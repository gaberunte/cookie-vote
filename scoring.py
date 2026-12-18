"""Turns raw rating events into standings. Pure pandas, no Streamlit."""

from __future__ import annotations

import pandas as pd

KEY = ["guest_id", "cookie_id", "category_id"]


def latest(ratings: pd.DataFrame) -> pd.DataFrame:
    """Keep only each guest's most recent score per cookie and category."""
    if ratings.empty:
        return ratings
    return ratings.sort_values("id").drop_duplicates(subset=KEY, keep="last")


def standings(cookies: pd.DataFrame, categories: pd.DataFrame, ratings: pd.DataFrame,
              min_votes: int = 0) -> pd.DataFrame:
    """One row per cookie: overall score, voter count, and per-category averages.

    Overall = weighted average of the category averages (Taste counts double by
    default). A cookie is `eligible` once `min_votes` different guests rated it.
    Sorted best first; ties broken by number of voters.
    """
    base = cookies[["id", "display_number", "name", "baker"]].rename(columns={"id": "cookie_id"}).copy()
    cat_ids = list(categories["id"])
    lat = latest(ratings)
    if not lat.empty:
        lat = lat[lat["category_id"].isin(cat_ids) & lat["cookie_id"].isin(base["cookie_id"])]

    if lat.empty:
        for cid in cat_ids:
            base[f"cat_{cid}"] = float("nan")
        base["voters"] = 0
        base["overall"] = float("nan")
    else:
        avg = lat.pivot_table(index="cookie_id", columns="category_id", values="score", aggfunc="mean")
        avg = avg.reindex(columns=cat_ids)
        weights = categories.set_index("id")["weight"].reindex(cat_ids).fillna(1.0)
        has = avg.notna()
        overall = (avg.fillna(0) * weights).sum(axis=1) / (has * weights).sum(axis=1).replace(0, float("nan"))
        voters = lat.groupby("cookie_id")["guest_id"].nunique()
        avg.columns = [f"cat_{c}" for c in avg.columns]
        base = base.merge(avg, left_on="cookie_id", right_index=True, how="left")
        base["voters"] = base["cookie_id"].map(voters).fillna(0).astype(int)
        base["overall"] = base["cookie_id"].map(overall)

    base["eligible"] = base["voters"] >= max(min_votes, 1)
    base = base.sort_values(["eligible", "overall", "voters"], ascending=[False, False, False], na_position="last")
    base["rank"] = range(1, len(base) + 1)
    return base.reset_index(drop=True)


def category_winners(st_df: pd.DataFrame, categories: pd.DataFrame, top: int = 3) -> list[dict]:
    """For each category (in order), the top cookies by that category's average."""
    out = []
    elig = st_df[st_df["eligible"]]
    for cat in categories.itertuples():
        col = f"cat_{cat.id}"
        if col not in elig:
            ranked = elig.iloc[0:0]
        else:
            ranked = elig.dropna(subset=[col]).sort_values([col, "voters"], ascending=[False, False]).head(top)
        out.append({"category": cat.name, "award": cat.award, "col": col, "ranked": ranked})
    return out


def replay_frames(cookies: pd.DataFrame, categories: pd.DataFrame, ratings: pd.DataFrame,
                  steps: int = 40) -> pd.DataFrame:
    """Overall score of every cookie at `steps` moments across the night.

    Returns long data: frame, time, display_number, label, overall.
    """
    if ratings.empty:
        return pd.DataFrame(columns=["frame", "time", "display_number", "label", "overall"])
    t0, t1 = ratings["created_at"].min(), ratings["created_at"].max()
    times = pd.date_range(t0, t1, periods=max(steps, 2))
    rows = []
    for i, t in enumerate(times):
        s = standings(cookies, categories, ratings[ratings["created_at"] <= t])
        for r in s.itertuples():
            if pd.notna(r.overall):
                rows.append({"frame": i, "time": t, "display_number": r.display_number,
                             "label": r.name, "overall": r.overall})
    return pd.DataFrame(rows)
