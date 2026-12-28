#!/usr/bin/env python3
"""
Test case analyzer suggestion insertion into Court_Decisions table.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, ClassVar
from unittest.mock import MagicMock, patch

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from app.services.moderation_writer import MainDBWriter
from app.services.suggestion_approval import (
    StructuredDataError,
    approve_case_analyzer,
    merge_opinions,
    normalize_case_analyzer_payload,
    normalize_for_approval,
    prepare_nocodb_data,
)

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
            assert result["decision_date"] == "2024-03-15"
            assert result["date"] == "15.03.2024"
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
            # 8 direct fields: case_citation, decision_date, date, abstract, relevant_facts, pil_provisions,
            #                  choice_of_law_issue, courts_position
            # 1 linking field: jurisdiction
            # 1 combined field: internal_notes (from metadata)
            expected_field_count = 11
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

        saved = writer.insert_record(
            "Court_Decisions",
            {
                "id_number": "case-123",
                "created_by": "must-not-be-written",
            },
        )

        with engine.connect() as connection:
            row = connection.execute(
                sa.select(court_decisions.c.ID_Number, court_decisions.c.created_by).where(
                    court_decisions.c.id == saved.record_id
                )
            ).one()

        assert row.ID_Number == "case-123"
        assert row.created_by is None
        assert saved.unsaved_fields == []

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
        assert _nocodb_data_for(build_payload(**{key: "2025-12-11"}))["Date of Judgment"] == "2025-12-11"

    @pytest.mark.parametrize("submitted", ["2025-12-11", "11.12.2025", "2025-12-11T00:00:00"])
    def test_full_day_fills_both_dates(self, build_payload: PayloadBuilder, submitted: str):
        assert _nocodb_data_for(build_payload(decision_date=submitted)) == {
            "Abstract": "Abstract",
            "Date of Judgment": "2025-12-11",
            "Date": "11.12.2025",
        }

    @pytest.mark.parametrize("submitted", ["2025", "December 2025", "31.02.2025"])
    def test_anything_less_than_a_full_day_fills_only_the_general_date(self, build_payload: PayloadBuilder, submitted: str):
        assert _nocodb_data_for(build_payload(decision_date=submitted)) == {"Abstract": "Abstract", "Date": submitted}

    def test_edited_decision_date_wins(self, build_payload: PayloadBuilder):
        payload = build_payload(decision_date="2025-12-10", date_edited="2025-12-11")

        assert _nocodb_data_for(payload)["Date of Judgment"] == "2025-12-11"

    def test_blank_edited_date_does_not_hide_the_decision_date(self, build_payload: PayloadBuilder):
        payload = build_payload(decision_date_edited="", decision_date="2025-12-11")

        assert _nocodb_data_for(payload)["Date of Judgment"] == "2025-12-11"


class TestCaseCitation:
    """The submitter's citation is published; the analyzer's is used only when they gave none."""

    def test_sparse_submission_keeps_corrected_citation(self):
        submitted = {"case_citation": "Corrected"}
        normalized, legacy = normalize_for_approval(
            {"case_citation": "Extracted", "submitted_data": submitted, "payload": submitted}
        )
        assert not legacy
        assert normalized["case_citation"] == "Corrected"

    @pytest.mark.parametrize(("country", "expected"), [("India", "Held.\n\nObiter Dicta: Aside."), ("France", "Held.")])
    def test_legacy_position_uses_same_opinion_rules(self, country: str, expected: str):
        payload = _old_format(precise_jurisdiction=country, courts_position_edited="Held.", obiter_dicta_edited="Aside.")
        assert merge_opinions(_nocodb_data_for(payload))["Court's Position"] == expected

    @pytest.mark.parametrize(
        ("payload", "expected"),
        [
            (_new_format(case_citation="Corrected"), "Corrected"),
            (_new_format(case_citation=""), "Extracted"),
            (_new_format(), "Extracted"),
            (_old_format(case_citation_edited="Corrected"), "Corrected"),
            (_old_format(case_citation_edited=""), "Extracted"),
            (_old_format(), "Extracted"),
        ],
    )
    def test_submitted_citation_wins(self, payload: dict[str, Any], expected: str):
        normalized = normalize_case_analyzer_payload(payload, {"id": 1, "case_citation": "Extracted"})

        assert normalized["case_citation"] == expected


def _step(**result: Any) -> dict[str, Any]:
    return {
        **result,
        "confidence": "high",
        "reasoning": "Because.",
        "_evidence": {"policy_version": 9, "navigation_tools": []},
    }


def _step_results(**overrides: Any) -> dict[str, Any]:
    return {
        "jurisdiction": {
            "legal_system_type": "Common-law jurisdiction",
            "precise_jurisdiction": "Australia",
            "jurisdiction_code": "AU",
            "confidence": "high",
            "reasoning": "Because.",
        },
        "col_extraction": _step(col_sections=["First passage.", "Second passage."]),
        "theme_classification": _step(themes=["Party autonomy", "Tacit choice"]),
        "case_citation": _step(case_citation="[2015] NSWSC 468", source_text="Citation: [2015] NSWSC 468"),
        "relevant_facts": _step(relevant_facts="Facts."),
        "pil_provisions": _step(pil_provisions=["Art. 3", "Art. 4"]),
        "col_issue": _step(col_issue="Issue?"),
        "courts_position": _step(courts_position="Position."),
        "obiter_dicta": _step(obiter_dicta="Aside."),
        "dissenting_opinions": _step(dissenting_opinions="Dissent."),
        "abstract": _step(abstract="Abstract."),
        **overrides,
    }


def _approved_data_for(payload: dict[str, Any]) -> dict[str, Any]:
    writer = MainDBWriter.__new__(MainDBWriter)
    normalized, _ = normalize_for_approval({"id": 1, "model": "gpt-test", "payload": payload})
    return writer.prepare_case_analyzer_for_court_decisions(normalized)


class TestUnsubmittedAnalysis:
    """An analysis that was never submitted holds step results; only their text is published."""

    def test_every_step_is_published_as_text(self):
        assert _approved_data_for(_step_results()) == {
            "case_citation": "[2015] NSWSC 468",
            "abstract": "Abstract.",
            "relevant_facts": "Facts.",
            "pil_provisions": "Art. 3, Art. 4",
            "choice_of_law_issue": "Issue?",
            "courts_position": "Position.",
            "obiter_dicta": "Aside.",
            "dissenting_opinions": "Dissent.",
            "quote": "First passage.\n\nSecond passage.",
            "jurisdiction": "Australia",
            "internal_notes": (
                "Jurisdiction Type: Common-law jurisdiction\nTheme: Party autonomy, Tacit choice\nAI Model: gpt-test"
            ),
        }

    def test_indian_decisions_keep_obiter_dicta(self):
        india = {"legal_system_type": "Indian jurisdiction", "precise_jurisdiction": "India"}

        assert _approved_data_for(_step_results(jurisdiction=india))["obiter_dicta"] == "Aside."

    def test_civil_law_decisions_have_no_opinions(self):
        france = {"legal_system_type": "Civil-law jurisdiction", "precise_jurisdiction": "France"}

        data = _approved_data_for(_step_results(jurisdiction=france))

        assert data["courts_position"] == "Position."
        assert not {"obiter_dicta", "dissenting_opinions"} & data.keys()

    def test_placeholders_are_not_published(self):
        payload = _step_results(
            case_citation=_step(case_citation="NA"),
            theme_classification=_step(themes=["NA"]),
            pil_provisions=_step(pil_provisions=[]),
        )

        data = _approved_data_for(payload)

        assert "case_citation" not in data
        assert "pil_provisions" not in data
        assert "Theme" not in data["internal_notes"]

    def test_an_incomplete_analysis_is_published_as_text(self):
        payload = {"relevant_facts": _step(relevant_facts="Facts.")}

        assert _approved_data_for(payload) == {"relevant_facts": "Facts.", "internal_notes": "AI Model: gpt-test"}

    @pytest.mark.parametrize(
        ("payload", "field"),
        [
            (_new_format(relevant_facts={"x": "y"}), "Relevant facts"),
            (_old_format(relevant_facts={"x": "y"}), "Relevant facts"),
            (_new_format(themes={"x": "y"}), "Theme"),
            (_old_format(classification=[{"x": "y"}]), "Theme"),
        ],
    )
    def test_unreadable_structured_data_is_refused(self, payload: dict[str, Any], field: str):
        with pytest.raises(StructuredDataError, match=f"{field} holds structured data"):
            _approved_data_for(payload)

    @pytest.mark.parametrize(
        "payload",
        [
            _new_format(themes=["Party autonomy", "Tacit choice"]),
            _old_format(classification=[["Party autonomy", "Tacit choice"]]),
        ],
    )
    def test_listed_themes_are_published_as_text(self, payload: dict[str, Any]):
        assert "Theme: Party autonomy, Tacit choice\n" in _approved_data_for(payload)["internal_notes"]


class TestClearedFields:
    """What the submitter cleared stays cleared; the analyzer's text returns only when edits were not recorded."""

    ANALYSIS: ClassVar = {
        "analysisResults": {
            "col_extraction": {"col_sections": ["First passage.", "Second passage."]},
            "theme_classification": {"themes": ["Party autonomy", "Tacit choice"]},
        }
    }

    def test_cleared_sections_and_themes_stay_empty(self):
        raw_data = json.dumps({**self.ANALYSIS, "editedFields": {"themes": "", "choiceOfLawSections": ""}})

        assert _approved_data_for(_new_format(raw_data=raw_data)) == {
            "abstract": "Abstract",
            "internal_notes": "AI Model: gpt-test",
        }

    def test_older_submissions_keep_every_section_and_theme(self):
        data = _approved_data_for(_new_format(raw_data=json.dumps(self.ANALYSIS)))

        assert data["quote"] == "First passage.\n\nSecond passage."
        assert "Theme: Party autonomy, Tacit choice\n" in data["internal_notes"]


@pytest.mark.parametrize("stored_url", ["https://storage.example/uploaded.pdf", None])
def test_approval_attaches_only_the_pdf_stored_with_the_draft(stored_url: str | None) -> None:
    submitted = {"abstract": "Abstract", "pdf_url": "https://storage.example/submitted.pdf"}
    nocodb = MagicMock()
    nocodb.create_row.return_value = {"id": 3}
    item = {"id": 7, "payload": submitted, "submitted_data": submitted, "data": {"pdf_url": stored_url}}

    with patch("app.services.suggestion_approval.download_blob_with_managed_identity", return_value=b"%PDF") as download:
        approve_case_analyzer(MagicMock(item=item), MainDBWriter.__new__(MainDBWriter), nocodb)

    assert [call.args[0] for call in download.call_args_list] == ([stored_url] if stored_url else [])
    assert nocodb.upload_file.call_count == len(download.call_args_list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
