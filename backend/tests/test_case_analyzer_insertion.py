"""Tests for reading case analyses as court decisions, and for publishing them."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, ClassVar
from unittest.mock import MagicMock, patch

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from app.services.moderation_writer import MainDBWriter
from app.services.proposed_court_decision import (
    ProposedCourtDecision,
    StructuredDataError,
    merge_opinions,
    propose_court_decision,
)
from app.services.suggestion_approval import approve_case_analyzer

type PayloadBuilder = Callable[..., dict[str, Any]]

SUBMITTED_AT = datetime(2026, 4, 26, 19, 18, 49, 906107, tzinfo=UTC)


def _nocodb_data_for(payload: dict[str, Any]) -> dict[str, Any]:
    return propose_court_decision({"id": 1, "created_at": SUBMITTED_AT, "payload": payload}).values


def _new_format(**dates: Any) -> dict[str, Any]:
    return {"abstract": "Abstract", **dates}


def _old_format(**dates: Any) -> dict[str, Any]:
    return {"data": {"abstract": "Abstract", **dates}}


class TestCaseAnalyzerInsertion:
    """Tests for case analyzer insertion into Court_Decisions table."""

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
        item = {"case_citation": "Extracted", "submitted_data": submitted, "payload": submitted}

        assert propose_court_decision(item).values == {"Case Citation": "Corrected"}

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
        item = {"id": 1, "case_citation": "Extracted", "payload": payload}

        assert propose_court_decision(item).values["Case Citation"] == expected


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


def _proposal(payload: dict[str, Any], **item: Any) -> ProposedCourtDecision:
    return propose_court_decision({"id": 1, "model": "gpt-test", "payload": payload, **item})


def _approved_data_for(payload: dict[str, Any]) -> dict[str, Any]:
    return _proposal(payload).fields


def test_every_submitted_field_is_published() -> None:
    """The keys are those the analyzer form sends, in `buildCaseAnalyzerPayload`."""
    submitted = {
        "case_citation": "Citation",
        "decision_date": "2015-04-27",
        "jurisdiction": "Australia",
        "choice_of_law_sections": "Sections.",
        "themes": "Themes",
        "abstract": "Abstract.",
        "relevant_facts": "Facts.",
        "legal_provisions": "Art. 3",
        "choice_of_law_issue": "Issue?",
        "courts_position": "Position.",
        "obiter_dicta": "Aside.",
        "dissenting_opinions": "Dissent.",
        "draft_id": 1,
        "raw_data": json.dumps({"jurisdiction": {"legal_system_type": "Common-law jurisdiction"}, "editedFields": {}}),
    }

    assert _proposal(submitted, submitted_data=submitted).fields == {
        "Case Citation": "Citation",
        "Date of Judgment": "2015-04-27",
        "Date": "27.04.2015",
        "Abstract": "Abstract.",
        "Relevant Facts": "Facts.",
        "PIL Provisions": "Art. 3",
        "Choice of Law Issue": "Issue?",
        "Court's Position": "Position.",
        "Court's Position (Obiter Dicta)": "Aside.",
        "Court's Position (Dissenting Opinions)": "Dissent.",
        "Quote": "Sections.",
        "Internal Notes": "Jurisdiction Type: Common-law jurisdiction\nTheme: Themes\nAI Model: gpt-test",
        "Jurisdictions": "Australia",
    }


class TestUnsubmittedAnalysis:
    """An analysis that was never submitted holds step results; only their text is published."""

    def test_every_step_is_published_as_text(self):
        assert _approved_data_for(_step_results()) == {
            "Case Citation": "[2015] NSWSC 468",
            "Abstract": "Abstract.",
            "Relevant Facts": "Facts.",
            "PIL Provisions": "Art. 3, Art. 4",
            "Choice of Law Issue": "Issue?",
            "Court's Position": "Position.",
            "Court's Position (Obiter Dicta)": "Aside.",
            "Court's Position (Dissenting Opinions)": "Dissent.",
            "Quote": "First passage.\n\nSecond passage.",
            "Internal Notes": (
                "Jurisdiction Type: Common-law jurisdiction\nTheme: Party autonomy, Tacit choice\nAI Model: gpt-test"
            ),
            "Jurisdictions": "Australia",
        }

    def test_indian_decisions_keep_obiter_dicta(self):
        india = {"legal_system_type": "Indian jurisdiction", "precise_jurisdiction": "India"}

        assert _approved_data_for(_step_results(jurisdiction=india))["Court's Position (Obiter Dicta)"] == "Aside."

    def test_civil_law_decisions_have_no_opinions(self):
        france = {"legal_system_type": "Civil-law jurisdiction", "precise_jurisdiction": "France"}

        data = _approved_data_for(_step_results(jurisdiction=france))

        assert data["Court's Position"] == "Position."
        assert not [title for title in data if title.startswith("Court's Position (")]

    def test_placeholders_are_not_published(self):
        payload = _step_results(
            case_citation=_step(case_citation="NA"),
            theme_classification=_step(themes=["NA"]),
            pil_provisions=_step(pil_provisions=[]),
        )

        data = _approved_data_for(payload)

        assert "Case Citation" not in data
        assert "PIL Provisions" not in data
        assert "Theme" not in data["Internal Notes"]

    def test_an_incomplete_analysis_is_published_as_text(self):
        payload = {"relevant_facts": _step(relevant_facts="Facts.")}

        assert _approved_data_for(payload) == {"Relevant Facts": "Facts.", "Internal Notes": "AI Model: gpt-test"}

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
        assert "Theme: Party autonomy, Tacit choice\n" in _approved_data_for(payload)["Internal Notes"]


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
            "Abstract": "Abstract",
            "Internal Notes": "AI Model: gpt-test",
        }

    def test_older_submissions_keep_every_section_and_theme(self):
        data = _approved_data_for(_new_format(raw_data=json.dumps(self.ANALYSIS)))

        assert data["Quote"] == "First passage.\n\nSecond passage."
        assert "Theme: Party autonomy, Tacit choice\n" in data["Internal Notes"]


class TestOlderPayloads:
    """Older payloads keep edits apart, nested in `data` or not; the edited text is what gets published."""

    FIELDS: ClassVar = {
        "abstract": "Draft.",
        "abstract_edited": "Edited.",
        "precise_jurisdiction": "Austria",
        "precise_jurisdiction_edited": "India",
        "jurisdiction": "Common law",
        "col_section": ["Draft section", "Final section", " "],
        "classification_edited": ["Tacit choice"],
        "obiter_dicta": "Aside.",
    }

    @pytest.mark.parametrize("payload", [FIELDS, {"data": FIELDS}, {"data": json.dumps(FIELDS)}])
    def test_edited_text_is_published(self, payload: dict[str, Any]) -> None:
        assert _approved_data_for(payload) == {
            "Abstract": "Edited.",
            "Court's Position (Obiter Dicta)": "Aside.",
            "Quote": "Final section",
            "Internal Notes": "Jurisdiction Type: Common law\nTheme: Tacit choice\nAI Model: gpt-test",
            "Jurisdictions": "India",
        }

    @pytest.mark.parametrize("nested", [False, True])
    def test_fields_named_as_in_a_submission_are_published_too(self, nested: bool) -> None:
        fields = {
            "abstract": "Draft.",
            "abstract_edited": "Edited.",
            "legal_provisions": "Art. 3",
            "themes": ["Party autonomy", "Tacit choice"],
            "choice_of_law_sections": ["First passage.", "Second passage."],
            "jurisdiction": "Switzerland",
        }

        assert _approved_data_for({"data": fields} if nested else fields) == {
            "Abstract": "Edited.",
            "PIL Provisions": "Art. 3",
            "Quote": "First passage.\n\nSecond passage.",
            "Internal Notes": "Theme: Party autonomy, Tacit choice\nAI Model: gpt-test",
            "Jurisdictions": "Switzerland",
        }

    @pytest.mark.parametrize("family", ["Common law", "Civil-law jurisdiction", "Mixed", "Unknown", "No court decision"])
    def test_a_law_family_is_not_taken_for_a_country(self, family: str) -> None:
        assert _proposal({"abstract_edited": "Edited.", "jurisdiction": family}).jurisdiction is None

    @pytest.mark.parametrize("blank", [None, "", " ", []])
    @pytest.mark.parametrize("nested", [False, True])
    def test_a_blank_edit_does_not_hide_the_original(self, blank: Any, nested: bool) -> None:
        fields = {"abstract": "Draft.", "abstract_edited": blank}

        assert _approved_data_for({"data": fields} if nested else fields)["Abstract"] == "Draft."

    @pytest.mark.parametrize("payload", [{}, {"data": "{"}, {"file_name": "a.pdf"}, _new_format(raw_data="{", abstract=" ")])
    def test_nothing_readable_proposes_no_text(self, payload: dict[str, Any]) -> None:
        assert _approved_data_for(payload) == {"Internal Notes": "AI Model: gpt-test"}


class TestSearchText:
    """An analysis is looked up by its bare case number, which the stored record is most likely to have too."""

    CITATION = "Bundesgericht, BGE 140 III 473, 28.10.2014"

    def _submitted(self, citation: str, identifier: Any) -> dict[str, Any]:
        results = {"case_citation": {"case_citation": citation, "identifier": identifier}}
        return _new_format(case_citation=citation, raw_data=json.dumps({"analysisResults": results}))

    def test_prefers_the_extracted_number(self) -> None:
        assert _proposal(self._submitted(self.CITATION, "BGE 140 III 473")).search_text == "BGE 140 III 473"

    def test_reads_the_number_of_an_unsubmitted_analysis(self) -> None:
        payload = {"case_citation": _step(case_citation=self.CITATION, identifier="BGE 140 III 473")}

        assert _proposal(payload).search_text == "BGE 140 III 473"

    def test_uses_the_citation_when_the_author_replaced_the_number(self) -> None:
        assert _proposal(self._submitted("BGE 141 III 1", "BGE 140 III 473")).search_text == "BGE 141 III 1"

    @pytest.mark.parametrize("identifier", [None, "", "NA", ["1"]])
    def test_uses_the_citation_without_a_number(self, identifier: Any) -> None:
        assert _proposal(self._submitted("NATIONAL 1", identifier)).search_text == "NATIONAL 1"

    def test_uses_the_extracted_citation_when_the_author_gave_none(self) -> None:
        assert _proposal(_new_format(), case_citation="Extracted").search_text == "Extracted"


@pytest.mark.parametrize("stored_url", ["https://storage.example/uploaded.pdf", None])
def test_approval_attaches_only_the_pdf_stored_with_the_draft(stored_url: str | None) -> None:
    submitted = {"abstract": "Abstract", "pdf_url": "https://storage.example/submitted.pdf"}
    nocodb = MagicMock()
    nocodb.create_row.return_value = {"id": 3}
    item = {"id": 7, "payload": submitted, "submitted_data": submitted, "data": {"pdf_url": stored_url}}

    with patch("app.services.suggestion_approval.download_blob_with_managed_identity", return_value=b"%PDF") as download:
        approve_case_analyzer(MagicMock(item=item), nocodb)

    assert [call.args[0] for call in download.call_args_list] == ([stored_url] if stored_url else [])
    assert nocodb.upload_file.call_count == len(download.call_args_list)
