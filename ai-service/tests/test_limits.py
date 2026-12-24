import logging

import pytest
from fastapi.testclient import TestClient

SAMPLE_GAMES = [
    {
        "title": "Metro 2033",
        "platform": "PC",
        "genre": "Horror, Shooter",
        "status": "playing",
        "hours_played": 4.0,
        "estimated_hours": 9.0,
        "rating": 8,
    }
]


def test_usage_logging_omits_user_mood(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    secret_mood = "TOP_SECRET_MOOD_TOKEN_9876"
    with caplog.at_level(logging.INFO, logger="ai_service"):
        resp = client.post(
            "/recommend",
            json={
                "mood": secret_mood,
                "available_minutes": 60,
                "games": SAMPLE_GAMES,
            },
        )
    assert resp.status_code == 200
    assert "ai_recommend_completed" in caplog.text
    assert secret_mood not in caplog.text
