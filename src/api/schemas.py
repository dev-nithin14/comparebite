"""Pydantic schemas for CompareBite API."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class CompareRequest(BaseModel):
    """Request body for comparing two restaurants."""

    restaurant_a: str = Field(..., min_length=1, description="Name of Restaurant A")
    restaurant_b: str = Field(..., min_length=1, description="Name of Restaurant B")
    restaurant_a_id: Optional[str] = Field(None, description="Optional canonical ID of Restaurant A")
    restaurant_b_id: Optional[str] = Field(None, description="Optional canonical ID of Restaurant B")
    preference: str = Field("", description="Optional comparison preference (e.g., breakfast)")


class AssistantTurn(BaseModel):
    """A bounded chat turn used only to resolve an assistant follow-up."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=800)


class AssistantRequest(BaseModel):
    """Request body for the CompareBite concierge."""

    message: str = Field(..., min_length=1, max_length=1000)
    history: list[AssistantTurn] = Field(default_factory=list, max_length=6)


class HealthResponse(BaseModel):
    """Service health and dataset/index readiness response."""

    status: str
    restaurants_count: int
    reviews_count: int
    food_items_count: int
    indexed_chunks: int
    vector_db_available: bool
    llm_available: bool


class DiscoverResponse(BaseModel):
    """Response for locality-based restaurant discovery."""

    location: Optional[str]
    distance_available: bool
    note: str
    count: int
    recommendations: list[dict[str, Any]]
