from pathlib import Path

import httpx
import respx
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
BASE_URL = "http://127.0.0.1:8000"

SAMPLE_GAMES = [
    {
        "id": 1,
        "title": "Hades II",
        "platform": "PC",
        "status": "playing",
        "hours_played": 12.5,
        "rating": 9,
    }
]


@respx.mock
def test_ai_advisor_success():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=SAMPLE_GAMES))
    respx.post(f"{BASE_URL}/games/recommend").mock(
        return_value=httpx.Response(
            200,
            json={
                "recommended_title": "Hades II",
                "session_category": "standard",
                "reason": "Matches your mood for fast action.",
                "session_plan": "Do two underworld runs.",
                "confidence": 0.9,
            },
        )
    )

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.text_input(key="ai_mood").set_value("fast action")
    next(b for b in at.button if b.label == "Ask AI Advisor").click().run()

    assert not at.exception
    assert any("Hades II" in s.value for s in at.subheader)


@respx.mock
def test_ai_advisor_503_shows_error():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=SAMPLE_GAMES))
    respx.post(f"{BASE_URL}/games/recommend").mock(
        return_value=httpx.Response(503, json={"detail": "AI service unavailable"})
    )

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.text_input(key="ai_mood").set_value("cozy")
    next(b for b in at.button if b.label == "Ask AI Advisor").click().run()

    assert not at.exception
    assert any("currently unavailable" in e.value for e in at.error)


@respx.mock
def test_ai_advisor_502_shows_error():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=SAMPLE_GAMES))
    respx.post(f"{BASE_URL}/games/recommend").mock(
        return_value=httpx.Response(502, json={"detail": "AI service returned invalid output"})
    )

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.text_input(key="ai_mood").set_value("cozy")
    next(b for b in at.button if b.label == "Ask AI Advisor").click().run()

    assert not at.exception
    assert any("invalid response" in e.value for e in at.error)
