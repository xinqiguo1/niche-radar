"""Demand source: Google autocomplete recursive expansion.

Ported from the original ``collectors/suggest.py``. Seeds come from the market's locale
(``market.locale.seeds`` / ``.expansion_chars``) instead of a hardcoded dict, so a new
language is a TOML file, not a code change.

Quirk preserved: the suggest endpoint must be called with ``oe=utf-8`` or non-Latin
scripts come back mojibake (HttpClient also forces utf-8 decoding).
Caveat: autocomplete is language-level, not country-level (it ignores ``gl``).
"""
from __future__ import annotations

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace
from .base import CollectStatus, SourceResult

SUGGEST_URL = "https://suggestqueries.google.com/complete/search"


def query_suggest(http: HttpClient, q: str, hl: str) -> list[str]:
    data = http.get_json(SUGGEST_URL, {
        "client": "firefox", "hl": hl, "ie": "utf-8", "oe": "utf-8", "q": q,
    })
    if not data or len(data) < 2:
        return []
    return [s for s in data[1] if isinstance(s, str)]


def expand_market(
    http: HttpClient,
    market: Market,
    *,
    depth: int = 1,
    max_queries: int = 2000,
    char_limit: "int | None" = None,
    seeds: "list[str] | None" = None,
) -> list[dict]:
    loc = market.locale
    # ``seeds`` overrides the locale's broad seed list — this is Focus mode: a single
    # user topic narrows the autocomplete neighbourhood (fewer probes, faster, sharper).
    seeds = list(seeds) if seeds else list(loc.seeds)
    chars = loc.expansion_chars[:char_limit] if char_limit else loc.expansion_chars

    records: list[dict] = []
    seen: set[str] = set()
    n_queries = 0

    def run(q: str, seed: str, d: int) -> list[str]:
        nonlocal n_queries
        if n_queries >= max_queries:
            return []
        n_queries += 1
        fresh = []
        for rank, phrase in enumerate(query_suggest(http, q, market.hl)):
            if phrase in seen:
                continue
            seen.add(phrase)
            fresh.append(phrase)
            records.append({
                "market": market.cc, "lang": loc.lang, "seed": seed,
                "query": q, "phrase": phrase, "rank": rank, "depth": d,
            })
        return fresh

    level1: list[str] = []
    for seed in seeds:
        level1 += run(seed, seed, 0)
        for ch in chars:
            level1 += run(f"{seed} {ch}", seed, 1)

    if depth >= 2:
        for phrase in level1:
            run(phrase, phrase, 2)

    return records


class GoogleSuggest:
    name = "google_suggest"
    kind = "demand"
    requires: tuple = ()

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        return None  # public endpoint, no SNI/geo blocking observed

    def collect(self, market: Market, ws: Workspace, http: HttpClient,
                *, depth: int = 1, max_queries: int = 2000,
                char_limit: "int | None" = None, seeds: "list[str] | None" = None,
                day: "str | None" = None, **_) -> SourceResult:
        recs = expand_market(http, market, depth=depth, max_queries=max_queries,
                             char_limit=char_limit, seeds=seeds)
        ws.write(market.cc, "suggest", recs, day)
        status = CollectStatus.OK if recs else CollectStatus.EMPTY
        return SourceResult(self.name, market.cc, status, count=len(recs), records=recs)
