"""Mutual fund tools: search, single-fund profile, category rankings."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

import pandas as pd

from ...analytics import compare, metrics
from ...config import MF_DIR, load_settings
from ...data import mutual_funds as mf
from .base import Source, ToolResult, tool

AMFI_SOURCE = Source("AMFI: daily NAV of all schemes", mf.AMFI_NAV_URL)
RANKINGS_URL = "https://github.com/krishnab1810/india-invest-guide/blob/main/data/mutual_funds/fund_metrics.csv"


@lru_cache(maxsize=1)
def _master() -> pd.DataFrame:
    return mf.fetch_amfi_nav_master()


def _rankings() -> pd.DataFrame:
    path = MF_DIR / "fund_metrics.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


@tool("fund_search", "Find mutual fund schemes by name words (e.g. 'parag parikh flexi', 'hdfc mid cap'). "
      "Returns AMFI scheme codes, category, plan (Direct/Regular), option (Growth/IDCW) and latest NAV. "
      "Prefer Direct-Growth schemes for analysis.",
      {"query": {"type": "string"},
       "direct_growth_only": {"type": "boolean", "default": True}},
      ["query"], group="funds")
def fund_search(query: str, direct_growth_only: bool = True) -> ToolResult:
    m = _master()
    words = query.lower().split()
    hits = m[m["scheme_name"].str.lower().apply(lambda n: all(w in n for w in words))]
    if direct_growth_only:
        hits = hits[(hits["plan"] == "Direct") & (hits["option"] == "Growth")]
    cols = ["scheme_code", "scheme_name", "fund_house", "category", "plan", "option", "nav", "nav_date"]
    src = Source(AMFI_SOURCE.title, AMFI_SOURCE.url, date.today().isoformat())
    return ToolResult({"matches": hits[cols].head(15), "total_matches": len(hits)}, [src])


@tool("fund_profile", "Full analysis of one mutual fund by AMFI scheme code: 1/3/5-year CAGR, volatility, "
      "Sharpe, Sortino, worst fall, beta/alpha vs a Nifty 50 index fund, rolling-return consistency, "
      "and its rank within its SEBI category.",
      {"scheme_code": {"type": "integer"}}, ["scheme_code"], group="funds")
def fund_profile(scheme_code: int) -> ToolResult:
    settings = load_settings()
    rf = settings["risk_free_rate"]
    nav = mf.fetch_nav_history(int(scheme_code))
    if nav.empty:
        raise ValueError(f"No NAV history for scheme {scheme_code}.")
    bench_info = mf.find_fund(_master(), settings["mutual_funds"]["benchmark_fund_query"])
    bench = mf.fetch_nav_history(int(bench_info["scheme_code"])) if bench_info is not None else None
    row = metrics.full_profile(nav, rf, bench)
    meta = _master().set_index("scheme_code")
    if int(scheme_code) in meta.index:
        m = meta.loc[int(scheme_code)]
        row.update({"scheme_name": m["scheme_name"], "fund_house": m["fund_house"],
                    "category": m["category"], "plan": m["plan"], "option": m["option"]})
    if bench_info is not None:
        row["benchmark"] = bench_info["scheme_name"]
    rk = _rankings()
    if not rk.empty and int(scheme_code) in set(rk["scheme_code"]):
        r = rk[rk["scheme_code"] == int(scheme_code)].iloc[0]
        row["category_rank"] = r.get("category_rank")
        row["funds_in_category"] = r.get("funds_in_category")
        row["composite_score_pctile"] = r.get("composite_score")
    row["risk_free_rate_used"] = rf
    today = date.today().isoformat()
    srcs = [Source(f"mfapi.in: NAV history of scheme {scheme_code}",
                   mf.MFAPI_URL.format(code=scheme_code), today),
            Source(AMFI_SOURCE.title, AMFI_SOURCE.url, today)]
    if "category_rank" in row:
        srcs.append(Source("india-invest-guide: category rankings", RANKINGS_URL))
    return ToolResult(row, srcs)


@tool("category_ranking", "Top mutual funds in one SEBI category from the nightly ranking. Equity: Large Cap "
      "Fund, Large & Mid Cap Fund, Flexi Cap Fund, Multi Cap Fund, Mid Cap Fund, Small Cap Fund, Focused Fund, "
      "Value Fund, ELSS. Debt: Overnight Fund, Liquid Fund, Money Market Fund, Short Duration Fund, Corporate "
      "Bond Fund, Banking and PSU Fund, Gilt Fund, Dynamic Bond. Hybrid: Arbitrage Fund, Conservative Hybrid "
      "Fund, Balanced Advantage / Dynamic Asset Allocation, Aggressive Hybrid Fund, Multi Asset Allocation. "
      "Includes category medians; equity categories also show how many beat the Nifty 50.",
      {"category": {"type": "string"},
       "top_n": {"type": "integer", "default": 10},
       "sort_by": {"type": "string", "default": "composite_score",
                   "description": "composite_score, cagr_3y, cagr_5y, sharpe_3y, max_drawdown_5y"}},
      ["category"], group="funds")
def category_ranking(category: str, top_n: int = 10, sort_by: str = "composite_score") -> ToolResult:
    rk = _rankings()
    if rk.empty:
        raise ValueError("Rankings file not found; run scripts/update_data.py first.")
    cats = {c.lower(): c for c in rk["category"].unique()}
    key = category.lower()
    match = cats.get(key) or next((v for k, v in cats.items() if key in k), None)
    if match is None:
        raise ValueError(f"Unknown category '{category}'. Available: {sorted(cats.values())}")
    g = rk[rk["category"] == match]
    asc = sort_by == "volatility_3y"
    top = g.sort_values(sort_by, ascending=asc, na_position="last").head(int(top_n))
    cols = ["scheme_code", "scheme_name", "fund_house", "category_rank", "cagr_1y", "cagr_3y", "cagr_5y",
            "volatility_3y", "sharpe_3y", "max_drawdown_5y", "roll3y_pct_positive", "composite_score"]
    summ_path = MF_DIR / "category_summary.csv"
    summary = None
    if summ_path.exists():
        s = pd.read_csv(summ_path).set_index("category")
        summary = s.loc[match].to_dict() if match in s.index else None
    return ToolResult({"category": match, "funds_in_category": len(g), "top": top[cols],
                       "category_summary": summary,
                       "method": "composite_score = mean percentile of 3Y/5Y CAGR, Sharpe, Sortino, "
                                 "worst fall and rolling-return consistency; funds < 3 years old unranked"},
                      [Source("india-invest-guide: category rankings (AMFI + mfapi.in data)", RANKINGS_URL)])
