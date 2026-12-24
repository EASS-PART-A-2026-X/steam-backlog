import asyncio
import logging
import os

from fastapi import FastAPI, HTTPException, status
from pydantic_ai import (
    ModelAPIError,
    ModelHTTPError,
    UnexpectedModelBehavior,
    UsageLimitExceeded,
    UsageLimits,
)
from pydantic_ai.models.test import TestModel

from app.agent import BacklogDeps, agent, classify_session
from app.schemas import GameSnapshot, RecommendRequest, RecommendResponse

logger = logging.getLogger("ai_service")
LIMITS = UsageLimits(request_limit=5, tool_calls_limit=5, total_tokens_limit=20_000)
MODEL_TIMEOUT_SECONDS = 25.0

app = FastAPI(title="Steam Backlog AI Service")

_MOOD_GENRE_HINTS: dict[str, tuple[str, ...]] = {
    "horror": ("horror", "scary", "creepy", "dark", "survival"),
    "shooter": ("shooter", "fps", "gun", "fast action", "shoot"),
    "action": ("action", "fast", "combat", "fight", "roguelike"),
    "rpg": ("rpg", "story", "quest", "fantasy", "level"),
    "strategy": ("strategy", "tactics", "think", "build", "plan"),
    "indie": ("indie", "cozy", "chill", "relax", "short"),
    "adventure": ("adventure", "explore", "exploration", "journey"),
    "puzzle": ("puzzle", "brain", "logic", "riddle"),
    "simulation": ("simulation", "sim", "manage", "farm"),
    "sports": ("sports", "race", "racing", "football"),
}


def _remaining_hours(g: GameSnapshot) -> float:
    return max(0.5, round(g.estimated_hours - g.hours_played, 1))


def _rank_for_test_model(req: RecommendRequest) -> list[GameSnapshot]:
    if req.play_preference == "continue":
        candidates = [g for g in req.games if g.status == "playing"]
    elif req.play_preference == "new":
        candidates = [g for g in req.games if g.status == "backlog"]
    else:
        candidates = [g for g in req.games if g.status in ("backlog", "playing")]

    if not candidates:
        candidates = [
            g for g in req.games if g.status in ("backlog", "playing")
        ] or req.games

    mood_low = req.mood.lower()
    pref_status = "playing" if req.priority == "continue" else "backlog"

    scored: list[tuple[int, float, int, float, GameSnapshot]] = []
    for g in candidates:
        tags = [part.strip().lower() for part in g.genre.split(",") if part.strip()]
        hits = 0
        for tag in tags:
            hints = _MOOD_GENRE_HINTS.get(tag, ())
            if tag in mood_low or any(h in mood_low for h in hints):
                hits += 1
        prio_bonus = 1 if g.status == pref_status else 0
        scored.append((hits, -g.estimated_hours, prio_bonus, -_remaining_hours(g), g))

    matched = [item for item in scored if item[0] > 0]
    pool = matched or scored
    pool.sort(key=lambda x: (x[0], x[1], x[2], x[3]), reverse=True)
    return [item[4] for item in pool[:3]]


def _reason_for(g: GameSnapshot, req: RecommendRequest, prefix: str) -> str:
    rem = _remaining_hours(g)
    session_hrs = req.available_minutes / 60.0
    pct = min(100, round((session_hrs / g.estimated_hours) * 100))
    return (
        f"{prefix} your request ('{req.mood}') — {g.genre} ({g.status}, "
        f"~{rem:.1f} hrs left of {g.estimated_hours:.1f} hrs; "
        f"~{pct}% of full game in {req.available_minutes} min)."
    )


def _fallback_test_model(req: RecommendRequest) -> TestModel:
    ranked = _rank_for_test_model(req)
    pick = ranked[0]
    alt_games = ranked[1:3]
    category = classify_session(req.available_minutes)
    alt_details = [
        {
            "title": g.title,
            "reason": _reason_for(g, req, "Also fits"),
            "session_plan": (
                f"Spend {req.available_minutes} minutes playing "
                f"{g.title} ({category} session)."
            ),
            "confidence": round(max(0.55, 0.78 - 0.1 * idx), 2),
        }
        for idx, g in enumerate(alt_games)
    ]
    return TestModel(
        custom_output_args={
            "recommended_title": pick.title,
            "session_category": category,
            "reason": _reason_for(pick, req, "Best fit for"),
            "session_plan": (
                f"Spend {req.available_minutes} minutes playing "
                f"{pick.title} ({category} session)."
            ),
            "confidence": 0.85,
            "alternatives": [g.title for g in alt_games],
            "alternative_details": alt_details,
        }
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/recommend", response_model=RecommendResponse)
async def recommend_game(req: RecommendRequest) -> RecommendResponse:
    deps = BacklogDeps(games=req.games, available_minutes=req.available_minutes)
    prompt = (
        f"Available time: {req.available_minutes} minutes.\n"
        f"User mood / request: {req.mood}"
    )
    model = (
        _fallback_test_model(req) if os.getenv("AI_MODEL", "test") == "test" else None
    )
    try:
        async with asyncio.timeout(MODEL_TIMEOUT_SECONDS):
            result = await agent.run(
                prompt,
                deps=deps,
                model=model,
                usage_limits=LIMITS,
            )
    except UsageLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="AI usage limit exceeded",
        ) from exc
    except UnexpectedModelBehavior as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI returned invalid output",
        ) from exc
    except (ModelHTTPError, ModelAPIError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AI provider error",
        ) from exc
    except TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="AI request timed out",
        ) from exc

    usage = result.usage
    logger.info(
        "ai_recommend_completed requests=%s total_tokens=%s games=%d",
        usage.requests,
        usage.total_tokens,
        len(req.games),
    )
    return result.output
