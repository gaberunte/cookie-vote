"""Small helpers shared by the pages."""

from __future__ import annotations

import io
from urllib.parse import urlsplit

import qrcode
import streamlit as st

import db

PHASES = {
    "setup": "Setup (voting not open yet)",
    "open": "Voting open",
    "closed": "Voting closed",
    "revealed": "Winners revealed",
}


def base_url() -> str:
    """Public address of the app, used for the QR code."""
    configured = db.get_settings().get("app_url", "").strip().rstrip("/")
    if configured:
        return configured
    try:
        parts = urlsplit(st.context.url)
        return f"{parts.scheme}://{parts.netloc}"
    except Exception:
        return "http://localhost:8501"


def qr_png(url: str, box_size: int = 10) -> bytes:
    img = qrcode.make(url, box_size=box_size, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ------------------------------------------------------------------ design

# Evergreen, cranberry and gold on warm cream: festive without clip art.
EVERGREEN = "#1E3A2F"
EVERGREEN_DEEP = "#132820"
PINE = "#2F5D4A"
SAGE = "#7F9C8C"
CRANBERRY = "#A8323E"
GOLD = "#C9A24D"
GOLD_LIGHT = "#E8CF8F"
CREAM = "#FAF6EF"
PAPER = "#FFFFFF"
INK = "#1F2924"
MUTED = "#6E7A73"
LINE = "#E4DACA"

SERIF = "Fraunces, Georgia, serif"
SANS = "Inter, system-ui, sans-serif"

BASE_CSS = f"""
<style>
  #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {{display: none !important;}}
  .block-container {{padding-top: 1.25rem; padding-bottom: 3rem;}}
  h1, h2, h3, h4 {{letter-spacing: -0.01em;}}

  .eyebrow {{font: 600 0.72rem/1.2 {SANS}; letter-spacing: 0.18em; text-transform: uppercase;
             color: {GOLD};}}
  .serif {{font-family: {SERIF}; letter-spacing: -0.01em;}}
  .muted {{color: {MUTED};}}

  /* Evergreen banner with a faint snowfall texture */
  .hero {{position: relative; overflow: hidden; border-radius: 20px; padding: 1.4rem 1.4rem 1.3rem;
          margin-bottom: 1.1rem; color: {CREAM};
          background:
            radial-gradient(circle at 12% 30%, rgba(255,255,255,.10) 0 2px, transparent 3px),
            radial-gradient(circle at 78% 18%, rgba(255,255,255,.08) 0 2px, transparent 3px),
            radial-gradient(circle at 60% 80%, rgba(255,255,255,.07) 0 1.5px, transparent 2.5px),
            radial-gradient(circle at 32% 70%, rgba(255,255,255,.06) 0 1.5px, transparent 2.5px),
            linear-gradient(135deg, {EVERGREEN} 0%, {EVERGREEN_DEEP} 100%);
          background-size: 120px 120px, 90px 90px, 70px 70px, 150px 150px, 100% 100%;}}
  .hero .title {{font: 600 1.85rem/1.1 {SERIF}; margin: .35rem 0 .3rem; color: {CREAM};}}
  .hero .sub {{font: 400 .95rem/1.4 {SANS}; color: rgba(250,246,239,.78);}}
  .hero::after {{content: ""; position: absolute; left: 1.4rem; right: 1.4rem; bottom: 0; height: 3px;
                 background: linear-gradient(90deg, {GOLD}, {CRANBERRY}); border-radius: 3px 3px 0 0;}}

  .note {{border-radius: 14px; padding: .9rem 1rem; margin: .4rem 0 1rem; background: {PAPER};
          border: 1px solid {LINE}; font: 400 .98rem/1.45 {SANS};}}
  .note b {{font-weight: 600;}}
  .note.green {{background: #EEF3EE; border-color: #D3E0D6;}}
  .note.gold {{background: #FBF3DF; border-color: #EEDDB0;}}

  .rank-row {{display: flex; align-items: baseline; gap: .8rem; padding: .7rem 0;
              border-bottom: 1px solid {LINE};}}
  .rank-row .pos {{font: 600 1.05rem {SERIF}; color: {GOLD}; min-width: 2.4rem;}}
  .rank-row .name {{font: 600 1.02rem {SANS}; flex: 1;}}
  .rank-row .by {{font: 400 .85rem {SANS}; color: {MUTED};}}
  .rank-row .val {{font: 600 1rem {SANS}; color: {INK};}}

  .stButton button[kind="primary"] {{background: {CRANBERRY}; border-color: {CRANBERRY};}}
  .stButton button:disabled {{opacity: .45;}}
  .stButton button {{font-weight: 600;}}
  [data-testid="stProgress"] > div > div > div {{background: {LINE};}}
</style>
"""


@st.cache_data(show_spinner=False, max_entries=400)
def thumb(photo: bytes, size: int = 360) -> bytes:
    """Square-cropped JPEG thumbnail."""
    from PIL import Image, ImageOps
    img = ImageOps.fit(Image.open(io.BytesIO(photo)).convert("RGB"), (size, size))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return buf.getvalue()


def data_uri(photo, size: int = 360) -> str:
    """Inline image for HTML cards; a soft placeholder when there is no photo."""
    import base64
    if photo is None:
        return ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1 1'>"
                "<rect width='1' height='1' fill='%23EFE7D8'/></svg>")
    return "data:image/jpeg;base64," + base64.b64encode(thumb(bytes(photo), size)).decode()


def ordinal(n: int) -> str:
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def apply_style() -> None:
    st.markdown(BASE_CSS, unsafe_allow_html=True)


def hero(eyebrow: str, title: str, sub: str = "") -> None:
    sub_html = f"<div class='sub'>{sub}</div>" if sub else ""
    st.markdown(f"<div class='hero'><div class='eyebrow'>{eyebrow}</div>"
                f"<div class='title'>{title}</div>{sub_html}</div>", unsafe_allow_html=True)


def note(html: str, tone: str = "") -> None:
    st.markdown(f"<div class='note {tone}'>{html}</div>", unsafe_allow_html=True)


def hide_chrome() -> None:
    """Kept for compatibility: applies the shared style."""
    apply_style()


def cookie_label(row) -> str:
    return str(row['name'])
