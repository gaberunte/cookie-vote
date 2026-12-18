"""TV page: live dashboard, suspense mode, replay, and the reveal.

Designed for a 1920x1080 TV: deep evergreen background, cream type, gold for leaders.
"""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st

import db
import scoring
from common import (CREAM, EVERGREEN, EVERGREEN_DEEP, GOLD, GOLD_LIGHT, SAGE, SANS, SERIF,
                    apply_style, base_url, data_uri, ordinal, qr_png)

REPLAY_SECONDS = 30  # how long the replay time-lapse takes to play
REPLAY_STEPS = 40

CREAM_SOFT = "rgba(250,246,239,.68)"
CARD_BG = "rgba(255,255,255,.045)"
CARD_LINE = "rgba(255,255,255,.09)"
BAR_REST = "#4E7A65"          # every cookie that isn't leading
HEAT_RANGE = ["#1F3A2F", "#3E6550", "#8E9F6A", GOLD, GOLD_LIGHT]  # dark -> gold, by lightness

TV_CSS = f"""
<style>
  .stApp {{
    background:
      radial-gradient(circle at 15% 20%, rgba(255,255,255,.05) 0 1.5px, transparent 2.5px),
      radial-gradient(circle at 70% 60%, rgba(255,255,255,.04) 0 1.5px, transparent 2.5px),
      radial-gradient(1200px 600px at 85% -10%, rgba(201,162,77,.10), transparent 60%),
      linear-gradient(160deg, {EVERGREEN} 0%, {EVERGREEN_DEEP} 70%);
    background-size: 140px 140px, 110px 110px, 100% 100%, 100% 100%;
    color: {CREAM};
  }}
  .block-container {{max-width: 100% !important; padding: 1.6rem 2.6rem 1rem !important;}}
  .stApp p, .stApp span, .stApp div {{color: inherit;}}
  [data-testid="stMarkdownContainer"] p {{margin: 0;}}

  .tv-eyebrow {{font: 600 .85rem/1 {SANS}; letter-spacing: .24em; text-transform: uppercase; color: {GOLD};}}
  .tv-title {{font: 600 3rem/1.05 {SERIF}; color: {CREAM}; margin-top: .45rem; letter-spacing: -.01em;}}
  .tv-h {{font: 600 1.35rem/1.2 {SERIF}; color: {CREAM}; margin: .2rem 0 .7rem;}}
  .tv-h small {{font: 400 .85rem {SANS}; color: {CREAM_SOFT}; margin-left: .5rem;}}
  .tv-soft {{color: {CREAM_SOFT}; font: 400 1.05rem/1.4 {SANS};}}

  .stats {{display: flex; gap: 2.6rem; justify-content: flex-end;}}
  .stat b {{display: block; font: 600 2.5rem/1 {SERIF}; color: {CREAM};}}
  .stat span {{font: 500 .78rem/1 {SANS}; letter-spacing: .16em; text-transform: uppercase; color: {CREAM_SOFT};}}

  .qr {{background: #fff; border-radius: 14px; padding: 8px; display: inline-block; text-align: center;}}
  .qr img {{display: block; width: 104px; height: 104px;}}
  .qr div {{font: 600 .62rem {SANS}; letter-spacing: .14em; text-transform: uppercase; color: {EVERGREEN}; margin-top: 4px;}}

  .panel {{background: {CARD_BG}; border: 1px solid {CARD_LINE}; border-radius: 20px; padding: 1.1rem 1.2rem;}}

  /* Top three photo cards */
  .podium {{display: grid; grid-template-columns: repeat(3, 1fr); gap: .9rem; margin-bottom: 1rem;}}
  .pod {{position: relative; border-radius: 16px; overflow: hidden; background: {CARD_BG}; border: 1px solid {CARD_LINE};}}
  .pod img {{width: 100%; aspect-ratio: 4/3; object-fit: cover !important; display: block;}}
  .pod .cap {{padding: .6rem .75rem .7rem;}}
  .pod .pos {{position: absolute; top: .6rem; left: .6rem; font: 600 .8rem {SANS}; letter-spacing: .12em;
              text-transform: uppercase; padding: .3rem .6rem; border-radius: 999px;
              background: rgba(19,40,32,.85); color: {CREAM}; border: 1px solid {CARD_LINE};}}
  .pod.first {{border-color: {GOLD};}}
  .pod.first .pos {{background: {GOLD}; color: {EVERGREEN_DEEP}; border-color: {GOLD};}}
  .pod .nm {{font: 600 1.15rem/1.15 {SERIF}; color: {CREAM};}}
  .pod .sc {{font: 600 .95rem {SANS}; color: {GOLD_LIGHT}; margin-top: .15rem;}}

  /* Award cards */
  .awards {{display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: .8rem;}}
  .award {{background: {CARD_BG}; border: 1px solid {CARD_LINE}; border-radius: 16px; overflow: hidden;}}
  .award img {{width: 100%; aspect-ratio: 16/10; object-fit: cover !important; display: block;}}
  .award .body {{padding: .6rem .75rem .7rem;}}
  .award .aw {{font: 600 .68rem/1.2 {SANS}; letter-spacing: .16em; text-transform: uppercase; color: {GOLD};}}
  .award .ld {{font: 600 1.05rem/1.15 {SERIF}; color: {CREAM}; margin: .25rem 0 .35rem;
               display: flex; justify-content: space-between; gap: .4rem;}}
  .award .ld em {{font: 600 .95rem {SANS}; font-style: normal; color: {GOLD_LIGHT};}}
  .award .ru {{display: flex; justify-content: space-between; font: 400 .8rem/1.55 {SANS}; color: {CREAM_SOFT};}}
  .award .ru i {{font-style: normal; opacity: .7; margin-right: .35rem;}}

  /* Suspense photo wall */
  .wall {{display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: .9rem;}}
  .wall .tile {{background: {CARD_BG}; border: 1px solid {CARD_LINE}; border-radius: 16px; overflow: hidden;}}
  .wall img {{width: 100%; aspect-ratio: 1; object-fit: cover !important; display: block;}}
  .wall .cap {{padding: .55rem .7rem .65rem;}}
  .wall .nm {{font: 600 1rem/1.15 {SERIF}; color: {CREAM};}}
  .wall .ct {{font: 500 .75rem {SANS}; letter-spacing: .12em; text-transform: uppercase; color: {GOLD_LIGHT}; margin-top: .2rem;}}
  .meter {{height: 4px; background: rgba(255,255,255,.08); border-radius: 4px; margin-top: .45rem; overflow: hidden;}}
  .meter span {{display: block; height: 100%; background: {GOLD};}}

  /* Reveal */
  @keyframes rise {{from {{opacity: 0; transform: translateY(18px);}} to {{opacity: 1; transform: none;}}}}
  .reveal {{animation: rise .9s ease-out both;}}
  .ornament {{display: flex; align-items: center; gap: 1rem; color: {GOLD}; justify-content: center;}}
  .ornament::before, .ornament::after {{content: ""; height: 1px; width: 120px;
                                       background: linear-gradient(90deg, transparent, {GOLD});}}
  .ornament::after {{transform: scaleX(-1);}}
  .hero-photo {{width: 100%; aspect-ratio: 4/3; object-fit: cover !important; border-radius: 22px;
                border: 2px solid {GOLD}; box-shadow: 0 30px 60px -30px rgba(0,0,0,.6);}}
  .win-pos {{font: 600 .95rem {SANS}; letter-spacing: .24em; text-transform: uppercase; color: {GOLD};}}
  .win-name {{font: 600 4.2rem/1.02 {SERIF}; color: {CREAM}; margin: .4rem 0 .6rem;}}
  .win-by {{font: 400 1.5rem {SANS}; color: {CREAM_SOFT};}}
  .win-by b {{color: {CREAM}; font-weight: 600;}}
  .win-score {{font: 600 1.3rem {SANS}; color: {GOLD_LIGHT}; margin-top: .5rem;}}
  .runner {{display: flex; align-items: center; gap: 1rem; margin-top: 1.1rem; padding-top: 1.1rem;
            border-top: 1px solid {CARD_LINE};}}
  .runner img {{width: 72px; height: 72px; border-radius: 12px; object-fit: cover !important;}}
  .runner .p {{font: 600 .8rem {SANS}; letter-spacing: .18em; text-transform: uppercase; color: {GOLD}; width: 3rem;}}
  .runner .n {{font: 600 1.35rem/1.2 {SERIF}; color: {CREAM}; flex: 1;}}
  .runner .n span {{display: block; font: 400 .95rem {SANS}; color: {CREAM_SOFT};}}
  .runner .s {{font: 600 1.1rem {SANS}; color: {GOLD_LIGHT};}}

  table.final {{width: 100%; border-collapse: collapse; font: 400 1.02rem {SANS};}}
  table.final th {{text-align: right; font: 600 .72rem {SANS}; letter-spacing: .16em; text-transform: uppercase;
                   color: {GOLD}; padding: .5rem .6rem; border-bottom: 1px solid {CARD_LINE};}}
  table.final td {{text-align: right; padding: .55rem .6rem; border-bottom: 1px solid {CARD_LINE}; color: {CREAM};}}
  table.final th:nth-child(-n+3), table.final td:nth-child(-n+3) {{text-align: left;}}
  table.final td.nm {{font: 600 1.1rem {SERIF};}}
  table.final td.pos {{color: {GOLD}; font-weight: 600;}}
  table.final td.by {{color: {CREAM_SOFT};}}
  table.final tr.top td {{background: rgba(201,162,77,.10);}}
</style>
"""


# ------------------------------------------------------------------ pieces

def _dark(chart: alt.Chart) -> alt.Chart:
    """Shared chart styling for the dark TV background."""
    return (chart.configure(background="transparent", font="Inter")
            .configure_view(stroke=None)
            .configure_axis(labelColor=CREAM_SOFT, titleColor=CREAM_SOFT, gridColor="rgba(255,255,255,.07)",
                            domainColor="rgba(255,255,255,.15)", labelFont="Inter")
            .configure_legend(labelColor=CREAM, titleColor=CREAM_SOFT))


def _header(eyebrow: str, title: str, ratings, cookies, categories, show_qr: bool = True) -> None:
    left, right = st.columns([5, 5], vertical_alignment="center")
    with left:
        st.markdown(f"<div class='tv-eyebrow'>{escape(eyebrow)}</div>"
                    f"<div class='tv-title'>{escape(title)}</div>", unsafe_allow_html=True)
    with right:
        joined, n_ratings, finished = _pulse(ratings, cookies, categories)
        qr = ""
        if show_qr:
            import base64
            png = base64.b64encode(qr_png(base_url(), box_size=6)).decode()
            qr = f"<div class='qr'><img src='data:image/png;base64,{png}'><div>Scan to vote</div></div>"
        st.markdown(
            "<div style='display:flex;align-items:center;justify-content:flex-end;gap:2.6rem'>"
            "<div class='stats'>"
            f"<div class='stat'><b>{joined}</b><span>Guests</span></div>"
            f"<div class='stat'><b>{n_ratings}</b><span>Ratings</span></div>"
            f"<div class='stat'><b>{finished}</b><span>Finished</span></div>"
            f"</div>{qr}</div>", unsafe_allow_html=True)
    st.markdown("<div style='height:1.1rem'></div>", unsafe_allow_html=True)


def _pulse(ratings: pd.DataFrame, cookies, categories) -> tuple[int, int, int]:
    guests = db.list_guests()
    lat = scoring.latest(ratings)
    finished = 0
    if not lat.empty and len(cookies):
        # A cookie counts as done for a guest once every category is rated (or it was skipped).
        per = lat.groupby(["guest_id", "cookie_id"]).size()
        full = per[per >= len(categories)].groupby(level="guest_id").size()
        skips = db.all_skips().groupby("guest_id").size()
        done = full.add(skips, fill_value=0)
        finished = int((done >= len(cookies)).sum())
    return len(guests), len(lat), finished


def _waiting_note(table, min_votes: int) -> None:
    waiting = table[~table["eligible"]]
    if not waiting.empty:
        names = ", ".join(escape(n) for n in waiting["name"])
        st.markdown(f"<div class='tv-soft' style='font-size:.9rem;margin-top:.6rem'>"
                    f"Waiting for {min_votes} tasters: {names}</div>", unsafe_allow_html=True)


def _row_px(n: int, room: int) -> int:
    """Bar row height that fits n cookies into `room` pixels."""
    return max(16, min(34, room // max(n, 1)))


def _overall_chart(table: pd.DataFrame, room: int = 300) -> alt.Chart:
    df = table[table["eligible"]].copy()
    df["score"] = df["overall"].round(2)
    df["lead"] = [True] + [False] * (len(df) - 1)
    h = _row_px(len(df), room)
    fs = min(16, h * 0.55)
    base = alt.Chart(df).encode(
        y=alt.Y("name:N", sort=alt.EncodingSortField("overall", order="descending"), title=None,
                axis=alt.Axis(labelFontSize=fs, labelLimit=230, ticks=False, domain=False, labelPadding=10,
                              labelColor=CREAM)),
        x=alt.X("overall:Q", scale=alt.Scale(domain=[0, 5]), title=None, axis=None),
    )
    bars = base.mark_bar(cornerRadiusEnd=4, height={"band": 0.62}).encode(
        color=alt.condition("datum.lead", alt.value(GOLD), alt.value(BAR_REST)))
    text = base.mark_text(align="left", dx=8, fontSize=fs, fontWeight=600, color=CREAM).encode(
        text=alt.Text("score:Q", format=".2f"))
    return _dark((bars + text).properties(height=h * len(df)))


def _heatmap(table: pd.DataFrame, categories: pd.DataFrame, room: int = 330) -> alt.Chart:
    """Every cookie x every category, average score in each cell."""
    df = table[table["eligible"]]
    order = list(df["name"])
    rows = []
    for c in categories.itertuples():
        col = f"cat_{c.id}"
        for r in df.itertuples():
            v = getattr(r, col, None) if col in df else None
            if v is not None and pd.notna(v):
                rows.append({"name": r.name, "category": c.name, "score": round(float(v), 2)})
    long = pd.DataFrame(rows)
    h = _row_px(len(order), room)
    # Stretch the color ramp over the scores actually given, so differences show.
    lo = max(1.0, min(3.5, float(long["score"].min()) - 0.2)) if not long.empty else 1.0
    fs = min(15, h * 0.52)
    enc = dict(
        x=alt.X("category:N", sort=list(categories["name"]), title=None,
                axis=alt.Axis(orient="top", labelFontSize=13, labelAngle=0, ticks=False, domain=False,
                              labelLimit=160, labelColor=CREAM_SOFT)),
        y=alt.Y("name:N", sort=order, title=None,
                axis=alt.Axis(labelFontSize=fs, labelLimit=200, ticks=False, domain=False, labelPadding=10,
                              labelColor=CREAM)),
    )
    cells = alt.Chart(long).mark_rect(stroke=EVERGREEN_DEEP, strokeWidth=3, cornerRadius=5).encode(
        color=alt.Color("score:Q", scale=alt.Scale(domain=[lo, 5], range=HEAT_RANGE, clamp=True), legend=None),
        **enc)
    text = alt.Chart(long).mark_text(fontSize=fs, fontWeight=600).encode(
        text=alt.Text("score:Q", format=".1f"),
        color=alt.condition(f"datum.score >= {lo + (5 - lo) * 0.62:.2f}", alt.value(EVERGREEN_DEEP),
                            alt.value(CREAM)), **enc)
    return _dark((cells + text).properties(height=h * len(order)))


def _podium_cards(table, photos, n: int = 3) -> str:
    top = table[table["eligible"]].head(n)
    cards = []
    for i, r in enumerate(top.itertuples(), start=1):
        cards.append(
            f"<div class='pod {'first' if i == 1 else ''}'><div class='pos'>{ordinal(i)}</div>"
            f"<img src='{data_uri(photos.get(r.cookie_id), 420)}'>"
            f"<div class='cap'><div class='nm'>{escape(r.name)}</div>"
            f"<div class='sc'>{r.overall:.2f} overall</div></div></div>")
    return f"<div class='podium'>{''.join(cards)}</div>"


def _award_cards(table, categories, photos) -> str:
    awards = scoring.category_winners(table, categories, top=5)
    cards = []
    for a in awards:
        ranked = a["ranked"]
        if ranked.empty:
            cards.append(f"<div class='award'><div class='body'><div class='aw'>{escape(a['award'])}</div>"
                         f"<div class='tv-soft'>Not enough votes yet</div></div></div>")
            continue
        lead = ranked.iloc[0]
        runners = "".join(
            f"<div class='ru'><span><i>{i}</i>{escape(r['name'])}</span><span>{r[a['col']]:.2f}</span></div>"
            for i, (_, r) in enumerate(ranked.iloc[1:5].iterrows(), start=2))
        cards.append(
            f"<div class='award'><img src='{data_uri(photos.get(lead.cookie_id), 360)}'>"
            f"<div class='body'><div class='aw'>{escape(a['award'])}</div>"
            f"<div class='ld'><span>{escape(lead['name'])}</span><em>{lead[a['col']]:.2f}</em></div>"
            f"{runners}</div></div>")
    return f"<div class='awards' style='--n:{len(awards)}'>{''.join(cards)}</div>"


# ------------------------------------------------------------------ views

def _view_setup(settings) -> None:
    import base64
    png = base64.b64encode(qr_png(base_url(), box_size=10)).decode()
    st.markdown(
        "<div class='reveal' style='text-align:center;margin-top:9vh'>"
        "<div class='tv-eyebrow'>Blind tasting</div>"
        f"<div class='tv-title' style='font-size:5rem;margin:.8rem 0 .6rem'>{escape(settings['event_name'])}</div>"
        "<div class='tv-soft' style='font-size:1.4rem'>Scan to join. Voting opens shortly.</div>"
        f"<div class='qr' style='margin-top:2.4rem;padding:16px'><img src='data:image/png;base64,{png}' "
        "style='width:260px;height:260px'><div style='font-size:.8rem'>Scan to vote</div></div>"
        f"<div class='tv-soft' style='margin-top:1rem;font-size:1rem'>{escape(base_url())}</div></div>",
        unsafe_allow_html=True)


def _view_live(settings, cookies, categories, ratings, table) -> None:
    """Full dashboard: leaders with photos, overall race, every category, and each award race."""
    min_votes = int(settings["min_votes"])
    closed = settings["phase"] == "closed"
    photos = cookies.set_index("id")["photo"]
    _header("Voting closed · bakers still secret" if closed else "Live results",
            settings["event_name"], ratings, cookies, categories, show_qr=not closed)

    if not table["eligible"].any():
        st.markdown(f"<div class='panel tv-soft' style='font-size:1.3rem'>Scores appear once a cookie "
                    f"has been rated by {min_votes} different guests.</div>", unsafe_allow_html=True)
        _waiting_note(table, min_votes)
        return

    left, right = st.columns([5, 7], gap="large")
    with left:
        st.markdown("<div class='tv-h'>Best in Show<small>weighted average of all categories</small></div>",
                    unsafe_allow_html=True)
        st.markdown(_podium_cards(table, photos), unsafe_allow_html=True)
        st.altair_chart(_overall_chart(table), width="stretch", theme=None)
    with right:
        st.markdown("<div class='tv-h'>Category awards<small>leader and the four close behind</small></div>",
                    unsafe_allow_html=True)
        st.markdown(_award_cards(table, categories, photos), unsafe_allow_html=True)
        st.markdown("<div class='tv-h' style='margin-top:1.1rem'>Every score<small>average rating, "
                    "1 to 5</small></div>", unsafe_allow_html=True)
        st.altair_chart(_heatmap(table, categories), width="stretch", theme=None)
    _waiting_note(table, min_votes)


def _view_suspense(settings, cookies, categories, ratings) -> None:
    _header("Scores are secret until the reveal", settings["event_name"], ratings, cookies, categories,
            show_qr=settings["phase"] != "closed")
    lat = scoring.latest(ratings)
    voters = lat.groupby("cookie_id")["guest_id"].nunique() if not lat.empty else pd.Series(dtype=int)
    guests = max(len(db.list_guests()), 1)
    tiles = []
    for c in cookies.itertuples():
        n = int(voters.get(c.id, 0))
        tiles.append(
            f"<div class='tile'><img src='{data_uri(c.photo, 360)}'><div class='cap'>"
            f"<div class='nm'>{escape(c.name)}</div><div class='ct'>{n} taster{'s' if n != 1 else ''}</div>"
            f"<div class='meter'><span style='width:{min(100, n / guests * 100):.0f}%'></span></div>"
            "</div></div>")
    st.markdown(f"<div class='wall'>{''.join(tiles)}</div>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _frames(n_ratings: int, last_id: int, cat_sig: str, cookie_sig: str):
    # Arguments are only cache keys; recompute when ratings/categories/cookies change.
    cookies = db.list_cookies()
    categories = db.list_categories()
    ratings = db.all_ratings()
    return scoring.replay_frames(cookies, categories, ratings, steps=REPLAY_STEPS)


def _view_replay(settings, cookies, categories, ratings) -> None:
    if ratings.empty:
        _header("Replay of the night", settings["event_name"], ratings, cookies, categories, show_qr=False)
        st.markdown("<div class='tv-soft'>No votes yet to replay.</div>", unsafe_allow_html=True)
        return
    frames = _frames(len(ratings), int(ratings["id"].max()),
                     ",".join(map(str, categories["id"])) + str(categories["weight"].tolist()),
                     ",".join(map(str, cookies["id"])))
    started = settings.get("replay_started_at") or ""
    if started:
        elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds()
    else:
        elapsed = REPLAY_SECONDS  # no replay started: show the whole night
    frame = min(int(elapsed / REPLAY_SECONDS * (REPLAY_STEPS - 1)), REPLAY_STEPS - 1)
    shown = frames[frames["frame"] <= frame]
    if shown.empty:
        return
    now_t = shown["time"].max()
    try:
        local = now_t.tz_convert(ZoneInfo(st.context.timezone or "UTC"))
    except Exception:
        local = now_t
    _header(f"Replay of the night · {local:%-I:%M %p}", settings["event_name"], ratings, cookies, categories,
            show_qr=False)

    cur = shown[shown["frame"] == frame].sort_values("overall", ascending=False)
    top3 = list(cur["label"].head(3))
    hi = {name: color for name, color in zip(top3, [GOLD, CREAM, "#D98C7A"])}
    shown = shown.assign(hl=shown["label"].map(lambda n: n if n in hi else "Everyone else"))

    left, right = st.columns([3, 1.3], gap="large")
    with left:
        x = alt.X("time:T", title=None, axis=alt.Axis(format="%-I:%M %p", labelFontSize=13, tickCount=6),
                  scale=alt.Scale(domain=[frames["time"].min(), frames["time"].max()]))
        floor = max(1.0, float(frames["overall"].min()) - 0.3)
        y = alt.Y("overall:Q", scale=alt.Scale(domain=[floor, 5], clamp=True), title=None,
                  axis=alt.Axis(labelFontSize=13, tickCount=5))
        rest = alt.Chart(shown[shown["hl"] == "Everyone else"]).mark_line(
            strokeWidth=2, opacity=.35, color=SAGE, interpolate="monotone").encode(x=x, y=y, detail="label:N")
        lead = alt.Chart(shown[shown["hl"] != "Everyone else"]).mark_line(
            strokeWidth=4, interpolate="monotone").encode(
            x=x, y=y, color=alt.Color("label:N", scale=alt.Scale(domain=list(hi), range=list(hi.values())),
                                      legend=None))
        ends = alt.Chart(cur[cur["label"].isin(top3)]).mark_text(
            align="left", dx=10, fontSize=16, fontWeight=600, font="Fraunces").encode(
            x=alt.X("time:T"), y="overall:Q", text="label:N",
            color=alt.Color("label:N", scale=alt.Scale(domain=list(hi), range=list(hi.values())), legend=None))
        st.altair_chart(_dark((rest + lead + ends).properties(height=640)), width="stretch", theme=None)
    with right:
        photos = cookies.set_index("name")["photo"]
        rows = "".join(
            f"<div class='runner' style='margin-top:.7rem;padding-top:.7rem'>"
            f"<div class='p'>{ordinal(i)}</div><img src='{data_uri(photos.get(r.label), 160)}' "
            f"style='width:52px;height:52px'><div class='n' style='font-size:1.1rem'>{escape(r.label)}</div>"
            f"<div class='s' style='font-size:1rem'>{r.overall:.2f}</div></div>"
            for i, r in enumerate(cur.head(8).itertuples(), start=1))
        st.markdown(f"<div class='tv-h'>Standings at this moment</div>{rows}", unsafe_allow_html=True)


def _winner(ranked: pd.DataFrame, col: str, photos, eyebrow: str, title: str) -> None:
    st.markdown(f"<div class='reveal' style='text-align:center;margin:.6rem 0 1.6rem'>"
                f"<div class='ornament tv-eyebrow'>{escape(eyebrow)}</div>"
                f"<div class='tv-title' style='font-size:3.6rem'>{escape(title)}</div></div>",
                unsafe_allow_html=True)
    if ranked.empty:
        st.markdown("<div class='tv-soft' style='text-align:center'>Not enough votes for this award.</div>",
                    unsafe_allow_html=True)
        return
    win = ranked.iloc[0]
    left, right = st.columns([1, 1], gap="large", vertical_alignment="center")
    with left:
        st.markdown(f"<img class='hero-photo reveal' src='{data_uri(photos.get(win.cookie_id), 900)}'>",
                    unsafe_allow_html=True)
    with right:
        runners = "".join(
            f"<div class='runner'><div class='p'>{ordinal(i)}</div>"
            f"<img src='{data_uri(photos.get(r.cookie_id), 160)}'>"
            f"<div class='n'>{escape(r['name'])}<span>by {escape(r.baker)}</span></div>"
            f"<div class='s'>{r[col]:.2f}</div></div>"
            for i, (_, r) in enumerate(ranked.iloc[1:3].iterrows(), start=2))
        st.markdown(
            f"<div class='reveal' style='animation-delay:.25s'><div class='win-pos'>Winner</div>"
            f"<div class='win-name'>{escape(win['name'])}</div>"
            f"<div class='win-by'>Baked by <b>{escape(win.baker)}</b></div>"
            f"<div class='win-score'>{win[col]:.2f} average</div>{runners}</div>", unsafe_allow_html=True)


def _final_table(table, categories) -> None:
    cats = list(categories.itertuples())
    head = "".join(f"<th>{escape(c.name)}</th>" for c in cats)
    rows = []
    for r in table.itertuples():
        cells = "".join(
            f"<td>{getattr(r, f'cat_{c.id}'):.2f}</td>" if pd.notna(getattr(r, f"cat_{c.id}", None)) else "<td>&ndash;</td>"
            for c in cats)
        overall = f"{r.overall:.2f}" if pd.notna(r.overall) else "&ndash;"
        rows.append(f"<tr class='{'top' if r.rank == 1 else ''}'><td class='pos'>{ordinal(r.rank)}</td>"
                    f"<td class='nm'>{escape(r.name)}</td><td class='by'>{escape(r.baker)}</td>"
                    f"<td><b>{overall}</b></td>{cells}<td>{r.voters}</td></tr>")
    st.markdown(f"<table class='final'><tr><th></th><th>Cookie</th><th>Baker</th><th>Overall</th>{head}"
                f"<th>Tasters</th></tr>{''.join(rows)}</table>", unsafe_allow_html=True)


def _view_reveal(settings, cookies, categories, table) -> None:
    step = int(settings.get("reveal_step") or 0)
    awards = scoring.category_winners(table, categories, top=3)
    photos = cookies.set_index("id")["photo"]

    if step == 0:
        st.markdown(
            "<div class='reveal' style='text-align:center;margin-top:26vh'>"
            f"<div class='ornament tv-eyebrow'>{escape(settings['event_name'])}</div>"
            "<div class='tv-title' style='font-size:6rem;margin-top:1rem'>And the winners are</div></div>",
            unsafe_allow_html=True)
    elif step <= len(awards):
        a = awards[step - 1]
        _winner(a["ranked"], a["col"], photos, f"Highest {a['category']} score", a["award"])
    elif step == len(awards) + 1:
        _winner(table[table["eligible"]].head(3), "overall", photos, "The overall winner", "Best in Show")
    else:
        st.markdown("<div class='reveal'><div class='tv-eyebrow'>Final results</div>"
                    f"<div class='tv-title' style='margin-bottom:1.2rem'>{escape(settings['event_name'])}"
                    "</div></div>", unsafe_allow_html=True)
        _final_table(table, categories)


@st.fragment(run_every=1.5)
def _board() -> None:
    settings = db.get_settings()
    cookies = db.list_cookies()
    categories = db.list_categories()
    phase = settings["phase"]

    if phase == "setup":
        _view_setup(settings)
        return

    ratings = db.all_ratings()
    table = scoring.standings(cookies, categories, ratings, int(settings["min_votes"]))
    mode = settings["live_mode"]

    if phase == "revealed":
        _view_reveal(settings, cookies, categories, table)
    elif mode == "replay":
        _view_replay(settings, cookies, categories, ratings)
    elif mode == "suspense":
        _view_suspense(settings, cookies, categories, ratings)
    else:
        _view_live(settings, cookies, categories, ratings, table)


def render() -> None:
    apply_style()
    st.markdown(TV_CSS, unsafe_allow_html=True)
    _board()
