# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- **Agent Skill packaging** (`skills/niche-radar/SKILL.md` + `.claude-plugin/`): niche-radar
  is now primarily a Claude Code / Agent-Skills plugin. The host model is the interface —
  it maps a natural-language request to the right CLI call, picks the few phrases worth
  probing (so it stays fast), reads `gap_scores.jsonl` / `report.md`, and writes a readable
  cited brief. **No LLM API key needed** (the host model does the synthesis), which
  supersedes the optional bring-your-own-key TL;DR for skill users. Install via
  `/plugin marketplace add <owner>/niche-radar` + `/plugin install niche-radar@niche-radar`,
  or cross-harness via `npx skills add <owner>/niche-radar`.
- **Focus mode on the CLI**: `scan` / `collect` gained `--query`, reseeding autocomplete with
  a topic so a scan probes a handful of precise phrases instead of brute-forcing the whole
  market. This is the core speed lever — the App Store supply probe is rate-limited to
  ~3.2s/call, so fewer phrases = a sub-minute scan vs. many minutes.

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

- **Self-contained packaging** — added `python -m niche_radar` entry point so every command
  runs straight from source (`PYTHONPATH=src python -m niche_radar …`) with no install. The
  CLI and the agent skill now expose an identical surface of six commands (`markets`/
  `collect`/`analyze`/`report`/`scan`/`rivals`).
- **Skill is npm/GitHub-installable, no PyPI** — `skills/niche-radar/SKILL.md` gained the
  richer agent-skill frontmatter (`version`, `argument-hint`, `allowed-tools`, `homepage`,
  `repository`, `license`, `user-invocable`, `metadata.tags`). Install the skill via Claude
  Code (`/plugin marketplace add xinqiguo1/niche-radar` + `/plugin install niche-radar`) or
  any Agent-Skills host (`npx skills add xinqiguo1/niche-radar -g`); on first use it installs
  the engine straight from the repo with
  `pip install "niche-radar @ git+https://github.com/xinqiguo1/niche-radar"`.

### Notes
- Complaint vocabularies for `pt`/`ar`/`id`/`th`/`vi` were authored fresh (the original
  research only covered `ja`/`ko`/`de`/`it`/`fr`/`es`); contributions welcome.
- Thai (`th`) demand clusters are low-confidence — Google autocomplete tokenizes the
  no-space script unreliably. Supply/gap scoring is unaffected.
