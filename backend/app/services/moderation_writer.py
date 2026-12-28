from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.config import config
from app.services.db_manager import db_manager

PUBLISHED_DATE_FORMAT = "%d.%m.%Y"


def parse_day(value: Any) -> date | None:
    """Return the day a date in the published or ISO format names, or None when it is not a full day."""
    text = str(value or "").strip()
    try:
        return date.strptime(text, PUBLISHED_DATE_FORMAT)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


@dataclass(frozen=True)
class SavedRecord:
    """A record just added to CoLD, and the submitted fields that may be missing from it."""

    record_id: int
    unsaved_fields: list[str]


def has_value(value: Any) -> bool:
    """Return whether a submitted value holds anything to save. `False` and 0 do."""
    if isinstance(value, str):
        return bool(value.strip())
    return value is not None and value != [] and value != {}


class MainDBWriter:
    READ_ONLY_FIELDS: ClassVar[set[str]] = {
        "added_by",
        "created_by",
        "last_modified",
        "last_modified_by",
    }

    def __init__(self, engine: Engine | None = None) -> None:
        """Write to the main database through `engine`, defaulting to the lifespan-owned pool."""
        self.engine = engine if engine is not None else db_manager.get_engine()
        # Target schema from env (NocoDB schema)
        self.schema = config.NOCODB_POSTGRES_SCHEMA
        self.metadata = sa.MetaData(schema=self.schema)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)

    # Mapping from suggestion payload keys (snake_case) to NocoDB column names (Pascal/Title case)
    COLUMN_MAPPINGS: ClassVar[dict[str, dict[str, str]]] = {
        "Court_Decisions": {
            "case_citation": "Case_Citation",
            "official_source_url": "Official_Source__URL_",
            # removed: official_source_pdf
            "abstract": "Abstract",
            "internal_notes": "Internal_Notes",
            "english_translation": "English_Translation",
            "pil_provisions": "PIL_Provisions",
            "choice_of_law_issue": "Choice_of_Law_Issue",
            "courts_position": "Court_s_Position",
            "text_of_relevant_legal_provisions": "Text_of_the_Relevant_Legal_Provisions",
            "translated_excerpt": "Translated_Excerpt",
            "quote": "Quote",
            "copyright_issues": "Copyright_Issues",
            "relevant_facts": "Relevant_Facts",
            "id_number": "ID_Number",
            "case_rank": "Case_Rank",
            "decision_date": "Date_of_Judgment",
            "original_text": "Original_Text",
            "created": "Created",
            "date": "Date",
            "case_title": "Case_Title",
            "instance": "Instance",
            "official_keywords": "Official_Keywords",
            "publication_date_iso": "Publication_Date_ISO",
        },
        # Domestic Instruments
        "Domestic_Instruments": {
            "title_en": "Title__in_English_",
            "official_title": "Official_Title",
            "entry_into_force": "Entry_Into_Force",
            "source_url": "Source__URL_",
            # removed: source_pdf
            "publication_date": "Publication_Date",
            "abbreviation": "Abbreviation",
            "status": "Status",
            "compatible_hcch_principles": "Compatible_With_the_HCCH_Principles_",
            "compatible_uncitral_model_law": "Compatible_With_the_UNCITRAL_Model_Law_",
            "date_year_of_entry_into_force": "Date",
        },
        # Regional Instruments
        "Regional_Instruments": {
            "abbreviation": "Abbreviation",
            "title": "Title",
            "url": "URL",
            # removed: attachment
            "instrument_date": "Date",
        },
        # International Instruments
        "International_Instruments": {
            "name": "Name",
            "url": "URL",
            # removed: attachment
            "instrument_date": "Date",
        },
        # Literature
        "Literature": {
            "publication_year": "Publication_Year",
            "author": "Author",
            "title": "Title",
            "publication_title": "Publication_Title",
            "isbn": "ISBN",
            "issn": "ISSN",
            "doi": "DOI",
            "url": "Url",
            "publication_date": "Date",
        },
        # Case Analyzer (maps normalized fields to Court_Decisions columns)
        # Note: Some fields are combined into Internal_Notes via prepare_case_analyzer_for_court_decisions()
        "Case_Analyzer": {
            "case_citation": "Case_Citation",
            "date": "Date_of_Judgment",
            "abstract": "Abstract",
            "relevant_facts": "Relevant_Facts",
            "pil_provisions": "PIL_Provisions",
            "choice_of_law_issue": "Choice_of_Law_Issue",
            "courts_position": "Court_s_Position",
            "choice_of_law_sections": "Quote",
            "internal_notes": "Internal_Notes",
            # jurisdiction is used for linking, not direct column mapping
        },
    }

    JURISDICTION_LINKS: ClassVar[dict[str, dict[str, str]]] = {
        "Court_Decisions": {
            "link_table": "_nc_m2m_Jurisdictions_Court_Decisions",
            "left_key": "Court_Decisions_id",
            "right_key": "Jurisdictions_id",
        },
        "Domestic_Instruments": {
            "link_table": "_nc_m2m_Jurisdictions_Domestic_Instru",
            "left_key": "Domestic_Instruments_id",
            "right_key": "Jurisdictions_id",
        },
        "Literature": {
            "link_table": "_nc_m2m_Jurisdictions_Literature",
            "left_key": "Literature_id",
            "right_key": "Jurisdictions_id",
        },
    }
    """Target table -> the NocoDB table that links its records to jurisdictions."""

    # Field labels for metadata in Internal_Notes
    CASE_ANALYZER_METADATA_LABELS: ClassVar[dict[str, str]] = {
        "jurisdiction_type": "Jurisdiction Type",
        "theme": "Theme",
        "model": "AI Model",
    }

    @staticmethod
    def _parse_date(val: Any) -> Any:
        if val is None:
            return None
        if isinstance(val, date):
            return val
        if isinstance(val, str):
            if not val.strip():
                return None
            try:
                return datetime.fromisoformat(val).date()
            except ValueError:
                return val
        return val

    @staticmethod
    def _to_bool(val: Any) -> Any:
        if val is None or isinstance(val, bool):
            return val
        if isinstance(val, str):
            s = val.strip().lower()
            if s in {"true", "1", "yes", "y"}:
                return True
            if s in {"false", "0", "no", "n"}:
                return False
            if s == "":
                return None
        return val

    @staticmethod
    def _to_number(val: Any, integer: bool) -> Any:
        if val is None or isinstance(val, (int, float, Decimal)):
            return int(val) if integer and isinstance(val, (int, float, Decimal)) else val
        if isinstance(val, str):
            s = val.strip()
            if s == "":
                return None
            try:
                return int(s) if integer else float(s)
            except ValueError:
                return val
        return val

    def insert_record(self, table_name: str, data: dict[str, Any]) -> SavedRecord:
        """Insert the values that have a column in `table_name` and report the submitted fields that have none."""
        # Reflect table structure lazily
        table = sa.Table(table_name, self.metadata, autoload_with=self.engine)
        valid_columns = {col.name for col in table.columns}
        # Select mapping for this table if available
        mapping = self.COLUMN_MAPPINGS.get(table_name, {})

        coerced: dict[str, Any] = {}
        unsaved: list[str] = []
        for key, value in data.items():
            if key in self.READ_ONLY_FIELDS:
                continue
            db_key = mapping.get(key, key)
            if db_key not in valid_columns:
                if has_value(value):
                    unsaved.append(key)
                continue
            col = table.c[db_key]
            # Treat empty string as NULL for non-text columns
            if (
                isinstance(col.type, (sa.Integer, sa.Numeric, sa.Date, sa.Boolean))
                and isinstance(value, str)
                and value.strip() == ""
            ):
                coerced[db_key] = None
                continue
            # Coerce based on actual column type
            if isinstance(col.type, sa.Date):
                coerced[db_key] = self._parse_date(value)
            elif isinstance(col.type, sa.Boolean):
                coerced[db_key] = self._to_bool(value)
            elif isinstance(col.type, sa.Integer):
                coerced[db_key] = self._to_number(value, integer=True)
            elif isinstance(col.type, sa.Numeric):
                coerced[db_key] = self._to_number(value, integer=False)
            else:
                coerced[db_key] = value

        with self.Session() as session:
            if not coerced:
                raise ValueError(f"No valid columns to insert for table {table_name}")
            stmt = table.insert().values(**coerced).returning(table.c.id)
            result = session.execute(stmt)
            new_id = result.scalar_one()
            session.commit()
            return SavedRecord(int(new_id), unsaved)

    def prepare_case_analyzer_for_court_decisions(self, normalized: dict[str, Any]) -> dict[str, Any]:
        """
        Transform normalized case_analyzer data into Court_Decisions-compatible format.
        Combines multiple metadata fields into Internal_Notes.

        The decision date is the date of judgment, a column that takes only full days. It also
        fills the general date, in the published format that search sorts by. Anything less than
        a full day, such as a year, fills only the general date.
        """
        prepared: dict[str, Any] = {}

        # Direct mappings
        if normalized.get("case_citation"):
            prepared["case_citation"] = normalized["case_citation"]
        if normalized.get("date"):
            day = parse_day(normalized["date"])
            if day is None:
                prepared["date"] = normalized["date"]
            else:
                prepared["decision_date"] = day.isoformat()
                prepared["date"] = day.strftime(PUBLISHED_DATE_FORMAT)
        if normalized.get("abstract"):
            prepared["abstract"] = normalized["abstract"]
        if normalized.get("relevant_facts"):
            prepared["relevant_facts"] = normalized["relevant_facts"]
        if normalized.get("pil_provisions"):
            prepared["pil_provisions"] = normalized["pil_provisions"]
        if normalized.get("choice_of_law_issue"):
            prepared["choice_of_law_issue"] = normalized["choice_of_law_issue"]
        if normalized.get("courts_position"):
            prepared["courts_position"] = normalized["courts_position"]
        for opinion in ("obiter_dicta", "dissenting_opinions"):
            text = str(normalized.get(opinion) or "").strip()
            if text:
                prepared[opinion] = text
        if normalized.get("choice_of_law_sections"):
            prepared["quote"] = normalized["choice_of_law_sections"]

        # Store jurisdiction for linking (not a direct column)
        if normalized.get("jurisdiction"):
            prepared["jurisdiction"] = normalized["jurisdiction"]

        # Combine metadata fields into Internal_Notes
        notes_parts: list[str] = []
        for field_key, label in self.CASE_ANALYZER_METADATA_LABELS.items():
            if normalized.get(field_key):
                notes_parts.append(f"{label}: {normalized[field_key]}")
        if notes_parts:
            prepared["internal_notes"] = "\n".join(notes_parts)

        return prepared

    # --- Jurisdictions linking helpers ---
    def _resolve_jurisdiction_ids(self, raw_value: Any) -> list[int | None]:
        """Return the Jurisdictions.id of each jurisdiction in user input, or None for one that is not recognised.
        Accepts: integer id, numeric string id, ISO3 code (Alpha_3_Code), or Name; comma-separated list supported.
        """
        if raw_value is None:
            return []
        values: list[str]
        if isinstance(raw_value, (list, tuple)):
            values = [str(v) for v in raw_value]
        else:
            values = [s.strip() for s in str(raw_value).split(",")]
        values = [v for v in values if v]
        if not values:
            return []

        jur_table = sa.Table("Jurisdictions", self.metadata, autoload_with=self.engine)
        found: list[int | None] = []
        with self.Session() as session:
            for v in values:
                # Try numeric id first
                try:
                    vid = int(v)
                except ValueError:
                    vid = None
                if vid is not None:
                    q = sa.select(jur_table.c.id).where(jur_table.c.id == vid)
                    row = session.execute(q).scalar_one_or_none()
                    if row is not None:
                        found.append(int(row))
                        continue
                # Try ISO3 code (Alpha_3_Code)
                q = sa.select(jur_table.c.id).where(sa.func.lower(jur_table.c.Alpha_3_Code) == v.lower())
                row = session.execute(q).scalar_one_or_none()
                if row is not None:
                    found.append(int(row))
                    continue
                # Try exact name match (case-insensitive)
                q = sa.select(jur_table.c.id).where(sa.func.lower(jur_table.c.Name) == v.lower())
                row = session.execute(q).scalar_one_or_none()
                found.append(int(row) if row is not None else None)
        return found

    def link_jurisdictions(self, table_name: str, record_id: int, jurisdiction_value: Any) -> bool:
        """Link one or more jurisdictions to a record using NocoDB m2m link tables.
        table_name: target main table (e.g., 'Court_Decisions')
        jurisdiction_value: input that can be an id, ISO3, Name, or comma-separated values.

        Returns whether every jurisdiction was recognised and linked.
        """
        meta = self.JURISDICTION_LINKS.get(table_name)
        if not meta:
            return False
        resolved = self._resolve_jurisdiction_ids(jurisdiction_value)
        jur_ids = [jid for jid in resolved if jid is not None]
        if not jur_ids:
            return False

        link_table = sa.Table(meta["link_table"], self.metadata, autoload_with=self.engine)
        left_col = link_table.c[meta["left_key"]]
        right_col = link_table.c[meta["right_key"]]
        with self.Session() as session:
            for jid in jur_ids:
                # Avoid duplicate link
                exists_q = sa.select(sa.literal(1)).where(sa.and_(left_col == record_id, right_col == jid)).limit(1)
                exists = session.execute(exists_q).scalar_one_or_none()
                if exists is None:
                    session.execute(link_table.insert().values({meta["left_key"]: record_id, meta["right_key"]: jid}))
            session.commit()
        return len(jur_ids) == len(resolved)
