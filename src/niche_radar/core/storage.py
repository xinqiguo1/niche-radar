"""JSONL workspace.

Ported from ``collectors/util.py``. The hardcoded ``DATA_DIR = "data/raw"`` is gone;
the root is injected via ``Workspace(root)`` so the library makes no assumption about
the caller's working directory.

Layout: ``{root}/raw/{day}/{market}/{name}.jsonl`` for collected data,
``{root}/analysis/{day}/`` for analysis outputs.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Iterable, Optional


def today() -> str:
    return datetime.date.today().isoformat()


class Workspace:
    def __init__(self, root: str | Path = "niche-radar-data"):
        self.root = Path(root)

    # --- raw collected data ---
    def raw_path(self, market: str, name: str, day: Optional[str] = None) -> Path:
        d = self.root / "raw" / (day or today()) / market
        d.mkdir(parents=True, exist_ok=True)
        return d / f"{name}.jsonl"

    def write(self, market: str, name: str, records: Iterable[dict],
              day: Optional[str] = None) -> Path:
        path = self.raw_path(market, name, day)
        append_jsonl(path, records)
        return path

    def read(self, market: str, name: str, day: Optional[str] = None) -> list[dict]:
        return read_jsonl(self.raw_path(market, name, day))

    # --- analysis outputs ---
    def analysis_dir(self, day: Optional[str] = None) -> Path:
        d = self.root / "analysis" / (day or today())
        d.mkdir(parents=True, exist_ok=True)
        return d


def append_jsonl(path: str | Path, records: Iterable[dict]) -> None:
    with open(path, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def write_jsonl(path: str | Path, records: Iterable[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_jsonl(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
