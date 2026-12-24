import json
from pathlib import Path

import httpx
import respx
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
BASE_URL = "http://127.0.0.1:8000"


@respx.mock
def test_empty_state():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=[]))

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()

    assert not at.exception
    assert any("No games found" in info.value for info in at.info)


@respx.mock
def test_backend_down():
    respx.get(f"{BASE_URL}/health").mock(side_effect=httpx.ConnectError("Connection refused"))
    respx.get(f"{BASE_URL}/games").mock(side_effect=httpx.ConnectError("Connection refused"))

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()

    assert not at.exception
    assert any("Cannot reach the backend service." in err.value for err in at.error)


@respx.mock
def test_add_game_sends_exact_json_and_shows_notice():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=[]))
    post_route = respx.post(f"{BASE_URL}/games").mock(
        return_value=httpx.Response(
            201,
            json={
                "id": 1,
                "title": "Hades II",
                "platform": "PC",
                "genre": "Action",
                "status": "backlog",
                "hours_played": 0.0,
                "estimated_hours": 10.0,
                "rating": None,
            },
        )
    )

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.text_input[0].set_value("Hades II")
    at.button[0].click().run()

    assert not at.exception
    assert post_route.called
    sent = json.loads(post_route.calls.last.request.content)
    assert sent == {
        "title": "Hades II",
        "platform": "PC",
        "genre": "Other",
        "status": "backlog",
        "hours_played": 0.0,
        "estimated_hours": 10.0,
        "rating": None,
    }
    assert any("Added 'Hades II'" in s.value for s in at.success)


@respx.mock
def test_add_game_422_shows_plain_words():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=[]))
    respx.post(f"{BASE_URL}/games").mock(
        return_value=httpx.Response(
            422,
            json={
                "detail": [
                    {
                        "loc": ["body", "title"],
                        "msg": "String should have at least 1 character",
                    }
                ]
            },
        )
    )

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.text_input[0].set_value("Bad")
    at.button[0].click().run()

    assert not at.exception
    assert any("title: String should have at least 1 character" in e.value for e in at.error)


@respx.mock
def test_add_game_lost_reply_after_write():
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=[]))
    respx.post(f"{BASE_URL}/games").mock(side_effect=httpx.ReadTimeout("Timed out"))

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.text_input[0].set_value("Celeste")
    at.button[0].click().run()

    assert not at.exception
    assert any("may have been saved" in w.value for w in at.warning)


@respx.mock
def test_list_edit_and_delete_game():
    sample_game = {
        "id": 1,
        "title": "Portal 2",
        "platform": "PC",
        "genre": "Puzzle",
        "status": "completed",
        "hours_played": 12.0,
        "estimated_hours": 12.0,
        "rating": 10,
    }
    respx.get(f"{BASE_URL}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    respx.get(f"{BASE_URL}/games").mock(return_value=httpx.Response(200, json=[sample_game]))
    patch_route = respx.patch(f"{BASE_URL}/games/1").mock(
        return_value=httpx.Response(200, json=sample_game)
    )
    delete_route = respx.delete(f"{BASE_URL}/games/1").mock(return_value=httpx.Response(204))

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()

    assert not at.exception
    next(b for b in at.button if b.label == "Save").click().run()
    assert patch_route.called

    at.button(key="del_1").click().run()
    assert delete_route.called
