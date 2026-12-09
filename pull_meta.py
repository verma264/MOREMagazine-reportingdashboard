"""Instagram (Meta Graph API) -> CSV for Power BI.

Needs a Business/Creator Instagram account linked to a Facebook Page, and an access token with
instagram_basic + instagram_manage_insights (+ pages_show_list). Facebook-Login token, graph.facebook.com.

Env (put in a .env you never commit, or export in your shell):
  META_ACCESS_TOKEN   required
  IG_USER_ID          required (the Instagram *business account* ID, not the username)
  META_API_VERSION    default v26.0
  MAX_POSTS           default 200
Optional: raw/post_slug_map.csv with columns media_id,slug to link posts to articles.
Run: pip install requests pandas ; python pull_meta.py
"""
import os
import pathlib
import time
from datetime import date

import pandas as pd
import requests

API = os.environ.get("META_API_VERSION", "v26.0")
BASE = f"https://graph.facebook.com/{API}"
MAX_POSTS = int(os.environ.get("MAX_POSTS", "200"))
METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions"]
RATE_LIMIT_CODES = {4, 17, 32, 613}
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE.parent / "data"
RAW = HERE.parent / "raw"
DATA.mkdir(exist_ok=True)

FORMAT_MAP = {"REELS": "Reel", "CAROUSEL_ALBUM": "Carousel", "IMAGE": "Static", "VIDEO": "Video"}


class MetaError(Exception):
    pass


def get(path_or_url, params=None, retries=3):
    url = path_or_url if path_or_url.startswith("http") else f"{BASE}/{path_or_url}"
    params = dict(params or {})
    if not path_or_url.startswith("http"):
        params["access_token"] = os.environ["META_ACCESS_TOKEN"]
    for attempt in range(retries + 1):
        resp = requests.get(url, params=params, timeout=60)
        body = resp.json()
        err = body.get("error")
        if not err:
            return body
        if (err.get("code") in RATE_LIMIT_CODES or resp.status_code >= 500) and attempt < retries:
            time.sleep(30 * (attempt + 1))
            continue
        raise MetaError(f"{err.get('code')}: {err.get('message')}")


def parse_insights(body):
    out = {}
    for item in body.get("data", []):
        if item.get("values"):
            out[item["name"]] = item["values"][0].get("value")
        elif item.get("total_value"):
            out[item["name"]] = item["total_value"].get("value")
    return out


def media_insights(media_id):
    """One call for all metrics; if any metric is unsupported for this media type
    the API rejects the whole request, so fall back to one metric at a time."""
    try:
        return parse_insights(get(f"{media_id}/insights", {"metric": ",".join(METRICS)}))
    except MetaError:
        out = {}
        for m in METRICS:
            try:
                out.update(parse_insights(get(f"{media_id}/insights", {"metric": m})))
            except MetaError:
                pass
        return out


def list_media(ig_id):
    fields = "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count"
    body = get(f"{ig_id}/media", {"fields": fields, "limit": 50})
    items = []
    while True:
        items += body.get("data", [])
        nxt = body.get("paging", {}).get("next")
        if not nxt or len(items) >= MAX_POSTS:
            return items[:MAX_POSTS]
        body = get(nxt)


def build_rows(ig_id):
    rows = []
    for m in list_media(ig_id):
        ins = media_insights(m["id"])
        likes = ins.get("likes", m.get("like_count"))
        comments = ins.get("comments", m.get("comments_count"))
        row = {
            "media_id": m["id"],
            "posted_at": m.get("timestamp"),
            "format": FORMAT_MAP.get(m.get("media_product_type") if m.get("media_product_type") == "REELS" else m.get("media_type"), m.get("media_type")),
            "permalink": m.get("permalink"),
            "caption_short": (m.get("caption") or "")[:100],
            "likes": likes, "comments": comments,
            "shares": ins.get("shares"), "saves": ins.get("saved"),
            "views": ins.get("views"), "reach": ins.get("reach"),
            "total_interactions": ins.get("total_interactions"),
        }
        rows.append(row)
    return rows


def finish(df):
    if df.empty:
        return df
    df["post_date"] = pd.to_datetime(df["posted_at"], utc=True).dt.date
    engage = df[["likes", "comments", "saves", "shares"]].fillna(0).sum(axis=1)
    df["engagement_rate"] = (engage / df["reach"]).where(df["reach"] > 0)
    slug_map = RAW / "post_slug_map.csv"
    if slug_map.exists():
        df = df.merge(pd.read_csv(slug_map, dtype=str), on="media_id", how="left").rename(columns={"slug": "linked_slug"})
    else:
        df["linked_slug"] = None
    return df


def snapshot_followers(ig_id):
    body = get(ig_id, {"fields": "username,followers_count,media_count"})
    path = DATA / "ig_followers_snapshots.csv"
    today = date.today().isoformat()
    new = pd.DataFrame([{"snapshot_date": today, "followers": body.get("followers_count"), "media_count": body.get("media_count")}])
    if path.exists():
        old = pd.read_csv(path, dtype=str)
        old = old[old["snapshot_date"] != today]
        new = pd.concat([old, new.astype(str)], ignore_index=True)
    new.to_csv(path, index=False)


def main():
    ig_id = os.environ["IG_USER_ID"]
    df = finish(pd.DataFrame(build_rows(ig_id)))
    df.to_csv(DATA / "ig_media.csv", index=False)
    snapshot_followers(ig_id)
    print(f"{len(df)} posts -> data/ig_media.csv  (insights can lag up to 48h; empty cells mean the API returned nothing)")


if __name__ == "__main__":
    main()
