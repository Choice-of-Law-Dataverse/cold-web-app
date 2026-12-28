from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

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


def submitted_names(submitted: Any) -> list[str]:
    """Return the names in a submitted list or comma-separated text, without blanks."""
    if not has_value(submitted):
        return []
    names = submitted if isinstance(submitted, (list, tuple)) else str(submitted).split(",")
    return [name for name in (str(name).strip() for name in names) if name]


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

    THEME_LINKS: ClassVar[dict[str, dict[str, str]]] = {
        "Domestic_Instruments": {
            "link_table": "_nc_m2m_Domestic_Instru_Themes",
            "left_key": "Domestic_Instruments_id",
            "right_key": "Themes_id",
        },
        "Literature": {
            "link_table": "_nc_m2m_Themes_Literature",
            "left_key": "Literature_id",
            "right_key": "Themes_id",
        },
    }
    """Target table -> the NocoDB table that links its records to themes."""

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

    def _find_jurisdiction_id(self, session: Session, value: str) -> int | None:
        """Return the id of the jurisdiction whose id, ISO3 code or name is `value`, in that order."""
        jurisdictions = sa.Table("Jurisdictions", self.metadata, autoload_with=self.engine)
        matches = [
            sa.func.lower(jurisdictions.c.Alpha_3_Code) == value.lower(),
            sa.func.lower(jurisdictions.c.Name) == value.lower(),
        ]
        try:
            matches.insert(0, jurisdictions.c.id == int(value))
        except ValueError:
            pass
        for match in matches:
            found = session.execute(sa.select(jurisdictions.c.id).where(match)).scalar_one_or_none()
            if found is not None:
                return int(found)
        return None

    def _find_theme_id(self, session: Session, value: str) -> int | None:
        """Return the id of the theme named `value`, ignoring case."""
        themes = sa.Table("Themes", self.metadata, autoload_with=self.engine)
        query = sa.select(themes.c.id).where(sa.func.lower(themes.c.Theme) == value.lower())
        return session.execute(query).scalar_one_or_none()

    def _link(
        self, link: dict[str, str] | None, record_id: int, submitted: Any, find_id: Callable[[Session, str], int | None]
    ) -> list[str]:
        """Link a record to each submitted name that `find_id` knows, and return the names it does not know.

        `submitted` is a list or comma-separated text. Text is tried as one name before it is split, because
        names such as "Moldova, Republic of" have commas.
        """
        names = submitted_names(submitted)
        if link is None or not names:
            return names
        with self.Session() as session:
            if not isinstance(submitted, (list, tuple)):
                text = str(submitted).strip()
                if find_id(session, text) is not None:
                    names = [text]
            found = {name: find_id(session, name) for name in names}

            link_table = sa.Table(link["link_table"], self.metadata, autoload_with=self.engine)
            left, right = link_table.c[link["left_key"]], link_table.c[link["right_key"]]
            for linked_id in dict.fromkeys(found_id for found_id in found.values() if found_id is not None):
                exists = sa.select(sa.literal(1)).where(left == record_id, right == linked_id).limit(1)
                if session.execute(exists).scalar_one_or_none() is None:
                    session.execute(link_table.insert().values({left.name: record_id, right.name: linked_id}))
            session.commit()
        return [name for name, found_id in found.items() if found_id is None]

    def link_jurisdictions(self, table_name: str, record_id: int, submitted: Any) -> list[str]:
        """Link a record to jurisdictions given by id, ISO3 code or name.

        Returns the submitted jurisdictions that were not recognised.
        """
        return self._link(self.JURISDICTION_LINKS.get(table_name), record_id, submitted, self._find_jurisdiction_id)

    def link_themes(self, table_name: str, record_id: int, submitted: Any) -> list[str]:
        """Link a record to existing themes given by name. Never creates a theme.

        Returns the submitted themes that were not recognised.
        """
        return self._link(self.THEME_LINKS.get(table_name), record_id, submitted, self._find_theme_id)
