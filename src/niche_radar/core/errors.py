"""Shared exception/sentinel types."""


class NicheRadarError(Exception):
    """Base class for all niche-radar errors."""


class LocaleNotFound(NicheRadarError):
    """A requested market/locale is not registered."""


class MissingDependency(NicheRadarError):
    """An optional dependency (e.g. google-play-scraper) is required but not installed."""
