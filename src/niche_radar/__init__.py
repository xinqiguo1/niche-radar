"""niche-radar: find underserved app-market niches from free data, for non-English markets."""
from .core import HttpClient, Locale, LocaleRegistry, Market, RateLimiter, Workspace

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "HttpClient", "RateLimiter", "Workspace",
    "Locale", "Market", "LocaleRegistry",
]
