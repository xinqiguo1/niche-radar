# Contributing

Thanks for helping niche-radar cover more of the world's app markets.

## The most valuable contribution: a new locale

niche-radar's whole point is non-English coverage, and **adding a market is data, not
code**. To add, say, Polish:

1. Read `src/niche_radar/data/locales/_schema.md`.
2. Add `src/niche_radar/data/locales/pl.toml` with `seeds`, `expansion_chars`,
   `stop_words`, `noise_patterns`, and `complaint_themes` (your language's keywords only —
   generic English complaint words are matched universally).
3. Add a `[pl]` block to `src/niche_radar/data/locales/_markets.toml`.
4. Verify with `niche-radar markets` (your code lists) and a small
   `niche-radar scan --markets pl --char-limit 2 --max-phrases 5`.

Keep seeds **category-neutral** — generic function words ("manage", "tracker"), not
specific app categories. The scan should discover demand, not presuppose it.

## Dev setup

```bash
pip install -e '.[dev]'
pytest            # offline tests
ruff check src tests
pytest -m network # optional: live integration tests (flaky by nature)
```

Tests must stay offline by default — parse against fixtures in `tests/fixtures/`, don't
add live calls to the default suite.

## Adding a source

Implement the `Source` protocol in `src/niche_radar/sources/base.py` (name, kind, scope,
`requires`, `preflight`, `collect`) and register it in `sources/__init__.py`. Make network
fragility a `SKIPPED`/`PARTIAL` result with a human-readable reason — never a crash.
