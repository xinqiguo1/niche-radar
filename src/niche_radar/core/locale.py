"""Locale-as-data: markets and languages loaded from TOML, not hardcoded.

The headline feature. A *market* is a country code mapped to a *locale* (language)
plus an App Store storefront. One locale can power several markets (``es`` powers both
``es`` and ``mx``). Adding a market = adding TOML, never editing Python.

Resolution order (later wins): packaged ``data/locales/`` first, then an optional user
directory (``user_dir=`` or ``$NICHE_RADAR_LOCALES``) overlaid on top, so users extend
or override without forking.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Optional

from .errors import LocaleNotFound

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - exercised on 3.9/3.10
    import tomli as tomllib


@dataclass(frozen=True)
class Locale:
    lang: str
    script: str  # "latin" | "cjk" | "rtl" — drives tokenization & expansion
    seeds: tuple[str, ...] = ()
    expansion_chars: tuple[str, ...] = ()
    stop_words: frozenset = frozenset()
    noise_patterns: tuple[str, ...] = ()
    complaint_themes: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Market:
    cc: str
    hl: str  # Google suggest "hl" param
    locale: Locale
    store_country: str  # App Store / iTunes country code

    @property
    def lang(self) -> str:
        return self.locale.lang


def _load_toml(path: Path) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def _locale_from_toml(data: dict) -> Locale:
    return Locale(
        lang=data["lang"],
        script=data.get("script", "latin"),
        seeds=tuple(data.get("seeds", [])),
        expansion_chars=tuple(data.get("expansion_chars", [])),
        stop_words=frozenset(data.get("stop_words", [])),
        noise_patterns=tuple(data.get("noise_patterns", [])),
        complaint_themes={k: list(v) for k, v in data.get("complaint_themes", {}).items()},
    )


class LocaleRegistry:
    """Loads markets, locales and genres from packaged + user TOML files."""

    def __init__(self, *, builtin: bool = True, user_dir: Optional[str | Path] = None):
        self._locales: dict[str, Locale] = {}
        self._markets_raw: dict[str, dict] = {}
        self._genres: dict[str, str] = {}

        dirs: list[Path] = []
        if builtin:
            dirs.append(Path(str(resources.files("niche_radar").joinpath("data/locales"))))
        env_dir = os.environ.get("NICHE_RADAR_LOCALES")
        if env_dir:
            dirs.append(Path(env_dir))
        if user_dir:
            dirs.append(Path(user_dir))

        for d in dirs:
            if d.is_dir():
                self._load_dir(d)

    def _load_dir(self, d: Path) -> None:
        for toml_path in sorted(d.glob("*.toml")):
            name = toml_path.stem
            if name == "_markets":
                self._markets_raw.update(_load_toml(toml_path))
            elif name == "_genres":
                self._genres.update(_load_toml(toml_path).get("genres", {}))
            elif name.startswith("_"):
                continue
            else:
                loc = _locale_from_toml(_load_toml(toml_path))
                self._locales[loc.lang] = loc  # later dir overrides

    def markets(self) -> list[str]:
        return sorted(self._markets_raw)

    def has_market(self, cc: str) -> bool:
        return cc in self._markets_raw

    def market(self, cc: str) -> Market:
        if cc not in self._markets_raw:
            raise LocaleNotFound(
                f"market '{cc}' not registered. Available: {', '.join(self.markets())}"
            )
        m = self._markets_raw[cc]
        lang = m["lang"]
        if lang not in self._locales:
            raise LocaleNotFound(f"market '{cc}' references missing locale '{lang}.toml'")
        return Market(
            cc=cc,
            hl=m.get("hl", lang),
            locale=self._locales[lang],
            store_country=m.get("store_country", cc),
        )

    def genres(self) -> dict[str, str]:
        return dict(self._genres)
