import os

import anthropic
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.search import query as search_query
from app.search.filters import SearchFilters, parse_query

app = FastAPI(title="MetroBite API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("WEB_ORIGIN", "http://localhost:3000")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def get_db_connection():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=500, detail="DATABASE_URL is not configured")
    with psycopg.connect(database_url) as conn:
        yield conn


class ParseQueryRequest(BaseModel):
    query: str


@app.post("/search/parse", response_model=SearchFilters)
def parse_search_query(request: ParseQueryRequest) -> SearchFilters:
    """Turn free text into filters for the student to review before searching."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="Search assistant is not configured (missing ANTHROPIC_API_KEY)",
        )
    client = anthropic.Anthropic(api_key=api_key)
    try:
        return parse_query(client, request.query)
    except anthropic.APIError as exc:
        raise HTTPException(status_code=502, detail=f"Search assistant failed: {exc}") from exc


class SearchResultsResponse(BaseModel):
    station: dict | None
    spots: list[dict]


@app.get("/search/results", response_model=SearchResultsResponse)
def search_results(
    station_query: str,
    max_price_cents: int | None = None,
    cuisine: str | None = None,
    dietary_tags: list[str] | None = Query(default=None),
    conn: psycopg.Connection = Depends(get_db_connection),
) -> SearchResultsResponse:
    """Confirmed-filters search: resolve the station, then rank nearby spots."""
    station = search_query.find_station(conn, station_query)
    if station is None:
        raise HTTPException(status_code=404, detail=f"No subway station matching '{station_query}'")
    spots = search_query.search_near_station(
        conn,
        station_id=station["id"],
        max_price_cents=max_price_cents,
        cuisine=cuisine,
        dietary_tags=dietary_tags,
    )
    return SearchResultsResponse(station=station, spots=spots)
