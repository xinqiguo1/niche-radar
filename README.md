# niche-radar

**Find underserved app-market niches from free data — built for non-English markets.**

[中文文档](./README.zh.md)

niche-radar collects **demand signals** (what people search for) and **supply signals**
(what apps already exist and how good they are) from **free, public data sources**, then
scores the **gap** between them. A big gap = real demand that existing apps serve poorly.

Unlike English-centric idea databases, niche-radar treats **non-English markets as
first-class**: adding a new market (Poland, Turkey, Vietnam, …) is **a config file, not a
code change**.

> ⚠️ Alpha. APIs and the scoring model may change before 1.0.

## Install

niche-radar ships as an **agent skill** — ask in plain language and the host model drives
the CLI, picks the few phrases worth probing (so it stays fast), reads the scored output,
and writes you a readable, cited brief. **No LLM API key needed** — the host model does the
synthesis.

**Claude Code** (recommended):
```
/plugin marketplace add xinqiguo1/niche-radar
/plugin install niche-radar
```

**Other Agent-Skills hosts** (Codex, Cursor, Copilot, Gemini CLI, …) via the open
[Skills CLI](https://github.com/vercel-labs/skills):
```bash
npx skills add xinqiguo1/niche-radar -g
```

Then just ask: *"What underserved language-learning app niches are there in Japan?"*

Installing the skill brings the **instructions**; on first use the skill installs the Python
**engine** straight from this repo — **no PyPI**, no manual clone:
```bash
pip install "niche-radar @ git+https://github.com/xinqiguo1/niche-radar"
```
The skill spec lives in [`skills/niche-radar/SKILL.md`](./skills/niche-radar/SKILL.md) — the
source of truth for how the model invokes it.

> Prefer the raw CLI? It exposes the **exact same** six commands as the skill — see
> [Quickstart](#quickstart) below.

## Why it's different

- **Multi-channel, all free.** Google autocomplete (demand), Apple App Store charts +
  iTunes Search (supply), App Store / Google Play reviews (complaints), Reddit (English
  demand). No paid API keys required for the core loop.
- **Non-English first.** Locales are data files. A market is `(country → language)`, and
  one language file can power several markets (e.g. `es` powers both Spain and Mexico).
- **Honest about the network.** Some free sources are blocked or rate-limited depending on
  your network/region (Apple SNI blocks, EU GDPR walls, Reddit 403s). Sources **degrade
  gracefully** and the CLI tells you exactly which channels were live.

## Quickstart

niche-radar is **self-contained** — clone the repo and install it locally; no PyPI required.

```bash
git clone https://github.com/xinqiguo1/niche-radar && cd niche-radar
pip install -e .                 # core loop — installs the `niche-radar` command
pip install -e '.[play]'         # + Google Play review text (optional, heavier)
# don't want to install at all? run straight from source:
#   PYTHONPATH=src python -m niche_radar markets

niche-radar markets              # list available markets

# Fast, focused scan (recommended) — a topic keeps it to a handful of probes (~1 min):
niche-radar scan --markets jp --query "language learning" \
  --sources google_suggest,apple_charts,itunes_supply,apple_reviews \
  --max-phrases 12 --review-top-n 5 --char-limit 8 --skip-genres

# Whole-market sweep (no topic) — thorough but slow (probes hundreds of phrases):
niche-radar scan --markets jp
```

The scan writes raw data and a `report.md` under `./niche-radar-data/`.

> **Why `--query`?** The supply side probes the App Store once per demand phrase, and that
> endpoint is rate-limited to ~3.2s/call. A focused topic means a dozen probes (fast); a
> whole-market sweep means hundreds (minutes). Probe few and precise, not broad.

### Commands

| command | what it does |
|---|---|
| `markets` | list available markets |
| `collect` | run sources (dependency-ordered) for the given markets |
| `analyze` | gap scores + demand clusters + complaints + chart diff |
| `report` | re-render the gap report from existing analysis |
| `scan` | `collect` → `analyze`, end to end |
| `rivals` | deep-dive the competitor set for queries you supply |

```bash
# once a topic looks promising, profile its real competitors:
niche-radar rivals --market it --queries "quiz patente,patente b,esame patente"

# split it up: collect once, then re-analyze / re-render without re-fetching:
niche-radar collect --markets jp --query "language learning" --out ./nr-data
niche-radar analyze --markets jp --out ./nr-data    # gap scores + secondary digests
niche-radar report  --markets jp --out ./nr-data    # just re-render report.md
```

Every command accepts `--out` (workspace root), `--day` (date dir override), and
`--locales-dir` (extra locale overlay). Run `niche-radar <command> --help` for the full
flag list. **The CLI and the Claude skill expose the exact same six commands** — whichever
you use, you lose nothing.

## How it works

```
demand  (google_suggest, reddit)  ─┐
                                    ├─►  gap = demand × supply-weakness × competitor-fit
supply  (apple_charts, itunes,     ─┘
         apple_reviews, play_reviews)
```

- **demand**: autocomplete rank × depth weight (a phrase that pops straight from a seed is
  worth more than one pried out by character expansion).
- **supply-weakness**: `1 − supply_quality`, where supply_quality blends competitor rating,
  rating volume, update freshness, and localization (each 25%).
- **competitor-fit**: a sweet spot of 3–25 competitors scores highest (a real, monetizable
  category with room); 0–2 is usually noise, 40+ is a saturated red ocean.

## Adding a market (the headline feature)

1. Copy `src/niche_radar/data/locales/_schema.md` as your guide.
2. Drop a `pl.toml` (seeds, stop words, complaint vocabulary) into a folder.
3. Add a `pl` block to a `_markets.toml` in the same folder.
4. Run it — no Python changes:

```bash
niche-radar markets --locales-dir ./mylocales        # pl now listed
niche-radar scan --markets pl --locales-dir ./mylocales
```

`$NICHE_RADAR_LOCALES` works the same way globally.

## Known limits (free data is messy)

- Google autocomplete is **language-level, not country-level** — it ignores the `gl`
  geo param, so `es` and `mx` return near-identical phrases. Country-level supply still
  differentiates them via the App Store `country` param.
- Google autocomplete must be requested with `oe=utf-8` or non-Latin scripts come back
  mojibake (handled internally).
- Thai (and other no-space scripts) tokenize unreliably from autocomplete; treat clusters
  with caution.
- Apple endpoints (`itunes.apple.com`, `apps.apple.com`) are intermittently SNI-blocked on
  some networks; those sources self-skip with a reason rather than crashing.
- Google Play search hits a GDPR consent wall in EU countries; review text there falls back
  to the (thinner) iOS side.

## License

Apache-2.0. See [LICENSE](./LICENSE).
