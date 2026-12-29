import logging
import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic.alias_generators import to_camel

from app.schemas.details import TABLE_DETAIL_MODELS, AnyDetail, DetailBase
from app.schemas.records import AnyRecord, validate_record
from app.schemas.requests import FilterValue, FTFilterOption, FTSFilterOption
from app.schemas.responses import FullTextSearchResponse, SpecialistResponse
from app.schemas.search_result import validate_search_result
from app.services.search import SearchService

logger = logging.getLogger(__name__)


def _normalize_to_camel(key: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", key)
    return to_camel(s.lower().rstrip("_"))


def _camel_keys(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {_normalize_to_camel(k): _camel_keys(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_camel_keys(item) for item in obj]
    return obj


def _coerce_filter_value(raw: str) -> FilterValue:
    lowered = raw.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if raw and re.fullmatch(r"-?\d+", raw):
        return int(raw)
    return raw


def _parse_full_table_filter(raw: str) -> FTFilterOption:
    if ":" not in raw:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid filter '{raw}': expected format 'column:value' or 'column:val1,val2'",
        )
    column, _, value_part = raw.partition(":")
    column = column.strip()
    if not column:
        raise HTTPException(status_code=400, detail=f"Invalid filter '{raw}': column is empty")
    parts = [v.strip() for v in value_part.split(",")] if "," in value_part else [value_part]
    coerced = [_coerce_filter_value(v) for v in parts]
    value: FilterValue | list[FilterValue] = coerced[0] if len(coerced) == 1 else coerced
    return FTFilterOption(column=column, value=value)


def get_search_service() -> SearchService:
    return SearchService()


router = APIRouter(
    prefix="/search",
    tags=["Search"],
)


@router.get(
    "/",
    summary="Full-text search across all CoLD datasets",
    description=(
        "Searches across all CoLD datasets: Answers, HCCH Answers, Court Decisions, "
        "Domestic/Regional/International Instruments and their Legal Provisions, "
        "Literature, Arbitral Awards, Arbitral Rules, Arbitral Provisions, "
        "Arbitral Institutions, Jurisdictions, and Questions.\n\n"
        "Results are ranked by relevance and returned in a paginated envelope. "
        "Accents, word endings, and common synonyms are ignored (`UK` finds the United Kingdom). "
        "A misspelled word is corrected, and `correctedQuery` then holds the query that was searched. "
        "Put words in double quotes to find that exact phrase. "
        "When few records contain every word, records that contain only the most distinctive ones are listed too, after the others when sorted by date.\n\n"
        "Use the repeatable query parameters `tables`, `jurisdictions`, and `themes` to narrow results. "
        "Pass each filter value as a separate parameter, e.g. "
        "`?tables=Answers&tables=Court+Decisions&jurisdictions=Switzerland`.\n\n"
        "Set `sort_by_date=true` to order results chronologically (newest first) instead of by relevance."
    ),
    responses={
        200: {
            "description": "Search results including pagination and total matches.",
            "content": {
                "application/json": {
                    "example": {
                        "query": "example search",
                        "filters": [{"column": "tables", "values": ["Answers"]}],
                        "total_matches": 2,
                        "page": 1,
                        "page_size": 2,
                        "results": [
                            {
                                "source_table": "Answers",
                                "id": "CHE_15-TC",
                                "Title": "…",
                            },
                            {
                                "source_table": "Court Decisions",
                                "id": "CD-GBR-1167",
                                "Title": "…",
                            },
                        ],
                    }
                }
            },
        }
    },
)
def handle_full_text_search(
    search_string: Annotated[str | None, Query(description="Free-text query string")] = None,
    tables: Annotated[list[str] | None, Query(description="Restrict to source tables (repeatable)")] = None,
    jurisdictions: Annotated[list[str] | None, Query(description="Filter by jurisdictions (repeatable)")] = None,
    themes: Annotated[list[str] | None, Query(description="Filter by themes (repeatable)")] = None,
    page: Annotated[int, Query(ge=1, description="Page number, must be >= 1")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Number of results per page")] = 50,
    sort_by_date: Annotated[bool, Query(description="Sort results by date descending if True.")] = False,
    search_service: SearchService = Depends(get_search_service),
) -> FullTextSearchResponse:
    filters: list[FTSFilterOption] = []
    if tables:
        filters.append(FTSFilterOption(column="tables", values=tables))
    if jurisdictions:
        filters.append(FTSFilterOption(column="jurisdictions", values=jurisdictions))
    if themes:
        filters.append(FTSFilterOption(column="themes", values=themes))

    raw = search_service.full_text_search(
        search_string,
        filters,
        page,
        page_size,
        sort_by_date,
        response_type="parsed",
    )
    validated_results = [validate_search_result(r) for r in raw.pop("results", [])]
    return FullTextSearchResponse(results=validated_results, **raw)


@router.get(
    "/details",
    summary="Fetch a single record by CoLD ID with related entities",
    description=(
        "Returns the full detail for one record, identified by its source table and CoLD ID "
        "(e.g. `table=Court+Decisions&id=CD-CHE-42`). The response includes the record's own fields "
        "plus all first-hop relations (linked jurisdictions, themes, instruments, literature, etc.) "
        "in a standardised shape. Ideal for building detail pages or enriching search results."
    ),
    response_model=AnyDetail,
    responses={404: {"description": "Record not found."}},
)
def handle_entity_detail(
    table: Annotated[str, Query(description="Source table name (e.g. 'Answers')")],
    cold_id: Annotated[str, Query(alias="id", description="CoLD ID for the record")],
    search_service: SearchService = Depends(get_search_service),
) -> AnyDetail:
    try:
        result = search_service.get_entity_detail(table, cold_id)
    except ValueError as e:
        logger.warning("Invalid entity detail request: table=%s id=%s: %s", table, cold_id, e)
        raise HTTPException(status_code=400, detail="Invalid request parameters") from e
    if not result:
        raise HTTPException(status_code=404, detail=f"No record found for {cold_id} in {table}")
    model = TABLE_DETAIL_MODELS.get(result.get("source_table", ""), DetailBase)
    return model.model_validate(result)


@router.get(
    "/full_table",
    summary="Bulk export: return a full table or filtered subset",
    description=(
        "Returns every record from the specified table, or a filtered subset. "
        "This is the primary endpoint for **bulk data export**.\n\n"
        "**Available tables:** Answers, HCCH Answers, Questions, Court Decisions, "
        "Domestic Instruments, Domestic Legal Provisions, Regional Instruments, Regional Legal Provisions, "
        "International Instruments, International Legal Provisions, Literature, "
        "Arbitral Awards, Arbitral Rules, Arbitral Provisions, Arbitral Institutions, "
        "Jurisdictions, Specialists.\n\n"
        "Filters use the repeatable `filter` query parameter in `column:value` format "
        "(or `column:val1,val2` for OR). Values matching `true`/`false` are coerced to booleans; "
        "pure-digit strings to integers; everything else stays a string.\n\n"
        "Example: `?table=Court+Decisions&filter=caseRank:10&filter=jurisdiction:Switzerland`."
    ),
    responses={
        200: {
            "description": "Array of transformed records from the requested table.",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "source_table": "Answers",
                            "id": "CHE_15-TC",
                            "Jurisdictions": ["Switzerland"],
                            "Title": "…",
                        }
                    ]
                }
            },
        },
        400: {"description": "Missing or invalid table parameter."},
        500: {"description": "Server error while querying the table."},
    },
)
def return_full_table(
    table: Annotated[str, Query(description="Source table name")],
    filter_: Annotated[
        list[str] | None,
        Query(
            alias="filter",
            description="Filter as 'column:value' or 'column:val1,val2'. Repeatable.",
        ),
    ] = None,
    limit: Annotated[
        int | None,
        Query(ge=1, le=10000, description="Maximum number of rows to return. Omit for no limit."),
    ] = None,
    order_by: Annotated[
        str | None,
        Query(description="Column name to sort by (camelCase or snake_case). Unknown columns return 400."),
    ] = None,
    order_dir: Annotated[
        Literal["asc", "desc"] | None,
        Query(description="Sort direction when order_by is provided."),
    ] = "desc",
    search_service: SearchService = Depends(get_search_service),
) -> list[AnyRecord]:
    if not table:
        raise HTTPException(status_code=400, detail="No table provided")
    filters = [_parse_full_table_filter(f) for f in (filter_ or [])]
    try:
        if filters:
            results = search_service.filtered_table(
                table,
                filters,
                response_type="parsed",
                order_by=order_by,
                order_dir=order_dir,
                limit=limit,
            )
        else:
            results = search_service.full_table(
                table,
                response_type="parsed",
                order_by=order_by,
                order_dir=order_dir,
                limit=limit,
            )
    except ValueError as e:
        logger.warning("Invalid full_table request table=%s: %s", table, e)
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Failed to query table=%s filters=%d", table, len(filters))
        raise HTTPException(status_code=500, detail="Failed to query table") from e

    return [validate_record(_camel_keys(r)) for r in results]


@router.get(
    "/specialists/{jurisdiction_alpha_code}",
    response_model=list[SpecialistResponse],
    summary="Get specialists for a jurisdiction",
    description=(
        "Returns all choice-of-law specialists associated with a jurisdiction, "
        "identified by its ISO 3166-1 Alpha-3 code (e.g. `CHE` for Switzerland, `GBR` for the United Kingdom)."
    ),
    responses={
        200: {
            "description": "Array of specialists for the given jurisdiction.",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": 1,
                            "created_at": "2024-01-01T00:00:00",
                            "updated_at": "2024-01-15T10:30:00",
                            "created_by": "admin",
                            "updated_by": "admin",
                            "nc_order": 1.0,
                            "ncRecordId": "rec123",
                            "ncRecordHash": "hash123",
                            "Specialist": "Dr. Jane Smith",
                            "Created": "2024-01-01T00:00:00",
                        }
                    ]
                }
            },
        },
        404: {"description": "Jurisdiction not found."},
        500: {"description": "Server error while querying specialists."},
    },
)
def get_specialists_by_jurisdiction(
    jurisdiction_alpha_code: str,
    search_service: SearchService = Depends(get_search_service),
) -> list[SpecialistResponse]:
    try:
        results = search_service.get_specialists_by_jurisdiction(jurisdiction_alpha_code)
        return [SpecialistResponse(**r) for r in results]
    except Exception as e:
        logger.exception("Failed to fetch specialists for jurisdiction=%s", jurisdiction_alpha_code)
        raise HTTPException(status_code=500, detail="Failed to fetch specialists") from e
