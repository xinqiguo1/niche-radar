"""Render gap analysis to JSONL + a Markdown report.

Ported from ``analyze.write_report``. Report strings are English (the original was
Chinese); per-market sections plus a global credible-gap leaderboard.
"""
from __future__ import annotations

from ..core.locale import LocaleRegistry
from ..core.storage import Workspace, write_jsonl
from .gap import gap_scores


def _fmt(x, nd=2):
    return round(x, nd) if isinstance(x, (int, float)) else x


def build_report(ws: Workspace, registry: LocaleRegistry, markets: list[str],
                 *, day: "str | None" = None, top_k: int = 25) -> dict:
    """Compute gaps for each market, write gap_scores.jsonl + report.md, return summary."""
    all_gaps: list[dict] = []
    per_market: dict[str, list[dict]] = {}
    lines = [
        "# Gap analysis report",
        "",
        "> gap = demand (autocomplete rank × depth) × supply weakness (1 − quality) "
        "× competitor-count fit.",
        "> credible = ≥3 competitors and not a non-app noise query.",
        "> Caveat: demand is language-level (es ≈ mx); some scripts tokenize unreliably.",
        "",
    ]

    for cc in markets:
        market = registry.market(cc)
        rows = gap_scores(ws, market, day)
        all_gaps += rows
        per_market[cc] = rows
        if not rows:
            lines.append(f"## {cc}: no data (collection incomplete?)\n")
            continue
        cred = [r for r in rows if r["credible"]]
        lines.append(
            f"## {cc} — top {top_k} credible gaps "
            f"(credible {len(cred)} / {len(rows)} total)\n"
        )
        lines.append("| gap | phrase | demand | supply_q | results | rating | "
                     "fresh(d) | local | top app |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for r in cred[:top_k]:
            lines.append(
                f"| {r['gap']} | {r['phrase']} | {r['demand']} | {r['supply_quality']} "
                f"| {r['result_count']} | {_fmt(r['avg_rating'])} | {r['freshest_days']} "
                f"| {r['local_lang_share']} | {r['top1']} |"
            )
        lines.append("")

    # Global credible-gap leaderboard, inserted right after the header preamble.
    global_cred = sorted((r for r in all_gaps if r["credible"]), key=lambda r: -r["gap"])
    head = [
        "## 🌍 Global credible gaps — top 40\n",
        "| gap | market | phrase | competitors | rating | fresh(d) | local | top app |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in global_cred[:40]:
        head.append(
            f"| {r['gap']} | {r['market']} | {r['phrase'][:34]} | {r['result_count']} "
            f"| {_fmt(r['avg_rating'])} | {r['freshest_days']} | {r['local_lang_share']} "
            f"| {(r['top1'] or '')[:22]} |"
        )
    head.append("")
    lines[6:6] = head  # after the preamble's trailing blank line

    out_dir = ws.analysis_dir(day)
    gap_path = out_dir / "gap_scores.jsonl"
    write_jsonl(gap_path, sorted(all_gaps, key=lambda r: -r["gap"]))
    report_path = out_dir / "report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    return {
        "markets": markets,
        "gap_rows": len(all_gaps),
        "credible": len(global_cred),
        "gap_scores_path": str(gap_path),
        "report_path": str(report_path),
        "top": global_cred[:top_k],
    }
