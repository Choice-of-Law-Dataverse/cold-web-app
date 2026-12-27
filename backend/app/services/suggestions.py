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
from app.services.suggestions_schema import SUGGESTION_TABLES, entity_feedback, suggestions_case_analyzer

TERMINAL_STATUSES = frozenset({"approved", "rejected"})


class SuggestionNotFoundError(LookupError):
    """Raised when a moderation decision targets a suggestion that does not exist."""


class SuggestionAlreadyModeratedError(Exception):
    """Raised when a moderation decision targets a suggestion that already has one."""

    def __init__(self, status: str) -> None:
        super().__init__(f"Suggestion already {status}")
        self.status = status


def to_jsonable(obj: Any) -> Any:
    """Recursively convert a payload to JSON-serializable primitives, falling back to text."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(v) for v in obj]
    return str(obj)


def parse_json(val: Any) -> dict[str, Any] | None:
    """Parse a JSON value that may be a dict, string, or None."""
    if val is None:
        return None
    if isinstance(val, dict):
        return dict(val)
    try:
        return json.loads(val)
    except TypeError, ValueError:
        return None


class SuggestionService:
    """Stores suggested records in per-type Postgres tables using the default schema from the DSN, and entity feedback.

    Case analyses pass through more stages and have their own `CaseAnalysisStore`.
    Uses the suggestions pool that the application lifespan initializes.
    """

    def __init__(self) -> None:
        self.tables = SUGGESTION_TABLES

    def _table(self, name: str) -> sa.Table:
        target = self.tables.get(name)
        if target is None:
            raise ValueError(f"Unknown suggestions table '{name}'")
        return target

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
    def _decided_status(column_status: str | None, payload: Any) -> str | None:
        """Return the moderation decision already recorded on a suggestion row, if any."""
        if column_status is not None:
            return column_status
        payload_status = payload.get("moderation_status") if isinstance(payload, dict) else None
        return str(payload_status) if payload_status is not None else None

    @contextmanager
    def lock_for_moderation(self, table: str, suggestion_id: int) -> Generator[Session]:
        """Lock an undecided suggestion row for the duration of one moderation decision.

        A concurrent decision on the same row waits for the lock, then sees the recorded
        decision and raises `SuggestionAlreadyModeratedError`. Pass the yielded session to
        the reads and writes of the decision: it commits when the block exits normally and
        rolls back when it raises, so a failed approval leaves the suggestion undecided.

        Raises:
            ValueError: `table` is not a suggestions table.
            SuggestionNotFoundError: no row has `suggestion_id`.
            SuggestionAlreadyModeratedError: the row already carries a decision.
        """
        target = self._table(table)
        query = (
            sa.select(target.c.moderation_status, target.c.payload)
            .where(target.c.id == suggestion_id)
            .with_for_update(of=target)
        )
        with suggestions_db_manager.get_session() as session:
            row = session.execute(query).first()
            if row is None:
                raise SuggestionNotFoundError(f"Suggestion {suggestion_id} not found in {table}")
            decided = self._decided_status(row[0], row[1])
            if decided is not None:
                raise SuggestionAlreadyModeratedError(decided)
            yield session
            session.commit()

    @staticmethod
    def _extract_moderation_status(payload: Any) -> str | None:
        if isinstance(payload, dict):
            status = payload.get("moderation_status")
            if isinstance(status, str):
                stripped = status.strip()
                return stripped or None
        return None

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
        target = self._table(table)
        stmt = (
            target.insert()
            .values(
                payload=to_jsonable(payload),
                client_ip=client_ip,
                user_agent=user_agent,
                source=source,
                token_sub=extract_user_identity(user),
                moderation_status=self._extract_moderation_status(payload),
            )
            .returning(target.c.id)
        )
        with suggestions_db_manager.get_session() as session:
            result = session.execute(stmt)
            session.commit()
            return int(result.scalar_one())

    def list_pending(self, table: str, limit: int = 100) -> list[dict[str, Any]]:
        target = self._table(table)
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
        with suggestions_db_manager.get_session() as session:
            rows = session.execute(query).mappings().all()
        results = []
        for r in rows:
            row_dict: dict[str, Any] = {**r}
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
        session: Session | None = None,
    ) -> dict[str, Any] | None:
        target = self._table(table)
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

        with self._session_scope(session) as active_session:
            row = active_session.execute(query).mappings().first()
            if not row:
                return None
            return {
                "id": row["id"],
                "created_at": row["created_at"],
                "payload": parse_json(row["payload"]) or {},
                "source": row["source"],
                "token_sub": row["token_sub"],
                "moderation_status": row["moderation_status"],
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
        target = self._table(table)
        with self._session_scope(session) as active_session:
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
        """Return how many submissions wait for moderation, by suggestions table, plus case analyses and feedback."""
        pending_queries: dict[str, sa.Select[tuple[int]]] = {
            table_name: sa.select(sa.func.count())
            .select_from(target)
            .where(target.c.moderation_status.is_(None), ~target.c.payload.has_key("moderation_status"))
            for table_name, target in self.tables.items()
            if table_name != "generic"
        }
        for label, target in (("case_analyzer", suggestions_case_analyzer), ("feedback", entity_feedback)):
            pending_queries[label] = (
                sa.select(sa.func.count())
                .select_from(target)
                .where(target.c.moderation_status == FeedbackModerationStatus.PENDING)
            )
        with suggestions_db_manager.get_session() as session:
            rows = session.execute(sa.union_all(*pending_queries.values())).fetchall()
        return {label: row[0] for label, row in zip(pending_queries, rows, strict=True)}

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
