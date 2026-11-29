"""Relative valuation: how a stock's ratios compare with its sector peers.

The output is descriptive ("cheaper than sector peers on P/E"), never a
buy/sell/hold call. A low P/E can mean a bargain or a business in trouble.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Ratio -> True if a LOWER value means "cheaper".
VALUATION_RATIOS = {"pe": True, "pb": True}
# Quality ratios -> True if HIGHER is better.
QUALITY_RATIOS = {"roe": True, "net_margin": True, "debt_to_equity": False}


def _band(rel: float, lower_is_cheaper: bool = True) -> str:
    if rel is None or np.isnan(rel):
        return "n/a"
    if rel < 0.8:
        return "cheaper than peers" if lower_is_cheaper else "below peers"
    if rel > 1.2:
        return "more expensive than peers" if lower_is_cheaper else "above peers"
    return "in line with peers"


def sector_relative(fund: pd.DataFrame, group_col: str = "sector",
                    min_peers: int = 2) -> pd.DataFrame:
    """Add sector medians, each stock's ratio relative to that median, and a label."""
    df = fund.copy()
    for col in ("pe", "pb"):
        if col in df:
            # Negative or zero P/E (loss-making) or P/B has no valuation meaning.
            df.loc[df[col] <= 0, col] = np.nan
    peer_count = df.groupby(group_col)["symbol"].transform("count")
    for col in list(VALUATION_RATIOS) + list(QUALITY_RATIOS):
        if col not in df:
            continue
        med = df.groupby(group_col)[col].transform("median")
        df[f"{col}_sector_median"] = med.where(peer_count >= min_peers)
        df[f"{col}_vs_sector"] = df[col] / df[f"{col}_sector_median"]
    for col, lower_cheaper in VALUATION_RATIOS.items():
        if f"{col}_vs_sector" in df:
            df[f"{col}_label"] = df[f"{col}_vs_sector"].apply(lambda r: _band(r, lower_cheaper))
    df["peers_in_sample"] = peer_count
    return df


def earnings_yield(pe: float) -> float:
    """1 / P/E: the profit you 'buy' per rupee invested. Easy to compare with bond yields."""
    return 1 / pe if pe and pe > 0 else np.nan


def position_in_52w_range(price: float, low: float, high: float) -> float:
    """0 = at 52-week low, 1 = at 52-week high."""
    if any(v is None or np.isnan(v) for v in (price, low, high)) or high <= low:
        return np.nan
    return (price - low) / (high - low)
