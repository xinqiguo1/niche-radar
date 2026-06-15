"""Hybrid source: App Store product-page reviews + rating histogram.

Ported from ``collectors/apple_reviews.py``. The review RSS / WebObjects endpoints are
dead and the paging amp-api is SNI-blocked on some networks; what still works is the
``serialized-server-data`` JSON embedded in the ``?see-all=reviews`` product page: ~10
curated reviews + the full [5★..1★] histogram. The histogram yields ``low_star_share`` —
the signal that exposes "high average but 1★ pile-up" bloated competitors.

``scrape_app`` is kept importable: the rivals analysis (M3) reuses it.
"""
from __future__ import annotations

import html
import json
import re

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from .base import CollectStatus, SourceResult

PAGE_URL = "https://apps.apple.com/{cc}/app/id{app_id}?see-all=reviews"
DATA_RE = re.compile(
    r'<script type="application/json" id="serialized-server-data">(.*?)</script>', re.S)


def scrape_app(http: HttpClient, cc: str, app_id: str) -> "dict | None":
    src = http.get_text(PAGE_URL.format(cc=cc, app_id=app_id))
    if not src:
        return None
    m = DATA_RE.search(src)
    if not m:
        return None
    try:
        data = json.loads(html.unescape(m.group(1)))
    except ValueError:
        return None

    reviews, histogram, total, avg = [], None, None, None
    for page in data.get("data", []):
        sm = page.get("data", {}).get("shelfMapping", {})
        for item in sm.get("allProductReviews", {}).get("items", []):
            r = item.get("review", {})
            reviews.append({
                "rating": r.get("rating"),
                "title": r.get("title"),
                "body": r.get("contents") if isinstance(r.get("contents"), str) else None,
                "date": r.get("dateText") or r.get("date"),
            })
        for item in sm.get("productRatings", {}).get("items", []):
            histogram = item.get("ratingCounts")  # [5★,4★,3★,2★,1★]
            total = item.get("totalNumberOfRatings")
            avg = item.get("ratingAverage")
    if not reviews and histogram is None:
        return None
    low_star_share = None
    if histogram and total:
        low_star_share = round((histogram[3] + histogram[4]) / total, 4)
    return {
        "market": cc, "app_id": app_id,
        "rating_avg": avg, "rating_total": total,
        "histogram_5to1": histogram, "low_star_share": low_star_share,
        "reviews": reviews,
    }


def _paid_chart_ids(ws: Workspace, market: Market, top_n: int, day) -> list[str]:
    charts = ws.read(market.cc, "charts", day)
    paid = [r for r in charts if "paid" in (r.get("chart") or "")]
    return list(dict.fromkeys(str(r["app_id"]) for r in paid if r.get("app_id")))[:top_n]


class AppleReviews:
    name = "apple_reviews"
    kind = "hybrid"
    requires = ("apple_charts",)

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        if http.get_text(PAGE_URL.format(cc=market.store_country, app_id="284882215")) is None:
            return "apps.apple.com unreachable (SNI block?) — apple_reviews skipped"
        return None

    def collect(self, market: Market, ws: Workspace, http: HttpClient,
                *, top_n: int = 20, app_ids: "list[str] | None" = None,
                day: "str | None" = None, **_) -> SourceResult:
        reason = self.preflight(market, http)
        if reason:
            return SourceResult(self.name, market.cc, CollectStatus.SKIPPED, reason=reason)
        ids = app_ids or _paid_chart_ids(ws, market, top_n, day)
        if not ids:
            return SourceResult(self.name, market.cc, CollectStatus.SKIPPED,
                                reason="no chart app ids — run apple_charts first")
        done = {r["app_id"] for r in ws.read(market.cc, "apple_reviews", day)}
        recs = []
        for app_id in (i for i in ids if i not in done):
            rec = scrape_app(http, market.store_country, app_id)
            if rec:
                rec["market"] = market.cc
                ws.write(market.cc, "apple_reviews", [rec], day)
                recs.append(rec)
        status = CollectStatus.OK if recs else CollectStatus.PARTIAL
        return SourceResult(self.name, market.cc, status, count=len(recs), records=recs)
