"""niche-radar command line.

Subcommands:
  markets   list available markets (honors --locales-dir overlay)
  collect   run sources (dependency-ordered) for the given markets
  analyze   compute gap scores + render report.md from collected raw data
  report    re-render report.md from existing analysis
  scan      collect -> analyze, end to end
  rivals    deep-dive the competitor set for user-supplied queries
"""
from __future__ import annotations

from typing import Optional

import typer

from ..analysis import chart_diff, complaints, demand_clusters
from ..analysis import rivals as rivals_mod
from ..analysis.report import build_report
from ..core.http import HttpClient
from ..core.locale import LocaleRegistry
from ..core.storage import Workspace
from .. import sources as src

app = typer.Typer(add_completion=False, help=__doc__)

DEFAULT_OUT = "niche-radar-data"


def _registry(locales_dir: Optional[str]) -> LocaleRegistry:
    return LocaleRegistry(user_dir=locales_dir)


def _market_list(registry: LocaleRegistry, markets: Optional[str]) -> list[str]:
    if not markets:
        return registry.markets()
    out = []
    for cc in (m.strip() for m in markets.split(",")):
        if not cc:
            continue
        if not registry.has_market(cc):
            raise typer.BadParameter(
                f"unknown market '{cc}'. Available: {', '.join(registry.markets())}"
            )
        out.append(cc)
    return out


@app.command()
def markets(locales_dir: Optional[str] = typer.Option(None, help="extra locale directory")):
    """List available markets."""
    reg = _registry(locales_dir)
    ccs = reg.markets()
    if not ccs:
        typer.echo("no markets registered")
        raise typer.Exit(1)
    for cc in ccs:
        m = reg.market(cc)
        typer.echo(f"  {cc:<4} lang={m.lang:<3} store={m.store_country:<3} hl={m.hl}")


@app.command()
def collect(
    markets: Optional[str] = typer.Option(None, help="comma-separated market codes (default: all)"),
    sources: Optional[str] = typer.Option(None, help="comma-separated source names (default: all)"),
    query: Optional[str] = typer.Option(
        None, help="Focus mode: a topic to scope autocomplete (few precise phrases, fast)"),
    out: str = typer.Option(DEFAULT_OUT, help="workspace root"),
    depth: int = typer.Option(1, help="autocomplete expansion depth (1 or 2)"),
    max_phrases: int = typer.Option(300, help="supply probe cap per market"),
    char_limit: Optional[int] = typer.Option(
        None, help="cap autocomplete expansion chars per language (fast smoke runs)"),
    top: int = typer.Option(100, help="chart depth per feed"),
    skip_genres: bool = typer.Option(False, help="charts: skip the per-genre feeds"),
    review_top_n: int = typer.Option(20, help="reviews: top-N chart apps to scrape"),
    day: Optional[str] = typer.Option(None, help="date dir override (YYYY-MM-DD)"),
    locales_dir: Optional[str] = typer.Option(None, help="extra locale directory"),
):
    """Run sources for the given markets, then print a per-source status table."""
    reg = _registry(locales_dir)
    ccs = _market_list(reg, markets)
    names = [s.strip() for s in sources.split(",")] if sources else None
    _do_collect(reg, ccs, names, Workspace(out),
                depth=depth, max_phrases=max_phrases, char_limit=char_limit,
                top=top, skip_genres=skip_genres, review_top_n=review_top_n, day=day,
                query=query)


def _do_collect(reg, ccs, names, ws, *, depth, max_phrases, char_limit,
                top, skip_genres, review_top_n, day, query=None):
    pipeline = src.ordered(names)
    http = HttpClient()
    # Focus mode: a topic query reseeds autocomplete (few precise phrases -> few supply
    # probes -> fast), replacing the locale's broad whole-market seed sweep.
    seeds = [query.strip()] if query and query.strip() else None
    opts = dict(depth=depth, max_phrases=max_phrases, char_limit=char_limit,
                top=top, skip_genres=skip_genres, genres=reg.genres(),
                top_n=review_top_n, day=day, seeds=seeds)

    market_sources = [s for s in pipeline if src.scope_of(s) == "market"]
    global_sources = [s for s in pipeline if src.scope_of(s) == "global"]
    rows = []

    for cc in ccs:
        market = reg.market(cc)
        for source in market_sources:
            res = source.collect(market, ws, http, **opts)
            rows.append(res)
            typer.echo(f"  [{cc}] {source.name:<16} {res.status.value:<8} "
                       f"{res.reason or f'{res.count} records'}")

    # Global sources (e.g. Reddit) run once, not per market.
    for source in global_sources:
        res = source.collect(reg.market(ccs[0]), ws, http, **opts)
        rows.append(res)
        typer.echo(f"  [global] {source.name:<14} {res.status.value:<8} "
                   f"{res.reason or f'{res.count} records'}")
    _status_table(rows)
    return rows


@app.command()
def analyze(
    markets: Optional[str] = typer.Option(None, help="comma-separated market codes (default: all)"),
    out: str = typer.Option(DEFAULT_OUT, help="workspace root"),
    day: Optional[str] = typer.Option(None, help="date dir override (YYYY-MM-DD)"),
    top: int = typer.Option(25, help="rows per market in the report"),
    locales_dir: Optional[str] = typer.Option(None, help="extra locale directory"),
):
    """Compute gap scores + demand clusters + complaints + chart diff, render reports."""
    reg = _registry(locales_dir)
    ccs = _market_list(reg, markets)
    _do_analyze(reg, ccs, Workspace(out), day=day, top=top, secondary=True)


def _do_analyze(reg, ccs, ws, *, day, top, secondary):
    summary = build_report(ws, reg, ccs, day=day, top_k=top)
    _print_summary(summary)
    if not secondary:
        return summary
    market_objs = [reg.market(cc) for cc in ccs]
    # Secondary analyses — each returns None (and prints nothing) if its inputs are absent.
    for path in (
        demand_clusters.write_digest(ws, market_objs, top=40, day=day),
        complaints.write_digest(ws, market_objs, day=day),
        chart_diff.write_digest(ws, ccs, day=day),
    ):
        if path:
            typer.echo(f"  + {path}")
    return summary


@app.command()
def report(
    markets: Optional[str] = typer.Option(None, help="comma-separated market codes (default: all)"),
    out: str = typer.Option(DEFAULT_OUT, help="workspace root"),
    day: Optional[str] = typer.Option(None, help="date dir override (YYYY-MM-DD)"),
    top: int = typer.Option(25, help="rows per market in the report"),
    locales_dir: Optional[str] = typer.Option(None, help="extra locale directory"),
):
    """Re-render report.md from existing analysis (gap scores only)."""
    reg = _registry(locales_dir)
    ccs = _market_list(reg, markets)
    _do_analyze(reg, ccs, Workspace(out), day=day, top=top, secondary=False)


@app.command()
def scan(
    markets: Optional[str] = typer.Option(None, help="comma-separated market codes (default: all)"),
    query: Optional[str] = typer.Option(
        None, help="Focus mode: a topic to scope autocomplete (few precise phrases, fast)"),
    sources: Optional[str] = typer.Option(
        None, help="comma-separated source names to run (default: all). "
                   "Drop 'reddit_demand' for non-English markets — it's English-only and "
                   "can stall on networks that block Reddit."),
    out: str = typer.Option(DEFAULT_OUT, help="workspace root"),
    depth: int = typer.Option(1, help="autocomplete expansion depth (1 or 2)"),
    max_phrases: int = typer.Option(300, help="supply probe cap per market"),
    char_limit: Optional[int] = typer.Option(
        None, help="cap autocomplete expansion chars per language (fast smoke runs)"),
    skip_genres: bool = typer.Option(False, help="charts: skip the per-genre feeds"),
    review_top_n: int = typer.Option(20, help="reviews: top-N chart apps to scrape"),
    day: Optional[str] = typer.Option(None, help="date dir override (YYYY-MM-DD)"),
    top: int = typer.Option(25, help="rows per market in the report"),
    locales_dir: Optional[str] = typer.Option(None, help="extra locale directory"),
):
    """Collect -> analyze, end to end."""
    reg = _registry(locales_dir)
    ccs = _market_list(reg, markets)
    names = [s.strip() for s in sources.split(",")] if sources else None
    ws = Workspace(out)
    _do_collect(reg, ccs, names, ws, depth=depth, max_phrases=max_phrases,
                char_limit=char_limit, top=100, skip_genres=skip_genres,
                review_top_n=review_top_n, day=day, query=query)
    _do_analyze(reg, ccs, ws, day=day, top=top, secondary=True)


@app.command()
def rivals(
    market: str = typer.Option(..., help="market code (e.g. it, jp)"),
    queries: str = typer.Option(..., help="comma-separated precise competitor queries"),
    out: str = typer.Option(DEFAULT_OUT, help="workspace root"),
    no_reviews: bool = typer.Option(False, help="skip scraping rival review pain points"),
    label: Optional[str] = typer.Option(None, help="output filename label"),
    day: Optional[str] = typer.Option(None, help="date dir override (YYYY-MM-DD)"),
    locales_dir: Optional[str] = typer.Option(None, help="extra locale directory"),
):
    """Deep-dive the true competitor set for a topic (user-supplied queries)."""
    reg = _registry(locales_dir)
    if not reg.has_market(market):
        raise typer.BadParameter(
            f"unknown market '{market}'. Available: {', '.join(reg.markets())}")
    qs = [q.strip() for q in queries.split(",") if q.strip()]
    if not qs:
        raise typer.BadParameter("provide at least one query via --queries")
    res = rivals_mod.dig(HttpClient(), reg.market(market), qs, fetch_reviews=not no_reviews)
    path = rivals_mod.write_result(Workspace(out), res, label=label, day=day)
    typer.echo(f"\n  {res['n_rivals']} rivals -> {path}")
    for rv in res["rivals"][:10]:
        typer.echo(f"    {(rv['name'] or '')[:40]:<40} rating={rv['rating']} "
                   f"({rv['rating_count']}), updated {rv['days_since_update']}d ago")


def _status_table(rows: list) -> None:
    if not rows:
        return
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r.status.value] = by_status.get(r.status.value, 0) + 1
    typer.echo("\n  source status: " + ", ".join(f"{k}={v}" for k, v in by_status.items()))
    skipped = [r for r in rows if r.reason]
    for r in skipped:
        typer.echo(f"  ! [{r.market}] {r.name}: {r.reason}")


def _print_summary(summary: dict) -> None:
    typer.echo(f"\n  {summary['gap_rows']} gap rows, {summary['credible']} credible")
    typer.echo(f"  report -> {summary['report_path']}")
    if summary["top"]:
        typer.echo("\n  top gaps:")
        for r in summary["top"][:10]:
            typer.echo(f"    {r['gap']:<7} [{r['market']}] {r['phrase'][:40]}  "
                       f"(competitors={r['result_count']}, top={r['top1']})")


if __name__ == "__main__":
    app()
