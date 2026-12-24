import os
from collections.abc import Generator
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8001").rstrip("/")
TIMEOUT = httpx.Timeout(connect=2.0, read=30.0, write=5.0, pool=2.0)


class RecommendInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mood: str = Field(min_length=1, max_length=500)
    available_minutes: int = Field(default=60, ge=10, le=600)
    play_preference: Literal["all", "continue", "new"] = "all"
    priority: Literal["continue", "new"] = "continue"


class AlternativePick(BaseModel):
    title: str
    reason: str
    session_plan: str
    confidence: float


class Recommendation(BaseModel):
    recommended_title: str
    session_category: str
    reason: str
    session_plan: str
    confidence: float
    alternatives: list[str] = Field(default_factory=list)
    alternative_details: list[AlternativePick] = Field(default_factory=list)


class AIServiceUnavailable(Exception):
    """Raised when the AI service cannot be reached or times out."""


class AIServiceBadOutput(Exception):
    """Raised when the AI service returns an unreadable or invalid response."""


class _TransientAIError(Exception):
    """Internal marker for errors safe to retry."""


class AIClient:
    def __init__(
        self,
        base_url: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or AI_SERVICE_URL).rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=TIMEOUT,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    @retry(
        retry=retry_if_exception_type(_TransientAIError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, max=4),
        reraise=True,
    )
    def _post_recommend(self, payload: dict[str, Any]) -> httpx.Response:
        try:
            resp = self._client.post("/recommend", json=payload)
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            raise _TransientAIError("transient network error") from exc
        except httpx.RequestError as exc:
            raise AIServiceUnavailable("AI service unavailable") from exc

        if resp.status_code in (503, 504):
            raise _TransientAIError(f"HTTP {resp.status_code}")
        return resp

    def recommend(
        self,
        mood: str,
        available_minutes: int,
        games: list[dict[str, Any]],
        play_preference: str = "all",
        priority: str = "continue",
    ) -> Recommendation:
        payload = {
            "mood": mood,
            "available_minutes": available_minutes,
            "games": games,
            "play_preference": play_preference,
            "priority": priority,
        }
        try:
            resp = self._post_recommend(payload)
        except _TransientAIError as exc:
            raise AIServiceUnavailable("AI service unavailable") from exc

        if resp.status_code == 429:
            raise AIServiceUnavailable("AI service rate limited")
        if resp.status_code >= 400:
            raise AIServiceBadOutput(f"AI service returned HTTP {resp.status_code}")

        try:
            return Recommendation.model_validate(resp.json())
        except (ValueError, ValidationError) as exc:
            raise AIServiceBadOutput("AI service returned invalid output") from exc


def get_ai_client() -> Generator[AIClient]:
    client = AIClient()
    try:
        yield client
    finally:
        client.close()
