---
name: niche-radar
version: "0.1.0"
description: >-
  Find underserved app-market niches from free, multi-channel data (App Store charts +
  iTunes search, App Store / Google Play reviews, Google autocomplete, Reddit) — built for
  non-English markets. Use when the user wants app ideas, market-gap analysis, ASO
  opportunity research, or to know which apps are missing or weak in a given country /
  language. The CLI collects demand + supply signals and scores the gap; YOU read its
  output and write the readable brief.
argument-hint: 'niche-radar language learning apps in Japan | underserved fitness apps in Brazil | quiz patente competitors in Italy'
allowed-tools: Bash, Read, Write, AskUserQuestion
homepage: https://github.com/xinqiguo1/niche-radar
repository: https://github.com/xinqiguo1/niche-radar
author: xinqiguo1
license: Apache-2.0
user-invocable: true
metadata:
  tags:
    - app-store
    - aso
    - market-research
    - market-gap
    - niche
    - non-english
    - google-autocomplete
    - app-reviews
    - reddit
    - competitor-analysis
    - ai-skill
---

# niche-radar — operating guide

niche-radar is a local Python CLI that gathers **demand** signals (what people search for)
and **supply** signals (what apps exist and how good they are) from **free** sources, then
scores the **gap**. A big gap = real demand that existing apps serve poorly. **You are the
interface and the narrator:** run the CLI, read its structured output, and synthesize a
short, cited brief. No LLM API key is needed — you do the synthesis.

## Setup (once)

This skill drives a small Python engine. It is **not on PyPI** — install it straight from
the source repo (pip pulls the code *and* its deps; no PyPI account, no manual clone):

```bash
pip install "niche-radar @ git+https://github.com/xinqiguo1/niche-radar"
# + optional Google Play review text (heavier):
pip install "niche-radar[play] @ git+https://github.com/xinqiguo1/niche-radar"
```

That makes the `niche-radar` command available — verify with `niche-radar markets`. Do this
once per machine; if it's already installed, skip straight to scanning.

**Fallbacks** if `niche-radar` isn't on PATH:
- Already have the repo cloned (the Claude Code plugin install clones it)? Run
  `pip install -e .` from the repo root.
- No install at all? Every command below works as
  `PYTHONPATH=<repo>/src python -m niche_radar <command> …` — just substitute
  `python -m niche_radar` for `niche-radar` everywhere.

Check available markets first — markets are data files, non-English first:
```bash
niche-radar markets
```
Each row is a `(country → language)`; e.g. `it` = Italy/Italian, `mx` = Mexico/Spanish.
If the user names a market that isn't listed, say so and offer the closest available one.

## The fast path (DEFAULT — use this almost always)

**Always run in Focus mode** — a topic query keeps it fast. A whole-market scan probes
hundreds of phrases against a rate-limited API (~3.2s each) and can take many minutes;
Focus probes a handful and finishes in well under a minute.

```bash
niche-radar scan --markets <cc> --query "<topic>" \
  --sources google_suggest,apple_charts,itunes_supply,apple_reviews \
  --max-phrases 12 --review-top-n 5 --char-limit 8 --skip-genres --out ./nr-data
```

- `--query` is the user's topic ("language learning", "driving licence quiz", "habit
  tracker", …). Translate/keep it in the **market's language** when natural — autocomplete
  is language-level.
- `--sources …` scopes to the fast, reliable core (demand + Apple supply + complaints).
  **Deliberately omits `reddit_demand`**: it's English-only (low value for non-English
  markets) and can stall for minutes on networks that block Reddit. Add it back
  (`,reddit_demand`) only if the user wants global/English signal AND Reddit is reachable.
  `play_reviews` also needs the optional `[play]` extra and hits a GDPR wall in the EU —
  add it only when relevant.
- `--max-phrases 12` (supply probes, ~3.2s each) and `--char-limit 8` (autocomplete
  expansion breadth) are the two speed dials; `--review-top-n 5` caps the review scrape.
  Raise them only if the user explicitly asks for a deeper, slower scan.
- Tell the user it's running and roughly how long (**~60–90s**); the CLI prints a per-source
  status table as it goes. Keep `google_suggest` + `itunes_supply` together (the latter
  reads the former) and `apple_charts` + `apple_reviews` together (same dependency).

### Whole-market discovery (only on explicit request)
If the user truly wants "what's underserved across the *whole* market" with no topic, run
`niche-radar scan --markets <cc> --max-phrases 40 --skip-genres` and **warn them it's
slower** (a couple of minutes). Prefer suggesting 2–3 focus topics instead.

### Competitor deep-dive (when the user has precise terms)
```bash
niche-radar rivals --market <cc> --queries "term1,term2,term3"
```
Use this when the user already knows the exact competitor search terms and wants the rival
set profiled (ratings, rating volume, update freshness). Add `--no-reviews` to skip the
slower review scrape.

### Going even faster / sharper (optional two-step)
For tight control, split it: first get cheap candidate phrases, then probe only the best
ones **you** pick:
```bash
niche-radar collect --markets <cc> --sources google_suggest --query "<topic>" --out ./nr-data
# read ./nr-data/raw/<day>/<cc>/suggest.jsonl, pick the ~8 most promising 'phrase' values
niche-radar rivals --market <cc> --queries "<your 8 picks>" --no-reviews --out ./nr-data
```
This is the real speed lever — fewer, smarter probes beat brute force.

### Re-analyzing without re-collecting (`analyze` / `report`)
`scan` is just `collect` + `analyze`. When the raw data is already on disk (a prior
`collect` or `scan` wrote `raw/<day>/<cc>/…`), recompute **without** re-fetching anything:
```bash
niche-radar analyze --markets <cc> --out ./nr-data   # gap scores + demand/complaints/chart-diff
niche-radar report  --markets <cc> --out ./nr-data   # only re-render report.md (gaps only, no secondary)
```
Use `analyze` after a bare `collect`, or to regenerate digests with a different `--top`.
Use `report` for the cheapest possible refresh of `report.md` from existing `gap_scores.jsonl`.
Both take `--day <YYYY-MM-DD>` to target a specific dated run.

> These six commands — `markets`, `collect`, `analyze`, `report`, `scan`, `rivals` — are the
> **entire** surface; the CLI and this skill expose exactly the same set.

## Reading the output

The scan writes under `--out`:
- `analysis/<day>/report.md` — human-readable gap tables (read this first).
- `analysis/<day>/gap_scores.jsonl` — one JSON object per phrase (parse for exact numbers).
- `analysis/<day>/complaints_digest.md`, `demand_clusters.md`, `chart_diff.md` — secondary
  signals (complaint themes are gold for the "why underserved" story).

Key fields in each gap row:
| field | meaning |
|---|---|
| `gap` | the score; higher = more underserved demand |
| `phrase` | the demand phrase |
| `result_count` | number of competing apps (3–25 = a real, monetizable category) |
| `avg_rating`, `freshest_days` | how good / how stale the existing apps are |
| `supply_quality` | 0–1 blend of rating, volume, freshness, localization |
| `top1` | the leading existing app |
| `credible` | true if ≥3 competitors and not a non-app noise query |

## Writing the brief (this is the deliverable)

Read `report.md` + `gap_scores.jsonl` and write a **short, concrete, cited** brief. Don't
dump the table — interpret it:

1. **Top 3–5 opportunities.** For each: one line on *what* the niche is, one line on *why
   it's underserved* citing the numbers (competitor count, avg rating, stale-days,
   complaint themes from `complaints_digest.md`), and the concrete app idea.
2. **Which channels were live.** The CLI degrades gracefully — some sources self-skip (Apple
   SNI block, EU GDPR wall, Reddit 403). State which ran so the user can judge confidence.
3. **Caveats, honestly.** Demand is language-level (so `es` ≈ `mx`); some scripts (e.g.
   Thai) tokenize unreliably; `result_count` 0–2 is usually noise, 40+ is a red ocean.

Never invent numbers — every claim must trace to a row in the data. If a scan came back
thin (most channels skipped), say so and suggest re-running (network/region dependent)
rather than over-reading sparse data.

## Honest limits

- Free data is messy and partly network-dependent; the same scan can differ by region/IP.
- Apple endpoints are intermittently SNI-blocked; Google Play hits a GDPR wall in the EU.
- Demand is language-level, not country-level (autocomplete ignores the geo param); supply
  still differentiates countries via the App Store `country` param.
