import re

import streamlit as st

import api

STATUSES = ["backlog", "playing", "completed", "dropped"]
PLATFORMS = ["PC", "PlayStation", "Xbox", "Switch"]
GENRES = [
    "Action",
    "Adventure",
    "Horror",
    "Indie",
    "Puzzle",
    "RPG",
    "Shooter",
    "Simulation",
    "Sports",
    "Strategy",
    "Other",
]
_MD_SPECIAL = re.compile(r"([\\`*_\[\]$~#><|])")


def plain(text: str) -> str:
    return _MD_SPECIAL.sub(r"\\\1", text)


def notify(level: str, message: str) -> None:
    st.session_state["notice"] = (level, message)
    st.rerun()


st.set_page_config(
    page_title="Steam Smart Store & Discovery",
    layout="wide",
)

if st.session_state.pop("reset_add_form", False):
    st.session_state["new_title"] = ""
    st.session_state["new_hours"] = 0.0
    st.session_state["include_rating"] = False
    for g in GENRES:
        st.session_state[f"genre_cb_{g}"] = False

st.title("Steam Smart Store & Discovery")
st.caption("Personal Backlog & AI Game Discovery Manager")

notice_box = st.empty()
notice = st.session_state.pop("notice", None)
if notice:
    level, message = notice
    if level == "success":
        notice_box.success(message)
    elif level == "warning":
        notice_box.warning(message)
    elif level == "error":
        notice_box.error(message)
    else:
        notice_box.info(message)

backend_url = api.get_backend_url()
is_online = api.check_health()

with st.sidebar:
    st.header("System Status")
    if is_online:
        st.success(f"Backend: Online ({plain(backend_url)})")
    else:
        st.error(f"Backend: Offline ({plain(backend_url)})")
        st.info("Start the stack (`docker compose up`) and reload the page.")

    st.divider()
    st.header("Filters")
    status_filter = st.selectbox(
        "Filter by Status",
        options=["All", *STATUSES],
        index=0,
    )

tab_catalog, tab_ai = st.tabs(
    ["Catalog & Backlog", "AI Backlog Advisor"],
    key="main_tabs",
    on_change="rerun",
)

with tab_catalog:
    st.subheader("Add a Game to Your Backlog")
    with st.container(border=True):
        col1, col2, col3 = st.columns([3, 2, 2])
        with col1:
            new_title = st.text_input("Title *", placeholder="e.g. Hades II", key="new_title")
        with col2:
            new_platform = st.selectbox("Platform", options=PLATFORMS, key="new_platform")
        with col3:
            new_status = st.selectbox("Status", options=STATUSES, index=0, key="new_status")

        is_new_backlog = new_status == "backlog"

        col4, col5 = st.columns(2, vertical_alignment="bottom")
        with col4:
            st.caption("Genres")
            with st.popover("Select genres (default: Other)", width="stretch"):
                new_genres = [g for g in GENRES if st.checkbox(g, key=f"genre_cb_{g}")]
        with col5:
            new_hours = st.number_input(
                "Hours Played",
                min_value=0.0,
                step=0.5,
                value=0.0,
                disabled=is_new_backlog,
                key="new_hours",
            )

        col6, col7, col8 = st.columns([2, 1, 2], vertical_alignment="bottom")
        with col6:
            new_rating = st.slider(
                "Rating (1-10, optional)",
                min_value=1,
                max_value=10,
                value=8,
                key="new_rating",
            )
        with col7:
            include_rating = st.checkbox("Include rating", value=False, key="include_rating")
        with col8:
            new_estimated = st.number_input(
                "Avg. Completion Time (hrs)",
                min_value=0.5,
                step=0.5,
                value=10.0,
                key="new_estimated",
            )

        submitted = st.button(
            "Add Game",
            disabled=not is_online,
            width="stretch",
            key="add_game_btn",
        )

        if submitted:
            cleaned_title = new_title.strip()
            if not cleaned_title:
                st.error("Game title cannot be empty.")
            else:
                try:
                    with st.spinner("Adding game..."):
                        created = api.create_game(
                            title=cleaned_title,
                            platform=new_platform,
                            genre=", ".join(new_genres) if new_genres else "Other",
                            status=new_status,
                            hours_played=0.0 if is_new_backlog else float(new_hours),
                            estimated_hours=float(new_estimated),
                            rating=int(new_rating) if include_rating else None,
                        )
                    st.session_state["reset_add_form"] = True
                    notify("success", f"Added '{plain(created['title'])}' successfully!")
                except api.BackendNoAnswer as exc:
                    st.warning(str(exc))
                except api.BackendError as exc:
                    st.error(str(exc))

    st.subheader("Catalog & Backlog")

    selected_status = None if status_filter == "All" else status_filter
    try:
        with st.spinner("Loading backlog..."):
            games = api.list_games(status=selected_status)
    except api.BackendError as exc:
        st.error(str(exc))
        st.stop()

    if not games:
        st.info("No games found matching the selected filter.")
    else:
        playing_count = sum(1 for g in games if g["status"] == "playing")
        completed_count = sum(1 for g in games if g["status"] == "completed")
        total_hours = sum(float(g["hours_played"]) for g in games)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Games", len(games))
        m2.metric("Playing", playing_count)
        m3.metric("Completed", completed_count)
        m4.metric("Total Hours", f"{total_hours:.1f} hrs")

        for game in games:
            genre_label = game.get("genre", "Other")
            header = f"{plain(game['title'])} ({plain(game['platform'])} · {plain(genre_label)})"
            with st.expander(header):
                col_info1, col_info2, col_info3 = st.columns([2, 2, 2])
                with col_info1:
                    st.write(f"**Platform:** {plain(game['platform'])}")
                    st.write(f"**Genre:** {plain(genre_label)}")
                with col_info2:
                    st.write(f"**Status:** {game['status']}")
                    est = float(game.get("estimated_hours", 10.0))
                    rem = max(0.0, est - float(game["hours_played"]))
                    st.write(
                        f"**Hours:** {game['hours_played']} / {est:.1f} hrs (~{rem:.1f} hrs left)"
                    )
                with col_info3:
                    rating_str = f"{game['rating']} / 10" if game["rating"] else "Not rated"
                    st.write(f"**Rating:** {rating_str}")
                    st.write(f"**ID:** {game['id']}")

                st.divider()
                gid = game["id"]
                hours_key = f"hours_{gid}"
                status_key = f"status_{gid}"
                if hours_key not in st.session_state:
                    st.session_state[hours_key] = float(game["hours_played"])

                def _sync_edit_hours(sk: str = status_key, hk: str = hours_key) -> None:
                    if st.session_state.get(sk) == "backlog":
                        st.session_state[hk] = 0.0

                col_act1, col_act2, col_act3 = st.columns([2, 2, 1], vertical_alignment="bottom")
                with col_act1:
                    updated_status = st.selectbox(
                        "Change Status",
                        options=STATUSES,
                        index=STATUSES.index(game["status"]),
                        key=status_key,
                        on_change=_sync_edit_hours,
                    )
                is_edit_backlog = updated_status == "backlog"
                with col_act2:
                    updated_hours = st.number_input(
                        "Update Hours",
                        min_value=0.0,
                        step=0.5,
                        disabled=is_edit_backlog,
                        key=hours_key,
                    )
                with col_act3:
                    save_clicked = st.button("Save", width="stretch", key=f"save_{game['id']}")

                if save_clicked:
                    try:
                        with st.spinner("Saving changes..."):
                            api.update_game(
                                game_id=game["id"],
                                status=updated_status,
                                hours_played=0.0 if is_edit_backlog else float(updated_hours),
                            )
                        notify("success", f"Updated '{plain(game['title'])}'!")
                    except api.BackendNoAnswer as exc:
                        st.warning(str(exc))
                    except api.BackendError as exc:
                        st.error(str(exc))

                if st.button("Delete Game", key=f"del_{game['id']}", type="secondary"):
                    try:
                        with st.spinner("Deleting game..."):
                            api.delete_game(game["id"])
                        notify("success", f"Deleted '{plain(game['title'])}'.")
                    except api.BackendNoAnswer as exc:
                        st.warning(str(exc))
                    except api.BackendError as exc:
                        st.error(str(exc))

with tab_ai:
    st.subheader("AI Backlog Advisor")
    st.caption("Ask the AI service to pick the best next game from your current backlog.")

    with st.form("ai_recommend_form"):
        ai_mood = st.text_input(
            "What are you in the mood for? (optional if genres selected)",
            placeholder="e.g. Dark horror, fast shooter, or story-driven RPG",
            key="ai_mood",
        )
        with st.popover("Or simply choose genres (optional)", width="stretch"):
            ai_genres = [g for g in GENRES if st.checkbox(g, key=f"ai_genre_cb_{g}")]
        ai_minutes = st.slider(
            "Available play time (minutes)",
            min_value=15,
            max_value=300,
            value=60,
            step=15,
            key="ai_minutes",
        )
        p_col1, p_col2 = st.columns(2)
        with p_col1:
            ai_pref_label = st.radio(
                "Which games to consider?",
                options=["All games", "Continue playing", "Start new game"],
                horizontal=True,
                key="ai_pref",
            )
        with p_col2:
            ai_prio_label = st.radio(
                "Priority (when All games)",
                options=["Continue playing first", "New games first"],
                horizontal=True,
                key="ai_prio",
            )
        ask_ai = st.form_submit_button(
            "Ask AI Advisor",
            disabled=not is_online,
            width="stretch",
        )

        if ask_ai:
            cleaned_mood = ai_mood.strip()
            parts = []
            if cleaned_mood:
                parts.append(cleaned_mood)
            if ai_genres:
                parts.append("Preferred genres: " + ", ".join(ai_genres))
            if not parts:
                st.error("Please describe your mood or select at least one genre.")
            else:
                combined_mood = " | ".join(parts)
                try:
                    with st.spinner("Asking AI Backlog Advisor..."):
                        pref_map = {
                            "All games": "all",
                            "Continue playing": "continue",
                            "Start new game": "new",
                        }
                        prio_map = {"Continue playing first": "continue", "New games first": "new"}
                        st.session_state["last_recommendation"] = api.recommend_game(
                            mood=combined_mood,
                            available_minutes=int(ai_minutes),
                            play_preference=pref_map[ai_pref_label],
                            priority=prio_map[ai_prio_label],
                        )
                except api.BackendError as exc:
                    st.error(str(exc))

    rec = st.session_state.get("last_recommendation")
    if rec:
        with st.container(border=True):
            st.subheader(f"Recommended: {plain(rec['recommended_title'])}")
            r1, r2 = st.columns(2)
            r1.metric("Session Type", rec["session_category"].capitalize())
            r2.metric("Confidence", f"{int(rec['confidence'] * 100)}%")
            st.write(f"**Why this game:** {plain(rec['reason'])}")
            st.write(f"**Session plan:** {plain(rec['session_plan'])}")

        alt_details = rec.get("alternative_details") or []
        for alt in alt_details:
            with st.container(border=True):
                st.subheader(f"Also recommended: {plain(alt['title'])}")
                a1, a2 = st.columns(2)
                a1.metric("Session Type", rec["session_category"].capitalize())
                a2.metric("Confidence", f"{int(alt['confidence'] * 100)}%")
                st.write(f"**Why this game:** {plain(alt['reason'])}")
                st.write(f"**Session plan:** {plain(alt['session_plan'])}")
