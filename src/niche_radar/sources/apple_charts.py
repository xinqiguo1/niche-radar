"""Supply source: App Store top charts.

Ported from ``collectors/charts.py``. Two feeds:
- all-genre: Apple Marketing Tools RSS (modern, stable).
- per-genre: the legacy iTunes ``genre=`` RSS, with genre IDs from ``_genres.toml``.

Feeds the review sources (reviews/apple_reviews read chart app ids/names) and the
cross-country chart diff analysis.
"""
from __future__ import annotations

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from .base import CollectStatus, SourceResult

MT_URL = "https://rss.marketingtools.apple.com/api/v2/{cc}/apps/{feed}/{n}/apps.json"
LEGACY_URL = "https://itunes.apple.com/{cc}/rss/{feed}/limit={n}/genre={genre}/json"


def fetch_overall(http: HttpClient, cc: str, feed: str, n: int) -> list[dict]:
    data = http.get_json(MT_URL.format(cc=cc, feed=feed, n=n))
    results = (data or {}).get("feed", {}).get("results", [])
    return [{
        "market": cc, "chart": feed, "genre": "all", "pos": i + 1,
        "app_id": r.get("id"), "name": r.get("name"), "artist": r.get("artistName"),
        "release_date": r.get("releaseDate"),
        "genres": [g.get("name") for g in r.get("genres", [])],
    } for i, r in enumerate(results)]


def fetch_genre(http: HttpClient, cc: str, feed: str, genre_id: str,
                genre_name: str, n: int) -> list[dict]:
    data = http.get_json(LEGACY_URL.format(cc=cc, feed=feed, n=n, genre=genre_id))
    entries = (data or {}).get("feed", {}).get("entry", [])
    if isinstance(entries, dict):  # a single result is not wrapped in a list
        entries = [entries]
    recs = []
    for i, e in enumerate(entries):
        price = e.get("im:price", {}).get("attributes", {})
        recs.append({
            "market": cc, "chart": feed, "genre": genre_name, "pos": i + 1,
            "app_id": e.get("id", {}).get("attributes", {}).get("im:id"),
            "name": e.get("im:name", {}).get("label"),
            "artist": e.get("im:artist", {}).get("label"),
            "price": price.get("amount"), "currency": price.get("currency"),
        })
    return recs


class AppleCharts:
    name = "apple_charts"
    kind = "supply"
    requires: tuple = ()

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        return None  # marketingtools RSS is reliable; legacy genre feed degrades to empty

    def collect(self, market: Market, ws: Workspace, http: HttpClient,
                *, top: int = 100, skip_genres: bool = False,
                genres: "dict | None" = None, day: "str | None" = None, **_) -> SourceResult:
        cc = market.store_country
        recs: list[dict] = []
        for feed in ("top-free", "top-paid"):
            recs += fetch_overall(http, cc, feed, top)
        if not skip_genres and genres:
            for gid, gname in genres.items():
                for feed in ("topfreeapplications", "toppaidapplications"):
                    recs += fetch_genre(http, cc, feed, gid, gname, min(top, 100))
        # Tag each record with the market code (not just storefront) for downstream joins.
        for r in recs:
            r["market"] = market.cc
        ws.write(market.cc, "charts", recs, day)
        status = CollectStatus.OK if recs else CollectStatus.EMPTY
        return SourceResult(self.name, market.cc, status, count=len(recs), records=recs)
