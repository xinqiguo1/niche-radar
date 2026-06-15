"""Complaint-theme analysis over low-star reviews.

Ported from ``collectors/complaints.py``. CJK reviews have no word boundaries, so themes are
matched by case-insensitive substring against a per-language keyword list. The original code
kept one global multilingual dict; here the vocabulary is **inverted**: theme ids are
language-neutral and each locale contributes only its own language's keywords
(``locale.complaint_themes``), unioned with a universal English set every market shares.

Source auto-select: Google Play low-star text if present (CJK has volume), else the iOS
product-page reviews (EU, where Play hits the GDPR wall).
"""
from __future__ import annotations

import collections

from ..core.locale import Market
from ..core.storage import Workspace

# Language-neutral theme labels (English) for the report.
THEME_LABELS = {
    "ads": "Too many ads",
    "crash": "Crashes",
    "slow": "Slow / laggy",
    "pricing": "Expensive / subscription",
    "bug": "Bugs",
    "sync": "Sync issues",
    "login": "Login / account",
    "update_regression": "Worse after update",
    "paid_still_ads": "Paid but still ads",
    "missing_feature": "Missing / broken feature",
    "data_loss": "Data loss",
    "notifications": "Notification issues",
}

# Generic English complaint vocabulary matched in every market (reviews are often English).
UNIVERSAL_THEMES = {
    "ads": ["ad ", "ads", "advert"],
    "crash": ["crash"],
    "slow": ["slow", "lag", "laggy"],
    "pricing": ["expensive", "subscription", "paywall", "too pricey"],
    "bug": ["bug", "error", "glitch"],
    "sync": ["sync"],
    "login": ["login", "log in", "sign in", "account"],
    "update_regression": ["after update", "since the update", "latest update"],
    "missing_feature": ["can't", "cannot", "doesn't work", "does not work", "not working"],
    "data_loss": ["lost data", "lost my data", "data gone", "deleted my"],
    "notifications": ["notification"],
}


def themes_for(market: Market) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {k: list(v) for k, v in UNIVERSAL_THEMES.items()}
    for theme, kws in market.locale.complaint_themes.items():
        merged.setdefault(theme, [])
        merged[theme].extend(kws)
    return merged


def load_low_star(ws: Workspace, market: Market, day: "str | None" = None) -> tuple[list, str]:
    """Return (reviews, source_label). Play preferred, iOS fallback."""
    play = ws.read(market.cc, "reviews", day)
    if play:
        return [{"app": r.get("play_app_title"), "body": r.get("body") or ""} for r in play], "Play"
    out = []
    for r in ws.read(market.cc, "apple_reviews", day):
        for rv in r.get("reviews", []):
            if (rv.get("rating") or 5) <= 2:
                out.append({"app": r.get("app_id"), "body": rv.get("body") or ""})
    return out, "iOS"


def theme_counts(reviews: list[dict], themes: dict[str, list[str]]):
    counts: collections.Counter = collections.Counter()
    samples: dict[str, str] = {}
    for r in reviews:
        body = r["body"].lower()
        for theme, kws in themes.items():
            if any(kw.lower() in body for kw in kws):
                counts[theme] += 1
                if theme not in samples and r["body"].strip():
                    samples[theme] = r["body"][:140]
    return counts, samples


def write_digest(ws: Workspace, markets: list, *, day: "str | None" = None) -> "str | None":
    lines = ["# Complaint themes", "",
             "> Pain points = gaps in existing supply. CJK uses Play; EU uses iOS reviews.", ""]
    any_data = False
    for market in markets:
        revs, source = load_low_star(ws, market, day)
        if not revs:
            continue
        any_data = True
        counts, samples = theme_counts(revs, themes_for(market))
        lines.append(f"## {market.cc} ({len(revs)} low-star, source {source})\n")
        if not counts:
            lines.append("(no dictionary themes matched)\n")
            continue
        lines.append("| hits | pain point | sample |")
        lines.append("|---|---|---|")
        for theme, n in counts.most_common():
            label = THEME_LABELS.get(theme, theme)
            s = (samples.get(theme, "") or "").replace("\n", " ")[:90]
            lines.append(f"| {n} | {label} | {s} |")
        lines.append("")
    if not any_data:
        return None
    path = ws.analysis_dir(day) / "complaints_digest.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)
