import json
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.auth import extract_user_identity
from app.schemas.feedback import FeedbackModerationStatus
from app.services.db_manager import suggestions_db_manager
from app.services.suggestions_schema import SUGGESTION_TABLES, entity_feedback

TERMINAL_STATUSES = frozenset({"approved", "rejected"})
SUBMITTED_STATUSES = TERMINAL_STATUSES | {"pending"}


class SuggestionNotFoundError(LookupError):
    """Raised when a moderation decision targets a suggestion that does not exist."""


class SuggestionAlreadyModeratedError(Exception):
    """Raised when a moderation decision targets a suggestion that already has one."""

    def __init__(self, status: str) -> None:
        super().__init__(f"Suggestion already {status}")
        self.status = status


class AnalysisSubmittedError(Exception):
    """Raised when an analysis run would change a case analysis that was already submitted for moderation."""

    def __init__(self, status: str) -> None:
        super().__init__(f"Draft already submitted for moderation (status: {status})")
        self.status = status


class PendingDecisionUpdateError(Exception):
    """An interrupted update must be reconciled before another moderation decision."""

    def __init__(self) -> None:
        super().__init__("Check the unfinished court decision update before continuing.")


class StaleReconciliationError(Exception):
    """The verified outcome does not belong to the update that is waiting for one."""

    def __init__(self) -> None:
        super().__init__("This interrupted update was already resolved or replaced. Reload the analysis.")


class SuggestionService:
    """Stores suggestions in per-type Postgres tables using the default schema from the DSN.

    Uses the suggestions pool that the application lifespan initializes.
    """

    def __init__(self) -> None:
        self.tables = SUGGESTION_TABLES

    @contextmanager
    def _session_scope(self, session: Session | None) -> Generator[Session]:
        """Yield the caller's session unchanged, or a new one that commits when the block succeeds."""
        if session is not None:
            yield session
            return
        with suggestions_db_manager.get_session() as own_session:
            yield own_session
            own_session.commit()

    @staticmethod
    def _decided_status(table: str, column_status: str | None, payload: Any) -> str | None:
        """Return the moderation decision already recorded on a suggestion row, if any."""
        if table == "case_analyzer":
            return column_status if column_status in TERMINAL_STATUSES else None
        if column_status is not None:
            return column_status
        payload_status = payload.get("moderation_status") if isinstance(payload, dict) else None
        return str(payload_status) if payload_status is not None else None

    @contextmanager
    def lock_for_moderation(self, table: str, suggestion_id: int, *, resume_update: bool = False) -> Generator[Session]:
        """Lock an undecided suggestion row for the duration of one moderation decision.

        A concurrent decision on the same row waits for the lock, then sees the recorded
        decision and raises `SuggestionAlreadyModeratedError`. Pass the yielded session to
        the reads and writes of the decision: it commits when the block exits normally and
        rolls back when it raises, so a failed approval leaves the suggestion undecided.

        Raises:
            ValueError: `table` is not a suggestions table.
            SuggestionNotFoundError: no row has `suggestion_id`.
            SuggestionAlreadyModeratedError: the row already carries a decision.
            PendingDecisionUpdateError: an interrupted update awaits its outcome and `resume_update` is not set.
        """
        target = self.tables.get(table)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{table}'")
        metadata_column = target.c.data if table == "case_analyzer" else target.c.payload
        query = (
            sa.select(target.c.moderation_status, metadata_column)
            .where(target.c.id == suggestion_id)
            .with_for_update(of=target)
        )
        with suggestions_db_manager.get_session() as session:
            row = session.execute(query).first()
            if row is None:
                raise SuggestionNotFoundError(f"Suggestion {suggestion_id} not found in {table}")
            decided = self._decided_status(table, row[0], row[1])
            if decided is not None:
                raise SuggestionAlreadyModeratedError(decided)
            if table == "case_analyzer" and not resume_update and self._has_pending_update(row[1]):
                raise PendingDecisionUpdateError
            yield session
            session.commit()

    def lock_court_decision(self, session: Session, record_id: int) -> None:
        """Serialize updates from different suggestions across workers until the moderation transaction ends."""
        session.execute(
            sa.text("SELECT pg_advisory_xact_lock(hashtext('Court_Decisions'), :record_id)"), {"record_id": record_id}
        )

    def save_decision_data(self, session: Session, suggestion_id: int, data: dict[str, Any]) -> None:
        """Persist the locked analysis metadata without changing its workflow status."""
        target = self.tables["case_analyzer"]
        session.execute(sa.update(target).where(target.c.id == suggestion_id).values(data=self._to_jsonable(data)))

    @staticmethod
    def _to_jsonable(obj: Any) -> Any:
        """Recursively convert payload to JSON-serializable primitives."""
        if obj is None or isinstance(obj, (str, int, float, bool)):
            return obj
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            # Prefer float for JSON
            return float(obj)
        if isinstance(obj, dict):
            return {str(k): SuggestionService._to_jsonable(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple, set)):
            return [SuggestionService._to_jsonable(v) for v in obj]
        # Fallback to string representation
        return str(obj)

    @staticmethod
    def _extract_moderation_status(payload: Any) -> str | None:
        if isinstance(payload, dict):
            status = payload.get("moderation_status")
            if isinstance(status, str):
                stripped = status.strip()
                return stripped or None
        return None

    @staticmethod
    def _normalize_case_citation(value: Any) -> str | None:
        """Return a persistable citation, mapping model placeholders to SQL null."""
        if not isinstance(value, str):
            return None
        stripped = value.strip()
        if stripped.lower().rstrip(".") in {"", "na", "n/a", "none", "not applicable", "unknown"}:
            return None
        return stripped

    @staticmethod
    def _parse_json(val: Any) -> dict[str, Any] | None:
        """Parse a JSON value that may be a dict, string, or None."""
        if val is None:
            return None
        if isinstance(val, dict):
            return dict(val)
        try:
            return json.loads(val)
        except TypeError, ValueError:
            return None

    @classmethod
    def _has_pending_update(cls, data: Any) -> bool:
        """Return whether the data column of a case analysis holds an interrupted court decision update."""
        return bool((cls._parse_json(data) or {}).get("pending_court_decision"))

    def save_suggestion(
        self,
        payload: dict[str, Any],
        *,
        table: str = "generic",
        client_ip: str | None = None,
        user_agent: str | None = None,
        source: str | None = None,
        user: dict[str, Any] | None = None,
    ) -> int:
        token_sub = extract_user_identity(user)
        target = self.tables.get(table)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{table}'")

        with suggestions_db_manager.get_session() as session:
            status_value = self._extract_moderation_status(payload)
            safe_payload = self._to_jsonable(payload)
            # Case analyzer table stores JSON in 'data' column
            if table == "case_analyzer":
                values: dict[str, Any] = {
                    "data": safe_payload,
                    "moderation_status": status_value,
                }
                if hasattr(target.c, "client_ip"):
                    values["client_ip"] = client_ip
                if hasattr(target.c, "user_agent"):
                    values["user_agent"] = user_agent
                if hasattr(target.c, "source"):
                    values["source"] = source
                if hasattr(target.c, "token_sub"):
                    values["token_sub"] = token_sub
                if hasattr(target.c, "user_email") and token_sub:
                    values["user_email"] = token_sub
                if hasattr(target.c, "username") and user and user.get("name"):
                    values["username"] = user.get("name")
                # Extract case_citation from nested structure if present
                if hasattr(target.c, "case_citation"):
                    case_citation_value = None
                    if isinstance(payload.get("case_citation"), dict):
                        case_citation_value = payload["case_citation"].get("case_citation")
                    elif isinstance(payload.get("case_citation"), str):
                        case_citation_value = payload["case_citation"]
                    values["case_citation"] = self._normalize_case_citation(case_citation_value)
                stmt = target.insert().values(**values).returning(target.c.id)
            else:
                stmt = (
                    target.insert()
                    .values(
                        payload=safe_payload,
                        client_ip=client_ip,
                        user_agent=user_agent,
                        source=source,
                        token_sub=token_sub,
                        moderation_status=status_value,
                    )
                    .returning(target.c.id)
                )
            result = session.execute(stmt)
            session.commit()
            new_id = result.scalar_one()
            return int(new_id)

    def list_pending(self, table: str, limit: int = 100) -> list[dict[str, Any]]:
        target = self.tables.get(table)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{table}'")
        with suggestions_db_manager.get_session() as session:
            if table == "case_analyzer":
                # Select raw 'data' and filter in Python for moderation status
                cols = [target.c.id]
                created_col = getattr(target.c, "created_at", None)
                if created_col is not None:
                    cols.append(created_col)
                data_col = getattr(target.c, "data", None)
                if data_col is None:
                    return []
                cols.append(data_col)

                # Optional meta columns
                def _optional_column(name: str) -> sa.Column[Any] | None:
                    col = getattr(target.c, name, None)
                    if col is None:
                        return None
                    cols.append(col)
                    return col

                username_col = _optional_column("username")
                user_email_col = _optional_column("user_email")
                model_col = _optional_column("model")
                citation_col = _optional_column("case_citation")
                source_col = _optional_column("source")
                query = sa.select(*cols)
                query = query.where(target.c.moderation_status.is_(None))
                if created_col is not None:
                    query = query.order_by(created_col.desc())
                query = query.limit(limit * 2)
                rows = session.execute(query).mappings().all()

                results: list[dict[str, Any]] = []

                for r in rows:
                    raw_data = r.get("data")
                    payload: Any
                    if isinstance(raw_data, dict):
                        payload = raw_data
                    else:
                        try:
                            payload = json.loads(raw_data) if raw_data is not None else {}
                        except TypeError, ValueError:
                            payload = {}
                    status = payload.get("moderation_status") if isinstance(payload, dict) else None
                    if status in TERMINAL_STATUSES:
                        continue
                    results.append(
                        {
                            "id": r["id"],
                            "created_at": r.get("created_at"),
                            "payload": payload,
                            "source": r.get("source") if source_col is not None else None,
                            "username": r.get("username") if username_col is not None else None,
                            "user_email": r.get("user_email") if user_email_col is not None else None,
                            "model": r.get("model") if model_col is not None else None,
                            "case_citation": r.get("case_citation") if citation_col is not None else None,
                        }
                    )
                return results[:limit]

            # Default flow uses JSONB 'payload'
            pending_condition = sa.and_(
                target.c.moderation_status.is_(None),
                sa.or_(
                    ~target.c.payload.has_key("moderation_status"),
                    target.c.payload["moderation_status"].astext.is_(None),
                ),
            )
            query = (
                sa.select(
                    target.c.id,
                    target.c.created_at,
                    target.c.payload,
                    target.c.source,
                    target.c.token_sub,
                )
                .where(pending_condition)
                .order_by(target.c.created_at.desc())
                .limit(limit)
            )
            rows = session.execute(query).mappings().all()
            results = []
            for r in rows:
                row_dict = dict(r)
                email = row_dict.pop("token_sub", None)
                payload = row_dict.get("payload") or {}
                if not email and isinstance(payload, dict):
                    email = payload.get("submitter_email")
                row_dict["user_email"] = email
                results.append(row_dict)
            return results

    def get_suggestion_by_id(
        self,
        table: str,
        suggestion_id: int,
        *,
        token_sub: str | None = None,
        pending_only: bool = False,
        session: Session | None = None,
    ) -> dict[str, Any] | None:
        target = self.tables.get(table)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{table}'")

        with self._session_scope(session) as active_session:
            if table == "case_analyzer":
                cols = [target.c.id]
                created_col = getattr(target.c, "created_at", None)
                if created_col is not None:
                    cols.append(created_col)
                data_col = getattr(target.c, "data", None)
                if data_col is None:
                    return None
                cols.append(data_col)

                def _optional_column(name: str) -> sa.Column[Any] | None:
                    col = getattr(target.c, name, None)
                    if col is None:
                        return None
                    cols.append(col)
                    return col

                username_col = _optional_column("username")
                user_email_col = _optional_column("user_email")
                model_col = _optional_column("model")
                citation_col = _optional_column("case_citation")
                source_col = _optional_column("source")
                status_col = _optional_column("moderation_status")
                submitted_data_col = _optional_column("submitted_data")
                analyzer_col = _optional_column("analyzer")

                query = sa.select(*cols).where(target.c.id == suggestion_id)
                if token_sub:
                    ownership_filters: list[Any] = []
                    if username_col is not None:
                        ownership_filters.append(username_col == token_sub)
                    if user_email_col is not None:
                        ownership_filters.append(user_email_col == token_sub)
                    if ownership_filters:
                        query = query.where(sa.or_(*ownership_filters))
                    else:
                        return None
                if pending_only:
                    # Support both old format (NULL = pending) and new format (status = 'pending')
                    query = query.where(
                        sa.or_(
                            target.c.moderation_status.is_(None),
                            target.c.moderation_status == FeedbackModerationStatus.PENDING,
                        )
                    )
                row = active_session.execute(query).mappings().first()
                if not row:
                    return None

                # Parse data (legacy column - contains file info, full_text, etc.)
                raw_data = row.get("data")
                if isinstance(raw_data, dict):
                    legacy_data: Any = raw_data
                else:
                    try:
                        legacy_data = json.loads(raw_data) if raw_data is not None else {}
                    except TypeError, ValueError:
                        legacy_data = {}

                # Parse submitted_data (new column - contains user-edited analysis data)
                raw_submitted = row.get("submitted_data") if submitted_data_col is not None else None
                submitted_data: dict[str, Any] | None = None
                if raw_submitted is not None:
                    if isinstance(raw_submitted, dict):
                        submitted_data = raw_submitted
                    else:
                        try:
                            submitted_data = json.loads(raw_submitted)
                        except TypeError, ValueError:
                            submitted_data = None

                # Parse analyzer data
                raw_analyzer = row.get("analyzer") if analyzer_col is not None else None
                analyzer_data: dict[str, Any] | None = self._parse_json(raw_analyzer)

                # Priority: submitted_data > analyzer > legacy data
                if submitted_data:
                    payload: Any = submitted_data
                elif analyzer_data:
                    payload = analyzer_data
                else:
                    payload = legacy_data

                result = {
                    "id": row["id"],
                    "created_at": row.get("created_at"),
                    "payload": payload,
                    "data": legacy_data,  # Include legacy data for file_name, pdf_url access
                    "submitted_data": submitted_data,
                    "source": row.get("source") if source_col is not None else None,
                    "username": row.get("username") if username_col is not None else None,
                    "user_email": row.get("user_email") if user_email_col is not None else None,
                    "model": row.get("model") if model_col is not None else None,
                    "case_citation": row.get("case_citation") if citation_col is not None else None,
                    "moderation_status": row.get("moderation_status") if status_col is not None else None,
                }

                if pending_only:
                    status_val = result.get("moderation_status")
                    if status_val in TERMINAL_STATUSES:
                        return None

                return result

            query = sa.select(
                target.c.id,
                target.c.created_at,
                target.c.payload,
                target.c.source,
                target.c.token_sub,
                target.c.moderation_status,
            ).where(target.c.id == suggestion_id)

            if token_sub:
                query = query.where(target.c.token_sub == token_sub)

            if pending_only:
                query = query.where(target.c.moderation_status.is_(None)).where(
                    sa.or_(
                        ~target.c.payload.has_key("moderation_status"),
                        target.c.payload["moderation_status"].astext.is_(None),
                    )
                )

            row = active_session.execute(query).mappings().first()
            if not row:
                return None

            payload_value = row.get("payload")
            if isinstance(payload_value, dict):
                payload_data: Any = payload_value
            else:
                try:
                    payload_data = json.loads(payload_value) if payload_value is not None else {}
                except TypeError, ValueError:
                    payload_data = {}

            return {
                "id": row["id"],
                "created_at": row.get("created_at"),
                "payload": payload_data,
                "source": row.get("source"),
                "token_sub": row.get("token_sub"),
                "moderation_status": row.get("moderation_status"),
            }

    def mark_status(
        self,
        table: str,
        suggestion_id: int,
        status: str,
        moderator: str,
        note: str | None = None,
        merged_id: int | None = None,
        session: Session | None = None,
    ) -> None:
        if status not in TERMINAL_STATUSES:
            raise ValueError("status must be 'approved' or 'rejected'")
        target = self.tables.get(table)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{table}'")
        with self._session_scope(session) as active_session:
            if table == "case_analyzer":
                sel = sa.select(target.c.data).where(target.c.id == suggestion_id).limit(1)
                row = active_session.execute(sel).first()
                current: dict[str, Any]
                if row and isinstance(row[0], dict):
                    current = dict(row[0])
                else:
                    try:
                        current = json.loads(row[0]) if row else {}
                    except TypeError, ValueError:
                        current = {}
                current["moderation_status"] = status
                current["moderated_by"] = moderator
                current["moderation_note"] = note or ""
                if merged_id is not None:
                    current["merged_record_id"] = int(merged_id)
                json_ready = self._to_jsonable(current)
                upd = sa.update(target).where(target.c.id == suggestion_id).values(data=json_ready, moderation_status=status)
                active_session.execute(upd)
                return

            # Ensure concrete SQL types to avoid polymorphic unknown errors in to_jsonb
            status_json = sa.func.to_jsonb(sa.cast(sa.literal(status), sa.Text))
            moderator_json = sa.func.to_jsonb(sa.cast(sa.literal(moderator), sa.Text))
            note_json = sa.func.to_jsonb(sa.cast(sa.literal(note or ""), sa.Text))

            update_expr = sa.func.jsonb_set(
                sa.func.jsonb_set(
                    sa.func.jsonb_set(
                        target.c.payload,
                        "{moderation_status}",
                        status_json,
                        True,
                    ),
                    "{moderated_by}",
                    moderator_json,
                    True,
                ),
                "{moderation_note}",
                note_json,
                True,
            )
            if merged_id is not None:
                merged_id_json = sa.func.to_jsonb(sa.cast(sa.literal(merged_id), sa.Integer))
                update_expr = sa.func.jsonb_set(
                    update_expr,
                    "{merged_record_id}",
                    merged_id_json,
                    True,
                )
            stmt = sa.update(target).where(target.c.id == suggestion_id).values(payload=update_expr, moderation_status=status)
            active_session.execute(stmt)

    def get_case_analyzer_draft(self, draft_id: int) -> dict[str, Any] | None:
        """Get a case analyzer draft by ID. Returns the data payload or None if not found."""
        result = self.get_suggestion_by_id("case_analyzer", draft_id)
        if result is None:
            return None
        return result.get("payload", {})

    def update_case_analyzer_draft(self, draft_id: int, updates: dict[str, Any]) -> None:
        """Update a case analyzer draft by merging new fields into existing data."""
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            # Load existing data
            sel = sa.select(target.c.data).where(target.c.id == draft_id).limit(1)
            row = session.execute(sel).first()
            current: dict[str, Any]
            if row and isinstance(row[0], dict):
                current = dict(row[0])
            else:
                try:
                    current = json.loads(row[0]) if row else {}
                except TypeError, ValueError:
                    current = {}

            # Preserve critical fields if not explicitly being updated
            preserved_fields = ["pdf_url", "file_name", "full_text"]
            for field in preserved_fields:
                if field in current and field not in updates:
                    updates[field] = current[field]

            # Merge updates into existing data
            merged = {**current, **updates}
            status_value = self._extract_moderation_status(merged)
            json_ready = self._to_jsonable(merged)

            # Update the record
            upd = sa.update(target).where(target.c.id == draft_id).values(data=json_ready, moderation_status=status_value)
            session.execute(upd)
            session.commit()

    # Generic update method for backward compatibility
    def update_payload(
        self,
        table: str,
        suggestion_id: int,
        payload: dict[str, Any],
        session: Session | None = None,
    ) -> None:
        target = self.tables.get(table)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{table}'")
        with self._session_scope(session) as active_session:
            if table == "case_analyzer":
                sel = sa.select(target.c.data).where(target.c.id == suggestion_id).limit(1)
                row = active_session.execute(sel).first()
                current: dict[str, Any]
                if row and isinstance(row[0], dict):
                    current = dict(row[0])
                else:
                    try:
                        current = json.loads(row[0]) if row else {}
                    except TypeError, ValueError:
                        current = {}
                merged = {**current, **payload}
                status_value = self._extract_moderation_status(merged)
                json_ready = self._to_jsonable(merged)
                upd = (
                    sa.update(target)
                    .where(target.c.id == suggestion_id)
                    .values(data=json_ready, moderation_status=status_value)
                )
                active_session.execute(upd)
                return

            status_value = self._extract_moderation_status(payload)
            stmt = (
                sa.update(target)
                .where(target.c.id == suggestion_id)
                .values(payload=self._to_jsonable(payload), moderation_status=status_value)
            )
            active_session.execute(stmt)

    # ========================================================================
    # New structured column methods for case_analyzer
    # ========================================================================

    def update_analyzer_step(
        self,
        draft_id: int,
        step_name: str,
        step_data: dict[str, Any],
    ) -> None:
        """
        Update a single step in the analyzer column.

        The analyzer column stores AI analysis steps with reasoning/confidence.
        Each step is stored as a key in the JSONB object.

        Args:
            draft_id: The case analyzer record ID
            step_name: Name of the step (e.g., 'jurisdiction', 'col_extraction')
            step_data: Step data including result, confidence, reasoning, etc.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            # Load existing analyzer data
            sel = sa.select(target.c.analyzer).where(target.c.id == draft_id).limit(1)
            row = session.execute(sel).first()

            current: dict[str, Any] = {}
            if row and row[0]:
                if isinstance(row[0], dict):
                    current = dict(row[0])
                else:
                    try:
                        current = json.loads(row[0])
                    except TypeError, ValueError:
                        current = {}

            # Add/update the step
            current[step_name] = self._to_jsonable(step_data)

            # Keep the searchable column and recovery JSON synchronized in one update.
            values: dict[str, Any] = {"analyzer": current}
            if step_name == "case_citation" and hasattr(target.c, "case_citation"):
                values["case_citation"] = self._normalize_case_citation(step_data.get("case_citation"))

            upd = sa.update(target).where(target.c.id == draft_id).values(**values)
            session.execute(upd)
            session.commit()

    def clear_analyzer_steps(self, draft_id: int, step_names: list[str]) -> None:
        """Remove the given step keys from the analyzer column, keeping all other keys.

        Used before a non-resume re-run so results from a previous run (possibly
        under a different jurisdiction) cannot survive into the new analysis.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            sel = sa.select(target.c.analyzer).where(target.c.id == draft_id).limit(1)
            row = session.execute(sel).first()

            current: dict[str, Any] = {}
            if row and row[0]:
                if isinstance(row[0], dict):
                    current = dict(row[0])
                else:
                    try:
                        current = json.loads(row[0])
                    except TypeError, ValueError:
                        current = {}

            removals = set(step_names)
            remaining = {k: v for k, v in current.items() if k not in removals}
            if remaining == current:
                return

            upd = sa.update(target).where(target.c.id == draft_id).values(analyzer=remaining)
            session.execute(upd)
            session.commit()

    def get_analyzer_data(self, draft_id: int) -> dict[str, Any] | None:
        """
        Get the analyzer column data for a case analyzer record.

        Returns the analyzer JSONB data or None if not found.
        For backwards compatibility, returns empty dict if analyzer column is null.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            sel = sa.select(target.c.analyzer).where(target.c.id == draft_id).limit(1)
            row = session.execute(sel).first()

            if not row or row[0] is None:
                return {}

            if isinstance(row[0], dict):
                return dict(row[0])
            try:
                return json.loads(row[0])
            except TypeError, ValueError:
                return {}

    def set_submitted_data(
        self,
        draft_id: int,
        submitted_data: dict[str, Any],
    ) -> None:
        """
        Set the submitted_data column when user submits for approval.

        This also updates moderation_status to 'pending' and removes full_text
        from the data column (text can be re-extracted from PDF in Azure blob if needed).

        Args:
            draft_id: The case analyzer record ID
            submitted_data: The user-edited data submitted for moderation

        Raises:
            SuggestionAlreadyModeratedError: the draft was already approved or rejected.
            PendingDecisionUpdateError: an interrupted update of a court decision awaits its outcome.
        """
        target = self.tables["case_analyzer"]
        json_ready = self._to_jsonable(submitted_data)

        with suggestions_db_manager.get_session() as session:
            sel = sa.select(target.c.data, target.c.moderation_status).where(target.c.id == draft_id).with_for_update()
            row = session.execute(sel).first()
            if row and row[1] in TERMINAL_STATUSES:
                raise SuggestionAlreadyModeratedError(row[1])
            if row and self._has_pending_update(row[0]):
                raise PendingDecisionUpdateError

            updated_data = None
            if row and row[0]:
                current_data: dict[str, Any]
                if isinstance(row[0], dict):
                    current_data = dict(row[0])
                else:
                    try:
                        current_data = json.loads(row[0])
                    except TypeError, ValueError:
                        current_data = {}

                # Remove full_text from data column - it can be re-extracted from blob if needed
                if "full_text" in current_data:
                    del current_data["full_text"]
                    updated_data = self._to_jsonable(current_data)

            # Update the record
            values: dict[str, Any] = {
                "submitted_data": json_ready,
                "moderation_status": FeedbackModerationStatus.PENDING,
            }
            if updated_data is not None:
                values["data"] = updated_data

            upd = sa.update(target).where(target.c.id == draft_id).values(**values)
            session.execute(upd)
            session.commit()

    def get_submitted_data(self, draft_id: int) -> dict[str, Any] | None:
        """
        Get the submitted_data column for a case analyzer record.

        Returns the submitted_data JSONB or None if not set.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            sel = sa.select(target.c.submitted_data).where(target.c.id == draft_id).limit(1)
            row = session.execute(sel).first()

            if not row or row[0] is None:
                return None

            if isinstance(row[0], dict):
                return dict(row[0])
            try:
                return json.loads(row[0])
            except TypeError, ValueError:
                return None

    def get_case_analyzer_full(self, draft_id: int) -> dict[str, Any] | None:
        """
        Get complete case analyzer record with all columns.

        Returns a dict with:
        - id, created_at, username, user_email, model, case_citation
        - data: legacy data column (for backwards compat)
        - analyzer: AI analysis steps
        - submitted_data: user-submitted data for approval
        - moderation_status: current status
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            query = sa.select(
                target.c.id,
                target.c.created_at,
                target.c.username,
                target.c.user_email,
                target.c.model,
                target.c.case_citation,
                target.c.data,
                target.c.analyzer,
                target.c.submitted_data,
                target.c.moderation_status,
            ).where(target.c.id == draft_id)

            row = session.execute(query).mappings().first()
            if not row:
                return None

            return {
                "id": row["id"],
                "created_at": row["created_at"],
                "username": row["username"],
                "user_email": row["user_email"],
                "model": row["model"],
                "case_citation": row["case_citation"],
                "data": self._parse_json(row["data"]) or {},
                "analyzer": self._parse_json(row["analyzer"]) or {},
                "submitted_data": self._parse_json(row["submitted_data"]),
                "moderation_status": row["moderation_status"],
            }

    def get_display_data_for_moderation(self, draft_id: int) -> dict[str, Any] | None:
        """
        Get the data to display for moderation with backwards compatibility.

        Priority:
        1. submitted_data (new records with user submissions)
        2. data column (legacy records)

        Returns None if record not found.
        """
        record = self.get_case_analyzer_full(draft_id)
        if not record:
            return None

        # Prefer submitted_data if available
        if record.get("submitted_data"):
            return record["submitted_data"]

        # Fall back to legacy data column
        return record.get("data", {})

    def list_pending_case_analyzer(self, limit: int = 100) -> list[dict[str, Any]]:
        """
        List case analyzer records pending moderation.

        Uses moderation_status column as source of truth.
        Returns records where status is 'pending'.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            query = (
                sa.select(
                    target.c.id,
                    target.c.created_at,
                    target.c.username,
                    target.c.user_email,
                    target.c.model,
                    target.c.case_citation,
                    target.c.data,
                    target.c.analyzer,
                    target.c.submitted_data,
                    target.c.moderation_status,
                )
                .where(target.c.moderation_status == FeedbackModerationStatus.PENDING)
                .order_by(target.c.created_at.desc())
                .limit(limit)
            )

            rows = session.execute(query).mappings().all()

            results: list[dict[str, Any]] = []
            for r in rows:
                submitted = self._parse_json(r["submitted_data"])
                legacy_data = self._parse_json(r["data"]) or {}
                analyzer_data = self._parse_json(r["analyzer"]) or {}

                if submitted:
                    display_data = submitted
                elif analyzer_data:
                    display_data = analyzer_data
                else:
                    display_data = legacy_data

                results.append(
                    {
                        "id": r["id"],
                        "created_at": r["created_at"],
                        "username": r["username"],
                        "user_email": r["user_email"],
                        "model": r["model"],
                        "case_citation": r["case_citation"],
                        "payload": display_data,
                        "data": legacy_data,
                        "submitted_data": submitted,
                        "analyzer": self._parse_json(r["analyzer"]) or {},
                        "moderation_status": r["moderation_status"],
                    }
                )

            return results

    def list_all_case_analyzer(self, limit: int = 100) -> list[dict[str, Any]]:
        """
        List ALL case analyzer records regardless of moderation status.

        Used by admins/editors to view all submissions.
        Returns records ordered by created_at desc.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            query = (
                sa.select(
                    target.c.id,
                    target.c.created_at,
                    target.c.username,
                    target.c.user_email,
                    target.c.model,
                    target.c.case_citation,
                    target.c.data,
                    target.c.analyzer,
                    target.c.submitted_data,
                    target.c.moderation_status,
                )
                .order_by(target.c.created_at.desc())
                .limit(limit)
            )

            rows = session.execute(query).mappings().all()

            results: list[dict[str, Any]] = []
            for r in rows:
                submitted = self._parse_json(r["submitted_data"])
                legacy_data = self._parse_json(r["data"]) or {}
                analyzer_data = self._parse_json(r["analyzer"]) or {}

                if submitted:
                    display_data = submitted
                elif analyzer_data:
                    display_data = analyzer_data
                else:
                    display_data = legacy_data

                results.append(
                    {
                        "id": r["id"],
                        "created_at": r["created_at"],
                        "username": r["username"],
                        "user_email": r["user_email"],
                        "model": r["model"],
                        "case_citation": r["case_citation"],
                        "payload": display_data,
                        "data": legacy_data,
                        "submitted_data": submitted,
                        "analyzer": analyzer_data,
                        "moderation_status": r["moderation_status"],
                    }
                )

            return results

    def list_user_case_analyses(self, user_email: str, limit: int = 100) -> list[dict[str, Any]]:
        """
        List all case analyzer records for a specific user.

        Returns records owned by the user, ordered by created_at desc.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            query = (
                sa.select(
                    target.c.id,
                    target.c.created_at,
                    target.c.case_citation,
                    target.c.data,
                    target.c.submitted_data,
                    target.c.analyzer,
                    target.c.moderation_status,
                )
                .where(target.c.user_email == user_email)
                .order_by(target.c.created_at.desc())
                .limit(limit)
            )

            rows = session.execute(query).mappings().all()

            results: list[dict[str, Any]] = []
            for r in rows:
                # Parse data columns
                legacy_data = self._parse_json(r["data"]) or {}
                submitted = self._parse_json(r["submitted_data"])
                analyzer_data = self._parse_json(r["analyzer"]) or {}

                # Get case citation from column first, then try JSON data
                case_citation = r["case_citation"]
                if not case_citation:
                    # Try submitted_data first (user-edited)
                    if submitted and submitted.get("case_citation"):
                        case_citation = submitted["case_citation"]
                    # Then try analyzer data (AI-extracted)
                    # Structure is: analyzer.case_citation.case_citation
                    elif analyzer_data.get("case_citation"):
                        cc_data = analyzer_data["case_citation"]
                        if isinstance(cc_data, dict) and cc_data.get("case_citation"):
                            case_citation = cc_data["case_citation"]
                        elif isinstance(cc_data, str):
                            case_citation = cc_data
                    # Finally try legacy data
                    else:
                        case_citation = legacy_data.get("case_citation")

                # Get file name from legacy data
                file_name = legacy_data.get("file_name")

                # Format created_at
                created_at = r["created_at"]
                created_at_str = None
                if created_at and hasattr(created_at, "isoformat"):
                    created_at_str = created_at.isoformat()

                results.append(
                    {
                        "id": r["id"],
                        "created_at": created_at_str,
                        "case_citation": case_citation,
                        "file_name": file_name,
                        "moderation_status": r["moderation_status"] or "draft",
                    }
                )

            return results

    def update_moderation_status(
        self,
        draft_id: int,
        status: str,
    ) -> None:
        """Record the progress of an analysis run: 'draft', 'analyzing', 'completed' or 'failed'.

        Raises:
            AnalysisSubmittedError: the analysis was submitted for moderation, so its status belongs to the moderators.
        """
        valid_statuses = {"draft", "analyzing", "completed", "failed"}
        if status not in valid_statuses:
            raise ValueError(f"Invalid status '{status}'. Must be one of: {valid_statuses}")

        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            current = session.scalar(sa.select(target.c.moderation_status).where(target.c.id == draft_id).with_for_update())
            if current in SUBMITTED_STATUSES:
                raise AnalysisSubmittedError(current)
            upd = sa.update(target).where(target.c.id == draft_id).values(moderation_status=status)
            session.execute(upd)
            session.commit()

    def delete_case_analyzer(self, draft_id: int) -> bool:
        """
        Delete a case analyzer record.

        Returns True if a record was deleted, False if not found.
        """
        target = self.tables["case_analyzer"]
        with suggestions_db_manager.get_session() as session:
            data = session.scalar(sa.select(target.c.data).where(target.c.id == draft_id).with_for_update())
            if self._has_pending_update(data):
                raise PendingDecisionUpdateError
            result = cast(CursorResult[Any], session.execute(sa.delete(target).where(target.c.id == draft_id)))
            session.commit()
            return result.rowcount > 0

    def save_entity_feedback(
        self,
        *,
        entity_type: str,
        entity_id: str,
        entity_title: str | None,
        feedback_type: str,
        message: str,
        submitter_email: str,
        token_sub: str | None = None,
        client_ip: str | None = None,
        user_agent: str | None = None,
    ) -> int:
        with suggestions_db_manager.get_session() as session:
            stmt = (
                entity_feedback.insert()
                .values(
                    entity_type=entity_type,
                    entity_id=entity_id,
                    entity_title=entity_title,
                    feedback_type=feedback_type,
                    message=message,
                    submitter_email=submitter_email,
                    token_sub=token_sub,
                    client_ip=client_ip,
                    user_agent=user_agent,
                    moderation_status="pending",
                )
                .returning(entity_feedback.c.id)
            )
            result = session.execute(stmt)
            session.commit()
            return int(result.scalar_one())

    def list_pending_feedback(self, limit: int = 100) -> list[dict[str, Any]]:
        with suggestions_db_manager.get_session() as session:
            query = (
                sa.select(
                    entity_feedback.c.id,
                    entity_feedback.c.created_at,
                    entity_feedback.c.entity_type,
                    entity_feedback.c.entity_id,
                    entity_feedback.c.entity_title,
                    entity_feedback.c.feedback_type,
                    entity_feedback.c.message,
                    entity_feedback.c.submitter_email,
                    entity_feedback.c.moderation_status,
                )
                .where(entity_feedback.c.moderation_status == FeedbackModerationStatus.PENDING)
                .order_by(entity_feedback.c.created_at.desc())
                .limit(limit)
            )
            rows = session.execute(query).mappings().all()
            return [dict(r) for r in rows]

    def get_feedback_by_id(self, feedback_id: int) -> dict[str, Any] | None:
        with suggestions_db_manager.get_session() as session:
            query = sa.select(
                entity_feedback.c.id,
                entity_feedback.c.created_at,
                entity_feedback.c.entity_type,
                entity_feedback.c.entity_id,
                entity_feedback.c.entity_title,
                entity_feedback.c.feedback_type,
                entity_feedback.c.message,
                entity_feedback.c.submitter_email,
                entity_feedback.c.token_sub,
                entity_feedback.c.moderation_status,
            ).where(entity_feedback.c.id == feedback_id)
            row = session.execute(query).mappings().first()
            if not row:
                return None
            return dict(row)

    def count_pending_by_category(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        with suggestions_db_manager.get_session() as session:
            pending_queries: list[sa.Select] = []  # type: ignore[type-arg]
            pending_labels: list[str] = []

            for table_name, target in self.tables.items():
                if table_name == "generic":
                    continue
                if table_name == "case_analyzer":
                    pending_queries.append(
                        sa.select(sa.func.count())
                        .select_from(target)
                        .where(target.c.moderation_status == FeedbackModerationStatus.PENDING)
                    )
                else:
                    pending_queries.append(
                        sa.select(sa.func.count())
                        .select_from(target)
                        .where(
                            sa.and_(
                                target.c.moderation_status.is_(None),
                                ~target.c.payload.has_key("moderation_status"),
                            )
                        )
                    )
                pending_labels.append(table_name)

            pending_queries.append(
                sa.select(sa.func.count())
                .select_from(entity_feedback)
                .where(entity_feedback.c.moderation_status == FeedbackModerationStatus.PENDING)
            )
            pending_labels.append("feedback")

            combined = sa.union_all(*pending_queries)
            rows = session.execute(combined).fetchall()
            for label, row in zip(pending_labels, rows, strict=True):
                counts[label] = row[0]

        return counts

    def update_feedback_status(self, feedback_id: int, status: str) -> bool:
        valid = set(FeedbackModerationStatus)
        if status not in valid:
            raise ValueError(f"Invalid feedback status '{status}'. Must be one of: {valid}")
        with suggestions_db_manager.get_session() as session:
            result = cast(
                CursorResult[Any],
                session.execute(
                    sa.update(entity_feedback).where(entity_feedback.c.id == feedback_id).values(moderation_status=status)
                ),
            )
            session.commit()
            return result.rowcount > 0
