#!/usr/bin/env python3
"""
Test case analyzer suggestion insertion into Court_Decisions table.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from app.services.moderation_writer import MainDBWriter
from app.services.suggestion_approval import approve_case_analyzer, normalize_case_analyzer_payload, prepare_nocodb_data

type PayloadBuilder = Callable[..., dict[str, Any]]

SUBMITTED_AT = datetime(2026, 4, 26, 19, 18, 49, 906107, tzinfo=UTC)


def _nocodb_data_for(payload: dict[str, Any]) -> dict[str, Any]:
    writer = MainDBWriter.__new__(MainDBWriter)
    normalized = normalize_case_analyzer_payload(payload, {"id": 1, "created_at": SUBMITTED_AT})
    return prepare_nocodb_data(writer, writer.prepare_case_analyzer_for_court_decisions(normalized))


def _new_format(**dates: Any) -> dict[str, Any]:
    return {"abstract": "Abstract", **dates}


def _old_format(**dates: Any) -> dict[str, Any]:
    return {"data": {"abstract": "Abstract", **dates}}


class TestCaseAnalyzerInsertion:
    """Tests for case analyzer insertion into Court_Decisions table."""

    def test_prepare_case_analyzer_for_court_decisions_basic(self):
        """Test basic transformation of normalized case analyzer data."""
        # Create a mock writer (we don't need real DB connection for this test)
        with patch.object(MainDBWriter, "__init__", return_value=None):
            writer = MainDBWriter()
            # Mock normalized case analyzer data
            normalized = {
                "case_citation": "Smith v. Jones [2024] EWCA Civ 123",
                "date": "2024-03-15",
                "abstract": "This case deals with choice of law in contract disputes.",
                "relevant_facts": "The parties entered into a contract in 2020.",
                "pil_provisions": "Rome I Regulation, Article 3",
                "choice_of_law_issue": "Which law governs the contract?",
                "courts_position": "The court held that English law applies.",
                "jurisdiction": "United Kingdom",
                "jurisdiction_type": "Common Law",
                "choice_of_law_sections": "Section 3",
                "theme": "Contract Law",
                "model": "gpt-4",
            }

            result = writer.prepare_case_analyzer_for_court_decisions(normalized)

            # Check direct mappings
            assert result["case_citation"] == "Smith v. Jones [2024] EWCA Civ 123"
            assert result["date"] == "2024-03-15"
            assert result["abstract"] == "This case deals with choice of law in contract disputes."
            assert result["relevant_facts"] == "The parties entered into a contract in 2020."
            assert result["pil_provisions"] == "Rome I Regulation, Article 3"
            assert result["choice_of_law_issue"] == "Which law governs the contract?"
            assert result["courts_position"] == "The court held that English law applies."
            assert result["jurisdiction"] == "United Kingdom"

            # Check that metadata is combined in internal_notes
            assert "internal_notes" in result
            assert "Jurisdiction Type: Common Law" in result["internal_notes"]
            assert result["quote"] == "Section 3"
            assert "Theme: Contract Law" in result["internal_notes"]
            assert "AI Model: gpt-4" in result["internal_notes"]

    def test_prepare_case_analyzer_for_court_decisions_minimal(self):
        """Test transformation with minimal data."""
        with patch.object(MainDBWriter, "__init__", return_value=None):
            writer = MainDBWriter()

            normalized = {
                "case_citation": "Test Case [2024]",
                "jurisdiction": "Germany",
            }

            result = writer.prepare_case_analyzer_for_court_decisions(normalized)

            assert result["case_citation"] == "Test Case [2024]"
            assert result["jurisdiction"] == "Germany"
            # Should not have internal_notes if no metadata present
            assert "internal_notes" not in result

    def test_prepare_case_analyzer_for_court_decisions_empty_values(self):
        """Test transformation with None/empty values."""
        with patch.object(MainDBWriter, "__init__", return_value=None):
            writer = MainDBWriter()

            normalized = {
                "case_citation": None,
                "date": None,
                "abstract": "",
                "jurisdiction": "France",
                "jurisdiction_type": "",
                "theme": None,
            }

            result = writer.prepare_case_analyzer_for_court_decisions(normalized)

            # Should only include non-empty values
            assert "case_citation" not in result
            assert "date" not in result
            assert "abstract" not in result
            assert result["jurisdiction"] == "France"
            # Empty/None metadata should not appear in internal_notes
            assert "internal_notes" not in result

    def test_prepare_case_analyzer_for_court_decisions_all_fields(self):
        """Test transformation with all possible fields."""
        with patch.object(MainDBWriter, "__init__", return_value=None):
            writer = MainDBWriter()

            normalized = {
                "case_citation": "Complete Case [2024]",
                "date": "2024-01-01",
                "abstract": "Full abstract",
                "relevant_facts": "Full facts",
                "pil_provisions": "Full provisions",
                "choice_of_law_issue": "Full issue",
                "courts_position": "Full position",
                "jurisdiction": "United States",
                "jurisdiction_type": "Federal Common Law",
                "choice_of_law_sections": "Sections 1-5",
                "theme": "International Commerce",
                "model": "gpt-4-turbo",
                "username": "test_user",
                "user_email": "test@example.com",
            }

            result = writer.prepare_case_analyzer_for_court_decisions(normalized)

            # Check all expected fields are present
            # 7 direct fields: case_citation, date, abstract, relevant_facts, pil_provisions,
            #                  choice_of_law_issue, courts_position
            # 1 linking field: jurisdiction
            # 1 combined field: internal_notes (from metadata)
            expected_field_count = 10
            assert len(result) == expected_field_count
            assert result["case_citation"] == "Complete Case [2024]"
            assert result["jurisdiction"] == "United States"

            # Check internal notes contains all metadata
            notes = result["internal_notes"]
            assert "Jurisdiction Type: Federal Common Law" in notes
            assert result["quote"] == "Sections 1-5"
            assert "Theme: International Commerce" in notes
            assert "AI Model: gpt-4-turbo" in notes

            # username and user_email should not be in the result
            assert "username" not in result
            assert "user_email" not in result

    def test_insert_record_maps_id_number_and_ignores_legacy_audit_fields(self):
        engine = sa.create_engine("sqlite://")
        metadata = sa.MetaData()
        court_decisions = sa.Table(
            "Court_Decisions",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("ID_Number", sa.String),
            sa.Column("created_by", sa.String),
        )
        metadata.create_all(engine)

        writer = MainDBWriter.__new__(MainDBWriter)
        writer.engine = engine
        writer.schema = None
        writer.metadata = sa.MetaData()
        writer.Session = sessionmaker(bind=engine, expire_on_commit=False)

        record_id = writer.insert_record(
            "Court_Decisions",
            {
                "id_number": "case-123",
                "created_by": "must-not-be-written",
            },
        )

        with engine.connect() as connection:
            row = connection.execute(
                sa.select(court_decisions.c.ID_Number, court_decisions.c.created_by).where(court_decisions.c.id == record_id)
            ).one()

        assert row.ID_Number == "case-123"
        assert row.created_by is None

    def test_prepare_nocodb_data_uses_api_field_titles(self):
        writer = MainDBWriter.__new__(MainDBWriter)

        result = prepare_nocodb_data(
            writer,
            {
                "case_citation": "Example",
                "courts_position": "Position",
                "jurisdiction": "GTM",
            },
        )

        assert result == {
            "Case Citation": "Example",
            "Court's Position": "Position",
        }


@pytest.mark.parametrize("build_payload", [_new_format, _old_format])
class TestDecisionDate:
    """The date sent to NocoDB is the decision date, never the submission time."""

    @pytest.mark.parametrize(
        "dates",
        [{}, {"decision_date": None}, {"decision_date": "", "date_edited": "  "}],
    )
    def test_date_is_not_sent_without_a_decision_date(self, build_payload: PayloadBuilder, dates: dict[str, Any]):
        assert _nocodb_data_for(build_payload(**dates)) == {"Abstract": "Abstract"}

    @pytest.mark.parametrize(
        "key",
        [
            "decision_date",
            "date_of_judgment",
            "date",
            "decision_date_edited",
            "date_of_judgment_edited",
            "date_edited",
        ],
    )
    def test_decision_date_is_sent(self, build_payload: PayloadBuilder, key: str):
        assert _nocodb_data_for(build_payload(**{key: "2025-12-11"}))["Date"] == "2025-12-11"

    def test_edited_decision_date_wins(self, build_payload: PayloadBuilder):
        payload = build_payload(decision_date="2025-12-10", date_edited="2025-12-11")

        assert _nocodb_data_for(payload)["Date"] == "2025-12-11"

    def test_blank_edited_date_does_not_hide_the_decision_date(self, build_payload: PayloadBuilder):
        payload = build_payload(decision_date_edited="", decision_date="2025-12-11")

        assert _nocodb_data_for(payload)["Date"] == "2025-12-11"


@pytest.mark.parametrize("stored_url", ["https://storage.example/uploaded.pdf", None])
def test_approval_attaches_only_the_pdf_stored_with_the_draft(stored_url: str | None) -> None:
    submitted = {"abstract": "Abstract", "pdf_url": "https://storage.example/submitted.pdf"}
    nocodb = MagicMock()
    nocodb.create_row.return_value = {"id": 3}
    item = {"id": 7, "payload": submitted, "submitted_data": submitted, "data": {"pdf_url": stored_url}}

    with patch("app.services.suggestion_approval.download_blob_with_managed_identity", return_value=b"%PDF") as download:
        approve_case_analyzer(MagicMock(), MainDBWriter.__new__(MainDBWriter), nocodb, item, session=MagicMock())

    assert [call.args[0] for call in download.call_args_list] == ([stored_url] if stored_url else [])
    assert nocodb.upload_file.call_count == len(download.call_args_list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
