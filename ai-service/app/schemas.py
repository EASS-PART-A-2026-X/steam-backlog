from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GameSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    platform: str = Field(min_length=1, max_length=50)
    genre: str = Field(default="Other", min_length=1, max_length=200)
    status: Literal["backlog", "playing", "completed", "dropped"]
    hours_played: float = Field(ge=0.0)
    estimated_hours: float = Field(default=10.0, gt=0.0)
    rating: int | None = Field(default=None, ge=1, le=10)


class RecommendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mood: str = Field(
        min_length=1,
        max_length=500,
        description="What kind of game or experience the user feels like playing.",
    )
    available_minutes: int = Field(
        default=60,
        ge=10,
        le=600,
        description="Available play session duration in minutes.",
    )
    games: list[GameSnapshot] = Field(
        min_length=1,
        max_length=100,
        description="Games currently in the user's backlog.",
    )
    play_preference: Literal["all", "continue", "new"] = Field(
        default="all",
        description="Whether to pick from all active games, only playing, or only backlog.",
    )
    priority: Literal["continue", "new"] = Field(
        default="continue",
        description="Tie-breaker priority when play_preference is all.",
    )


class AlternativePick(BaseModel):
    """Details for an additional matching game recommendation."""

    title: str = Field(min_length=1, description="Exact title from the user list.")
    reason: str = Field(min_length=1, description="Why this game also fits.")
    session_plan: str = Field(min_length=1, description="What to do in this session.")
    confidence: float = Field(ge=0.0, le=1.0)


class RecommendResponse(BaseModel):
    """Structured recommendation picking one game from the user's backlog."""

    recommended_title: str = Field(
        min_length=1,
        description="Exact title of one game from the user's provided list.",
    )
    session_category: Literal["quick", "standard", "marathon"] = Field(
        description="Session length category: quick (<45m), standard (45-120m), or marathon (>120m).",
    )
    reason: str = Field(
        min_length=1,
        description="Short explanation of why this game matches the user's mood and time.",
    )
    session_plan: str = Field(
        min_length=1,
        description="Concrete suggestion for what to focus on during this play session.",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )
    alternatives: list[str] = Field(
        default_factory=list,
        description="Up to 2 additional matching game titles from the user list.",
    )
    alternative_details: list[AlternativePick] = Field(
        default_factory=list,
        description="Structured cards for up to 2 additional matching games.",
    )
