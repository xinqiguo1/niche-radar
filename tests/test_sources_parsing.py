"""Parse-layer tests for sources — no network. We inject fake HTTP responses so the
brittle parsing (the thing that breaks when an upstream format changes) is pinned."""
from niche_radar.core.locale import Locale, LocaleRegistry, Market
from niche_radar.sources.google_suggest import expand_market, query_suggest
from niche_radar.sources.itunes_supply import probe


class FakeHttp:
    """Stand-in HttpClient: returns canned JSON keyed by the term/query param."""

    def __init__(self, json_for):
        self.json_for = json_for
        self.calls = []

    def get_json(self, url, params=None, timeout=20):
        self.calls.append((url, params))
        return self.json_for(params or {})


def test_query_suggest_parses_firefox_shape():
    # Google "firefox" client returns [query, [suggestions...], ...]
    http = FakeHttp(lambda p: ["seed", ["seed eins", "seed zwei", 12345]])
    out = query_suggest(http, "seed", "de")
    assert out == ["seed eins", "seed zwei"]   # non-strings dropped


def test_query_suggest_handles_empty():
    assert query_suggest(FakeHttp(lambda p: None), "x", "de") == []
    assert query_suggest(FakeHttp(lambda p: ["x"]), "x", "de") == []


def test_expand_market_dedupes_and_records_depth():
    # build a minimal market (single seed + single expansion char) for determinism
    loc = Locale(lang="de", script="latin", seeds=("app",), expansion_chars=("a",))
    de = Market(cc="de", hl="de", locale=loc, store_country="de")

    def fake_json(params):
        q = params["q"]
        if q == "app":
            return ["app", ["app finanzen", "app rezepte"]]
        if q == "app a":
            return ["app a", ["app rezepte", "app auto"]]  # 1 dup, 1 fresh
        return [q, []]

    http = FakeHttp(fake_json)
    recs = expand_market(http, de, depth=1)

    phrases = [r["phrase"] for r in recs]
    assert phrases == ["app finanzen", "app rezepte", "app auto"]  # dedup keeps first
    assert recs[0]["depth"] == 0 and recs[-1]["depth"] == 1
    assert all(r["market"] == "de" for r in recs)


def test_probe_parses_itunes_results_and_scores():
    jp = LocaleRegistry().market("jp")
    payload = {
        "resultCount": 2,
        "results": [
            {"trackId": 1, "trackName": "A", "averageUserRating": 4.0,
             "userRatingCount": 500, "price": 0,
             "currentVersionReleaseDate": "2026-01-01T00:00:00Z",
             "languageCodesISO2A": ["JA", "EN"], "genres": ["Finance"]},
            {"trackId": 2, "trackName": "B", "averageUserRating": 2.0,
             "userRatingCount": 10, "price": 0,
             "currentVersionReleaseDate": "2020-01-01T00:00:00Z",
             "languageCodesISO2A": ["EN"], "genres": ["Finance"]},
        ],
    }
    http = FakeHttp(lambda p: payload)
    rec = probe(http, "配当 管理", jp)
    assert rec["result_count"] == 2
    assert rec["market"] == "jp"
    assert rec["top"][0]["has_local_lang"] is True     # JA present
    assert rec["top"][1]["has_local_lang"] is False
    assert 0.0 < rec["supply_quality"] < 1.0
    # the search hit the JP storefront
    assert http.calls[0][1]["country"] == "jp"
