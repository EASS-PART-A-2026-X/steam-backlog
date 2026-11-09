# Steam Smart Store & Discovery

A full-fledged replica of the core Steam Store (https://store.steampowered.com/) and personal backlog experience, augmented with an unbiased AI discovery engine designed to solve choice paralysis when browsing catalog games or managing an owned backlog.

**Purpose:** help a PC gamer find exactly what to buy and play tonight out of catalog titles or a crowded personal backlog, using natural language mood and free time preferences rather than publisher-promoted marketing banners.

**Operational principle:** after a player queries the catalog with available hours, platform preferences, and current mood, the AI service matches and ranks existing titles with concrete reasoning; afterwards every recommended game exists in the database, fits within the requested time constraints, and can be viewed or tracked in the user's backlog.

## User stories

1. As a player, I can browse, create, view, update, and delete game records (title, platform, status, hours played, rating) so that store inventory and personal backlog live in one place.
2. As a player with limited evening time, I can track games by hours played and status so that I avoid picking 100+ hour epics when I only have 2 hours free.
3. As a store visitor facing choice paralysis, I can input my current mood and session time into an AI assistant to get an objective, tailored game recommendation instead of browsing marketing-boosted titles.

## Data sketch

The main record is a **Game** entry.

| Field | Type | Limits |
|---|---|---|
| `id` | integer | Primary key, autoincrement |
| `title` | text | 1–150 characters, unique per platform (case-insensitive) |
| `platform` | text | 1–50 characters (e.g., PC, PlayStation, Xbox, Switch, default "PC") |
| `status` | text | `backlog`, `playing`, `completed`, `dropped` (default `backlog`) |
| `hours_played` | float | ≥ 0.0 (default 0.0) |
| `rating` | integer | 1–10 (optional user rating) |

## The AI service

- **Input:** available session hours tonight, player mood prompt in free text, platform, and candidate catalog games with their `hours_played` and `status`.
- **Output (structured):** selected game title, suggested session goal (max 100 chars), and a one-sentence recommendation reason.
- **Rules the code enforces, not the model:** every recommended game must strictly exist in the database (no invented games); session playtime fits within the player's available hours; game status transitions follow backend logic.
- The AI service only proposes recommendations. It never touches the database; the backend validates and formats all queries before returning them to the frontend.

## Data flow

    Browser ---> Frontend (:8501) ---> Backend (:8000) ---> AI service (:8001)
                                              |
                                              +---> Database (only the backend reads and writes it)

The frontend never talks to the database or to the AI service directly.

## API endpoints and predicted request behavior

| Endpoint | Method | Purpose | Success status | Error statuses |
|---|---|---|---|---|
| `/health` | `GET` | Liveness check | `200 OK` (`{"status":"ok"}`) | — |
| `/games` | `POST` | Create a new game record | `201 Created` | `409 Conflict` (duplicate title on same platform), `422 Unprocessable Entity` (validation failure) |
| `/games` | `GET` | List all games (optional `status`, `platform` filters) | `200 OK` | `422 Unprocessable Entity` (invalid query filter) |
| `/games/{game_id}` | `GET` | Fetch a single game by ID | `200 OK` | `404 Not Found` |
| `/games/{game_id}` | `PATCH` | Partially update a game record | `200 OK` | `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity` |
| `/games/{game_id}` | `DELETE` | Delete a game record by ID | `204 No Content` | `404 Not Found` |

### Six predicted requests (happy and broken paths)

| # | Request | Input payload / URL | Expected status | FastAPI stage (1–5) | Why |
|---|---|---|---|---|---|
| 1 | `POST /games` (happy) | `{"title": "Hades", "platform": "PC", "status": "playing", "hours_played": 24.5, "rating": 9}` | `201 Created` | Stage 5 (Response serialization) | Valid schema, unique title+platform, stored in SQLite and serialized via `GamePublic`. |
| 2 | `GET /games` (happy) | `GET /games?status=playing` | `200 OK` | Stage 5 (Response serialization) | Valid enum query filter; handler queries SQLite and returns matching list. |
| 3 | `POST /games` (broken: empty title) | `{"title": "", "platform": "PC"}` | `422 Unprocessable Entity` | Stage 2 (Pydantic request validation) | Rejected by `Field(min_length=1)` before the route handler runs; database is untouched. |
| 4 | `POST /games` (broken: rating out of range) | `{"title": "Celeste", "rating": 15}` | `422 Unprocessable Entity` | Stage 2 (Pydantic request validation) | Rejected by `Field(ge=1, le=10)` during body validation before reaching the handler. |
| 5 | `POST /games` (broken: duplicate title on platform) | `{"title": "hades", "platform": "pc"}` (when `"Hades"` on `"PC"` exists) | `409 Conflict` | Stage 4 (Route handler / business rule) | Passes Pydantic validation, but handler detects case-insensitive duplicate in DB and raises `HTTPException(409)`. |
| 6 | `GET /games/99999` (broken: missing ID) | `GET /games/99999` | `404 Not Found` | Stage 4 (Route handler / DB lookup) | Path integer is valid (`Stage 2`), `session.get(Game, 99999)` returns `None`, handler raises `HTTPException(404)`. |

## Configuration

The services read configuration from environment variables or `.env` files (see `backend/.env.example` and `frontend/.env.example`):

- `DATABASE_URL` (backend): SQLite connection string (defaults to `sqlite:///data/steam_backlog.db`).
- `BACKEND_URL` (frontend): HTTP base URL of the backend API (defaults to `http://127.0.0.1:8000` for local runs and `http://backend:8000` inside Docker Compose).

## How to run

### Full stack with Docker Compose (recommended)

From the repository root, build and start both `backend` and `frontend`:

    docker compose up -d --build

Check that the containers are running, healthy, and executing as non-root `appuser` (`uid=10001`):

    docker compose ps
    curl http://127.0.0.1:8000/health
    docker exec steam-backend id
    docker exec steam-frontend id

Open the Streamlit UI in your browser at: http://localhost:8501 (Interactive API docs: http://localhost:8000/docs).

Stop the stack when done:

    docker compose down

### Local development

Start the backend from `backend/`:

    cd backend
    uv sync
    uv run fastapi dev app/main.py

Check that the backend answers:

    curl http://localhost:8000/health

Expected response: `{"status":"ok"}`. Interactive API docs: http://localhost:8000/docs.

In a second terminal, start the Streamlit frontend from `frontend/`:

    cd frontend
    uv sync
    uv run streamlit run app.py

Open http://localhost:8501 in your browser.

### Standalone Docker container (backend)

Build the production image:

    cd backend
    docker build -t steam-backlog-backend .

Run the container with persistent volume storage and non-root execution:

    docker run -d --name backend -p 8000:8000 -v backend-data:/app/data steam-backlog-backend

Then check that the container answers and runs as non-root `appuser`:

    curl http://localhost:8000/health
    docker exec backend id

Expected response: `{"status":"ok"}`.

Stop and remove the container when done:

    docker stop backend && docker rm backend

## How to test and lint

Run automated backend unit tests (using isolated in-memory SQLite) and Ruff checks:

    cd backend
    uv run pytest -v
    uv run ruff check .
    uv run ruff format --check .

Run automated frontend UI tests (using Streamlit `AppTest` with mocked `httpx`) and Ruff checks:

    cd frontend
    uv run pytest -v
    uv run ruff check .
    uv run ruff format --check .

### Testing strategy and input partitions

Automated backend tests in `backend/tests/test_games.py` use an isolated in-memory SQLite database (`sqlite://` with `StaticPool`) injected via `app.dependency_overrides[get_session]`, ensuring tests never touch the development database file and run independently in any order. Frontend tests in `frontend/tests/test_app.py` use Streamlit `AppTest` with `unittest.mock.patch` on `httpx.get` to verify both online rendering and graceful offline handling without requiring a live backend.

- **`title` partitions:** valid string (`1..150` chars, trimmed), empty/whitespace-only string (`422`), >150 chars (`422`), duplicate title on the same platform with different casing (`409`).
- **`status` partitions:** valid enum values (`backlog`, `playing`, `completed`, `dropped`), omitted (defaults to `backlog`), unknown status string (`422`).
- **`hours_played` partitions:** `0.0` boundary (valid default), positive float (`24.5`), negative number (`-1.0` -> `422`).
- **`rating` partitions:** `None` (optional), boundaries `1` and `10` (valid), `< 1` or `> 10` (`0`, `11` -> `422`).
- **ID lookup & lifecycle (`GET`, `PATCH`, `DELETE`):** existing ID (`200` / `204`), non-existent ID (`404`), and verifying a deleted ID returns `404` on subsequent `GET`.

## AI use

- **Tools:** Claude / ChatGPT as a coding assistant.
- **Help received:** project scaffolding (`uv init`, `uv add`), SQLModel models with Pydantic validation, `/health` and CRUD endpoints, handling in-memory SQLite isolation with `StaticPool` in unit tests, Streamlit UI with `httpx` and `AppTest` tests, Dockerfile non-root configuration, Docker Compose orchestration, and drafting documentation.
- **Checks I ran:**
  - Verified local backend test suite passes cleanly with `uv run pytest -v` (6/6 tests passing) and frontend test suite passes (`2/2` tests passing).
  - Executed `uv run ruff check .` and `uv run ruff format --check .` in both `backend/` and `frontend/` with zero errors.
  - Verified live endpoints via `curl` inside Docker (`/health` returning 200 with `{"status":"ok"}`, duplicate conflict returning 409, 404 on missing game).
  - Tested multi-container build with `docker compose up -d --build` and verified non-root `appuser` (`uid=10001`) permissions in both containers.
  - Confirmed `.gitignore` excludes `.venv`, database files, and caches.

## Open-source shortlist

Checked on 2026-11-09: official upstream repos, more than 10,000 stars, open-source license, and maintainers who merge PRs from outside contributors.

| Repository | Stars (date checked) | License | CONTRIBUTING | Why it fits me & observed review norms |
|---|---|---|---|---|
| [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | 64.2k+ (2026-11-09) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | [CONTRIBUTING.md](https://github.com/tldr-pages/tldr/blob/main/CONTRIBUTING.md) | Community-maintained CLI cheatsheets used daily in terminal workflows. Review norms: strict `tldr-lint` CI checks (max 8 examples, imperative mood starting with verbs like `List`, `{{placeholder}}` syntax, exact header matching) and requires 2 maintainer approvals before merge. |

## Open-source evidence

Only merged PRs count. Each row is checked with `gh pr view <PR_URL> --json state,mergedAt,baseRefName,mergeCommit`.

| # | Student (GitHub) | Official repository | License | Stars (date checked) | PR | Contribution | Merge evidence |
|---|------------------|---------------------|---------|----------------------|----|--------------|----------------|
| 1 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-09) | [#25056](https://github.com/tldr-pages/tldr/pull/25056) | Add Hebrew translation for echo command | Merged (`main`) — [pages.he/common/echo.md](https://github.com/tldr-pages/tldr/blob/main/pages.he/common/echo.md) |
| 2 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-09) | [#25034](https://github.com/tldr-pages/tldr/pull/25034) | Add new page for gitman | Merged (`main`) — [pages/common/gitman.md](https://github.com/tldr-pages/tldr/blob/main/pages/common/gitman.md) |
| 3 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-09) | [#25061](https://github.com/tldr-pages/tldr/pull/25061) | Add Hebrew translation for cd command | Merged (`main`) — [pages.he/common/cd.md](https://github.com/tldr-pages/tldr/blob/main/pages.he/common/cd.md) |
| 4 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-09) | [#25062](https://github.com/tldr-pages/tldr/pull/25062) | Add Hebrew translation for cat command | Merged (`main`) — [pages.he/common/cat.md](https://github.com/tldr-pages/tldr/blob/main/pages.he/common/cat.md) |
