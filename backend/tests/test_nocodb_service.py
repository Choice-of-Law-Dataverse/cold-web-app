from collections.abc import Callable
from typing import Any

import pytest
import requests
from pytest_mock import MockerFixture

from app.services.nocodb import (
    COURT_DECISIONS_JURISDICTIONS_FIELD_ID,
    COURT_DECISIONS_PDF_FIELD_ID,
    COURT_DECISIONS_TABLE_ID,
    JURISDICTIONS_TABLE_ID,
    NocoDBService,
    WriteOutcomeUnknownError,
)


@pytest.mark.parametrize("alpha_code_key", ["Alpha-3 Code", "Alpha_3_Code"])
def test_list_jurisdictions_accepts_api_title_and_physical_column_name(
    mocker: MockerFixture,
    alpha_code_key: str,
) -> None:
    rows: list[dict[str, Any]] = [
        {
            "Id": 42,
            alpha_code_key: "GTM",
            "Name": "Guatemala",
        }
    ]
    service = NocoDBService.__new__(NocoDBService)
    list_rows = mocker.patch.object(service, "list_rows", return_value=rows)

    assert service.list_jurisdictions("GTM") == [42]
    list_rows.assert_called_once_with(JURISDICTIONS_TABLE_ID, limit=1000)


def test_list_rows_uses_v2_table_id_endpoint(mocker: MockerFixture) -> None:
    response = mocker.Mock()
    response.json.return_value = {
        "list": [{"Id": 42, "Alpha-3 Code": "GTM"}],
        "pageInfo": {"isLastPage": True},
    }
    service = NocoDBService(
        "https://nocodb.example/api/v1/db/data/noco/p1q5x3pj29vkrdr",
        "token",
    )
    service.session = mocker.Mock()
    service.session.get.return_value = response

    assert service.list_rows(JURISDICTIONS_TABLE_ID) == [{"Id": 42, "Alpha-3 Code": "GTM"}]
    service.session.get.assert_called_once_with(
        f"https://nocodb.example/api/v2/tables/{JURISDICTIONS_TABLE_ID}/records",
        headers={"xc-token": "token"},
        params={"limit": 100, "offset": 0},
    )


def test_create_and_read_use_v2_table_endpoint(mocker: MockerFixture) -> None:
    create_response = mocker.Mock()
    create_response.json.return_value = {"Id": 7}
    create_response.text = ""
    read_response = mocker.Mock()
    read_response.json.return_value = {"Id": 7, "Case Citation": "Example"}
    read_response.text = ""
    service = NocoDBService(
        "https://nocodb.example/api/v1/db/data/noco/p1q5x3pj29vkrdr",
        "token",
    )
    service.session = mocker.Mock()
    service.session.post.return_value = create_response
    service.session.get.return_value = read_response

    assert service.create_row(COURT_DECISIONS_TABLE_ID, {"Case Citation": "Example"}) == {"Id": 7}
    assert service.get_row(COURT_DECISIONS_TABLE_ID, "7") == {"Id": 7, "Case Citation": "Example"}
    service.session.post.assert_called_once_with(
        f"https://nocodb.example/api/v2/tables/{COURT_DECISIONS_TABLE_ID}/records",
        headers={"xc-token": "token"},
        json={"Case Citation": "Example"},
    )
    service.session.get.assert_called_once_with(
        f"https://nocodb.example/api/v2/tables/{COURT_DECISIONS_TABLE_ID}/records/7",
        headers={"xc-token": "token"},
        params=None,
    )


def test_get_row_asks_only_for_the_given_fields(mocker: MockerFixture) -> None:
    response = mocker.Mock()
    response.json.return_value = {"Id": 7, "Court's Position": None}
    response.text = ""
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.get.return_value = response

    service.get_row(COURT_DECISIONS_TABLE_ID, "7", ["Id", "Court's Position"])

    assert service.session.get.call_args.kwargs["params"] == {"fields": "Id,Court's Position"}


def test_link_records_uses_named_table_and_field_ids(mocker: MockerFixture) -> None:
    response = mocker.Mock()
    response.json.return_value = {"success": True}
    response.text = ""
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.post.return_value = response

    assert service.link_records(
        COURT_DECISIONS_TABLE_ID,
        7,
        COURT_DECISIONS_JURISDICTIONS_FIELD_ID,
        [42],
    ) == {"success": True}
    service.session.post.assert_called_once_with(
        "https://nocodb.example/api/v2/tables/"
        f"{COURT_DECISIONS_TABLE_ID}/links/{COURT_DECISIONS_JURISDICTIONS_FIELD_ID}/records/7",
        headers={"xc-token": "token"},
        json=[{"Id": 42}],
    )


@pytest.mark.parametrize("existing", [None, [], [{"url": "old.pdf"}]])
def test_upload_file_updates_named_attachment_field(mocker: MockerFixture, existing: Any) -> None:
    upload_response = mocker.Mock()
    upload_response.json.return_value = [{"url": "download/noco/example.pdf"}]
    upload_response.text = ""
    update_response = mocker.Mock()
    update_response.json.return_value = {"Id": 7}
    update_response.text = ""
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.post.return_value = upload_response
    service.session.patch.return_value = update_response
    mocker.patch.object(service, "get_row", return_value={"Official Source (PDF)": existing})

    assert service.upload_file(
        COURT_DECISIONS_TABLE_ID,
        7,
        COURT_DECISIONS_PDF_FIELD_ID,
        b"pdf",
        "example.pdf",
        field_name="Official Source (PDF)",
    ) == {"Id": 7}
    service.session.patch.assert_called_once_with(
        f"https://nocodb.example/api/v2/tables/{COURT_DECISIONS_TABLE_ID}/records",
        headers={"xc-token": "token"},
        json={"Id": 7, "Official Source (PDF)": (existing or []) + [{"url": "download/noco/example.pdf"}]},
    )


@pytest.mark.parametrize("row", [{}, {"Files": {}}, {"Files": ""}])
def test_upload_refuses_unknown_attachments(mocker: MockerFixture, row: dict[str, Any]) -> None:
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.post.return_value.text = ""
    service.session.post.return_value.json.return_value = [{"url": "new.pdf"}]
    mocker.patch.object(service, "get_row", return_value=row)
    with pytest.raises(ValueError, match="attachment"):
        service.upload_file(COURT_DECISIONS_TABLE_ID, 7, COURT_DECISIONS_PDF_FIELD_ID, b"pdf", "new.pdf", field_name="Files")
    service.session.patch.assert_not_called()


def test_upload_file_does_not_replace_attachments_it_cannot_read(mocker: MockerFixture) -> None:
    upload_response = mocker.Mock()
    upload_response.json.return_value = [{"url": "download/noco/example.pdf"}]
    upload_response.text = ""
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.post.return_value = upload_response
    mocker.patch.object(service, "get_row", side_effect=requests.ConnectionError("unavailable"))

    with pytest.raises(requests.ConnectionError):
        service.upload_file(COURT_DECISIONS_TABLE_ID, 7, COURT_DECISIONS_PDF_FIELD_ID, b"pdf", "example.pdf")

    service.session.patch.assert_not_called()


def test_update_row_sends_the_record_id_in_the_body(mocker: MockerFixture) -> None:
    response = mocker.Mock()
    response.json.return_value = {"Id": 7}
    response.text = ""
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.patch.return_value = response

    assert service.update_row(COURT_DECISIONS_TABLE_ID, 7, {"Abstract": "New"}) == {"Id": 7}
    service.session.patch.assert_called_once_with(
        f"https://nocodb.example/api/v2/tables/{COURT_DECISIONS_TABLE_ID}/records",
        headers={"xc-token": "token"},
        json={"Id": 7, "Abstract": "New"},
    )


def _create_record(service: NocoDBService) -> None:
    service.create_row(COURT_DECISIONS_TABLE_ID, {"Abstract": "New"})


def _write_text(service: NocoDBService) -> None:
    service.update_row(COURT_DECISIONS_TABLE_ID, 7, {"Abstract": "New"})


def _write_link(service: NocoDBService) -> None:
    service.link_records(COURT_DECISIONS_TABLE_ID, 7, COURT_DECISIONS_JURISDICTIONS_FIELD_ID, [42])


def _reply(status_code: int, body: bytes = b"{}") -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = body
    return response


def test_creation_requires_a_readable_record(mocker: MockerFixture) -> None:
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.post.return_value = _reply(200, b"null")
    with pytest.raises(WriteOutcomeUnknownError):
        _create_record(service)
    service.session.post.assert_called_once()


@pytest.mark.parametrize("write", [_create_record, _write_text, _write_link])
@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (_reply(422), requests.HTTPError),
        (_reply(504), WriteOutcomeUnknownError),
        (_reply(200, b"<html>"), WriteOutcomeUnknownError),
        (requests.ReadTimeout("no answer"), WriteOutcomeUnknownError),
        (requests.ConnectionError("reset"), WriteOutcomeUnknownError),
    ],
    ids=["refused", "gateway timeout", "unreadable reply", "read timeout", "connection lost"],
)
def test_a_write_tells_a_refusal_from_an_unknown_outcome(
    mocker: MockerFixture,
    write: Callable[[NocoDBService], None],
    outcome: requests.Response | Exception,
    error: type[Exception],
) -> None:
    service = NocoDBService("https://nocodb.example", "token")
    service.session = mocker.Mock()
    service.session.patch.side_effect = [outcome]
    service.session.post.side_effect = [outcome]

    with pytest.raises(error):
        write(service)
