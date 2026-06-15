from niche_radar.analysis.gap import _competitor_fit, credible, gap_scores, noise_regex
from niche_radar.core.locale import LocaleRegistry
from niche_radar.core.storage import Workspace


def test_competitor_fit_sweet_spot():
    assert _competitor_fit(0) == 0.3      # noise
    assert _competitor_fit(2) == 0.3
    assert _competitor_fit(3) == 1.15     # sweet spot
    assert _competitor_fit(25) == 1.15
    assert _competitor_fit(26) == 1.0
    assert _competitor_fit(40) == 1.0
    assert _competitor_fit(41) == 0.7     # red ocean


def test_supply_quality_formula():
    from niche_radar.sources.itunes_supply import supply_metrics
    # perfect supply: 5.0 rating, >=1000 ratings, fresh, fully localized -> ~1.0
    top = [{"rating": 5.0, "rating_count": 2000, "days_since_update": 0, "has_local_lang": True}]
    assert supply_metrics(top)["supply_quality"] == 1.0
    # empty supply -> 0.0 (max weakness)
    assert supply_metrics([])["supply_quality"] == 0.0


def test_credible_filters_noise_and_thin_competition():
    de = LocaleRegistry().market("de")
    noise = noise_regex(de)
    assert credible({"result_count": 5, "phrase": "rezepte app"}, noise) is True
    assert credible({"result_count": 2, "phrase": "rezepte app"}, noise) is False  # <3
    assert credible({"result_count": 9, "phrase": "iphone bedeutung"}, noise) is False  # noise
    assert credible({"result_count": 9, "phrase": "stock alert"}, noise) is False  # universal noise


def test_gap_scores_end_to_end(tmp_path):
    ws = Workspace(tmp_path)
    de = LocaleRegistry().market("de")
    ws.write("de", "suggest", [
        {"market": "de", "phrase": "rezepte planer app", "rank": 0, "depth": 0},
        {"market": "de", "phrase": "kfz kosten app", "rank": 1, "depth": 0},
    ], day="2026-01-01")
    ws.write("de", "supply", [
        # strong demand (rank 0) + weak supply + sweet-spot competitors -> high gap
        {"market": "de", "phrase": "rezepte planer app", "result_count": 8,
         "supply_quality": 0.1, "top": [{"name": "WeakApp"}], "avg_rating": 3.0,
         "freshest_days": 200, "local_lang_share": 0.5},
        # strong supply -> low gap
        {"market": "de", "phrase": "kfz kosten app", "result_count": 8,
         "supply_quality": 0.9, "top": [{"name": "StrongApp"}], "avg_rating": 4.8,
         "freshest_days": 5, "local_lang_share": 1.0},
    ], day="2026-01-01")

    rows = gap_scores(ws, de, day="2026-01-01")
    assert rows[0]["phrase"] == "rezepte planer app"   # weak-supply phrase ranks first
    assert rows[0]["gap"] > rows[1]["gap"]
    assert all(r["credible"] for r in rows)
