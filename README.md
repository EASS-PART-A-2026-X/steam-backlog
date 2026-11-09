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

## Configuration

The backend reads configuration from environment variables or a `.env` file (see `.env.example`):

- `DATABASE_URL`: SQLite connection string (defaults to `sqlite:///data/steam_backlog.db`).

## How to run

### Local development

From the backend directory:

    uv run fastapi dev app/main.py

Then check that the server answers:

    curl http://localhost:8000/health

Expected response: {"status":"ok"}. Interactive API docs: http://localhost:8000/docs.

### Docker container

Build the production image:

    docker build -t steam-backlog-backend .

Run the container with persistent volume storage and non-root execution:

    docker run -d --name backend -p 8000:8000 -v backend-data:/app/data steam-backlog-backend
Then check that the container answers:

    curl http://localhost:8000/health
Expected response: {"status":"ok"}

## How to test and lint

Run automated unit tests (using isolated in-memory SQLite):

    uv run pytest -v

Run code formatting and linter checks:

    uv run ruff check .
    uv run ruff format --check .

## AI use

- **Tools:** Claude / ChatGPT as a coding assistant.
- **Help received:** project scaffolding (`uv init`, `uv add`), SQLModel models with Pydantic validation, `/health` and CRUD endpoints, handling in-memory SQLite isolation with `StaticPool` in unit tests, Dockerfile non-root configuration, and drafting documentation.
- **Checks I ran:** 
  - Verified local test suite passes cleanly with `uv run pytest -v` (6/6 tests passing).
  - Executed `uv run ruff check .` and `uv run ruff format --check .` with zero errors.
  - Verified live endpoints via `curl` inside Docker (`/health` returning 200 with `{"status":"healthy"}`, duplicate conflict returning 409, 404 on missing game).
  - Tested container build with `docker build` and verified non-root appuser permissions.
  - Confirmed `.gitignore` excludes `.venv`, database files, and caches.

## Open-source shortlist

Checked on 2026-11-04: official upstream repos, more than 10,000 stars, open-source license, and maintainers who merge PRs from outside contributors.

| Repository | Stars (date checked) | License | Why it fits me |
|---|---|---|---|
| tiangolo/fastapi | 103,177 (2026-11-04) | MIT | Core HTTP API framework used throughout the backend in this course. |
| pydantic/pydantic | 29,172 (2026-11-04) | MIT | Pydantic is part of the course stack and used for request and response schema validation in my backend. |

## Open-source evidence

Only merged PRs count. Each row is checked with `gh pr view <PR_URL> --json state,mergedAt,baseRefName,mergeCommit`.

| # | Student (GitHub) | Official repository | License | Stars (date checked) | PR | Contribution | Merge evidence |
|---|------------------|---------------------|---------|----------------------|----|--------------|----------------|
| 1 | YuriYakubov | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | MIT | 64.2k+ (2026-11-09) | [#25056](https://github.com/tldr-pages/tldr/pull/25056) | Add Hebrew translation for echo command | Merged |
| 2 | YuriYakubov | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | MIT | 64.2k+ (2026-11-09) | [#25034](https://github.com/tldr-pages/tldr/pull/25034) | Add new page for gitman | Merged |
| 3 | YuriYakubov | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | MIT | 64.2k+ (2026-11-09) | [#25061](https://github.com/tldr-pages/tldr/pull/25061) | Add Hebrew translation for cd command | Merged |
| 4 | YuriYakubov | [tldr-pages/tldr](https://github.com/tldr-pages/tldr) | MIT | 64.2k+ (2026-11-09) | [#25062](https://github.com/tldr-pages/tldr/pull/25062) | Add Hebrew translation for cat command | Merged |
