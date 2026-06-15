"""Cross-market chart comparison + bloated-competitor detection.

Ported from ``collectors/analyze.py`` (``chart_diff``/``norm_name``/``bloated``).

- Paid apps charting in only ONE market are a localized-demand signal; apps charting in
  many markets are saturated directions to avoid.
- "Bloated" competitors carry a high average rating but a fat 1–2★ share (from
  apple_reviews histograms) — a high-average app people quietly hate is an opening.
"""
from __future__ import annotations

import collections
import re

from ..core.storage import Workspace


def norm_name(name: str) -> str:
    return re.sub(r"[^\w]", "", (name or "").lower())[:40]


def chart_diff(ws: Workspace, markets: list[str], day: "str | None" = None) -> dict:
    presence: dict[str, set] = collections.defaultdict(set)
    display: dict[str, str] = {}
    for cc in markets:
        for r in ws.read(cc, "charts", day):
            if "paid" not in (r.get("chart") or ""):
                continue
            key = norm_name(r.get("name"))
            if not key:
                continue
            presence[key].add(cc)
            display.setdefault(key, r["name"])
    local_only = [{"name": display[k], "market": next(iter(v))}
                  for k, v in presence.items() if len(v) == 1]
    multi = sorted(
        ({"name": display[k], "markets": sorted(v)} for k, v in presence.items() if len(v) >= 4),
        key=lambda r: -len(r["markets"]))
    return {"local_only": local_only, "multi_market": multi[:30]}


def bloated(ws: Workspace, cc: str, *, share: float = 0.08, min_ratings: int = 500,
            day: "str | None" = None) -> list[dict]:
    out = []
    for r in ws.read(cc, "apple_reviews", day):
        if (r.get("low_star_share") or 0) >= share and (r.get("rating_total") or 0) >= min_ratings:
            out.append({"app_id": r["app_id"], "rating_avg": r.get("rating_avg"),
                        "rating_total": r.get("rating_total"),
                        "low_star_share": r.get("low_star_share")})
    return sorted(out, key=lambda r: -r["low_star_share"])


def write_digest(ws: Workspace, markets: list[str], *, day: "str | None" = None) -> "str | None":
    diff = chart_diff(ws, markets, day)
    if not diff["local_only"] and not diff["multi_market"]:
        return None
    lines = ["# Cross-market chart diff", ""]

    cnt = collections.Counter(r["market"] for r in diff["local_only"])
    lines.append(f"## Single-market paid apps (localized-demand signal) — {len(diff['local_only'])} total\n")
    if cnt:
        lines.append(", ".join(f"{c}: {n}" for c, n in cnt.most_common()) + "\n")
    shown: collections.Counter = collections.Counter()
    for r in diff["local_only"]:
        if shown[r["market"]] < 3:
            shown[r["market"]] += 1
            lines.append(f"- [{r['market']}] {r['name']}")

    lines.append("\n## Multi-market paid apps (≥4 markets — saturated, avoid)\n")
    for r in diff["multi_market"][:10]:
        lines.append(f"- {r['name']} ({len(r['markets'])} markets)")

    for cc in markets:
        bl = bloated(ws, cc, day=day)
        if bl:
            lines.append(f"\n## {cc} — bloated competitors (high avg, ≥8% 1–2★)\n")
            for b in bl[:5]:
                lines.append(f"- id{b['app_id']} avg {b['rating_avg']}, "
                             f"{b['rating_total']} ratings, low-star {b['low_star_share']:.1%}")

    path = ws.analysis_dir(day) / "chart_diff.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)
