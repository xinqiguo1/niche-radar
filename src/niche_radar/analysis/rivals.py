"""Competitor deep-dive: triangulate the true rival set for a set of queries.

Queries are always caller-supplied (CLI ``--queries`` or your own code) — the tool ships
no built-in topics of its own.

Given several precise queries, it unions the iTunes Search results into a deduped rival
set with full profiles (rating, rating volume, price, update recency, language coverage),
then pulls 1–2★ review pain points for the top rivals by rating volume (via the
``apple_reviews`` source's ``scrape_app``).
"""
from __future__ import annotations

import datetime
import json
import re

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from ..sources.apple_reviews import scrape_app

SEARCH_URL = "https://itunes.apple.com/search"


def profile(r: dict, lang: str) -> dict:
    updated = r.get("currentVersionReleaseDate") or r.get("releaseDate")
    days = None
    if updated:
        try:
            dt = datetime.datetime.fromisoformat(updated.replace("Z", "+00:00"))
            days = (datetime.datetime.now(datetime.timezone.utc) - dt).days
        except ValueError:
            pass
    langs = r.get("languageCodesISO2A") or []
    return {
        "app_id": r.get("trackId"), "name": r.get("trackName"),
        "seller": r.get("sellerName"),
        "rating": r.get("averageUserRating"), "rating_count": r.get("userRatingCount"),
        "price": r.get("price"), "currency": r.get("currency"),
        "days_since_update": days,
        "n_languages": len(langs),
        "has_local_lang": lang.upper()[:2] in langs,
        "genres": r.get("genres"),
        "desc_snippet": (r.get("description") or "")[:160],
    }


def dig(http: HttpClient, market: Market, queries: list[str], *,
        fetch_reviews: bool = True, limit: int = 12, top_reviews: int = 6) -> dict:
    cc, lang = market.store_country, market.lang
    seen: dict[int, dict] = {}
    for q in queries:
        d = http.get_json(SEARCH_URL,
                          {"term": q, "country": cc, "entity": "software", "limit": limit})
        for r in (d or {}).get("results", []):
            tid = r.get("trackId")
            if tid and tid not in seen:
                seen[tid] = profile(r, lang)
    rivals = sorted(seen.values(), key=lambda r: -(r["rating_count"] or 0))

    if fetch_reviews:
        for rv in rivals[:top_reviews]:
            rec = scrape_app(http, cc, str(rv["app_id"]))
            if rec:
                rv["histogram_5to1"] = rec.get("histogram_5to1")
                rv["low_star_share"] = rec.get("low_star_share")
                rv["low_star_reviews"] = [
                    {"rating": x["rating"], "body": (x["body"] or "")[:180]}
                    for x in rec.get("reviews", []) if (x.get("rating") or 5) <= 2][:5]
    return {"market": market.cc, "queries": queries, "n_rivals": len(rivals),
            "rivals": rivals}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:30] or "rivals"


def write_result(ws: Workspace, result: dict, *, label: "str | None" = None,
                 day: "str | None" = None) -> str:
    name = label or (result["queries"][0] if result["queries"] else "rivals")
    path = ws.analysis_dir(day) / f"rivals_{result['market']}_{_slug(name)}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)
