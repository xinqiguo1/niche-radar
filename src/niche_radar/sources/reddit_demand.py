"""Demand source: Reddit "is there an app that…" posts (RSS).

Ported from ``collectors/reddit.py``. Reddit JSON endpoints 403 scripts; only RSS/Atom
is allowed, and it 429s on bursts (HttpClient throttles www.reddit.com to 7s + long
backoff). This is an English, global signal — it is ``scope="global"`` and writes to the
``global`` partition once, not per market. Small-language markets stay on autocomplete.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from .base import CollectStatus, SourceResult

NS = {"a": "http://www.w3.org/2005/Atom"}
TAG_RE = re.compile(r"<[^>]+>")

NEED_QUERIES = [
    '"is there an app that"',
    '"looking for an app"',
    '"why is there no app"',
    '"app that can"',
    '"wish there was an app"',
]
NEED_SUBS = [
    "AppIdeas", "SomebodyMakeThis", "Lightbulb",
    "iosapps", "androidapps", "ProductivityApps",
]
SEARCH_URL = "https://www.reddit.com/search.rss"
SUB_URL = "https://www.reddit.com/r/{sub}/new.rss"


def parse_feed(xml_text: str, source: str) -> list[dict]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    recs = []
    for e in root.findall("a:entry", NS):
        content = e.find("a:content", NS)
        body = TAG_RE.sub(" ", content.text or "") if content is not None else ""
        cat = e.find("a:category", NS)
        if cat is None:  # search mixes in "community" entries with no category — not posts
            continue
        link = e.find("a:link", NS)
        idel = e.find("a:id", NS)
        recs.append({
            "source": source,
            "id": (idel.text or "").strip() if idel is not None else "",
            "subreddit": cat.get("term"),
            "title": (e.find("a:title", NS).text or "").strip(),
            "body": " ".join(body.split())[:2000],
            "url": link.get("href") if link is not None else None,
            "published": getattr(e.find("a:published", NS), "text", None),
        })
    return recs


class RedditDemand:
    name = "reddit_demand"
    kind = "demand"
    scope = "global"
    requires: tuple = ()

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        return None

    def collect(self, market: Market, ws: Workspace, http: HttpClient,
                *, queries: "list[str] | None" = None, subs: "list[str] | None" = None,
                sort: str = "new", day: "str | None" = None, **_) -> SourceResult:
        queries = queries or NEED_QUERIES
        subs = subs or NEED_SUBS
        seen = {r["id"] for r in ws.read("global", "reddit", day)}
        fresh: list[dict] = []

        def take(recs):
            for r in recs:
                if r["id"] and r["id"] not in seen:
                    seen.add(r["id"])
                    fresh.append(r)

        for q in queries:
            take(parse_feed(http.get_text(SEARCH_URL, {"q": q, "sort": sort}) or "",
                            f"search:{q}"))
        for sub in subs:
            take(parse_feed(http.get_text(SUB_URL.format(sub=sub)) or "", f"r/{sub}"))

        if fresh:
            ws.write("global", "reddit", fresh, day)
        status = CollectStatus.OK if fresh else CollectStatus.EMPTY
        return SourceResult(self.name, "global", status, count=len(fresh), records=fresh)
