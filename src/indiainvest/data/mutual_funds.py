"""Mutual fund data from AMFI (all schemes, latest NAV) and mfapi.in (NAV history).

Sources
- AMFI NAVAll.txt: official daily NAV file for every scheme in India.
- mfapi.in: free API that serves the full NAV history of a scheme by AMFI code.
"""

from __future__ import annotations

import io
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


# AMFI lists some categories under an older label as well as the current SEBI name.
CATEGORY_ALIASES = {
    "Banking and PSU Debt Fund": "Banking and PSU Fund",
    "Short Term Fund": "Short Duration Fund",
    "Ultra Short Term Fund": "Ultra Short Duration Fund",
    "Medium Term Fund": "Medium Duration Fund",
    "Medium to Long Term Fund": "Medium to Long Duration Fund",
    "Long Term Fund": "Long Duration Fund",
    "Dynamic Term Fund": "Dynamic Bond",
    "Floating Interest Rates Fund": "Floater Fund",
    "Equity Savings Fund": "Equity Savings",
    "Multi Asset Allocation Fund": "Multi Asset Allocation",
    "Balanced Advantage Fund/ Dynamic Asset Allocation": "Balanced Advantage / Dynamic Asset Allocation",
    "Dynamic Asset Allocation or Balanced Advantage": "Balanced Advantage / Dynamic Asset Allocation",
}


def normalise_category(category: str) -> str:
    """One name per SEBI category (AMFI spells some two ways, e.g. 'ELSS' and 'ELSS- Tax Saver Fund')."""
    c = re.sub(r"\s+", " ", category).strip()
    if c.upper().startswith("ELSS"):
        return "ELSS"
    return CATEGORY_ALIASES.get(c, c)


def normalise_asset_class(asset_class: str) -> str:
    a = re.sub(r"\s+", " ", asset_class).strip()
    return re.sub(r"Schemes$", "Scheme", a)


def _plan_from_text(text: str) -> str | None:
    low = text.lower()
    if "direct" in low:
        return "Direct"
    if "regular" in low:
        return "Regular"
    return None


def _option_from_text(text: str) -> str | None:
    low = text.lower()
    if any(k in low for k in ("idcw", "dividend", "payout", "reinvest", "bonus")):
        return "IDCW"
    if "growth" in low:
        return "Growth"
    return None


def _column_map(header: str) -> dict[str, int]:
    """Locate columns by name so the parser survives AMFI adding or reordering columns."""
    cols = [c.strip().lower() for c in header.split(";")]
    found: dict[str, int] = {}
    for i, c in enumerate(cols):
        if "scheme code" in c:
            found.setdefault("code", i)
        elif "scheme name" in c:
            found.setdefault("name", i)
        elif "net asset value" in c or c == "nav":
            found.setdefault("nav", i)
        elif c == "date" or c.endswith(" date") or c.startswith("date"):
            found.setdefault("date", i)
        elif "isin" in c and ("growth" in c or "payout" in c):
            found.setdefault("isin_growth", i)
        elif "isin" in c and "reinvest" in c:
            found.setdefault("isin_reinvest", i)
        elif "plan" in c:
            found.setdefault("plan", i)
        elif "option" in c:
            found.setdefault("option", i)
    return found


LEGACY_COLUMNS = {"code": 0, "isin_growth": 1, "isin_reinvest": 2, "name": 3, "nav": 4, "date": 5}


def parse_amfi_nav_text(text: str) -> pd.DataFrame:
    """Parse the AMFI NAVAll.txt format into one row per scheme."""
    rows = []
    cmap = dict(LEGACY_COLUMNS)
    structure = asset_class = category = fund_house = ""

    def field(parts: list[str], key: str) -> str:
        i = cmap.get(key)
        return parts[i].strip() if i is not None and i < len(parts) else ""

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("scheme code"):
            found = _column_map(line)
            if {"code", "name", "nav"} <= found.keys():
                cmap = found
            continue
        parts = line.split(";")
        if len(parts) >= 5 and parts[0].strip().isdigit():
            name = field(parts, "name")
            name_plan, name_option = classify_plan(name)
            plan = _plan_from_text(field(parts, "plan")) or name_plan
            option = _option_from_text(field(parts, "option")) or name_option
            date_txt = field(parts, "date")
            date = pd.to_datetime(date_txt, format="%d-%b-%Y", errors="coerce")
            if pd.isna(date):
                date = pd.to_datetime(date_txt, dayfirst=True, errors="coerce")
            isin_g, isin_r = field(parts, "isin_growth"), field(parts, "isin_reinvest")
            rows.append({
                "scheme_code": int(parts[cmap["code"]].strip()),
                "isin_growth": isin_g if isin_g not in ("", "-") else None,
                "isin_reinvest": isin_r if isin_r not in ("", "-") else None,
                "scheme_name": name,
                "nav": pd.to_numeric(field(parts, "nav"), errors="coerce"),
                "nav_date": date,
                "fund_house": fund_house,
                "structure": structure,
                "asset_class": asset_class,
                "category": category,
                "plan": plan,
                "option": option,
            })
        elif "Schemes" in line and "(" in line:
            structure, asset_class, category = _split_category(line)
            asset_class = normalise_asset_class(asset_class)
            category = normalise_category(category)
        elif ";" not in line:
            fund_house = line
    return pd.DataFrame(rows)


def describe_raw_format(text: str, n_records: int = 3) -> str:
    """Header line plus a few record lines, for logs when the format needs checking."""
    out, records = [], 0
    for raw in text.splitlines():
        line = raw.strip()
        if line.lower().startswith("scheme code"):
            out.append(f"HEADER: {line}")
        elif line.split(";")[0].strip().isdigit() and records < n_records:
            out.append(f"RECORD: {line}")
            records += 1
        if records >= n_records and out and out[0].startswith("HEADER"):
            break
    return "\n".join(out)


def fetch_amfi_nav_master(timeout: int = 60) -> pd.DataFrame:
    resp = requests.get(AMFI_NAV_URL, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    print(describe_raw_format(resp.text), flush=True)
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


# ------------------------------------------------------------------ expense ratios
# AMFI publishes every scheme's Total Expense Ratio (TER). An open, MIT-licensed tracker republishes the latest
# AMFI figures daily as one CSV (github.com/captn3m0/india-mutual-fund-ter-tracker); reading that is simpler and
# steadier than AMFI's own export.
TER_URL = "https://raw.githubusercontent.com/captn3m0/india-mutual-fund-ter-tracker/main/data.csv"
TER_SOURCE = "AMFI, via the open india-mutual-fund-ter-tracker"


def _ter_key(name: str) -> str:
    s = str(name).lower().replace("&", " and ")
    s = re.sub(r"\b(the|fund|scheme|plan|direct|regular|growth|option)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def fetch_expense_ratios(session=None, url: str = TER_URL) -> pd.DataFrame:
    get = (session or requests).get
    r = get(url, timeout=60)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    need = {"Scheme Name", "Direct Plan - Total TER (%)", "Regular Plan - Total TER (%)"}
    if not need <= set(df.columns):
        raise ValueError(f"TER file columns changed: {sorted(set(df.columns))[:6]}")
    return df


def match_expense_ratios(funds: pd.DataFrame, ter: pd.DataFrame) -> pd.DataFrame:
    """scheme_code, ter_direct, ter_regular (fractions) for the funds whose names match."""
    lookup = {}
    for _, r in ter.iterrows():
        lookup.setdefault(_ter_key(r["Scheme Name"]), r)
    rows = []
    for _, f in funds.iterrows():
        m = lookup.get(_ter_key(f["scheme_name"]))
        if m is None:
            continue
        d, g = m["Direct Plan - Total TER (%)"], m["Regular Plan - Total TER (%)"]
        if pd.notna(d) and 0 < float(d) < 5:
            rows.append({"scheme_code": int(f["scheme_code"]), "ter_direct": round(float(d) / 100, 6),
                         "ter_regular": round(float(g) / 100, 6) if pd.notna(g) and float(g) > 0 else float("nan")})
    return pd.DataFrame(rows, columns=["scheme_code", "ter_direct", "ter_regular"])
