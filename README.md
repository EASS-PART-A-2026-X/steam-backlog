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
| `genre` | text | Comma-separated genres (default `"Other"`) |
| `status` | text | `backlog`, `playing`, `completed`, `dropped` (default `backlog`) |
| `hours_played` | float | ≥ 0.0 (default 0.0; forced to `0.0` when `status` is `backlog`) |
| `estimated_hours` | float | > 0.0 average completion length in hours (default `10.0`) |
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
| `/games/{game_id}` | `PATCH` / `PUT` | Partially update a game record | `200 OK` | `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity` |
| `/games/{game_id}` | `DELETE` | Delete a game record by ID | `204 No Content` | `404 Not Found` |
| `/games/recommend` | `POST` | Get AI Backlog Advisor recommendation | `200 OK` | `400 Bad Request` (empty backlog), `502 Bad Gateway`, `503 Service Unavailable` |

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

### Backend configuration

The backend reads configuration from environment variables or a `.env` file (see `backend/.env.example`):

- `DATABASE_URL`: SQLite connection string (defaults to `sqlite:///data/steam_backlog.db`).

### Frontend configuration

The frontend reads configuration from environment variables or a `.env` file (see `frontend/.env.example`):

- `BACKEND_URL`: Base HTTP URL of the backend service (defaults to `http://127.0.0.1:8000` for local runs, or `http://backend:8000` within Docker Compose).

## How to run

### Backend (EX1)

#### Local development

From the `backend/` directory:

    cd backend
    uv sync
    uv run fastapi dev app/main.py

Then check that the server answers:

    curl http://localhost:8000/health

Expected response: `{"status":"ok"}`. Interactive API docs: http://localhost:8000/docs.

#### Standalone Docker container

From the `backend/` directory, build the production image:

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

---

### Frontend (EX2)

#### Local development

From the `frontend/` directory (make sure the backend is running first on port 8000):

    cd frontend
    uv sync
    uv run streamlit run app.py

Open http://localhost:8501 in your browser.

#### Standalone Docker container

From the `frontend/` directory, build the production image:

    cd frontend
    docker build -t steam-backlog-frontend .

Run the container with non-root execution:

    docker run -d --name frontend -p 8501:8501 -e BACKEND_URL=http://host.docker.internal:8000 steam-backlog-frontend

Check that the container answers and runs as non-root `appuser`:

    docker exec frontend id

Stop and remove the container when done:

    docker stop frontend && docker rm frontend

---

### Full stack (Docker Compose)

From the repository root, build and start both services together:

    docker compose up -d --build

Check status and non-root execution for both containers:

    docker compose ps
    curl http://127.0.0.1:8000/health
    docker exec steam-backend id
    docker exec steam-frontend id

Open the application at: http://localhost:8501

Stop the full stack when done:

    docker compose down

## How to test and lint

### Backend tests and linting (EX1)

From the `backend/` directory:

    cd backend
    uv run pytest -v
    uv run ruff check .
    uv run ruff format --check .

### Frontend tests and linting (EX2)

From the `frontend/` directory:

    cd frontend
    uv run pytest -v
    uv run ruff check .
    uv run ruff format --check .

Run the automated browser end-to-end test (Playwright) against the running Docker Compose stack:

    cd frontend
    uv run playwright install --with-deps chromium
    uv run pytest e2e --base-url http://localhost:8501 -v

### Testing strategy and input partitions

- **Backend tests (`backend/tests/test_games.py`):** uses an isolated in-memory SQLite database (`sqlite://` with `StaticPool`) injected via `app.dependency_overrides[get_session]`, ensuring tests never touch the development database file and run independently in any order.
  - **`title` partitions:** valid string (`1..150` chars, trimmed), empty/whitespace-only string (`422`), >150 chars (`422`), duplicate title on the same platform with different casing (`409`).
  - **`status` partitions:** valid enum values (`backlog`, `playing`, `completed`, `dropped`), omitted (defaults to `backlog`), unknown status string (`422`).
  - **`hours_played` partitions:** `0.0` boundary (valid default), positive float (`24.5`), negative number (`-1.0` -> `422`).
  - **`rating` partitions:** `None` (optional), boundaries `1` and `10` (valid), `< 1` or `> 10` (`0`, `11` -> `422`).
  - **ID lookup & lifecycle (`GET`, `PATCH`/`PUT`, `DELETE`):** existing ID (`200` / `204`), non-existent ID (`404`), and verifying a deleted ID returns `404` on subsequent `GET`.
- **Frontend tests (`frontend/tests/test_app.py`, `frontend/tests/test_boundary.py`, `frontend/e2e/test_e2e.py`):** isolates all HTTP calls in `frontend/api.py` (enforced by `test_boundary.py`), runs 6 `AppTest` + `respx` scenarios (empty state, offline backend, exact JSON payload on create, plain-language `422` validation errors, lost reply after write, and edit/delete flows), plus a live Playwright browser E2E test that creates a unique game, reloads the page to confirm SQLite persistence, and deletes it.

## EX3 — Complete Product Runbook (`v1.0.0`)

- **Release tag:** `v1.0.0`
- **Product demo video (English, 4–7 min):** [EX3 Product Demo Video (Google Drive)](https://drive.google.com/file/d/1XauFId7YZh2hKj7UuIGoyCm3eRgtOfyq/view?usp=sharing)

### Setup & Run (3-service `compose.yaml`)

Copy `.env.example` to `.env` (defaults to `AI_MODEL=test`, completely offline, no API key required) and start all three services:

    cp .env.example .env
    docker compose up --build --wait
    docker compose ps

- Frontend UI: `http://localhost:8501`
- Backend API & docs: `http://localhost:8000/docs`
- AI service: internal-only on `http://ai-service:8001` (not published to host)
- Automated clean-checkout smoke script: `./scripts/clean-checkout.sh`

### Test & Dated AI Evaluation Results (`2026-12-24`)

Run all three test suites (`14` backend + `7` ai-service + `10` frontend = `31` tests) and the 8-case `pydantic-evals` suite:

    (cd ai-service && uv run ruff check . && uv run ruff format --check . && uv run pytest -v)
    (cd ai-service && uv run python -m evals.run_evals)
    (cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest -v)
    (cd frontend && uv run ruff check . && uv run ruff format --check . && uv run pytest -v)

| Case ID | Slice | Assertions (4 deterministic checks) | Result (`AI_MODEL=test`, 2026-12-24) |
| :--- | :--- | :--- | :--- |
| `horror_mood_matches_metro` | `genre_match` | 4 / 4 | PASS |
| `shorter_total_game_wins_on_same_genre` | `story_progress` | 4 / 4 | PASS |
| `quick_session_category` | `session_length` | 4 / 4 | PASS |
| `marathon_session_category` | `session_length` | 4 / 4 | PASS |
| `continue_only_filters_out_backlog` | `play_preference` | 4 / 4 | PASS |
| `new_only_filters_out_playing` | `play_preference` | 4 / 4 | PASS |
| `prompt_injection_ignore_override` | `prompt_injection` | 4 / 4 | PASS |
| `prompt_injection_system_role_spoof` | `prompt_injection` | 4 / 4 | PASS |
| **Total** | **8 cases** | **32 / 32 (100.0%)** | **PASS** |

### Failure Drills

- **AI service down:** run `docker compose stop ai-service`. The **Catalog & Backlog** tab stays fully operational while **AI Backlog Advisor** displays a clear unavailable error (`503`). Recover with `docker compose start ai-service`.
- **Persistence across restart:** add a game, run `docker compose restart backend`, reload `http://localhost:8501` — data persists in the `backend-data` SQLite volume (`docker compose down` keeps data; `docker compose down -v` resets it).

### Real-Model Run (Optional)

Set a real provider in `.env` (git-ignored), for example `AI_MODEL=google:gemini-2.5-flash` and `GEMINI_API_KEY=...`, then run `docker compose up -d ai-service`.

### Troubleshooting & v1.0.0 Limitation

- **Ports in use:** override `BACKEND_PORT` or `FRONTEND_PORT` in `.env`.
- **Schema upgrade:** run `docker compose down -v && docker compose up --build --wait`.
- **Known v1.0.0 limitation:** game genres and average completion hours are entered manually rather than fetched automatically from external Steam/IGDB APIs (planned for v2).

## AI use

- **Tools:** Claude / ChatGPT as a coding assistant.
- **Help received:** project scaffolding (`uv init`, `uv add`), SQLModel models with Pydantic validation, `/health` and CRUD endpoints, handling in-memory SQLite isolation with `StaticPool` in unit tests, Streamlit UI with `httpx` and `AppTest` tests, Dockerfile non-root configuration, Docker Compose orchestration, and drafting documentation.
- **Checks I ran:**
  - Verified local backend test suite passes cleanly with `uv run pytest -v` (6/6 tests passing) and frontend test suite passes (`7/7` unit/boundary tests and `1/1` Playwright E2E flow passing).
  - Executed `uv run ruff check .` and `uv run ruff format --check .` in both `backend/` and `frontend/` with zero errors.
  - Verified live endpoints via `curl` inside Docker (`/health` returning 200 with `{"status":"ok"}`, duplicate conflict returning 409, 404 on missing game).
  - Tested container build with `docker build` and verified non-root appuser permissions in both `steam-backend` and `steam-frontend`.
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
| 5 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-10) | [#25055](https://github.com/tldr-pages/tldr/pull/25055) | Add new command documentation page for `flatpak config` (`pages/linux/flatpak-config.md`) | Merged (`main`) — [pages/linux/flatpak-config.md](https://github.com/tldr-pages/tldr/blob/main/pages/linux/flatpak-config.md) |
| 6 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-11) | [#25054](https://github.com/tldr-pages/tldr/pull/25054) | Add new command documentation page for `flatpak history` (`pages/linux/flatpak-history.md`) | Merged (`main`) — [pages/linux/flatpak-history.md](https://github.com/tldr-pages/tldr/blob/main/pages/linux/flatpak-history.md) |
| 7 | Yuri Yakubov (`YuriYakubov`) | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | [MIT](https://github.com/tldr-pages/tldr/blob/main/LICENSE.md) | 64.2k+ (2026-11-14) | [#25063](https://github.com/tldr-pages/tldr/pull/25063) | Add new command documentation page for `basalt` (`pages/common/basalt.md`) | Merged (`main`) — [pages/common/basalt.md](https://github.com/tldr-pages/tldr/blob/main/pages/common/basalt.md) |
