import json
from pathlib import Path

from app.ai_client import Recommendation

SCHEMA_PATH = Path(__file__).parent / "ai_openapi.json"


def test_recommend_openapi_contract() -> None:
    spec = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert "/recommend" in spec["paths"]
    assert "post" in spec["paths"]["/recommend"]

    req_props = spec["components"]["schemas"]["RecommendRequest"]["properties"]
    assert {"mood", "available_minutes", "games"}.issubset(req_props.keys())

    game_props = spec["components"]["schemas"]["GameSnapshot"]["properties"]
    assert {
        "title",
        "platform",
        "genre",
        "status",
        "hours_played",
        "estimated_hours",
        "rating",
    }.issubset(game_props.keys())

    resp_props = spec["components"]["schemas"]["RecommendResponse"]["properties"]
    expected_fields = set(Recommendation.model_fields.keys())
    assert expected_fields.issubset(resp_props.keys())
