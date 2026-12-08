"""FastAPI routes for Elite19 – CompareBite."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.schemas import AssistantRequest, CompareRequest, DiscoverResponse, HealthResponse
from src.assistant.concierge import (
    AssistantInputError,
    AssistantPlanError,
    respond_to_concierge,
)
from src.comparison.comparison_service import ComparisonService
from src.comparison.drawback_analyzer import DrawbackAnalyzer
from src.comparison.review_evidence import format_evidence_snippet, parse_numeric_rating
from src.guardrails.location_privacy import sanitize_location_input
from src.guardrails.validation import detect_prompt_injection, sanitize_untrusted_text
from src.leaderboard.leaderboard_service import LeaderboardService
from src.llm.client import GroqLLMClient, LLMClientError
from src.location.location_service import DISTANCE_UNAVAILABLE_NOTE, LocationService
from src.rag.retriever import ReviewRetriever
from src.recommendations.preference_filter import filter_by_preferences
from src.recommendations.ranker import rank_restaurants
from src.recommendations.recommendation_service import RecommendationService

if TYPE_CHECKING:
    from src.rag.vector_store import ReviewVectorStore

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["CompareBite"])

PROCESSED_DIR = Path(__file__).resolve().parents[2] / "data" / "processed"
SUPPLEMENTAL_RESTAURANTS_PATH = (
    PROCESSED_DIR.parent / "supplemental" / "mysuru_openstreetmap.csv"
)
ZOMATO_DATASET_URL = "https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation"


def _load_restaurant_catalog() -> pd.DataFrame:
    """Load the Bengaluru review dataset with sourced, listing-only Mysuru places."""
    restaurants = pd.read_parquet(PROCESSED_DIR / "restaurants.parquet").copy()
    restaurants["data_source"] = "Zomato-derived review dataset"
    restaurants["source_url"] = ZOMATO_DATASET_URL
    if "city_aliases" not in restaurants.columns:
        restaurants["city_aliases"] = pd.NA

    supplemental = pd.read_csv(SUPPLEMENTAL_RESTAURANTS_PATH)
    required_columns = {
        "restaurant_id",
        "name",
        "location",
        "listed_in_city",
        "address",
        "rest_type",
        "city_aliases",
        "data_source",
        "source_url",
    }
    missing_columns = required_columns.difference(supplemental.columns)
    if missing_columns:
        raise ValueError(
            "The Mysuru listing catalog is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )
    if supplemental["restaurant_id"].duplicated().any():
        raise ValueError("The Mysuru listing catalog contains duplicate restaurant IDs.")

    for column in supplemental.columns:
        if column not in restaurants.columns:
            restaurants[column] = pd.NA
    for column in restaurants.columns:
        if column not in supplemental.columns:
            supplemental[column] = pd.NA

    return pd.concat(
        [restaurants, supplemental[restaurants.columns]],
        ignore_index=True,
    )


def _create_review_vector_store() -> ReviewVectorStore:
    from src.rag.vector_store import ReviewVectorStore

    return ReviewVectorStore()


class AppContext:
    """Holds loaded datasets and service singletons for the FastAPI app."""

    def __init__(
        self,
        restaurants_df: pd.DataFrame | None = None,
        reviews_df: pd.DataFrame | None = None,
        food_items_df: pd.DataFrame | None = None,
        vector_store: ReviewVectorStore | None = None,
        llm_client: GroqLLMClient | None = None,
    ) -> None:
        self.restaurants_df = (
            restaurants_df
            if restaurants_df is not None
            else _load_restaurant_catalog()
        )
        self.reviews_df = (
            reviews_df
            if reviews_df is not None
            else pd.read_parquet(PROCESSED_DIR / "demo_reviews.parquet")
        )
        self.food_items_df = (
            food_items_df
            if food_items_df is not None
            else pd.read_parquet(PROCESSED_DIR / "food_items.parquet")
        )

        # Normalize columns if a test DataFrame omitted name_normalized
        if "name_normalized" not in self.restaurants_df.columns and "name" in self.restaurants_df.columns:
            self.restaurants_df["name_normalized"] = (
                self.restaurants_df["name"].fillna("").astype(str).str.strip().str.lower()
            )

        self.vector_store = vector_store
        if self.vector_store is None:
            if os.getenv("ENABLE_VECTOR_STORE", "true").strip().lower() in {"0", "false", "no"}:
                logger.info("Vector store initialization is disabled.")
            else:
                try:
                    self.vector_store = _create_review_vector_store()
                except Exception as exc:
                    logger.warning("Vector store initialization failed: %s", exc)
                    self.vector_store = None

        self.retriever = ReviewRetriever(self.vector_store, reviews_df=self.reviews_df)
        self.llm_client = llm_client or GroqLLMClient()

        self.location_service = LocationService(self.restaurants_df)
        self.recommendation_service = RecommendationService(
            self.restaurants_df, self.reviews_df, self.food_items_df
        )
        self.comparison_service = ComparisonService(
            self.restaurants_df, self.retriever, self.llm_client
        )
        self.drawback_analyzer = DrawbackAnalyzer()
        self.leaderboard_service = LeaderboardService(self.food_items_df, self.reviews_df)
        self.review_counts = self.recommendation_service.review_counts


_APP_CONTEXT: Optional[AppContext] = None
_CONTEXT_LOCK = Lock()


def get_context() -> AppContext:
    """Dependency returning the initialized AppContext singleton."""
    global _APP_CONTEXT
    if _APP_CONTEXT is None:
        with _CONTEXT_LOCK:
            if _APP_CONTEXT is None:
                _APP_CONTEXT = AppContext()
    return _APP_CONTEXT


def set_context(ctx: AppContext | None) -> None:
    """Override AppContext (used in tests)."""
    global _APP_CONTEXT
    with _CONTEXT_LOCK:
        _APP_CONTEXT = ctx


def _row_to_metadata(row: pd.Series, review_count: int = 0) -> dict[str, Any]:
    votes = row.get("votes")
    return {
        "restaurant_id": str(row["restaurant_id"]),
        "name": row.get("name"),
        "location": None if pd.isna(row.get("location")) else row.get("location"),
        "listed_in_city": None if pd.isna(row.get("listed_in_city")) else row.get("listed_in_city"),
        "address": None if pd.isna(row.get("address")) else row.get("address"),
        "cuisines": None if pd.isna(row.get("cuisines")) else row.get("cuisines"),
        "rest_type": None if pd.isna(row.get("rest_type")) else row.get("rest_type"),
        "rate": None if pd.isna(row.get("rate")) else float(row.get("rate")),
        "votes": None if pd.isna(votes) else int(votes),
        "review_count": review_count,
        "approx_cost_for_two": (
            None if pd.isna(row.get("approx_cost_for_two")) else float(row.get("approx_cost_for_two"))
        ),
        "online_order": None if pd.isna(row.get("online_order")) else row.get("online_order"),
        "book_table": None if pd.isna(row.get("book_table")) else row.get("book_table"),
        "data_source": row.get("data_source") if isinstance(row.get("data_source"), str) else None,
        "source_url": row.get("source_url") if isinstance(row.get("source_url"), str) else None,
    }


def _retrieval_mode(reviews: list[dict[str, Any]]) -> str:
    modes = {review.get("retrieval_mode", "unknown") for review in reviews}
    if not modes:
        return "none"
    return next(iter(modes)) if len(modes) == 1 else "mixed"


def _find_restaurant_row(
    df: pd.DataFrame,
    restaurant_id: str | None = None,
    restaurant_name: str | None = None,
) -> pd.Series | None:
    if restaurant_id and restaurant_id.strip():
        matches = df[df["restaurant_id"].astype(str) == restaurant_id.strip()]
    elif restaurant_name and restaurant_name.strip():
        q = restaurant_name.strip().lower()
        matches = df[df["name_normalized"] == q]
        if matches.empty:
            matches = df[df["name_normalized"].str.contains(q, regex=False, na=False)]
    else:
        return None
    if matches.empty:
        return None
    if "votes" in matches.columns:
        matches = matches.sort_values(by="votes", ascending=False)
    return matches.iloc[0]


@router.get("/health", response_model=HealthResponse)
def health(ctx: AppContext = Depends(get_context)) -> HealthResponse:
    """Return service readiness, dataset counts, and ChromaDB indexing progress."""
    indexed_chunks = 0
    vdb_ok = False
    if ctx.vector_store is not None:
        try:
            indexed_chunks = ctx.vector_store.count()
            vdb_ok = True
        except Exception:
            vdb_ok = False

    return HealthResponse(
        status="ok",
        restaurants_count=len(ctx.restaurants_df),
        reviews_count=len(ctx.reviews_df),
        food_items_count=len(ctx.food_items_df),
        indexed_chunks=indexed_chunks,
        vector_db_available=vdb_ok,
        llm_available=ctx.llm_client.is_available,
    )


@router.post("/assistant")
def ask_concierge(
    req: AssistantRequest,
    ctx: AppContext = Depends(get_context),
) -> dict[str, Any]:
    """Answer app questions or prepare a user-confirmed restaurant action."""
    if not ctx.llm_client.is_available:
        raise HTTPException(
            status_code=503,
            detail="AI concierge is unavailable. Configure GROQ_API_KEY in the server environment.",
        )

    history = [{"role": turn.role, "content": turn.content} for turn in req.history]
    try:
        return respond_to_concierge(req.message, history, ctx)
    except AssistantInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AssistantPlanError as exc:
        logger.warning("Concierge returned an invalid plan: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except LLMClientError as exc:
        logger.warning("Concierge provider request failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="The AI concierge could not complete that request. Please try again.",
        ) from exc


@router.get("/locations")
def list_locations(ctx: AppContext = Depends(get_context)) -> dict[str, Any]:
    """List available dataset localities for manual selection."""
    locations = ctx.location_service.matcher.list_available_locations()
    return {"count": len(locations), "locations": locations}


@router.get("/restaurants")
def list_restaurants(
    q: Optional[str] = Query(None, description="Search restaurant name or cuisine"),
    location: Optional[str] = Query(None, description="Filter by locality"),
    limit: int = Query(30, ge=1, le=200),
    ctx: AppContext = Depends(get_context),
) -> dict[str, Any]:
    """Search/list restaurants from the cleaned dataset."""
    df = ctx.restaurants_df
    loc = sanitize_location_input(location)
    if loc:
        df = ctx.location_service.matcher.match_by_locality(loc)

    if q and q.strip():
        term = q.strip().lower()
        mask = (
            df["name"].fillna("").astype(str).str.lower().str.contains(term, regex=False)
            | df["cuisines"].fillna("").astype(str).str.lower().str.contains(term, regex=False)
        )
        df = df[mask]

    if "votes" in df.columns:
        df = df.sort_values(by=["votes", "rate"], ascending=[False, False], na_position="last")

    subset = df.head(limit)
    items = [
        _row_to_metadata(row, ctx.review_counts.get(str(row["restaurant_id"]), 0))
        for _, row in subset.iterrows()
    ]
    return {"count": len(items), "total_matches": len(df), "restaurants": items}


@router.get("/discover", response_model=DiscoverResponse)
def discover_restaurants(
    location: Optional[str] = Query(None, description="Locality or area"),
    q: Optional[str] = Query(None, description="Search restaurant, cuisine, or dish"),
    dietary_preference: Optional[str] = Query(None, description="vegetarian, non-vegetarian, or both"),
    cuisine: Optional[str] = Query(None, description="Cuisine filter"),
    food_item: Optional[str] = Query(None, description="Dish filter"),
    meal_type: Optional[str] = Query(None, description="Breakfast, Lunch, Dinner, etc."),
    min_rating: Optional[float] = Query(None, ge=0.0, le=5.0),
    min_budget: Optional[float] = Query(None, ge=0.0),
    max_budget: Optional[float] = Query(None, ge=0.0),
    limit: int = Query(20, ge=1, le=100),
    ctx: AppContext = Depends(get_context),
) -> DiscoverResponse:
    """Discover and rank restaurants using locality, preferences, and dataset ratings."""
    loc = sanitize_location_input(location)
    if loc:
        candidates = ctx.location_service.matcher.match_by_locality(loc)
        note = DISTANCE_UNAVAILABLE_NOTE if not candidates.empty else f"No restaurants found in the dataset matching '{loc}'."
    else:
        candidates = ctx.restaurants_df.copy()
        note = "Showing dataset matches across all localities. Enter an area to narrow results."

    if not candidates.empty and q and q.strip():
        term = q.strip().lower()
        dish_rids: set[str] = set()
        if not ctx.food_items_df.empty:
            dish_rids = set(
                ctx.food_items_df[
                    ctx.food_items_df["food_item_normalized"].fillna("").str.contains(term, regex=False)
                ]["restaurant_id"].astype(str)
            )
        search_mask = (
            candidates["name"].fillna("").astype(str).str.lower().str.contains(term, regex=False)
            | candidates["cuisines"].fillna("").astype(str).str.lower().str.contains(term, regex=False)
            | candidates["restaurant_id"].astype(str).isin(dish_rids)
        )
        candidates = candidates[search_mask]

    if not candidates.empty and min_rating is not None and "rate" in candidates.columns:
        candidates = candidates[candidates["rate"].notna() & (candidates["rate"] >= min_rating)]

    if not candidates.empty and min_budget is not None and "approx_cost_for_two" in candidates.columns:
        candidates = candidates[
            candidates["approx_cost_for_two"].notna() & (candidates["approx_cost_for_two"] >= min_budget)
        ]

    if candidates.empty:
        return DiscoverResponse(
            location=loc,
            distance_available=False,
            note=note if loc else "No restaurants matched your search criteria.",
            count=0,
            recommendations=[],
        )

    filtered = filter_by_preferences(
        restaurants_df=candidates,
        food_items_df=ctx.food_items_df,
        dietary_preference=dietary_preference,
        cuisine=cuisine,
        meal_type=meal_type,
        food_item=food_item,
        max_budget=max_budget,
    )

    if filtered.empty:
        return DiscoverResponse(
            location=loc,
            distance_available=False,
            note="No restaurants matched all selected filters.",
            count=0,
            recommendations=[],
        )

    ranked = rank_restaurants(
        df=filtered,
        review_counts=ctx.review_counts,
        target_location=loc,
        target_cuisine=cuisine,
        max_budget=max_budget,
        top_n=limit,
    )

    # Preserve dietary inference label and exact review_count on returned cards
    dietary_map = dict(zip(filtered["restaurant_id"].astype(str), filtered.get("dietary_label", "insufficient_evidence")))
    for item in ranked:
        item["dietary_label"] = dietary_map.get(item["restaurant_id"], "insufficient_evidence")

    return DiscoverResponse(
        location=loc,
        distance_available=False,
        note=note,
        count=len(ranked),
        recommendations=ranked,
    )


@router.post("/compare")
def compare_restaurants(
    req: CompareRequest,
    ctx: AppContext = Depends(get_context),
) -> dict[str, Any]:
    """Compare two restaurants side-by-side using retrieved review evidence."""
    if ctx.comparison_service is None:
        raise HTTPException(status_code=503, detail="Vector database is unavailable for review retrieval.")

    if detect_prompt_injection(req.preference) or detect_prompt_injection(req.restaurant_a) or detect_prompt_injection(req.restaurant_b):
        raise HTTPException(status_code=400, detail="Invalid input detected. Please enter valid restaurant names and dining preferences.")

    clean_pref = sanitize_untrusted_text(req.preference)
    result = ctx.comparison_service.compare(
        restaurant_a_name=req.restaurant_a,
        restaurant_b_name=req.restaurant_b,
        user_preference=clean_pref,
        restaurant_a_id=req.restaurant_a_id,
        restaurant_b_id=req.restaurant_b_id,
    )

    if "validation_error" in result:
        raise HTTPException(status_code=400, detail=result["validation_error"])

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    # Distinguish missing evidence from reviews retrieved by either available method.
    for key in ("restaurant_a", "restaurant_b"):
        block = result[key]
        rid = block["metadata"]["restaurant_id"]
        ds_count = ctx.review_counts.get(rid, 0)
        block["dataset_review_count"] = ds_count
        if block["review_count"] == 0 and ds_count > 0:
            block["indexing_incomplete"] = True
            result["warnings"].append(
                f"{block['metadata']['name']}: No review evidence was retrieved ({ds_count} reviews are available in the dataset)."
            )
        else:
            block["indexing_incomplete"] = False

    return result


@router.get("/drawbacks")
def get_drawbacks(
    restaurant_id: Optional[str] = Query(None, description="Canonical restaurant_id"),
    restaurant_name: Optional[str] = Query(None, description="Restaurant name"),
    q: Optional[str] = Query(None, description="Keyword to search within reviews"),
    limit: int = Query(15, ge=1, le=50),
    ctx: AppContext = Depends(get_context),
) -> dict[str, Any]:
    """Analyze customer-reported drawbacks and retrieve verbatim review quotations."""
    row = _find_restaurant_row(ctx.restaurants_df, restaurant_id=restaurant_id, restaurant_name=restaurant_name)
    if row is None:
        raise HTTPException(status_code=404, detail="Restaurant not found in dataset.")

    rid = str(row["restaurant_id"])
    rname = str(row["name"])
    ds_count = ctx.review_counts.get(rid, 0)

    retrieved: list[dict[str, Any]] = []
    indexing_incomplete = False
    if ctx.retriever is not None:
        query_text = q.strip() if q and q.strip() else "food service ambience hygiene wait time pricing complaints positive"
        try:
            retrieved = ctx.retriever.retrieve_for_restaurant(rid, query_text, top_k=limit)
        except Exception as exc:
            logger.warning("ChromaDB retrieval error for %s: %s", rid, exc)

    if q and q.strip() and retrieved:
        term = q.strip().lower()
        filtered_hits = [r for r in retrieved if term in str(r.get("review_text", "")).lower()]
        retrieved = filtered_hits

    indexing_incomplete = not retrieved and ds_count > 0
    retrieval_mode = _retrieval_mode(retrieved)
    analysis = ctx.drawback_analyzer.analyze(rname, retrieved)

    verbatim_quotes = []
    for rev in retrieved:
        score = parse_numeric_rating(rev.get("review_rating"))
        sentiment = "positive" if (score is not None and score >= 3.5) else ("concern" if (score is not None and score <= 2.5) else "neutral")
        snippet = format_evidence_snippet(rev)
        snippet["sentiment"] = sentiment
        snippet["location"] = rev.get("location") or row.get("location")
        verbatim_quotes.append(snippet)

    return {
        "metadata": _row_to_metadata(row, ds_count),
        "indexed_reviews_used": len(retrieved),
        "dataset_review_count": ds_count,
        "indexing_incomplete": indexing_incomplete,
        "retrieval_mode": retrieval_mode,
        "indexing_note": (
            f"No review evidence was retrieved for {rname} ({ds_count} reviews are available in the dataset)."
            if indexing_incomplete
            else None
        ),
        "analysis": analysis,
        "reviews": verbatim_quotes,
    }


@router.get("/leaderboard")
def get_food_leaderboard(
    location: Optional[str] = Query(None, description="Filter by locality"),
    restaurant_id: Optional[str] = Query(None, description="Filter by restaurant_id"),
    cuisine: Optional[str] = Query(None, description="Filter by cuisine"),
    limit: int = Query(20, ge=1, le=100),
    ctx: AppContext = Depends(get_context),
) -> dict[str, Any]:
    """Return 'Most Mentioned Food Items' ranked by dataset mentions and sentiment."""
    loc = sanitize_location_input(location)
    if loc and "," in loc:
        # Normalize 'Indiranagar, Bengaluru' -> 'Indiranagar' if full string not found
        if not ctx.food_items_df.empty:
            has_full = ctx.food_items_df["location"].fillna("").str.lower().str.contains(loc.lower(), regex=False).any()
            if not has_full:
                loc = loc.split(",")[0].strip()

    service = ctx.leaderboard_service
    if cuisine and cuisine.strip():
        cq = cuisine.strip().lower()
        matching_rids = set(
            ctx.restaurants_df[
                ctx.restaurants_df["cuisines"].fillna("").astype(str).str.lower().str.contains(cq, regex=False)
            ]["restaurant_id"].astype(str)
        )
        filtered_food = ctx.food_items_df[ctx.food_items_df["restaurant_id"].astype(str).isin(matching_rids)]
        service = LeaderboardService(
            filtered_food,
            ctx.reviews_df,
        )

    return service.get_leaderboard(location=loc, restaurant_id=restaurant_id, top_n=limit)


@router.get("/restaurants/{restaurant_id}")
def get_restaurant_details(
    restaurant_id: str,
    ctx: AppContext = Depends(get_context),
) -> dict[str, Any]:
    """Return detailed profile, top dishes, drawback summary, and review evidence for one restaurant."""
    row = _find_restaurant_row(ctx.restaurants_df, restaurant_id=restaurant_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found in dataset.")

    rid = str(row["restaurant_id"])
    rname = str(row["name"])
    ds_count = ctx.review_counts.get(rid, 0)

    retrieved: list[dict[str, Any]] = []
    indexing_incomplete = False
    if ctx.retriever is not None:
        try:
            retrieved = ctx.retriever.retrieve_for_restaurant(rid, "food service ambience value", top_k=10)
        except Exception as exc:
            logger.warning("ChromaDB retrieval error for %s: %s", rid, exc)

    indexing_incomplete = not retrieved and ds_count > 0
    retrieval_mode = _retrieval_mode(retrieved)

    drawback_summary = ctx.drawback_analyzer.analyze(rname, retrieved)
    top_dishes = ctx.leaderboard_service.get_leaderboard(restaurant_id=rid, top_n=5)

    return {
        "metadata": _row_to_metadata(row, ds_count),
        "indexed_reviews_used": len(retrieved),
        "dataset_review_count": ds_count,
        "indexing_incomplete": indexing_incomplete,
        "retrieval_mode": retrieval_mode,
        "top_dishes": top_dishes["items"],
        "drawback_analysis": drawback_summary,
        "reviews": retrieved,
    }
