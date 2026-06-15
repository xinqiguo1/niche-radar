from pathlib import Path

import pytest

from niche_radar.core.errors import LocaleNotFound
from niche_radar.core.locale import LocaleRegistry

FIXTURE_LOCALES = Path(__file__).parent / "fixtures" / "locales"


def test_builtin_markets_load():
    reg = LocaleRegistry()
    assert set(reg.markets()) >= {"jp", "de", "es", "mx"}


def test_shared_locale_mx_es():
    reg = LocaleRegistry()
    mx, es = reg.market("mx"), reg.market("es")
    assert mx.lang == es.lang == "es"
    assert mx.locale is es.locale          # one locale object backs both markets
    assert mx.store_country == "mx"        # but distinct storefronts
    assert es.store_country == "es"
    assert mx.hl == "es-419"


def test_cjk_locale_fields():
    jp = LocaleRegistry().market("jp")
    assert jp.locale.script == "cjk"
    assert jp.locale.seeds                 # non-empty
    assert "ads" in jp.locale.complaint_themes


def test_unknown_market_raises():
    with pytest.raises(LocaleNotFound):
        LocaleRegistry().market("zz")


def test_user_dir_overlay_adds_and_overrides():
    reg = LocaleRegistry(user_dir=FIXTURE_LOCALES)
    # adds a brand-new market with zero code changes
    assert "pl" in reg.markets()
    pl = reg.market("pl")
    assert pl.lang == "pl"
    assert pl.locale.seeds[0] == "aplikacja"
    # overlay wins over the packaged registry
    assert reg.market("de").store_country == "at"
