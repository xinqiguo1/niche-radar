"""The Source contract.

A source collects raw records for one market and writes them to the Workspace. It is
deliberately thin — a Protocol with a handful of attributes and two methods, not a
plugin framework. Network fragility is first-class: ``preflight`` lets a source declare
itself unreachable (SNI block, GDPR wall) and return SKIPPED with a human reason instead
of crashing the run.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol, runtime_checkable

from ..core.http import HttpClient
from ..core.locale import Market
from ..core.storage import Workspace


class CollectStatus(str, Enum):
    OK = "ok"            # ran and produced records
    EMPTY = "empty"      # ran fine, found nothing
    PARTIAL = "partial"  # some markets/items succeeded, some degraded
    SKIPPED = "skipped"  # preflight failed (block / wall) — expected, not an error


@dataclass
class SourceResult:
    name: str
    market: str
    status: CollectStatus
    count: int = 0
    reason: str = ""               # human-readable, surfaced in the CLI status table
    records: list = field(default_factory=list)


@runtime_checkable
class Source(Protocol):
    name: str
    kind: str                      # "demand" | "supply" | "hybrid"
    scope: str                     # "market" (per market) | "global" (run once)
    requires: tuple               # names of sources whose output this one reads

    def preflight(self, market: Market, http: HttpClient) -> "str | None":
        """Return ``None`` if reachable, else a reason string (-> SKIPPED)."""

    def collect(self, market: Market, ws: Workspace, http: HttpClient, **opts) -> SourceResult:
        ...
