"""Demand source: low-star Google Play reviews (unmet needs).

Ported from ``collectors/reviews.py``. Apple's review endpoints are dead, so review TEXT
comes from Google Play: take iOS chart app names, find the same/similar app on Play, pull
its 1–2★ reviews. Complaints generalize across platforms; iOS supply weakness is still
quantified by itunes_supply.

``google-play-scraper`` is an OPTIONAL dependency (``pip install niche-radar[play]``) — it
is the heaviest/most fragile dep and hits a GDPR consent wall in EU storefronts. Import is
lazy; a missing install yields a clean SKIPPED with an install hint, and EU walls yield
PARTIAL rather than a crash.
"""
from __future__ import annotations

import time

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from .base import CollectStatus, SourceResult


def _load_gps():
    """Lazy import so the core package works without google-play-scraper."""
    from google_play_scraper import Sort, reviews, search  # noqa: PLC0415
    return Sort, reviews, search


def _chart_app_names(ws: Workspace, market: Market, top_n: int, day) -> list[str]:
    charts = ws.read(market.cc, "charts", day)
    paid = [r for r in charts if "paid" in (r.get("chart") or "")]
    return list(dict.fromkeys(r["name"] for r in paid if r.get("name")))[:top_n]


class PlayReviews:
    name = "play_reviews"
    kind = "demand"
    requires = ("apple_charts",)

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        try:
            _load_gps()
        except ImportError:
            return "google-play-scraper not installed — run: pip install 'niche-radar[play]'"
        return None

    def collect(self, market: Market, ws: Workspace, http: HttpClient,
                *, top_n: int = 20, per_app: int = 200, max_stars: int = 2,
                queries: "list[str] | None" = None, day: "str | None" = None,
                **_) -> SourceResult:
        try:
            Sort, gp_reviews, gp_search = _load_gps()
        except ImportError:
            return SourceResult(
                self.name, market.cc, CollectStatus.SKIPPED,
                reason="google-play-scraper not installed — pip install 'niche-radar[play]'",
            )

        names = queries or _chart_app_names(ws, market, top_n, day)
        if not names:
            return SourceResult(self.name, market.cc, CollectStatus.SKIPPED,
                                reason="no chart app names — run apple_charts first")

        cc, lang = market.store_country, market.lang
        recs: list[dict] = []
        walls = 0
        for q in names:
            try:
                hits = gp_search(q, country=cc, lang=lang, n_hits=2)
            except Exception:  # GDPR consent wall (EU) or transient — count and move on
                walls += 1
                continue
            for hit in hits:
                try:
                    revs, _ = gp_reviews(hit["appId"], country=cc, lang=lang,
                                         sort=Sort.NEWEST, count=per_app)
                except Exception:
                    continue
                for r in revs:
                    if r["score"] > max_stars:
                        continue
                    recs.append({
                        "market": market.cc, "source_query": q,
                        "play_app_id": hit["appId"], "play_app_title": hit["title"],
                        "stars": r["score"], "body": r["content"],
                        "thumbs_up": r["thumbsUpCount"],
                        "at": r["at"].isoformat() if r.get("at") else None,
                    })
                time.sleep(1.0)
        if recs:
            ws.write(market.cc, "reviews", recs, day)

        if walls and not recs:
            return SourceResult(
                self.name, market.cc, CollectStatus.SKIPPED,
                reason=f"Google Play GDPR wall ({walls}/{len(names)} queries) — EU uses iOS reviews",
            )
        status = CollectStatus.OK if recs else CollectStatus.EMPTY
        if walls:
            status = CollectStatus.PARTIAL
        return SourceResult(self.name, market.cc, status, count=len(recs),
                            reason=(f"{walls} GDPR walls" if walls else ""), records=recs)
