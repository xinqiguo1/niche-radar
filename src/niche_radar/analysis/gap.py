"""Gap scoring: demand signal × supply weakness × competitor-count fit.

Ported from the original ``collectors/analyze.py``. The one structural change: the noise
filter is no longer a single hardcoded multilingual regex. It is built per-market from the
locale's ``noise_patterns`` (language-specific) unioned with a small universal set, so a new
language contributes its own noise terms via TOML.

- demand:  autocomplete (10 − rank) × depth weight, normalized 0–1 per market.
- supply weakness:  1 − supply_quality (from itunes_supply).
- competitor fit:  sweet spot of 3–25 results scores highest; 0–2 is usually non-app
  noise (penalize), 40+ is a saturated red ocean (penalize).
"""
from __future__ import annotations

import re

from ..core.locale import Market
from ..core.storage import Workspace

DEPTH_W = {0: 1.5, 1: 1.0, 2: 0.8}

# Language-neutral non-app demand (English autocomplete leaks into every market).
UNIVERSAL_NOISE = ["stock", "how to", "what is", "vs ", "meaning"]


def noise_regex(market: Market) -> "re.Pattern":
    patterns = list(market.locale.noise_patterns) + UNIVERSAL_NOISE
    return re.compile("|".join(p for p in patterns if p), re.IGNORECASE)


def credible(row: dict, noise: "re.Pattern") -> bool:
    """A real opportunity: ≥3 real competitors (proves a monetizable category) and the
    phrase is not a non-app noise query."""
    return row["result_count"] >= 3 and not noise.search(row["phrase"])


def _competitor_fit(rc: int) -> float:
    if rc < 3:
        return 0.3      # 0–2 results: usually non-app noise
    if rc <= 25:
        return 1.15     # sweet spot: real category with room
    if rc <= 40:
        return 1.0
    return 0.7          # saturated red ocean


def gap_scores(ws: Workspace, market: Market, day: "str | None" = None) -> list[dict]:
    noise = noise_regex(market)

    demand: dict[str, float] = {}
    for r in ws.read(market.cc, "suggest", day):
        score = (10 - r["rank"]) * DEPTH_W.get(r["depth"], 1.0)
        demand[r["phrase"]] = max(demand.get(r["phrase"], 0), score)
    if not demand:
        return []
    dmax = max(demand.values())

    rows = []
    for s in ws.read(market.cc, "supply", day):
        phrase = s["phrase"]
        if phrase not in demand:
            continue
        rc = s.get("result_count", 0)
        d_norm = demand[phrase] / dmax
        weak = 1.0 - (s.get("supply_quality") or 0.0)
        row = {
            "market": market.cc, "phrase": phrase,
            "gap": round(d_norm * weak * _competitor_fit(rc), 4),
            "demand": round(d_norm, 3),
            "supply_quality": s.get("supply_quality"),
            "result_count": rc,
            "avg_rating": s.get("avg_rating"),
            "freshest_days": s.get("freshest_days"),
            "local_lang_share": s.get("local_lang_share"),
            "top1": (s.get("top") or [{}])[0].get("name"),
        }
        row["credible"] = credible(row, noise)
        rows.append(row)
    rows.sort(key=lambda r: -r["gap"])
    return rows
