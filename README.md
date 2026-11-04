# Steam Smart Store & Discovery

A full-fledged replica of the core [Steam Store](https://store.steampowered.com/) and personal library experience, augmented with an unbiased AI discovery engine designed to solve choice paralysis when browsing thousands of games or managing an owned library.

**Purpose:** help a PC gamer find exactly what to buy and play tonight out of thousands of available games or a crowded personal library, using natural language mood and free time preferences rather than publisher-promoted marketing banners.

**Operational principle:** after a player queries the catalog with available hours, genre preferences, and current mood, the AI service matches and ranks existing store/library titles with concrete reasoning; afterwards every recommended game exists in the database, fits within the requested time constraints, and can be viewed or added to the user's library.

## User stories

1. As a player, I can browse, create, view, update, and manage game catalog records (title, genre, price, total hours, library ownership) so that store inventory and personal ownership live in one place.
2. As a player with limited evening time, I can filter the catalog and my owned games by average completion hours so that I avoid picking 100+ hour epics when I only have 2 hours free.
3. As a store visitor facing choice paralysis, I can input my current mood and session time into an AI assistant to get an objective, tailored game recommendation instead of browsing marketing-boosted titles.

## Data sketch

The main record is a **GameEntry**. A **PlaySession** (active playthrough and progress) is added later.

| Field | Type | Limits |
|---|---|---|
| `title` | text | 1–150 characters, unique |
| `genre` | text | 1–50 characters (e.g., Action, RPG, Roguelike, Puzzle) |
| `price` | float | 0.0–999.99 (0.0 for Free-to-Play, default 0.0) |
| `total_hours` | integer | 1–500 (estimated hours to beat main story) |
| `user_rating` | integer | 1–100 (percentage score, default 75) |
| `status` | text | `store`, `wishlist`, `library`, `completed` (default `store`) |

## The AI service

- **Input:** available session hours tonight, player mood prompt in free text, budget/price limit, and candidate catalog games with their genre, `total_hours`, and `status`.
- **Output (structured):** selected game title, suggested session goal (max 100 chars), and a one-sentence recommendation reason.
- **Rules the code enforces, not the model:** every recommended game must strictly exist in the database (no invented games); session playtime fits within the player's available hours; store and library status transitions follow backend logic.
- The AI service only proposes recommendations. It never touches the database; the backend validates and formats all queries before returning them to the frontend.

## Data flow

Browser ---> Frontend (:8501) ---> Backend (:8000) ---> AI service (:8001)
                                       |
                                       +---> Database (only the backend reads and writes it)

The frontend never talks to the database or to the AI service directly.

## How to run

From the repository root:

cd backend
uv run fastapi dev

Then check that the server answers:

curl http://localhost:8000/health

Expected: {"status":"ok"}. Interactive API docs: http://localhost:8000/docs.

## AI use

- **Tools:** Claude / ChatGPT as a coding assistant.
- **Help received:** project scaffolding commands (`uv init`, `uv add`), the `/health` endpoint, the root `.gitignore`, Pydantic schema constraints, and drafting this README.
- **Checks I ran:** started the server with `uv run fastapi dev`; `curl http://localhost:8000/health` returned `{"status":"ok"}`; opened `/docs` in the browser and executed `GET /health`; `git status` confirmed clean tracking and `.gitignore` properly excluded `.venv/` and databases.

## Open-source shortlist

Checked on 2026-10-26: official upstream repos, more than 10,000 stars, open-source license, and maintainers who merge PRs from outside contributors.

| Repository | Stars (date checked) | License | Why it fits me |
|---|---|---|---|
| [tiangolo/fastapi](https://github.com/tiangolo/fastapi) | 103,177 (2026-10-17) | MIT | Core HTTP API framework used throughout the backend in this course. |
| [pydantic/pydantic](https://github.com/pydantic/pydantic) | 29,172 (2026-10-25) | MIT | Pydantic is part of the course stack and I use it for request and response schema validation in my backend. |

## Open-source evidence

Only merged PRs count. Each row is checked with `gh pr view <PR_URL> --json state,mergedAt,baseRefName,mergeCommit`.

| # | Student (GitHub) | Official repository | License | Stars (date checked) | PR | Contribution | Merge evidence |
|---|---|---|---|---|---|---|---|
| 1 | Yuriyakubov | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 2 | Yuriyakubov | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 3 | Yuriyakubov | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
