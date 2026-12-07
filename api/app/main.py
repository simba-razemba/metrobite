import logging
import hmac
import os
from typing import Literal

import anthropic
import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.mealplan.assemble import assemble_entries
from app.mealplan.candidates import build_day_candidates
from app.mealplan.draft import draft_meal_plan
from app.moderation import reports as moderation_reports
from app.moderation import spot_submissions as moderation_spots
from app.search import query as search_query
from app.search.filters import AssistantNoAnswer, SearchFilters, parse_query

logger = logging.getLogger(__name__)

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
        logger.exception("Search assistant API error")
        raise HTTPException(status_code=502, detail=f"Search assistant failed: {exc}") from exc
    except AssistantNoAnswer as exc:
        logger.warning("Search assistant gave no answer: %s", exc)
        raise HTTPException(
            status_code=502, detail="Search assistant couldn't understand that -- try rephrasing."
        ) from exc
    except Exception as exc:
        # Return a real error (with CORS headers) instead of an unhandled 500,
        # which the browser would only report as "Failed to fetch".
        logger.exception("Search assistant crashed")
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
    sort: Literal["best", "distance", "price"] = "best",
    open_now: bool = False,
    open_late: bool = False,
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
        sort=sort,
        open_now=open_now,
        open_late=open_late,
    )
    return SearchResultsResponse(station=station, spots=spots)


@app.get("/stats/community")
def community_stats(conn: psycopg.Connection = Depends(get_db_connection)) -> dict:
    """How many prices students have shared, and how many spots still need one."""
    return search_query.community_price_stats(conn)


@app.get("/stations/nearest")
def nearest_station(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    conn: psycopg.Connection = Depends(get_db_connection),
) -> dict:
    """The subway station closest to the student's location (for "Use my location")."""
    station = search_query.find_nearest_station(conn, lat, lng)
    if station is None:
        raise HTTPException(
            status_code=404,
            detail="No subway station within 3 km of your location. Try typing a station instead.",
        )
    return station


class MealPlanDayRequest(BaseModel):
    day_of_week: int = Field(ge=0, le=6, description="0=Monday through 6=Sunday")
    meal_label: str = "Lunch"
    station_query: str


class MealPlanDraftRequest(BaseModel):
    days: list[MealPlanDayRequest] = Field(min_length=1, max_length=7)
    weekly_budget_cents: int | None = None
    dietary_tags: list[str] | None = None


class MealPlanDraftResponse(BaseModel):
    entries: list[dict]
    unresolved: list[dict]


@app.post("/meal-plan/draft", response_model=MealPlanDraftResponse)
def draft_meal_plan_route(
    request: MealPlanDraftRequest,
    conn: psycopg.Connection = Depends(get_db_connection),
) -> MealPlanDraftResponse:
    """Draft a week of lunches. Never requires auth or saves anything --
    the student reviews and the web app saves via Supabase once signed in.

    Falls back to the top-ranked candidate per day (no AI) if the
    assistant is unconfigured or fails, so a plan can always be drafted.
    """
    day_candidates = build_day_candidates(
        conn,
        days=[d.model_dump() for d in request.days],
        weekly_budget_cents=request.weekly_budget_cents,
        dietary_tags=request.dietary_tags,
    )

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    picks: list = []
    if api_key:
        try:
            client = anthropic.Anthropic(api_key=api_key)
            picks = draft_meal_plan(client, day_candidates)
        except Exception:
            # Any assistant failure falls back to the top-ranked spot per day.
            logger.exception("Meal plan assistant failed; using top-ranked fallback")
            picks = []

    entries, unresolved = assemble_entries(day_candidates, picks)
    return MealPlanDraftResponse(entries=entries, unresolved=unresolved)


def require_admin(x_admin_token: str = Header(...)) -> None:
    """Gate for moderation endpoints -- no mod role exists in the DB yet,
    so a single shared admin token (set as ADMIN_TOKEN in api/.env) is the
    whole access control story. Fine for one-instructor course-project
    moderation; would need real per-moderator auth beyond that.
    """
    admin_token = os.environ.get("ADMIN_TOKEN")
    if not admin_token:
        raise HTTPException(status_code=500, detail="ADMIN_TOKEN is not configured")
    # Constant-time comparison: `!=` stops at the first wrong character, so
    # response timing could reveal how much of a guess was right.
    if not hmac.compare_digest(x_admin_token.encode(), admin_token.encode()):
        raise HTTPException(status_code=403, detail="Invalid admin token")


class ReportResponse(BaseModel):
    id: str
    spot_id: str
    spot_name: str
    spot_status: str
    reporter_id: str
    issue: str
    description: str | None
    status: str
    created_at: str


@app.get(
    "/moderation/reports",
    response_model=list[ReportResponse],
    dependencies=[Depends(require_admin)],
)
def list_moderation_reports(
    status: str = "open",
    conn: psycopg.Connection = Depends(get_db_connection),
) -> list[dict]:
    return moderation_reports.list_reports(conn, status=status)


class ResolveReportRequest(BaseModel):
    resolution: str = Field(description="'resolved' or 'rejected'")
    spot_status: str | None = Field(
        default=None, description="Optional: 'active', 'closed', or 'flagged'"
    )


@app.post(
    "/moderation/reports/{report_id}/resolve",
    response_model=ReportResponse,
    dependencies=[Depends(require_admin)],
)
def resolve_moderation_report(
    report_id: str,
    request: ResolveReportRequest,
    conn: psycopg.Connection = Depends(get_db_connection),
) -> dict:
    try:
        updated = moderation_reports.resolve_report(
            conn,
            report_id,
            resolution=request.resolution,
            spot_status=request.spot_status,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=404, detail=f"No report with id '{report_id}'")
    return updated


@app.get("/moderation/spot-submissions", dependencies=[Depends(require_admin)])
def list_spot_submissions(
    status: str = "pending",
    conn: psycopg.Connection = Depends(get_db_connection),
) -> list[dict]:
    """Student-suggested spots waiting for review, with their nearest station."""
    return moderation_spots.list_spot_submissions(conn, status=status)


def _decide_spot_submission(decide, submission_id: str, conn: psycopg.Connection) -> dict:
    try:
        result = decide(conn, submission_id)
    except moderation_spots.SubmissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except psycopg.errors.InvalidTextRepresentation as exc:
        raise HTTPException(status_code=404, detail=f"No submission with id '{submission_id}'") from exc
    if result is None:
        raise HTTPException(status_code=404, detail=f"No submission with id '{submission_id}'")
    return result


@app.post("/moderation/spot-submissions/{submission_id}/approve", dependencies=[Depends(require_admin)])
def approve_spot_submission(
    submission_id: str, conn: psycopg.Connection = Depends(get_db_connection)
) -> dict:
    """Create the food spot, link it to nearby stations and record its price."""
    return _decide_spot_submission(moderation_spots.approve_spot_submission, submission_id, conn)


@app.post("/moderation/spot-submissions/{submission_id}/reject", dependencies=[Depends(require_admin)])
def reject_spot_submission(
    submission_id: str, conn: psycopg.Connection = Depends(get_db_connection)
) -> dict:
    return _decide_spot_submission(moderation_spots.reject_spot_submission, submission_id, conn)
