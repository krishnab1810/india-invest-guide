"""India interest rates from FRED (Federal Reserve Bank of St. Louis), which republishes OECD data.

Monthly averages: the 10-year government bond (G-sec) yield and the 3-month interbank rate.
"""

from __future__ import annotations

import io
import time

import pandas as pd
import requests

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
FRED_PAGE = "https://fred.stlouisfed.org/series/{sid}"


def parse_fred_csv(text: str) -> pd.Series:
    df = pd.read_csv(io.StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    s = pd.to_numeric(df[val_col], errors="coerce")
    s.index = pd.to_datetime(df[date_col])
    return (s.dropna() / 100).rename(val_col)        # percent -> fraction, like every other rate here


def fetch_series(sid: str, tries: int = 3, timeout: int = 90) -> pd.Series:
    last: Exception | None = None
    for i in range(tries):
        try:
            resp = requests.get(FRED_CSV.format(sid=sid), timeout=timeout,
                                headers={"User-Agent": "india-invest-guide (research project)"})
            resp.raise_for_status()
            return parse_fred_csv(resp.text)
        except Exception as err:   # FRED is slow at times; retry
            last = err
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"FRED {sid} failed: {last}")


def summary(series: dict[str, pd.Series]) -> dict:
    """Latest value, change over 3 and 12 months, and the term spread when both series exist."""
    out: dict = {}
    for name, s in series.items():
        if s.empty:
            continue
        last = s.iloc[-1]

        def ago(months: int):
            past = s.loc[:s.index[-1] - pd.DateOffset(months=months)]
            return None if past.empty else float(last - past.iloc[-1])
        out[name] = {"latest": float(last), "month": s.index[-1].strftime("%Y-%m"),
                     "change_3m": ago(3), "change_12m": ago(12),
                     "high_5y": float(s.loc[s.index[-1] - pd.DateOffset(years=5):].max()),
                     "low_5y": float(s.loc[s.index[-1] - pd.DateOffset(years=5):].min())}
    long_name = next((k for k in out if "10-year" in k), None)
    short_name = next((k for k in out if "3-month" in k), None)
    if long_name and short_name and out[long_name]["month"] == out[short_name]["month"]:
        out["term_spread"] = {"latest": out[long_name]["latest"] - out[short_name]["latest"],
                              "month": out[long_name]["month"],
                              "meaning": "10-year yield minus 3-month rate; negative (inverted) spreads "
                                         "have often come before slowdowns."}
    return out
