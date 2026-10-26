# Steam Backlog Selector

A personalized backlog triage tool for PC gamers who want to conquer their unplayed library based on mood and available session time. Steam Backlog Selector is a replica of the core of [HowLongToBeat](https://howlongtobeat.com/) and [Backloggd](https://www.backloggd.com/), with an AI planner that is not allowed to invent games.

**Purpose:** help a player turn an overwhelming Steam library into an actionable evening session: real owned games, sensible playtime filters (e.g., 10-hour stories instead of 100-hour epics), and concrete goals for tonight's free time.

**Operational principle:** after a player logs unplayed games with estimated completion hours, the catalog is saved; after the player provides available free time and a mood prompt, the AI service proposes one matching game with a session goal; afterwards every proposed game exists in the player's backlog, and the session fits within the specified time limit.

## User stories

1. As a player, I can create, view, and update game records (title, genre, total hours, status) so that all my plans live in one place.
2. As a player, I can filter games by total completion time so that I avoid picking 100+ hour epics when I only want a short 10-hour experience.
3. As a player, I can input my available free hours for tonight and get a concrete session goal (for example, "Complete Chapter 1"), so that I do not spend hours researching what to play.

## Data sketch

The main record is a **GameEntry**. A **PlaySession** (one active playthrough) is added later.

| Field | Type | Limits |
|---|---|---|
| `title` | text | 1–150 characters, unique |
| `genre` | text | 1–50 characters (e.g., RPG, Action, Shooter) |
| `total_hours` | integer | 1–500 (estimated hours to beat) |
| `user_priority` | integer | 1–5, default 3 |
| `status` | text | `backlog`, `playing`, `completed`, `dropped` (default `backlog`) |

## The AI service

* **Input:** available session hours tonight, mood prompt in free text, and candidate backlog titles with their genre and `total_hours`.
* **Output (structured):** selected game title, suggested session goal (max 100 chars), and a one-sentence recommendation reason.
* **Rules the code enforces, not the model:** every recommended game must come from the candidate backlog list (no invented games); session duration fits within available hours; status transitions follow backend logic.
* The AI service only proposes a recommendation. It never touches the database; the backend validates the plan before saving it.

## Data flow

```text
Browser ---> Frontend (:8501) ---> Backend (:8000) ---> AI service (:8001)
                                       |
                                       +---> Database (only the backend reads and writes it)
```

The frontend never talks to the database or to the AI service directly.

## How to run

From the repository root:

```bash
cd backend
uv run fastapi dev
```

Then check that the server answers:

```bash
curl http://localhost:8000/health
```

Expected: `{"status":"ok"}`. Interactive API docs: `http://localhost:8000/docs`.

## AI use

* **Tools:** Claude / ChatGPT as a coding assistant.
* **Help received:** project scaffolding commands (`uv init`, `uv add`), the `/health` endpoint, the root `.gitignore`, and a first draft of this README.
* **Checks I ran:** started the server with `uv run fastapi dev`; `curl http://localhost:8000/health` returned `{"status":"ok"}`; opened `/docs` in the browser and executed `GET /health`; `git status` listed only the expected files and `git check-ignore -v backend/.venv/` confirmed the virtual environment is ignored.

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
| 1 | Yuri | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 2 | Yuri | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| 3 | Yuri | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
