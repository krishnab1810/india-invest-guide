"""Mutual fund data from AMFI (all schemes, latest NAV) and mfapi.in (NAV history).

Sources
- AMFI NAVAll.txt: official daily NAV file for every scheme in India.
- mfapi.in: free API that serves the full NAV history of a scheme by AMFI code.
"""

from __future__ import annotations

import re
import time
from typing import Iterable

import pandas as pd
import requests

AMFI_NAV_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
MFAPI_URL = "https://api.mfapi.in/mf/{code}"
HEADERS = {"User-Agent": "Mozilla/5.0 (india-invest-guide data refresh)"}

_CATEGORY_RE = re.compile(r"^(?P<structure>.+?)\s*Schemes?\s*\((?P<body>.+)\)\s*$", re.I)


def _split_category(header: str) -> tuple[str, str, str]:
    """'Open Ended Schemes(Equity Scheme - Large Cap Fund)' -> ('Open Ended', 'Equity Scheme', 'Large Cap Fund')."""
    m = _CATEGORY_RE.match(header.strip())
    if not m:
        return "", "", header.strip()
    structure = m.group("structure").strip()
    body = m.group("body").strip()
    if " - " in body:
        asset_class, category = body.split(" - ", 1)
    else:
        asset_class, category = body, body
    return structure, asset_class.strip(), category.strip()


def classify_plan(name: str) -> tuple[str, str]:
    """Return (plan, option) from a scheme name, e.g. ('Direct', 'Growth')."""
    low = name.lower()
    plan = "Direct" if "direct" in low else "Regular"
    if any(k in low for k in ("idcw", "dividend", "payout", "reinvest", "bonus")):
        option = "IDCW"
    elif "growth" in low:
        option = "Growth"
    else:
        option = "Other"
    return plan, option


def parse_amfi_nav_text(text: str) -> pd.DataFrame:
    """Parse the AMFI NAVAll.txt format into one row per scheme."""
    rows = []
    structure = asset_class = category = fund_house = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("Scheme Code"):
            continue
        parts = line.split(";")
        if len(parts) >= 6 and parts[0].strip().isdigit():
            code, isin_growth, isin_reinv, name, nav, date = (p.strip() for p in parts[:6])
            plan, option = classify_plan(name)
            rows.append({
                "scheme_code": int(code),
                "isin_growth": isin_growth if isin_growth not in ("", "-") else None,
                "isin_reinvest": isin_reinv if isin_reinv not in ("", "-") else None,
                "scheme_name": name,
                "nav": pd.to_numeric(nav, errors="coerce"),
                "nav_date": pd.to_datetime(date, format="%d-%b-%Y", errors="coerce"),
                "fund_house": fund_house,
                "structure": structure,
                "asset_class": asset_class,
                "category": category,
                "plan": plan,
                "option": option,
            })
        elif "Schemes" in line and "(" in line:
            structure, asset_class, category = _split_category(line)
        elif ";" not in line:
            fund_house = line
    return pd.DataFrame(rows)


def fetch_amfi_nav_master(timeout: int = 60) -> pd.DataFrame:
    resp = requests.get(AMFI_NAV_URL, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    return parse_amfi_nav_text(resp.text)


def select_funds(master: pd.DataFrame, categories: Iterable[str],
                 plan: str = "Direct", option: str = "Growth") -> pd.DataFrame:
    """Open-ended equity funds in the given categories, one plan/option each."""
    cats = {c.lower() for c in categories}
    df = master[
        master["category"].str.lower().isin(cats)
        & (master["plan"] == plan)
        & (master["option"] == option)
        & master["structure"].str.lower().str.startswith("open")
    ]
    return df.drop_duplicates("scheme_code").reset_index(drop=True)


def find_fund(master: pd.DataFrame, query: str, plan: str = "Direct",
              option: str = "Growth") -> pd.Series | None:
    """Find a scheme whose name contains every word of `query`."""
    words = query.lower().split()
    mask = master["scheme_name"].str.lower().apply(lambda n: all(w in n for w in words))
    hits = master[mask & (master["plan"] == plan) & (master["option"] == option)]
    if hits.empty:
        return None
    # Prefer the shortest name: usually the plain scheme rather than a variant.
    return hits.loc[hits["scheme_name"].str.len().idxmin()]


def parse_mfapi_json(payload: dict) -> pd.Series:
    """mfapi.in JSON -> NAV series indexed by date (ascending)."""
    data = payload.get("data") or []
    if not data:
        return pd.Series(dtype=float)
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    s = df.dropna().set_index("date")["nav"].sort_index()
    s = s[~s.index.duplicated(keep="last")]
    s = s[s > 0]
    s.name = str(payload.get("meta", {}).get("scheme_code", ""))
    return s


def fetch_nav_history(code: int, session: requests.Session | None = None,
                      timeout: int = 30, retries: int = 2) -> pd.Series:
    sess = session or requests.Session()
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = sess.get(MFAPI_URL.format(code=code), headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return parse_mfapi_json(resp.json())
        except Exception as err:  # network hiccups are common; retry a couple of times
            last_err = err
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"NAV history for {code} failed: {last_err}")
