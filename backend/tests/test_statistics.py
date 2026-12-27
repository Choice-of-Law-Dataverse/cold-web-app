from typing import Any

import pytest
from fastapi import HTTPException

from app.routes.statistics import count_by_jurisdiction
from app.schemas.responses import JurisdictionCount
from app.services.statistics import StatisticsService


class _FakeDatabase:
    def __init__(self, rows: list[dict[str, Any]] | None = None):
        self.rows = rows or []
        self.queries: list[str] = []

    def execute_query(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        self.queries.append(query)
        return self.rows


def _statistics_service(db: _FakeDatabase) -> StatisticsService:
    service = StatisticsService.__new__(StatisticsService)
    service.db = db  # type: ignore[assignment]
    service.schema = "test_schema"
    return service


class TestCountByJurisdiction:
    @pytest.mark.parametrize(
        ("table", "link_table", "id_column"),
        [
            ("Court Decisions", "_nc_m2m_Jurisdictions_Court_Decisions", "Court_Decisions_id"),
            ("Domestic Instruments", "_nc_m2m_Jurisdictions_Domestic_Instru", "Domestic_Instruments_id"),
            ("Literature", "_nc_m2m_Jurisdictions_Literature", "Literature_id"),
        ],
    )
    def test_queries_link_table_and_id_columns(self, table: str, link_table: str, id_column: str):
        db = _FakeDatabase(rows=[{"jurisdiction": "Switzerland", "n": 3}])

        result = _statistics_service(db).count_by_jurisdiction(table)

        assert result == [JurisdictionCount(jurisdiction="Switzerland", n=3)]
        assert len(db.queries) == 1
        assert f'FROM "test_schema"."{link_table}" m' in db.queries[0]
        assert f'COUNT(DISTINCT m."{id_column}")' in db.queries[0]
        assert 'ON j.id = m."Jurisdictions_id"' in db.queries[0]

    @pytest.mark.parametrize("table", ["Not A Table", "Answers", ""])
    def test_route_rejects_unsupported_table(self, table: str):
        db = _FakeDatabase()

        with pytest.raises(HTTPException) as exc:
            count_by_jurisdiction(table=table, limit=None, statistics_service=_statistics_service(db))

        assert exc.value.status_code == 400
        assert db.queries == []
