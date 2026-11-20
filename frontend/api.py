import os
from typing import Any, TypedDict

import httpx

TIMEOUT = httpx.Timeout(10.0, connect=2.0)


class Game(TypedDict):
    id: int
    title: str
    platform: str
    status: str
    hours_played: float
    rating: int | None


class BackendError(Exception):
    """Base error for backend failures."""


class BackendUnavailable(BackendError):
    """Raised when the backend cannot be reached."""


class BackendNoAnswer(BackendError):
    """Raised when the connection drops or times out before a reply arrives."""


def get_backend_url() -> str:
    return os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")


def _json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError as exc:
        raise BackendError("The backend returned an unreadable response.") from exc


def _friendly(resp: httpx.Response) -> str:
    code = resp.status_code
    if code == 422:
        try:
            detail = resp.json().get("detail", [])
        except ValueError:
            detail = []
        if isinstance(detail, list) and detail:
            parts = []
            for err in detail:
                loc = err.get("loc") or []
                field = str(loc[-1]) if loc else "input"
                msg = err.get("msg", "Invalid value")
                parts.append(f"{field}: {msg}")
            return "Please check your input: " + "; ".join(parts)
        return "Validation error: please check your inputs."
    if code == 404:
        return "Game not found."
    if code == 409:
        try:
            detail = resp.json().get("detail")
            if isinstance(detail, str) and detail:
                return detail
        except ValueError:
            pass
        return "This game already exists on the selected platform."
    if code >= 500:
        return "The backend hit an internal error. Please try again later."
    return f"Unexpected backend error (HTTP {code})."


def _request(method: str, path: str, *, write: bool = False, **kwargs: Any) -> httpx.Response:
    url = f"{get_backend_url()}{path}"
    try:
        resp = httpx.request(method, url, timeout=TIMEOUT, **kwargs)
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.UnsupportedProtocol) as exc:
        raise BackendUnavailable("Cannot reach the backend service.") from exc
    except httpx.TransportError as exc:
        if write:
            raise BackendNoAnswer(
                "The backend stopped answering. Your change may have been saved. "
                "Reload the page and check before trying again."
            ) from exc
        raise BackendNoAnswer("The backend stopped answering. Please try again.") from exc

    if resp.status_code >= 400:
        raise BackendError(_friendly(resp))
    return resp


def check_health() -> bool:
    try:
        resp = _request("GET", "/health")
        return resp.status_code == 200
    except BackendError:
        return False


def list_games(status: str | None = None, platform: str | None = None) -> list[Game]:
    params: dict[str, str] = {}
    if status:
        params["status"] = status
    if platform:
        params["platform"] = platform
    resp = _request("GET", "/games", params=params)
    return _json(resp)


def create_game(
    title: str,
    platform: str,
    status: str,
    hours_played: float,
    rating: int | None = None,
) -> Game:
    payload = {
        "title": title,
        "platform": platform,
        "status": status,
        "hours_played": float(hours_played),
        "rating": rating,
    }
    resp = _request("POST", "/games", write=True, json=payload)
    return _json(resp)


def update_game(game_id: int, status: str, hours_played: float) -> Game:
    payload = {
        "status": status,
        "hours_played": float(hours_played),
    }
    resp = _request("PATCH", f"/games/{game_id}", write=True, json=payload)
    return _json(resp)


def delete_game(game_id: int) -> None:
    _request("DELETE", f"/games/{game_id}", write=True)
