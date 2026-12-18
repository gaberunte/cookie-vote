"""Guest page: join with a first name, then blind-rate each cookie."""

from __future__ import annotations

from html import escape

import streamlit as st

import db
import scoring
from common import apply_style, hero, note, ordinal

GUEST_CSS = """
<style>
  .block-container {max-width: 560px;}
  [data-testid="stTabs"] button[role="tab"] p {font-weight: 600; font-size: 1rem;}

  /* Cookie cards */
  [class*="st-key-card_"] {background: #FFFFFF; border: 1px solid #E4DACA; border-radius: 18px;
                           padding: 8px 8px 10px; box-shadow: 0 6px 18px -12px rgba(30,58,47,.35);}
  [class*="st-key-card_"] [data-testid="stImage"] img {border-radius: 12px;}
  .card-name {font: 600 1rem/1.2 Fraunces, Georgia, serif; color: #1F2924; padding: 0 4px;
              min-height: 2.4em; display: flex; align-items: center;}
  .card-status {font: 500 .72rem/1 Inter, sans-serif; letter-spacing: .08em; text-transform: uppercase;
                padding: 0 4px; color: #6E7A73;}
  .card-status.done {color: #2F5D4A;}
  [class*="st-key-card_"] button {min-height: 2.3rem;}

  /* Keep the grid two-up on phones (Streamlit stacks columns by default) */
  .st-key-cookie_grid [data-testid="stHorizontalBlock"] {flex-wrap: nowrap !important; gap: .75rem !important;}
  .st-key-cookie_grid [data-testid="stColumn"] {min-width: 0 !important; flex: 1 1 0 !important; width: auto !important;}

  /* Rating screen */
  .st-key-rate_photo img {border-radius: 18px;}
  [class*="st-key-cat_"] {background: #FFFFFF; border: 1px solid #E4DACA; border-radius: 14px;
                          padding: .7rem .9rem .5rem;}
  .cat-name {font: 600 .78rem/1 Inter, sans-serif; letter-spacing: .14em; text-transform: uppercase;
             color: #2F5D4A;}
  [data-testid="stFeedback"] button svg, [data-testid="stFeedback"] button span {font-size: 2rem !important;}
  .cookie-title {font: 600 2rem/1.1 Fraunces, Georgia, serif; margin: .2rem 0 .6rem;}
  .progress-label {display: flex; justify-content: space-between; font: 500 .9rem Inter, sans-serif;
                   color: #6E7A73; margin-bottom: -.4rem;}
  .progress-label b {color: #1F2924;}
</style>
"""


def _save(guest_id: int, cookie_id: int, category_id: int, key: str) -> None:
    value = st.session_state.get(key)
    if value is not None:  # st.feedback gives 0..4 for 1..5 stars
        db.add_rating(guest_id, cookie_id, category_id, value + 1)


def _toggle_skip(guest_id: int, cookie_id: int, key: str) -> None:
    db.set_skip(guest_id, cookie_id, bool(st.session_state.get(key)))


def _join(settings) -> None:
    hero("Blind tasting", escape(settings["event_name"]),
         "Taste every cookie, rate it, and help crown the best of the season.")
    with st.form("join", border=False):
        name = st.text_input("Your first name", max_chars=40, placeholder="e.g. Sam")
        if st.form_submit_button("Start voting", type="primary", width="stretch"):
            if name.strip():
                st.query_params["g"] = db.create_guest(name)
                st.rerun()
            else:
                st.warning("Please enter your name.")
    st.caption("Your name only lets the host see who has finished. Nobody sees how you voted.")


def _rate(guest, cookie, categories, mine, skipped, locked: bool) -> None:
    if st.button("All cookies", icon=":material/arrow_back:", type="tertiary"):
        st.session_state.pop("cookie_id", None)
        st.rerun()

    if cookie.photo is not None:
        with st.container(key="rate_photo"):
            st.image(bytes(cookie.photo), width="stretch")
    st.markdown("<div class='eyebrow'>Now tasting</div>"
                f"<div class='cookie-title'>{escape(str(cookie['name']))}</div>", unsafe_allow_html=True)

    skip_key = f"skip_{cookie.id}"
    is_skipped = st.checkbox(
        "This is my cookie (skip it)", value=cookie.id in skipped, key=skip_key,
        on_change=_toggle_skip, args=(guest.id, int(cookie.id), skip_key), disabled=locked,
    )

    if not is_skipped:
        for cat in categories.itertuples():
            with st.container(key=f"cat_{cookie.id}_{cat.id}"):
                st.markdown(f"<div class='cat-name'>{escape(cat.name)}</div>", unsafe_allow_html=True)
                key = f"r_{cookie.id}_{cat.id}"
                current = mine.get((cookie.id, cat.id))
                st.feedback(
                    "stars", key=key, default=None if current is None else current - 1,
                    on_change=_save, args=(guest.id, int(cookie.id), int(cat.id), key), disabled=locked,
                )
        st.caption("Ratings save as soon as you tap. You can change them until voting closes.")
    return None


def _progress(cookies, categories, mine, skipped) -> tuple[int, list[int]]:
    """How many cookies are fully rated, and the ids still to do."""
    cat_ids = list(categories["id"])
    todo = []
    for c in cookies.itertuples():
        if c.id in skipped:
            continue
        if not all((c.id, cid) in mine for cid in cat_ids):
            todo.append(int(c.id))
    return len(cookies) - len(todo), todo


def _vote_tab(guest, cookies, categories, phase: str) -> None:
    if phase == "setup":
        note("<b>Voting opens soon.</b> Grab a plate and start tasting; "
             "this page will let you rate once the host opens voting.", "gold")
        return
    if cookies.empty:
        note("No cookies have been added yet.")
        return

    locked = phase in ("closed", "revealed")
    if locked:
        note("<b>Voting is closed.</b> Keep an eye on the TV for the results.", "gold")

    mine = db.guest_ratings(guest.id)
    skipped = db.guest_skips(guest.id)
    done, todo = _progress(cookies, categories, mine, skipped)

    selected = st.session_state.get("cookie_id")
    if selected is not None and selected in set(cookies["id"]):
        cookie = cookies[cookies["id"] == selected].iloc[0]
        _rate(guest, cookie, categories, mine, skipped, locked)
        nxt = [i for i in todo if i != selected]
        if nxt and not locked:
            if st.button("Next cookie", icon=":material/arrow_forward:", type="primary", width="stretch"):
                st.session_state["cookie_id"] = nxt[0]
                st.rerun()
        elif not locked:
            note("<b>That's every cookie.</b> Thanks for tasting! Watch the TV for results.", "green")
        return

    st.markdown(f"<div class='progress-label'><span>Your progress</span>"
                f"<span><b>{done}</b> of {len(cookies)} rated</span></div>", unsafe_allow_html=True)
    st.progress(done / len(cookies))
    if not todo and not locked:
        note("<b>That's every cookie.</b> Thanks for tasting! You can still change any rating "
             "until voting closes.", "green")

    _grid(cookies, todo, skipped)


GRID_COLS = 2


@st.cache_data(show_spinner=False, max_entries=200)
def _thumb(cookie_id: int, photo: bytes) -> bytes:
    """Square-cropped thumbnail so the grid lines up evenly."""
    import io
    from PIL import Image, ImageOps
    img = ImageOps.fit(Image.open(io.BytesIO(photo)).convert("RGB"), (360, 360))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def _grid(cookies, todo, skipped) -> None:
    """Tap a cookie's card to open its rating screen."""
    rows = [cookies.iloc[i:i + GRID_COLS] for i in range(0, len(cookies), GRID_COLS)]
    with st.container(key="cookie_grid"):
        for row in rows:
            cols = st.columns(GRID_COLS)
            for col, c in zip(cols, row.itertuples()):
                with col, st.container(key=f"card_{c.id}"):
                    if c.photo is not None:
                        st.image(_thumb(int(c.id), bytes(c.photo)), width="stretch")
                    st.markdown(f"<div class='card-name'>{escape(c.name)}</div>", unsafe_allow_html=True)
                    if c.id in skipped:
                        status, cls = "Your cookie", ""
                    elif c.id not in todo:
                        status, cls = "Rated", "done"
                    else:
                        status, cls = "Not rated yet", ""
                    st.markdown(f"<div class='card-status {cls}'>{status}</div>", unsafe_allow_html=True)
                    done = c.id not in todo
                    if st.button("Edit" if done else "Rate", key=f"open_{c.id}", width="stretch",
                                 type="secondary" if done else "primary"):
                        st.session_state["cookie_id"] = int(c.id)
                        st.rerun()


def _results_tab(cookies, categories, settings) -> None:
    if settings["phase"] != "revealed":
        note("Results appear here once the winners are revealed on the TV.")
        return
    ratings = db.all_ratings()
    table = scoring.standings(cookies, categories, ratings, int(settings["min_votes"]))
    photos = cookies.set_index("id")["photo"]

    best = table[table["eligible"]].head(1)
    if not best.empty:
        b = best.iloc[0]
        hero("Best in Show", escape(b["name"]), f"Baked by {escape(b.baker)} &middot; {b.overall:.2f} average")
        if photos.get(b.cookie_id) is not None:
            with st.container(key="rate_photo"):
                st.image(bytes(photos[b.cookie_id]), width="stretch")

    st.markdown("<div class='eyebrow' style='margin-top:1rem'>Category awards</div>", unsafe_allow_html=True)
    rows = []
    for w in scoring.category_winners(table, categories, top=1):
        if w["ranked"].empty:
            continue
        r = w["ranked"].iloc[0]
        rows.append(f"<div class='rank-row'><span class='name'>{escape(w['award'])}<br>"
                    f"<span class='by'>{escape(r['name'])} by {escape(r.baker)}</span></span>"
                    f"<span class='val'>{r[w['col']]:.2f}</span></div>")
    st.markdown("".join(rows), unsafe_allow_html=True)

    st.markdown("<div class='eyebrow' style='margin-top:1.4rem'>Full standings</div>", unsafe_allow_html=True)
    rows = []
    for r in table.itertuples():
        score = f"{r.overall:.2f}" if r.eligible else "&ndash;"
        rows.append(f"<div class='rank-row'><span class='pos'>{ordinal(r.rank)}</span>"
                    f"<span class='name'>{escape(r.name)}<br><span class='by'>{escape(r.baker)}</span></span>"
                    f"<span class='val'>{score}</span></div>")
    st.markdown("".join(rows), unsafe_allow_html=True)


def render() -> None:
    apply_style()
    st.markdown(GUEST_CSS, unsafe_allow_html=True)
    settings = db.get_settings()
    guest = db.get_guest(st.query_params.get("g", ""))
    if guest is None:
        _join(settings)
        return

    cookies = db.list_cookies()
    categories = db.list_categories()
    # Blind voting: guests never see bakers until the reveal.
    if settings["phase"] != "revealed":
        cookies = cookies.assign(baker="")

    if st.session_state.get("cookie_id") is None:
        hero("Blind tasting", escape(settings["event_name"]),
             f"Hi {escape(guest.name)}. Bookmark this page to come back to your votes.")
    vote, results = st.tabs(["Vote", "Results"])
    with vote:
        _vote_tab(guest, cookies, categories, settings["phase"])
    with results:
        _results_tab(cookies, categories, settings)
