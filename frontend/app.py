import re

import streamlit as st

import api

STATUSES = ["backlog", "playing", "completed", "dropped"]
PLATFORMS = ["PC", "PlayStation", "Xbox", "Switch"]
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

st.title("Steam Smart Store & Discovery")
st.caption("Personal Backlog & Game Discovery Manager")

notice = st.session_state.pop("notice", None)
if notice:
    level, message = notice
    if level == "success":
        st.success(message)
    elif level == "warning":
        st.warning(message)
    elif level == "error":
        st.error(message)
    else:
        st.info(message)

backend_url = api.get_backend_url()
is_online = api.check_health()

with st.sidebar:
    st.header("System Status")
    if is_online:
        st.success(f"Backend: Online ({plain(backend_url)})")
    else:
        st.error(f"Backend: Offline ({plain(backend_url)})")
        st.info("Start the backend first (`uv run fastapi dev app/main.py`).")

    st.divider()
    st.header("Filters")
    status_filter = st.selectbox(
        "Filter by Status",
        options=["All", *STATUSES],
        index=0,
    )

st.subheader("Add a Game to Your Backlog")
with st.form("add_game_form", clear_on_submit=True):
    col1, col2, col3 = st.columns([3, 2, 2])
    with col1:
        new_title = st.text_input("Title *", placeholder="e.g. Hades II")
    with col2:
        new_platform = st.selectbox("Platform", options=PLATFORMS)
    with col3:
        new_status = st.selectbox("Status", options=STATUSES, index=0)

    col4, col5 = st.columns(2)
    with col4:
        new_hours = st.number_input("Hours Played", min_value=0.0, step=0.5, value=0.0)
    with col5:
        new_rating = st.slider("Rating (1-10, optional)", min_value=1, max_value=10, value=8)
        include_rating = st.checkbox("Include rating", value=False)

    submitted = st.form_submit_button("Add Game", disabled=not is_online, width="stretch")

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
                        status=new_status,
                        hours_played=float(new_hours),
                        rating=int(new_rating) if include_rating else None,
                    )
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
    st.write(f"Total games: **{len(games)}**")

    for game in games:
        header = f"{plain(game['title'])} ({plain(game['platform'])}) — {game['status']}"
        with st.expander(header):
            col_info1, col_info2, col_info3 = st.columns([2, 2, 2])
            with col_info1:
                st.write(f"**ID:** {game['id']}")
                st.write(f"**Platform:** {plain(game['platform'])}")
            with col_info2:
                st.write(f"**Status:** {game['status']}")
                st.write(f"**Hours Played:** {game['hours_played']} hrs")
            with col_info3:
                rating_str = f"{game['rating']} / 10" if game["rating"] else "Not rated"
                st.write(f"**Rating:** {rating_str}")

            st.divider()
            with st.form(f"edit_game_{game['id']}", border=False):
                col_act1, col_act2, col_act3 = st.columns([2, 2, 1])

                with col_act1:
                    updated_status = st.selectbox(
                        "Change Status",
                        options=STATUSES,
                        index=STATUSES.index(game["status"]),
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
                    save_clicked = st.form_submit_button("Save", width="stretch")

                if save_clicked:
                    try:
                        with st.spinner("Saving changes..."):
                            api.update_game(
                                game_id=game["id"],
                                status=updated_status,
                                hours_played=float(updated_hours),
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
