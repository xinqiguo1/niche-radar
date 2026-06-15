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

```bash
pip install niche-radar          # core loop
pip install 'niche-radar[play]'  # + Google Play review text (optional, heavier)

niche-radar markets              # list available markets
niche-radar scan --markets jp    # collect → analyze → report, end to end
```

The scan writes raw data and a `report.md` under `./niche-radar-data/`.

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
```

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
