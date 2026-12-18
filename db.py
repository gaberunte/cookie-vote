"""Database layer for the cookie voting app.

Works with any SQLAlchemy URL:
  * Local / laptop:  sqlite:///cookies.db   (the default)
  * Cloud:           a Supabase Postgres connection string, set as
                     DATABASE_URL in Streamlit secrets.

Photos are stored in the database as small JPEGs, so there is no separate
file storage to set up.
"""

from __future__ import annotations

import io
import os
import random
import secrets as pysecrets
from datetime import datetime, timezone

import pandas as pd
import sqlalchemy as sa
import streamlit as st
from PIL import Image, ImageOps

try:  # iPhone photos
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

DEFAULT_CATEGORIES = [
    # name, award, weight
    ("Taste", "Best Taste", 2.0),
    ("Texture", "Best Bite", 1.0),
    ("Looks", "Prettiest Cookie", 1.0),
    ("Holiday spirit", "Most Festive", 1.0),
    ("Creativity", "Most Creative", 1.0),
]

DEFAULT_SETTINGS = {
    "event_name": "Holiday Cookie Exchange",
    "phase": "setup",  # setup | open | closed | revealed
    "live_mode": "live",  # live | suspense | replay
    "reveal_step": "0",
    "replay_started_at": "",
    "min_votes": "3",
    "app_url": "",
}

metadata = sa.MetaData()

settings_t = sa.Table(
    "settings", metadata,
    sa.Column("key", sa.String(64), primary_key=True),
    sa.Column("value", sa.Text, nullable=False),
)

cookies_t = sa.Table(
    "cookies", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("display_number", sa.Integer, nullable=False),
    sa.Column("name", sa.String(200), nullable=False),
    sa.Column("baker", sa.String(200), nullable=False),
    sa.Column("photo", sa.LargeBinary, nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

categories_t = sa.Table(
    "categories", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("name", sa.String(100), nullable=False),
    sa.Column("award", sa.String(100), nullable=False),
    sa.Column("weight", sa.Float, nullable=False, default=1.0),
    sa.Column("sort_order", sa.Integer, nullable=False, default=0),
)

guests_t = sa.Table(
    "guests", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("token", sa.String(64), nullable=False, unique=True),
    sa.Column("name", sa.String(100), nullable=False),
    sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
)

# Append-only: every tap adds a row; the latest row per
# (guest, cookie, category) is the one that counts. History powers Replay.
ratings_t = sa.Table(
    "ratings", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("guest_id", sa.Integer, nullable=False, index=True),
    sa.Column("cookie_id", sa.Integer, nullable=False),
    sa.Column("category_id", sa.Integer, nullable=False),
    sa.Column("score", sa.Integer, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

# "This is my cookie" checkbox.
skips_t = sa.Table(
    "skips", metadata,
    sa.Column("guest_id", sa.Integer, primary_key=True),
    sa.Column("cookie_id", sa.Integer, primary_key=True),
)


def now() -> datetime:
    return datetime.now(timezone.utc)


def _database_url() -> str:
    try:
        url = st.secrets.get("DATABASE_URL")
    except Exception:  # no secrets file
        url = None
    url = url or os.environ.get("DATABASE_URL") or "sqlite:///cookies.db"
    # Supabase gives postgres:// or postgresql:// URLs; use psycopg2 driver.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


@st.cache_resource
def engine() -> sa.Engine:
    url = _database_url()
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    eng = sa.create_engine(url, **kwargs)
    metadata.create_all(eng)
    with eng.begin() as c:
        existing = {r.key for r in c.execute(sa.select(settings_t.c.key))}
        for k, v in DEFAULT_SETTINGS.items():
            if k not in existing:
                c.execute(settings_t.insert().values(key=k, value=v))
        if c.execute(sa.select(sa.func.count()).select_from(categories_t)).scalar() == 0:
            for i, (name, award, w) in enumerate(DEFAULT_CATEGORIES):
                c.execute(categories_t.insert().values(name=name, award=award, weight=w, sort_order=i))
    return eng


# ---------------------------------------------------------------- settings

def get_settings() -> dict[str, str]:
    with engine().connect() as c:
        rows = c.execute(sa.select(settings_t)).all()
    out = dict(DEFAULT_SETTINGS)
    out.update({r.key: r.value for r in rows})
    return out


def set_setting(key: str, value) -> None:
    with engine().begin() as c:
        updated = c.execute(
            settings_t.update().where(settings_t.c.key == key).values(value=str(value))
        ).rowcount
        if not updated:
            c.execute(settings_t.insert().values(key=key, value=str(value)))


# ----------------------------------------------------------------- cookies

def resize_photo(raw: bytes, max_px: int = 900) -> bytes:
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img).convert("RGB")  # respect phone rotation
    img.thumbnail((max_px, max_px))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80, optimize=True)
    return buf.getvalue()


@st.cache_data(ttl=30, show_spinner=False)
def list_cookies() -> pd.DataFrame:
    """All cookies with photos. Cached because photos are the heavy part."""
    with engine().connect() as c:
        df = pd.read_sql(sa.select(cookies_t).order_by(cookies_t.c.display_number), c)
    return df


def clear_cookie_cache() -> None:
    list_cookies.clear()


def add_cookie(name: str, baker: str, photo: bytes | None) -> None:
    with engine().begin() as c:
        n = c.execute(sa.select(sa.func.coalesce(sa.func.max(cookies_t.c.display_number), 0))).scalar()
        c.execute(cookies_t.insert().values(
            display_number=n + 1, name=name, baker=baker,
            photo=resize_photo(photo) if photo else None, created_at=now(),
        ))
    clear_cookie_cache()


def update_cookie(cookie_id: int, name: str, baker: str, photo: bytes | None) -> None:
    values = {"name": name, "baker": baker}
    if photo:
        values["photo"] = resize_photo(photo)
    with engine().begin() as c:
        c.execute(cookies_t.update().where(cookies_t.c.id == cookie_id).values(**values))
    clear_cookie_cache()


def delete_cookie(cookie_id: int) -> None:
    with engine().begin() as c:
        c.execute(cookies_t.delete().where(cookies_t.c.id == cookie_id))
        c.execute(ratings_t.delete().where(ratings_t.c.cookie_id == cookie_id))
        c.execute(skips_t.delete().where(skips_t.c.cookie_id == cookie_id))
    renumber(shuffle=False)


def renumber(shuffle: bool) -> None:
    """Give cookies display numbers 1..N, optionally in random order."""
    with engine().begin() as c:
        ids = [r.id for r in c.execute(sa.select(cookies_t.c.id).order_by(cookies_t.c.display_number))]
        if shuffle:
            random.shuffle(ids)
        for i, cid in enumerate(ids, start=1):
            c.execute(cookies_t.update().where(cookies_t.c.id == cid).values(display_number=i))
    clear_cookie_cache()


# -------------------------------------------------------------- categories

@st.cache_data(ttl=30, show_spinner=False)
def list_categories() -> pd.DataFrame:
    with engine().connect() as c:
        return pd.read_sql(sa.select(categories_t).order_by(categories_t.c.sort_order, categories_t.c.id), c)


def save_categories(df: pd.DataFrame) -> None:
    """Replace categories with the edited table. Keeps ids for existing rows."""
    df = df.dropna(subset=["name"])
    df = df[df["name"].astype(str).str.strip() != ""]
    with engine().begin() as c:
        keep = set()
        for i, row in enumerate(df.itertuples(index=False)):
            values = {
                "name": str(row.name).strip(),
                "award": (str(row.award).strip() if isinstance(row.award, str) and row.award.strip()
                          else f"Best {str(row.name).strip()}"),
                "weight": float(row.weight) if pd.notna(row.weight) else 1.0,
                "sort_order": i,
            }
            if pd.notna(getattr(row, "id", None)):
                cid = int(row.id)
                c.execute(categories_t.update().where(categories_t.c.id == cid).values(**values))
            else:
                cid = c.execute(categories_t.insert().values(**values)).inserted_primary_key[0]
            keep.add(cid)
        all_ids = {r.id for r in c.execute(sa.select(categories_t.c.id))}
        for gone in all_ids - keep:
            c.execute(categories_t.delete().where(categories_t.c.id == gone))
            c.execute(ratings_t.delete().where(ratings_t.c.category_id == gone))
    list_categories.clear()


# ------------------------------------------------------------------ guests

def create_guest(name: str) -> str:
    token = pysecrets.token_urlsafe(9)
    with engine().begin() as c:
        c.execute(guests_t.insert().values(token=token, name=name.strip()[:100], joined_at=now()))
    return token


def get_guest(token: str):
    if not token:
        return None
    with engine().connect() as c:
        return c.execute(sa.select(guests_t).where(guests_t.c.token == token)).first()


def list_guests() -> pd.DataFrame:
    with engine().connect() as c:
        return pd.read_sql(sa.select(guests_t.c.id, guests_t.c.name, guests_t.c.joined_at), c)


# ----------------------------------------------------------------- ratings

def add_rating(guest_id: int, cookie_id: int, category_id: int, score: int) -> None:
    with engine().begin() as c:
        c.execute(ratings_t.insert().values(
            guest_id=guest_id, cookie_id=cookie_id, category_id=category_id,
            score=int(score), created_at=now(),
        ))


def guest_ratings(guest_id: int) -> dict[tuple[int, int], int]:
    """Latest score per (cookie_id, category_id) for one guest."""
    with engine().connect() as c:
        rows = c.execute(
            sa.select(ratings_t.c.cookie_id, ratings_t.c.category_id, ratings_t.c.score)
            .where(ratings_t.c.guest_id == guest_id).order_by(ratings_t.c.id)
        ).all()
    return {(r.cookie_id, r.category_id): r.score for r in rows}


def guest_skips(guest_id: int) -> set[int]:
    with engine().connect() as c:
        return {r.cookie_id for r in c.execute(sa.select(skips_t.c.cookie_id).where(skips_t.c.guest_id == guest_id))}


def set_skip(guest_id: int, cookie_id: int, skip: bool) -> None:
    with engine().begin() as c:
        c.execute(skips_t.delete().where((skips_t.c.guest_id == guest_id) & (skips_t.c.cookie_id == cookie_id)))
        if skip:
            c.execute(skips_t.insert().values(guest_id=guest_id, cookie_id=cookie_id))


def all_skips() -> pd.DataFrame:
    with engine().connect() as c:
        return pd.read_sql(sa.select(skips_t), c)


def all_ratings() -> pd.DataFrame:
    """Every rating event (history), excluding cookies a guest marked as their own."""
    with engine().connect() as c:
        r = pd.read_sql(sa.select(ratings_t).order_by(ratings_t.c.id), c)
        s = pd.read_sql(sa.select(skips_t), c)
    if not s.empty and not r.empty:
        r = r.merge(s.assign(_skip=True), on=["guest_id", "cookie_id"], how="left")
        r = r[r["_skip"].isna()].drop(columns="_skip")
    if not r.empty:
        r["created_at"] = pd.to_datetime(r["created_at"], utc=True)
    return r


def reset_votes() -> None:
    with engine().begin() as c:
        c.execute(ratings_t.delete())
        c.execute(skips_t.delete())
        c.execute(guests_t.delete())
    set_setting("reveal_step", 0)
    set_setting("replay_started_at", "")
