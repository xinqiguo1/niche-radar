"""rivals tests — no network, no hardcoded research subjects."""
from niche_radar.analysis import rivals
from niche_radar.core.locale import LocaleRegistry
from niche_radar.core.storage import Workspace


class FakeHttp:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def get_json(self, url, params=None, timeout=20):
        self.calls.append(params)
        return {"results": self.results}


def test_profile_extracts_fields():
    it = LocaleRegistry().market("it")
    p = rivals.profile({
        "trackId": 7, "trackName": "Quiz X", "sellerName": "Acme",
        "averageUserRating": 4.5, "userRatingCount": 1200, "price": 0,
        "currentVersionReleaseDate": "2026-01-01T00:00:00Z",
        "languageCodesISO2A": ["IT", "EN"], "description": "x" * 300,
    }, it.lang)
    assert p["app_id"] == 7
    assert p["n_languages"] == 2
    assert p["has_local_lang"] is True          # IT present
    assert len(p["desc_snippet"]) == 160        # truncated


def test_dig_dedupes_across_queries_and_sorts_by_volume():
    it = LocaleRegistry().market("it")
    http = FakeHttp([
        {"trackId": 1, "trackName": "A", "userRatingCount": 10, "averageUserRating": 4.0},
        {"trackId": 2, "trackName": "B", "userRatingCount": 999, "averageUserRating": 3.0},
    ])
    res = rivals.dig(http, it, ["quiz a", "quiz b"], fetch_reviews=False)
    assert res["market"] == "it"
    assert res["n_rivals"] == 2                  # deduped across the two queries
    assert [r["app_id"] for r in res["rivals"]] == [2, 1]   # sorted by rating volume
    assert http.calls[0]["country"] == "it"      # hit the IT storefront


def test_write_result_slugifies(tmp_path):
    ws = Workspace(tmp_path)
    res = {"market": "it", "queries": ["Quiz Patente!"], "n_rivals": 0, "rivals": []}
    path = rivals.write_result(ws, res, day="2026-01-01")
    assert path.endswith("rivals_it_quiz-patente.json")
