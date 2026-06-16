"""CLI Focus-mode test: `--query` reseeds autocomplete with the user's topic.

Stubs the autocomplete endpoint so no network is touched; asserts the topic — not the
locale's broad seeds — rooted the expansion (the speed lever for the skill flow).
"""
from typer.testing import CliRunner

from niche_radar.cli.app import app
from niche_radar.sources import google_suggest as gs

runner = CliRunner()


def test_scan_query_focuses_seeds(tmp_path, monkeypatch):
    seen = []

    def fake_suggest(http, q, hl):
        seen.append(q)
        return [q + " app"]

    monkeypatch.setattr(gs, "query_suggest", fake_suggest)
    result = runner.invoke(app, [
        "collect", "--markets", "jp", "--sources", "google_suggest",
        "--query", "sushi quiz", "--out", str(tmp_path),
    ])
    assert result.exit_code == 0, result.output
    # Every probe is rooted on the user's topic — the locale's broad seeds were replaced.
    assert seen and seen[0] == "sushi quiz"
    assert all(q.startswith("sushi quiz") for q in seen)


def test_collect_without_query_uses_locale_seeds(tmp_path, monkeypatch):
    seen = []

    def fake_suggest(http, q, hl):
        seen.append(q)
        return []

    monkeypatch.setattr(gs, "query_suggest", fake_suggest)
    result = runner.invoke(app, [
        "collect", "--markets", "jp", "--sources", "google_suggest",
        "--out", str(tmp_path),
    ])
    assert result.exit_code == 0, result.output
    # Discover mode: many locale seeds drove the expansion, not a single topic.
    assert len({q.split()[0] for q in seen}) > 1
