from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from app.agent import agent

SAMPLE_GAMES = [
    {
        "title": "Hades II",
        "platform": "PC",
        "status": "playing",
        "hours_played": 12.5,
        "rating": 9,
    },
    {
        "title": "Hollow Knight",
        "platform": "PC",
        "status": "backlog",
        "hours_played": 0.0,
        "rating": None,
    },
]


def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_recommend_with_test_model(client: TestClient) -> None:
    fake_output = {
        "recommended_title": "Hollow Knight",
        "session_category": "standard",
        "reason": "Fits a 60-minute exploratory session from your backlog.",
        "session_plan": "Start a new save and explore Forgotten Crossroads.",
        "confidence": 0.85,
    }
    with agent.override(model=TestModel(custom_output_args=fake_output)):
        resp = client.post(
            "/recommend",
            json={
                "mood": "atmospheric single-player adventure",
                "available_minutes": 60,
                "games": SAMPLE_GAMES,
            },
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["recommended_title"] == "Hollow Knight"
    assert data["session_category"] == "standard"
    assert 0.0 <= data["confidence"] <= 1.0


def test_recommend_rejects_extra_fields(client: TestClient) -> None:
    resp = client.post(
        "/recommend",
        json={
            "mood": "quick action",
            "available_minutes": 30,
            "games": SAMPLE_GAMES,
            "unexpected": "nope",
        },
    )
    assert resp.status_code == 422


def test_recommend_rejects_empty_games(client: TestClient) -> None:
    resp = client.post(
        "/recommend",
        json={
            "mood": "anything",
            "available_minutes": 30,
            "games": [],
        },
    )
    assert resp.status_code == 422


def test_output_validator_retries_on_hallucinated_title(client: TestClient) -> None:
    calls = 0

    def fake_model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        tool_name = info.output_tools[0].name
        if calls == 1:
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        tool_name=tool_name,
                        args={
                            "recommended_title": "Hallucinated Game",
                            "session_category": "quick",
                            "reason": "Not in list.",
                            "session_plan": "Play.",
                            "confidence": 0.5,
                        },
                    )
                ]
            )
        return ModelResponse(
            parts=[
                ToolCallPart(
                    tool_name=tool_name,
                    args={
                        "recommended_title": "hades ii",
                        "session_category": "quick",
                        "reason": "Great for a fast 30-minute run.",
                        "session_plan": "Complete one underworld run.",
                        "confidence": 0.9,
                    },
                )
            ]
        )

    with agent.override(model=FunctionModel(fake_model)):
        resp = client.post(
            "/recommend",
            json={
                "mood": "fast roguelike run",
                "available_minutes": 30,
                "games": SAMPLE_GAMES,
            },
        )

    assert resp.status_code == 200
    assert calls == 2
    data = resp.json()
    assert data["recommended_title"] == "Hades II"
    assert data["session_category"] == "quick"
