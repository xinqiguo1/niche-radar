"""Demand-side token clustering (no supply data needed).

Ported from ``collectors/demand.py``. Aggregates autocomplete phrases into weighted demand
tokens + example phrases, so you can eyeball promising directions before supply lands.

Stop words come from the market's locale (``locale.stop_words``). Autocomplete returns
space-delimited tokens even for CJK, so tokenization splits on whitespace; the difference
by script is the length filter — trivially short LATIN tokens are platform noise and
dropped, while short CJK/RTL runs (a single meaningful character) are kept.
"""
from __future__ import annotations

import collections

from ..core.locale import Market
from ..core.storage import Workspace

DEPTH_W = {0: 1.5, 1: 1.0, 2: 0.8}
_PUNCT = "、。,.!?「」()【】"


def tokenize(phrase: str, locale) -> list[str]:
    stop = locale.stop_words
    toks = []
    for w in phrase.lower().split():
        w = w.strip(_PUNCT)
        if not w or w in stop:
            continue
        # drop trivially short LATIN tokens (platform noise); keep short CJK/RTL runs
        if len(w) <= 1 and w.isascii():
            continue
        toks.append(w)
    return toks


def cluster_market(ws: Workspace, market: Market, *, top: int = 40,
                   day: "str | None" = None) -> dict:
    rows = ws.read(market.cc, "suggest", day)
    weight: dict[str, float] = collections.defaultdict(float)
    examples: dict[str, list] = collections.defaultdict(list)
    for r in rows:
        w = (10 - r["rank"]) * DEPTH_W.get(r["depth"], 1.0)
        for tok in tokenize(r["phrase"], market.locale):
            weight[tok] += w
            if len(examples[tok]) < 3 and r["phrase"] not in examples[tok]:
                examples[tok].append(r["phrase"])
    ranked = sorted(weight.items(), key=lambda kv: -kv[1])[:top]
    return {
        "market": market.cc, "lang": market.lang, "n_phrases": len(rows),
        "top_needs": [{"token": t, "weight": round(w, 1), "examples": examples[t]}
                      for t, w in ranked],
    }


def write_digest(ws: Workspace, markets: list, *, top: int = 40,
                 day: "str | None" = None) -> "str | None":
    import json

    out_dir = ws.analysis_dir(day)
    lines = ["# Demand clusters", "",
             "> Token weight = Σ (10 − rank) × depth weight. Supply-independent preview.", ""]
    any_data = False
    for market in markets:
        if not ws.read(market.cc, "suggest", day):
            continue
        any_data = True
        res = cluster_market(ws, market, top=top, day=day)
        (out_dir / f"demand_{market.cc}.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        lines.append(f"## {market.cc} ({res['n_phrases']} phrases)\n")
        lines.append("| weight | demand token | examples |")
        lines.append("|---|---|---|")
        for n in res["top_needs"][:25]:
            lines.append(f"| {n['weight']} | {n['token']} | {' / '.join(n['examples'][:2])} |")
        lines.append("")
    if not any_data:
        return None
    path = out_dir / "demand_digest.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)
