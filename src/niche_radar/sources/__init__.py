"""Source registry + dependency-aware ordering.

M1 ships two sources (one demand, one supply); M2 adds the rest. Register a new source
by adding its instance to ``_SOURCES``.
"""
from __future__ import annotations

from .apple_charts import AppleCharts
from .apple_reviews import AppleReviews
from .base import CollectStatus, Source, SourceResult
from .google_suggest import GoogleSuggest
from .itunes_supply import ItunesSupply
from .play_reviews import PlayReviews
from .reddit_demand import RedditDemand

_SOURCES: dict[str, Source] = {
    s.name: s for s in (
        GoogleSuggest(),
        AppleCharts(),
        ItunesSupply(),
        AppleReviews(),
        PlayReviews(),
        RedditDemand(),
    )
}


def scope_of(source: Source) -> str:
    return getattr(source, "scope", "market")


def all_sources() -> list[str]:
    return list(_SOURCES)


def get_source(name: str) -> Source:
    if name not in _SOURCES:
        raise KeyError(f"unknown source '{name}'. Known: {', '.join(_SOURCES)}")
    return _SOURCES[name]


def ordered(names: "list[str] | None" = None) -> list[Source]:
    """Topologically order sources so each runs after the ones it `requires`."""
    selected = list(_SOURCES) if names is None else list(names)
    selected_set = set(selected)
    resolved: list[str] = []
    seen: set[str] = set()

    def visit(name: str, stack: tuple) -> None:
        if name in seen:
            return
        if name in stack:
            raise ValueError(f"circular source dependency: {' -> '.join(stack + (name,))}")
        for dep in _SOURCES[name].requires:
            if dep in selected_set:
                visit(dep, stack + (name,))
        seen.add(name)
        resolved.append(name)

    for n in selected:
        visit(n, ())
    return [_SOURCES[n] for n in resolved]


__all__ = ["CollectStatus", "Source", "SourceResult",
           "all_sources", "get_source", "ordered", "scope_of"]
