import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.database import get_session
from app.main import app


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_health_check(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_game_and_read(client: TestClient):
    payload = {
        "title": "Half-Life 2",
        "platform": "PC",
        "status": "backlog",
        "hours_played": 0.0,
    }
    response = client.post("/games", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Half-Life 2"
    assert "id" in data
    game_id = data["id"]

    # Чтение по ID
    get_res = client.get(f"/games/{game_id}")
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "Half-Life 2"


def test_create_duplicate_game_conflict(client: TestClient):
    payload = {"title": "Portal 2", "platform": "PC"}
    r1 = client.post("/games", json=payload)
    assert r1.status_code == 201

    # Повторная попытка (включая другой регистр) возвращает 409 Conflict
    r2 = client.post("/games", json={"title": "portal 2", "platform": "PC"})
    assert r2.status_code == 409


def test_get_nonexistent_game_404(client: TestClient):
    response = client.get("/games/99999")
    assert response.status_code == 404


def test_update_game_status(client: TestClient):
    r = client.post("/games", json={"title": "Hollow Knight", "status": "backlog"})
    game_id = r.json()["id"]

    update_res = client.put(
        f"/games/{game_id}", json={"status": "playing", "hours_played": 15.5}
    )
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["status"] == "playing"
    assert updated_data["hours_played"] == 15.5


def test_delete_game(client: TestClient):
    r = client.post("/games", json={"title": "Doom", "status": "backlog"})
    game_id = r.json()["id"]

    del_res = client.delete(f"/games/{game_id}")
    assert del_res.status_code == 204

    get_res = client.get(f"/games/{game_id}")
    assert get_res.status_code == 404
