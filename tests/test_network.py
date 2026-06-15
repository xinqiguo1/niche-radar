"""Live integration tests. Skipped by default (pyproject sets `-m 'not network'`).

Run explicitly with:  pytest -m network
These hit real free endpoints and are inherently flaky (rate limits, regional blocks);
they exist to catch upstream format drift, not to gate CI.
"""
import pytest

from niche_radar.core.http import HttpClient
from niche_radar.core.locale import LocaleRegistry
from niche_radar.sources.google_suggest import query_suggest
from niche_radar.sources.itunes_supply import probe

pytestmark = pytest.mark.network


def test_google_suggest_live_returns_phrases():
    out = query_suggest(HttpClient(), "app", "de")
    assert isinstance(out, list)
    assert any(isinstance(s, str) and s for s in out)


def test_itunes_supply_live_probe():
    de = LocaleRegistry().market("de")
    rec = probe(HttpClient(), "app", de)
    if rec is None:
        pytest.skip("itunes.apple.com unreachable from this network (SNI block)")
    assert rec["market"] == "de"
    assert "supply_quality" in rec
