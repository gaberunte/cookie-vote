"""Admin page: cookies, categories, event phase, TV mode, and the reveal."""

from __future__ import annotations

import hmac
import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

import db
import scoring
from html import escape

from common import PHASES, apply_style, base_url, hero, qr_png

LIVE_MODES = {"live": "Live dashboard", "suspense": "Suspense (hide scores)", "replay": "Replay of the night"}


def _password() -> str:
    try:
        pw = st.secrets.get("ADMIN_PASSWORD")
    except Exception:
        pw = None
    return pw or os.environ.get("ADMIN_PASSWORD") or "cookies"


def _login() -> bool:
    if st.session_state.get("is_admin"):
        return True
    hero("Host tools", "Admin")
    with st.form("login"):
        pw = st.text_input("Password", type="password")
        if st.form_submit_button("Log in", type="primary"):
            if hmac.compare_digest(pw, _password()):
                st.session_state["is_admin"] = True
                st.rerun()
            st.error("Wrong password.")
    if _password() == "cookies":
        st.caption("No ADMIN_PASSWORD set yet, so the password is `cookies`. Set one before the party.")
    return False


# ------------------------------------------------------------------ event

def _event_tab(settings) -> None:
    phase = st.radio("Phase", list(PHASES), format_func=PHASES.get,
                     index=list(PHASES).index(settings["phase"]), horizontal=True)
    if phase != settings["phase"]:
        db.set_setting("phase", phase)
        if phase == "revealed":
            db.set_setting("reveal_step", 0)
        st.rerun()

    st.divider()
    st.subheader("TV screen")
    st.caption("Open the Live page on the laptop plugged into the TV and make it full screen.")
    st.markdown(f"[Open the Live page]({base_url()}/live)")

    if settings["phase"] != "revealed":
        mode = st.radio("What the TV shows", list(LIVE_MODES), format_func=LIVE_MODES.get,
                        index=list(LIVE_MODES).index(settings["live_mode"]), horizontal=True)
        if mode != settings["live_mode"]:
            db.set_setting("live_mode", mode)
            if mode == "replay":
                db.set_setting("replay_started_at", datetime.now(timezone.utc).isoformat())
            st.rerun()
        if settings["live_mode"] == "replay":
            if st.button("Play replay from the start", icon=":material/replay:"):
                db.set_setting("replay_started_at", datetime.now(timezone.utc).isoformat())
                st.toast("Replay started on the TV")
    else:
        _reveal_controls(settings)


def _reveal_controls(settings) -> None:
    categories = db.list_categories()
    steps = ["Title card: \"And the winners are…\""]
    steps += [f"{c.award}" for c in categories.itertuples()]
    steps += ["Best in Show", "Full results table"]
    step = min(int(settings["reveal_step"] or 0), len(steps) - 1)
    st.markdown(f"**Reveal step {step + 1} of {len(steps)}:** {steps[step]}")
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Back", icon=":material/chevron_left:", disabled=step == 0, width="stretch"):
        db.set_setting("reveal_step", step - 1)
        st.rerun()
    if c2.button("Next", icon=":material/chevron_right:", type="primary", disabled=step >= len(steps) - 1, width="stretch"):
        db.set_setting("reveal_step", step + 1)
        st.rerun()
    if step + 1 < len(steps):
        st.caption(f"Next up: {steps[step + 1]}")


# ---------------------------------------------------------------- cookies

def _cookies_tab(settings) -> None:
    cookies = db.list_cookies()
    with st.expander("Add a cookie", icon=":material/add:", expanded=cookies.empty):
        with st.form("add_cookie", clear_on_submit=True):
            name = st.text_input("Cookie name", placeholder="Gingerbread snowflakes")
            baker = st.text_input("Baker", placeholder="Aunt Linda")
            upload = st.file_uploader("Photo", type=["jpg", "jpeg", "png", "heic", "webp"])
            use_cam = st.checkbox("Take the photo with this device's camera instead")
            cam = st.camera_input("Camera") if use_cam else None
            if st.form_submit_button("Add cookie", type="primary"):
                photo = (cam or upload)
                if not name.strip() or not baker.strip():
                    st.error("Name and baker are both needed.")
                elif name.strip().lower() in set(cookies["name"].str.lower()):
                    st.error("Another cookie already has that name. Add a word to tell them apart, "
                             "such as \"Chewy sugar cookies\".")
                else:
                    try:
                        db.add_cookie(name.strip(), baker.strip(), photo.getvalue() if photo else None)
                        st.toast(f"Added {name}")
                        st.rerun()
                    except Exception as e:  # e.g. unreadable image
                        st.error(f"Couldn't add that cookie: {e}")

    if cookies.empty:
        st.info("No cookies yet.")
        return

    c1, c2 = st.columns(2)
    if c1.button("Shuffle order", icon=":material/shuffle:", help="Randomize the order guests see cookies in, so it doesn't hint at bakers",
                 disabled=settings["phase"] != "setup"):
        db.renumber(shuffle=True)
        st.rerun()
    c2.caption("Shuffle once everyone's cookie is in.")

    for c in cookies.itertuples():
        with st.expander(f"{c.name} · by {c.baker}"):
            cols = st.columns([1, 2])
            if c.photo is not None:
                cols[0].image(bytes(c.photo), width="stretch")
            with cols[1].form(f"edit_{c.id}"):
                name = st.text_input("Cookie name", c.name)
                baker = st.text_input("Baker", c.baker)
                photo = st.file_uploader("Replace photo", type=["jpg", "jpeg", "png", "heic", "webp"])
                if st.form_submit_button("Save"):
                    db.update_cookie(int(c.id), name.strip(), baker.strip(), photo.getvalue() if photo else None)
                    st.rerun()
            confirm = cols[1].checkbox("Yes, delete this cookie and its votes", key=f"cdel_{c.id}")
            if cols[1].button("Delete", key=f"del_{c.id}", disabled=not confirm):
                db.delete_cookie(int(c.id))
                st.rerun()

    st.subheader("Table cards")
    st.caption("Label each plate with its cookie name only, never the baker.")
    st.dataframe(cookies[["name", "baker"]].rename(columns={"name": "Cookie", "baker": "Baker"}),
                 hide_index=True)


# ------------------------------------------------------------- categories

def _categories_tab() -> None:
    st.caption("Guests rate each category 1 to 5 stars. Weight sets how much it counts toward Best in Show.")
    cats = db.list_categories()[["id", "name", "award", "weight"]]
    edited = st.data_editor(
        cats, num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "id": None,  # hidden
            "name": st.column_config.TextColumn("Category", required=True),
            "award": st.column_config.TextColumn("Award name"),
            "weight": st.column_config.NumberColumn("Weight", min_value=0.0, max_value=5.0, step=0.5, default=1.0),
        },
    )
    st.caption("Removing a category deletes its ratings.")
    if st.button("Save categories", type="primary"):
        db.save_categories(edited)
        st.toast("Categories saved")
        st.rerun()


# ----------------------------------------------------------------- guests

def _votes_csv(guests, cookies, categories, lat) -> bytes:
    """One row per guest x cookie x category with that guest's latest score."""
    cols = ["guest", "cookie", "baker", "category", "score", "rated_at"]
    if lat.empty:
        return pd.DataFrame(columns=cols).to_csv(index=False).encode()
    df = (lat.merge(guests[["id", "name"]].rename(columns={"id": "guest_id", "name": "guest"}), on="guest_id")
             .merge(cookies[["id", "name", "baker"]].rename(columns={"id": "cookie_id", "name": "cookie"}), on="cookie_id")
             .merge(categories[["id", "name", "sort_order"]].rename(columns={"id": "category_id", "name": "category"}),
                    on="category_id"))
    df["rated_at"] = df["created_at"].dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    df = df.sort_values(["guest", "cookie", "sort_order"])
    return df[cols].to_csv(index=False).encode()


def _guests_tab(settings) -> None:
    guests = db.list_guests()
    if guests.empty:
        st.info("Nobody has joined yet.")
        return
    cookies = db.list_cookies()
    categories = db.list_categories()
    lat = scoring.latest(db.all_ratings())
    skips = db.all_skips()
    rows = []
    for g in guests.itertuples():
        mine = lat[lat["guest_id"] == g.id] if not lat.empty else lat
        per = mine.groupby("cookie_id").size() if not mine.empty else pd.Series(dtype=int)
        full = int((per >= len(categories)).sum())
        skipped = int((skips["guest_id"] == g.id).sum()) if not skips.empty else 0
        rows.append({"Guest": g.name, "Cookies rated": full, "Own cookie skipped": skipped,
                     "Done": "Yes" if full + skipped >= len(cookies) and len(cookies) else ""})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.download_button("Download all votes (CSV)", _votes_csv(guests, cookies, categories, lat),
                       "cookie-votes.csv", "text/csv", icon=":material/download:")

    if settings["phase"] != "revealed":
        st.caption("Peek at current standings (bakers shown). Keep this off the TV!")
        if st.toggle("Show standings"):
            table = scoring.standings(cookies, categories, db.all_ratings(), int(settings["min_votes"]))
            st.dataframe(table[["rank", "name", "baker", "overall", "voters"]],
                         hide_index=True, width="stretch")


# --------------------------------------------------------------- settings

def _settings_tab(settings) -> None:
    with st.form("settings"):
        name = st.text_input("Event name", settings["event_name"])
        url = st.text_input("App address for the QR code", settings["app_url"],
                            help="Leave blank to use the address you're on now. "
                                 "Set it if the QR code points to the wrong place.")
        min_votes = st.number_input("Votes a cookie needs before its score shows", 1, 20,
                                    int(settings["min_votes"]))
        if st.form_submit_button("Save settings", type="primary"):
            db.set_setting("event_name", name.strip() or "Cookie Exchange")
            db.set_setting("app_url", url.strip())
            db.set_setting("min_votes", int(min_votes))
            st.toast("Saved")
            st.rerun()

    st.subheader("QR code for guests")
    link = base_url()
    st.image(qr_png(link), width=220, caption=link)
    st.download_button("Download QR code (PNG)", qr_png(link, box_size=16), "cookie-vote-qr.png", "image/png")

    st.subheader("Danger zone")
    st.caption("Use after a practice run: removes all guests and votes, keeps cookies and categories.")
    sure = st.checkbox("I'm sure, erase every vote")
    if st.button("Reset all votes", disabled=not sure):
        db.reset_votes()
        db.set_setting("phase", "setup")
        st.toast("Votes erased")
        st.rerun()


def render() -> None:
    apply_style()
    if not _login():
        return
    settings = db.get_settings()
    hero("Host tools", escape(settings["event_name"]), "Run the tasting from here.")
    st.caption(f"Phase: **{PHASES[settings['phase']]}** · TV mode: **{LIVE_MODES.get(settings['live_mode'])}**")
    event, cookies, cats, guests, sett = st.tabs(["Event", "Cookies", "Categories", "Guests", "Settings"])
    with event:
        _event_tab(settings)
    with cookies:
        _cookies_tab(settings)
    with cats:
        _categories_tab()
    with guests:
        _guests_tab(settings)
    with sett:
        _settings_tab(settings)
