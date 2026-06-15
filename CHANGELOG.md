# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- M1 vertical slice: core (`HttpClient`, `Workspace`, `LocaleRegistry`), the `Source`
  protocol, `google_suggest` (demand) and `itunes_supply` (supply) sources, gap scoring
  and Markdown report, and the `niche-radar` CLI (`markets`/`collect`/`analyze`/`report`/
  `scan`). Ships `ja`/`de`/`es` locales as data files.
- M2: four more sources — `apple_charts` (supply), `apple_reviews` (hybrid, with importable
  `scrape_app`), `play_reviews` (demand, optional `[play]` extra, GDPR-wall → PARTIAL), and
  `reddit_demand` (global-scope, English demand). Three more analyses — `demand_clusters`,
  `complaints` (locale-inverted theme vocabulary + universal English), and `chart_diff`.
  Eight more locales (`ko`/`fr`/`it`/`pt`/`ar`/`id`/`th`/`vi`) covering 12 markets total.
  `collect` orders sources by their declared `requires` and runs global sources once;
  `analyze` now also emits demand/complaints/chart-diff digests.

- M3: `rivals` analysis + CLI subcommand — competitor deep-dive driven entirely by
  user-supplied `--queries` (no hardcoded subjects). CI workflow (ruff + pytest on Python
  3.9/3.11/3.12), an opt-in `network` integration test suite, `CONTRIBUTING.md`, and a
  `rivals`/commands reference in both READMEs.

### Notes
- Complaint vocabularies for `pt`/`ar`/`id`/`th`/`vi` were authored fresh (the original
  research only covered `ja`/`ko`/`de`/`it`/`fr`/`es`); contributions welcome.
- Thai (`th`) demand clusters are low-confidence — Google autocomplete tokenizes the
  no-space script unreliably. Supply/gap scoring is unaffected.
