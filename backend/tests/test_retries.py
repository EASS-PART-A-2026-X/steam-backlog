import httpx
import pytest
from tenacity import wait_none

from app.ai_client import AIClient, AIServiceBadOutput, AIServiceUnavailable


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(AIClient._post_recommend.retry, "wait", wait_none())


def test_retries_transient_503_then_succeeds() -> None:
    attempts = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, json={"detail": "busy"})
        return httpx.Response(
            200,
            json={
                "recommended_title": "Metro",
                "session_category": "standard",
                "reason": "Fits.",
                "session_plan": "Play.",
                "confidence": 0.9,
            },
        )

    client = AIClient(base_url="http://ai-test", transport=httpx.MockTransport(handler))
    try:
        rec = client.recommend("horror", 60, [{"title": "Metro", "platform": "PC"}])
    finally:
        client.close()

    assert attempts == 3
    assert rec.recommended_title == "Metro"


def test_does_not_retry_429() -> None:
    attempts = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(429, json={"detail": "rate limit"})

    client = AIClient(base_url="http://ai-test", transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(AIServiceUnavailable):
            client.recommend("horror", 60, [{"title": "Metro", "platform": "PC"}])
    finally:
        client.close()

    assert attempts == 1


def test_does_not_retry_502() -> None:
    attempts = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(502, json={"detail": "bad output"})

    client = AIClient(base_url="http://ai-test", transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(AIServiceBadOutput):
            client.recommend("horror", 60, [{"title": "Metro", "platform": "PC"}])
    finally:
        client.close()

    assert attempts == 1
