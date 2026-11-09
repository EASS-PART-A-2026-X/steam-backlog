from pathlib import Path
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def fake_online_get(url: str, *args, **kwargs):
    if url.endswith("/health"):
        return httpx.Response(200, json={"status": "ok"})
    if "/games" in url:
        return httpx.Response(
            200,
            json=[
                {
                    "id": 1,
                    "title": "Portal 2",
                    "platform": "PC",
                    "status": "completed",
                    "hours_played": 12.0,
                    "rating": 10,
                }
            ],
        )
    return httpx.Response(404)


def fake_offline_get(url: str, *args, **kwargs):
    raise httpx.ConnectError("Connection refused")


@patch("httpx.get", side_effect=fake_online_get)
def test_frontend_renders_online_and_games(mock_get):
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()

    assert not at.exception
    assert any("Steam Smart Store" in t.value for t in at.title)
    assert any("Online" in s.value for s in at.success)


@patch("httpx.get", side_effect=fake_offline_get)
def test_frontend_handles_offline_backend_gracefully(mock_get):
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()

    assert not at.exception
    assert any("Offline" in e.value for e in at.error)
    assert any("offline" in w.value.lower() for w in at.warning)
