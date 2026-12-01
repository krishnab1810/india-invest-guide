"""Comparison tables: funds within a category, and equities vs mutual funds vs index."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import metrics

RANK_COLUMNS = {  # metric -> higher is better?
    "cagr_3y": True,
    "cagr_5y": True,
    "sharpe_3y": True,
    "sortino_3y": True,
    "max_drawdown_5y": True,   # drawdowns are negative, so closer to 0 (higher) is better
    "roll3y_pct_positive": True,
}


def profile_many(series: dict[str, pd.Series], rf: float,
                 benchmark: pd.Series | None = None) -> pd.DataFrame:
    rows = []
    for key, s in series.items():
        row = metrics.full_profile(s, rf, benchmark)
        row["id"] = key
        rows.append(row)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).set_index("id")


def rank_within_category(df: pd.DataFrame, category_col: str = "category",
                         min_history_years: float = 3) -> pd.DataFrame:
    """Percentile rank (1.0 = best in category) for each metric, plus a composite score.

    Funds with less than `min_history_years` of NAV history are left unranked:
    a fund that only existed in a bull market would otherwise look unfairly good.
    """
    out = df.copy()
    eligible = out["history_years"] >= min_history_years
    for col, higher_better in RANK_COLUMNS.items():
        if col not in out:
            continue
        ranked = out[eligible].groupby(category_col)[col].rank(pct=True, ascending=higher_better)
        out[f"{col}_pctile"] = ranked
    pct_cols = [c for c in out.columns if c.endswith("_pctile")]
    out["composite_score"] = out[pct_cols].mean(axis=1, skipna=True)
    out.loc[~eligible, "composite_score"] = np.nan
    out["category_rank"] = (out[eligible].groupby(category_col)["composite_score"]
                            .rank(ascending=False, method="min"))
    out["funds_in_category"] = out.groupby(category_col)["scheme_name"].transform("count")
    return out


def category_summary(funds: pd.DataFrame, bench_row: dict | None = None,
                     category_col: str = "category") -> pd.DataFrame:
    """Median performance per category, and how many funds beat the benchmark."""
    g = funds.groupby(category_col)
    summary = pd.DataFrame({
        "funds": g.size(),
        "median_cagr_1y": g["cagr_1y"].median(),
        "median_cagr_3y": g["cagr_3y"].median(),
        "median_cagr_5y": g["cagr_5y"].median(),
        "median_volatility_3y": g["volatility_3y"].median(),
        "median_sharpe_3y": g["sharpe_3y"].median(),
        "median_max_drawdown_5y": g["max_drawdown_5y"].median(),
    })
    if bench_row is not None:
        for label in ("3y", "5y"):
            b = bench_row.get(f"cagr_{label}", np.nan)
            col = f"cagr_{label}"
            has = funds[col].notna()
            beat = funds[has & (funds[col] > b)].groupby(category_col).size()
            total = funds[has].groupby(category_col).size()
            summary[f"pct_beating_benchmark_{label}"] = (beat / total).reindex(summary.index).fillna(0)
    return summary.sort_values("median_cagr_3y", ascending=False)


def asset_type_comparison(stocks: pd.DataFrame, funds: pd.DataFrame,
                          indices: pd.DataFrame) -> pd.DataFrame:
    """One row per group: typical stock, typical fund in each category, and each index."""
    cols = ["cagr_1y", "cagr_3y", "cagr_5y", "volatility_3y", "sharpe_3y", "max_drawdown_5y"]
    rows = []
    if not stocks.empty:
        r = stocks[cols].median().to_dict()
        r.update({"group": "Median stock (tracked Nifty 500 companies)", "count": len(stocks)})
        rows.append(r)
    if not funds.empty:
        for cat, g in funds.groupby("category"):
            r = g[cols].median().to_dict()
            r.update({"group": f"Median fund: {cat}", "count": len(g)})
            rows.append(r)
    for name, row in indices.iterrows():
        r = {c: row.get(c, np.nan) for c in cols}
        r.update({"group": f"Index: {name}", "count": 1})
        rows.append(r)
    return pd.DataFrame(rows).set_index("group")[["count"] + cols]
