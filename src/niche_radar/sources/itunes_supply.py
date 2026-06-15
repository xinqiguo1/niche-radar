"""Supply source: iTunes Search probe per demand phrase.

Ported from the original ``collectors/supply.py``. For each candidate phrase it queries
the iTunes Search API and quantifies how strong the existing supply is (0–1). Weak supply
under strong demand = a gap.

This is the graceful-degradation poster child: ``itunes.apple.com`` is intermittently
SNI-blocked on some networks, so ``preflight`` probes once and the source self-skips with
a reason rather than burning retries on every phrase. Writes are incremental and resume
across runs (already-probed phrases are skipped).
"""
from __future__ import annotations

import datetime

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from .base import CollectStatus, SourceResult

SEARCH_URL = "https://itunes.apple.com/search"


def supply_metrics(top: list[dict]) -> dict:
    """Four supply-quality components, each 25%. Missing supply -> weak/neutral values."""
    if not top:
        return {"avg_rating": None, "median_rating_count": 0,
                "freshest_days": None, "local_lang_share": 0.0, "supply_quality": 0.0}
    rated = [a["rating"] for a in top if a["rating"]]
    counts = sorted(a["rating_count"] or 0 for a in top)
    staleness = [a["days_since_update"] for a in top if a["days_since_update"] is not None]
    avg_rating = sum(rated) / len(rated) if rated else None
    median_count = counts[len(counts) // 2]
    freshest = min(staleness) if staleness else None
    local_share = sum(a["has_local_lang"] for a in top) / len(top)
    # High rating + many ratings + fresh updates + good localization -> strong supply.
    q_rating = (avg_rating or 0) / 5
    q_count = min(median_count / 1000, 1.0)
    q_fresh = 1.0 - min((freshest if freshest is not None else 9999) / 365, 1.0)
    quality = 0.25 * q_rating + 0.25 * q_count + 0.25 * q_fresh + 0.25 * local_share
    return {"avg_rating": avg_rating, "median_rating_count": median_count,
            "freshest_days": freshest, "local_lang_share": round(local_share, 2),
            "supply_quality": round(quality, 3)}


def probe(http: HttpClient, phrase: str, market: Market, limit: int = 10) -> "dict | None":
    data = http.get_json(SEARCH_URL, {
        "term": phrase, "country": market.store_country, "entity": "software", "limit": limit,
    })
    if data is None:
        return None
    results = data.get("results", [])
    now = datetime.datetime.now(datetime.timezone.utc)
    lang2 = market.lang.upper()[:2]
    top = []
    for r in results:
        updated = r.get("currentVersionReleaseDate") or r.get("releaseDate")
        days_stale = None
        if updated:
            try:
                dt = datetime.datetime.fromisoformat(updated.replace("Z", "+00:00"))
                days_stale = (now - dt).days
            except ValueError:
                pass
        top.append({
            "app_id": r.get("trackId"), "name": r.get("trackName"),
            "rating": r.get("averageUserRating"), "rating_count": r.get("userRatingCount"),
            "price": r.get("price"), "days_since_update": days_stale,
            "has_local_lang": lang2 in (r.get("languageCodesISO2A") or []),
            "genres": r.get("genres"),
        })
    return {"market": market.cc, "phrase": phrase,
            "result_count": data.get("resultCount", 0), "top": top, **supply_metrics(top)}


class ItunesSupply:
    name = "itunes_supply"
    kind = "supply"
    requires = ("google_suggest",)

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        if probe(http, "__preflight__", market, limit=1) is None:
            return "itunes.apple.com unreachable (SNI block?) — supply skipped, rerun later"
        return None

    def collect(self, market: Market, ws: Workspace, http: HttpClient,
                *, max_phrases: int = 300, day: "str | None" = None, **_) -> SourceResult:
        reason = self.preflight(market, http)
        if reason:
            return SourceResult(self.name, market.cc, CollectStatus.SKIPPED, reason=reason)

        sugg = ws.read(market.cc, "suggest", day)
        if not sugg:
            return SourceResult(
                self.name, market.cc, CollectStatus.SKIPPED,
                reason="no suggest data — run google_suggest first",
            )
        # Dedupe, keep order; suggest rank ~ search volume, so probe high-rank first.
        phrases = list(dict.fromkeys(
            r["phrase"] for r in sorted(sugg, key=lambda r: r["rank"])
        ))[:max_phrases]
        done = {r["phrase"] for r in ws.read(market.cc, "supply", day)}  # resume
        todo = [p for p in phrases if p not in done]

        recs = []
        for phrase in todo:
            rec = probe(http, phrase, market)
            if rec:
                ws.write(market.cc, "supply", [rec], day)
                recs.append(rec)
        status = CollectStatus.OK if recs else CollectStatus.PARTIAL
        return SourceResult(self.name, market.cc, status, count=len(recs), records=recs)
