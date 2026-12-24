import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.ai_client import AIClient, get_ai_client
from app.database import get_session
from app.main import app


@pytest.fixture
def isolated_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def _override_ai(handler):
    transport = httpx.MockTransport(handler)

    def _dep():
        client = AIClient(base_url="http://ai-test", transport=transport)
        try:
            yield client
        finally:
            client.close()

    app.dependency_overrides[get_ai_client] = _dep


def test_recommend_requires_non_empty_backlog(isolated_client: TestClient) -> None:
    _override_ai(lambda req: httpx.Response(200, json={}))
    resp = isolated_client.post(
        "/games/recommend",
        json={"mood": "cozy", "available_minutes": 45},
    )
    assert resp.status_code == 400


def test_recommend_success(isolated_client: TestClient) -> None:
    isolated_client.post(
        "/games",
        json={
            "title": "Hades II",
            "platform": "PC",
            "status": "playing",
            "hours_played": 10,
        },
    )

    def ok_handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/recommend"
        return httpx.Response(
            200,
            json={
                "recommended_title": "Hades II",
                "session_category": "quick",
                "reason": "Fits a quick 30-minute run.",
                "session_plan": "Clear Erebus once.",
                "confidence": 0.9,
            },
        )

    _override_ai(ok_handler)
    resp = isolated_client.post(
        "/games/recommend",
        json={"mood": "fast action", "available_minutes": 30},
    )
    assert resp.status_code == 200
    assert resp.json()["recommended_title"] == "Hades II"


def test_recommend_ai_unavailable_returns_503(isolated_client: TestClient) -> None:
    isolated_client.post(
        "/games",
        json={"title": "Hollow Knight", "platform": "PC", "status": "backlog"},
    )

    def down_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=req)

    _override_ai(down_handler)
    resp = isolated_client.post(
        "/games/recommend",
        json={"mood": "exploration", "available_minutes": 60},
    )
    assert resp.status_code == 503
    assert resp.json() == {"detail": "AI service unavailable"}


def test_recommend_ai_bad_output_returns_502(isolated_client: TestClient) -> None:
    isolated_client.post(
        "/games",
        json={"title": "Hollow Knight", "platform": "PC", "status": "backlog"},
    )

    def bad_handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"wrong": "shape"})

    _override_ai(bad_handler)
    resp = isolated_client.post(
        "/games/recommend",
        json={"mood": "exploration", "available_minutes": 60},
    )
    assert resp.status_code == 502
    assert resp.json() == {"detail": "AI service returned invalid output"}
