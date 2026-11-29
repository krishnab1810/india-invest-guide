"""Paths and settings shared across the project."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = ROOT / "config" / "settings.json"

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"          # large downloads, not committed (see .gitignore)
EQUITY_DIR = DATA_DIR / "equity"
MF_DIR = DATA_DIR / "mutual_funds"
COMPARE_DIR = DATA_DIR / "comparison"
REPORTS_DIR = ROOT / "reports"

TRADING_DAYS = 252


def load_settings(path: Path = CONFIG_FILE) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def ensure_dirs() -> None:
    for d in (RAW_DIR, EQUITY_DIR, MF_DIR, COMPARE_DIR, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)
