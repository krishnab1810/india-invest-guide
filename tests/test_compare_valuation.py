import numpy as np
import pandas as pd

from indiainvest.analytics import compare, valuation


def test_sector_relative_labels():
    df = pd.DataFrame({
        "symbol": ["A", "B", "C", "D"],
        "sector": ["Tech", "Tech", "Tech", "Energy"],
        "pe": [15.0, 25.0, 40.0, 10.0],
        "pb": [3.0, 4.0, 5.0, 1.0],
        "roe": [0.2, 0.25, 0.3, 0.1],
        "net_margin": [0.1, 0.2, 0.2, 0.05],
        "debt_to_equity": [0.1, 0.2, 0.0, 1.0],
    })
    out = valuation.sector_relative(df).set_index("symbol")
    assert out.loc["A", "pe_sector_median"] == 25.0
    assert out.loc["A", "pe_label"] == "cheaper than peers"
    assert out.loc["B", "pe_label"] == "in line with peers"
    assert out.loc["C", "pe_label"] == "more expensive than peers"
    # A lone stock in its sector has no peer comparison.
    assert out.loc["D", "pe_label"] == "n/a"


def test_negative_pe_is_ignored():
    df = pd.DataFrame({"symbol": ["A", "B", "C"], "sector": ["X"] * 3,
                       "pe": [-5.0, 20.0, 30.0], "pb": [1.0, 2.0, 3.0]})
    out = valuation.sector_relative(df).set_index("symbol")
    assert np.isnan(out.loc["A", "pe"])
    assert out.loc["B", "pe_sector_median"] == 25.0


def test_earnings_yield_and_range():
    assert valuation.earnings_yield(20) == 0.05
    assert np.isnan(valuation.earnings_yield(-3))
    assert valuation.position_in_52w_range(150, 100, 200) == 0.5


def test_rank_within_category_and_summary():
    funds = pd.DataFrame({
        "scheme_name": ["F1", "F2", "F3", "New"],
        "category": ["Large Cap Fund"] * 4,
        "history_years": [6, 6, 6, 1],
        "cagr_1y": [0.10, 0.12, 0.08, 0.30],
        "cagr_3y": [0.15, 0.12, 0.10, np.nan],
        "cagr_5y": [0.14, 0.13, 0.09, np.nan],
        "volatility_3y": [0.15, 0.14, 0.16, np.nan],
        "sharpe_3y": [0.8, 0.6, 0.3, np.nan],
        "sortino_3y": [1.2, 0.9, 0.4, np.nan],
        "max_drawdown_5y": [-0.30, -0.25, -0.40, np.nan],
        "roll3y_pct_positive": [1.0, 0.95, 0.8, np.nan],
    })
    ranked = compare.rank_within_category(funds).set_index("scheme_name")
    assert ranked.loc["F1", "category_rank"] == 1
    assert ranked.loc["F3", "category_rank"] == 3
    assert np.isnan(ranked.loc["New", "composite_score"])

    summ = compare.category_summary(funds, {"cagr_3y": 0.11, "cagr_5y": 0.10})
    row = summ.loc["Large Cap Fund"]
    assert row["pct_beating_benchmark_3y"] == 2 / 3
    assert row["pct_beating_benchmark_5y"] == 2 / 3
