"""Search Console -> CSV for Power BI, via the Search Analytics API.

Uses YOUR Google login (OAuth), so you only need access to the property,
not Owner rights and not a Google Cloud billing account.

One-time setup:
  1. console.cloud.google.com -> new project -> enable "Google Search Console API"
  2. Credentials -> Create OAuth client ID -> Desktop app -> download as credentials.json (next to this file)
  3. pip install google-api-python-client google-auth-oauthlib pandas
Run:  python pull_gsc.py     (first run opens a browser to sign in; token.json is cached)
Env:  GSC_SITE_URL (default sc-domain:moremagazine.org), GSC_DAYS (default 90)
"""
import os
import pathlib
import re
from datetime import date, timedelta
from urllib.parse import urlparse

import pandas as pd
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]
SITE_URL = os.environ.get("GSC_SITE_URL", "sc-domain:moremagazine.org")
DAYS = int(os.environ.get("GSC_DAYS", "90"))
BRAND_REGEX = re.compile(r"\bmore\s*mag(azine)?\b", re.I)  # "more mag", "more magazine", "moremag"
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "data"
OUT.mkdir(exist_ok=True)


def get_service():
    creds = None
    token = HERE / "token.json"
    if token.exists():
        creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(HERE / "credentials.json"), SCOPES)
            creds = flow.run_local_server(port=0)
        token.write_text(creds.to_json())
    return build("searchconsole", "v1", credentials=creds)


def query(service, dimensions, start, end):
    rows, start_row, page = [], 0, 25000
    while True:
        body = {
            "startDate": start,
            "endDate": end,
            "dimensions": dimensions,
            "rowLimit": page,
            "startRow": start_row,
        }
        resp = service.searchanalytics().query(siteUrl=SITE_URL, body=body).execute()
        batch = resp.get("rows", [])
        rows += batch
        if len(batch) < page:
            return rows
        start_row += page


def to_frame(rows, dimensions):
    df = pd.DataFrame(
        [dict(zip(dimensions, r["keys"]), clicks=r["clicks"], impressions=r["impressions"], position=r["position"]) for r in rows]
    )
    if df.empty:
        return df
    df["ctr"] = df["clicks"] / df["impressions"]
    if "page" in df:
        df["page_path"] = df["page"].map(lambda u: urlparse(u).path.rstrip("/").lower() or "/")
        df["slug"] = df["page_path"].map(lambda p: p.rsplit("/", 1)[-1])
    return df


def main():
    service = get_service()
    end = (date.today() - timedelta(days=2)).isoformat()  # latest days are incomplete
    start = (date.today() - timedelta(days=DAYS)).isoformat()

    pages = to_frame(query(service, ["date", "page"], start, end), ["date", "page"])
    queries = to_frame(query(service, ["date", "page", "query"], start, end), ["date", "page", "query"])
    if not queries.empty:
        queries["is_branded"] = queries["query"].map(lambda q: bool(BRAND_REGEX.search(q)))

    pages.to_csv(OUT / "gsc_pages_daily.csv", index=False)
    queries.to_csv(OUT / "gsc_queries.csv", index=False)

    print(f"{start} -> {end}")
    print(f"page-level   clicks={pages['clicks'].sum():.0f}  impressions={pages['impressions'].sum():.0f}")
    if not queries.empty:
        print(f"query-level  clicks={queries['clicks'].sum():.0f}  impressions={queries['impressions'].sum():.0f}"
              "  (lower is normal: Google withholds anonymized queries)")
        branded = queries.loc[queries["is_branded"], "clicks"].sum() / max(queries["clicks"].sum(), 1)
        print(f"branded share of query-level clicks: {branded:.0%}")


if __name__ == "__main__":
    main()
