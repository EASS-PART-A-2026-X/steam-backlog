import os

import httpx
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(
    page_title="Steam Smart Store & Discovery",
    page_icon="🎮",
    layout="wide",
)

st.title("🎮 Steam Smart Store & Discovery")
st.caption("Personal Backlog & Game Discovery Manager")


def check_backend_health() -> tuple[bool, str]:
    try:
        resp = httpx.get(f"{BACKEND_URL}/health", timeout=2.0)
        if resp.status_code == 200:
            return True, "Online"
        return False, f"Degraded (status {resp.status_code})"
    except httpx.RequestError:
        return False, "Offline"


is_online, health_status = check_backend_health()

with st.sidebar:
    st.header("⚙️ System Status")
    if is_online:
        st.success(f"Backend: {health_status} ({BACKEND_URL})")
    else:
        st.error(f"Backend: {health_status} ({BACKEND_URL})")
        st.info("Start the backend first (`uv run fastapi dev app/main.py`).")

    st.divider()
    st.header("🔍 Filters")
    status_filter = st.selectbox(
        "Filter by Status",
        options=["All", "backlog", "playing", "completed", "dropped"],
        index=0,
    )

st.subheader("➕ Add a Game to Your Backlog")
with st.form("add_game_form", clear_on_submit=True):
    col1, col2, col3 = st.columns([3, 2, 2])
    with col1:
        new_title = st.text_input("Title *", placeholder="e.g. Hades II")
    with col2:
        new_platform = st.selectbox("Platform", options=["PC", "PlayStation", "Xbox", "Switch"])
    with col3:
        new_status = st.selectbox(
            "Status", options=["backlog", "playing", "completed", "dropped"], index=0
        )

    col4, col5 = st.columns(2)
    with col4:
        new_hours = st.number_input("Hours Played", min_value=0.0, step=0.5, value=0.0)
    with col5:
        new_rating = st.slider("Rating (1-10, optional)", min_value=1, max_value=10, value=8)
        include_rating = st.checkbox("Include rating", value=False)

    submitted = st.form_submit_button("Add Game", disabled=not is_online)

    if submitted:
        if not new_title.strip():
            st.error("Game title cannot be empty.")
        else:
            payload = {
                "title": new_title.strip(),
                "platform": new_platform,
                "status": new_status,
                "hours_played": float(new_hours),
                "rating": int(new_rating) if include_rating else None,
            }
            try:
                post_resp = httpx.post(f"{BACKEND_URL}/games", json=payload, timeout=5.0)
                if post_resp.status_code == 201:
                    st.success(f"Added '{new_title.strip()}' successfully!")
                    st.rerun()
                elif post_resp.status_code == 409:
                    st.warning(f"Game '{new_title.strip()}' already exists on '{new_platform}'.")
                elif post_resp.status_code == 422:
                    st.error("Validation error: please check your inputs.")
                else:
                    st.error(f"Failed to add game (status {post_resp.status_code}).")
            except httpx.RequestError as exc:
                st.error(f"Connection error while contacting backend: {exc}")

st.subheader("📚 Catalog & Backlog")


def fetch_games() -> list[dict]:
    params = {}
    if status_filter != "All":
        params["status"] = status_filter
    try:
        get_resp = httpx.get(f"{BACKEND_URL}/games", params=params, timeout=5.0)
        if get_resp.status_code == 200:
            return get_resp.json()
        st.error(f"Error fetching games: HTTP {get_resp.status_code}")
        return []
    except httpx.RequestError as exc:
        st.error(f"Cannot connect to backend: {exc}")
        return []


if is_online:
    games = fetch_games()

    if not games:
        st.info("No games found matching the selected filter.")
    else:
        st.write(f"Total games: **{len(games)}**")

        for game in games:
            with st.expander(f"🎮 {game['title']} ({game['platform']}) — **{game['status']}**"):
                col_info1, col_info2, col_info3 = st.columns([2, 2, 2])
                with col_info1:
                    st.write(f"**ID:** {game['id']}")
                    st.write(f"**Platform:** {game['platform']}")
                with col_info2:
                    st.write(f"**Status:** {game['status']}")
                    st.write(f"**Hours Played:** {game['hours_played']} hrs")
                with col_info3:
                    rating_str = f"{game['rating']} / 10" if game["rating"] else "Not rated"
                    st.write(f"**Rating:** {rating_str}")

                st.markdown("---")
                col_act1, col_act2, col_act3 = st.columns([2, 2, 1])

                with col_act1:
                    statuses = ["backlog", "playing", "completed", "dropped"]
                    updated_status = st.selectbox(
                        "Change Status",
                        options=statuses,
                        index=statuses.index(game["status"]),
                        key=f"status_{game['id']}",
                    )
                with col_act2:
                    updated_hours = st.number_input(
                        "Update Hours",
                        min_value=0.0,
                        value=float(game["hours_played"]),
                        step=0.5,
                        key=f"hours_{game['id']}",
                    )
                with col_act3:
                    st.write("")
                    st.write("")
                    if st.button("Save", key=f"save_{game['id']}"):
                        patch_payload = {
                            "status": updated_status,
                            "hours_played": float(updated_hours),
                        }
                        try:
                            patch_resp = httpx.patch(
                                f"{BACKEND_URL}/games/{game['id']}",
                                json=patch_payload,
                                timeout=5.0,
                            )
                            if patch_resp.status_code == 200:
                                st.success("Updated!")
                                st.rerun()
                            else:
                                st.error(f"Update failed: HTTP {patch_resp.status_code}")
                        except httpx.RequestError as exc:
                            st.error(f"Network error: {exc}")

                if st.button("🗑️ Delete Game", key=f"del_{game['id']}", type="secondary"):
                    try:
                        del_resp = httpx.delete(f"{BACKEND_URL}/games/{game['id']}", timeout=5.0)
                        if del_resp.status_code == 204:
                            st.success(f"Deleted '{game['title']}'")
                            st.rerun()
                        else:
                            st.error(f"Delete failed: HTTP {del_resp.status_code}")
                    except httpx.RequestError as exc:
                        st.error(f"Network error: {exc}")
else:
    st.warning(
        "Backend is currently offline. Please start the backend service to view your backlog."
    )
