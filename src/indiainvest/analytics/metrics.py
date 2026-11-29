"""Performance and risk metrics for any price or NAV series.

All functions take a pandas Series of prices (or NAVs) indexed by date and
work the same way for stocks, mutual funds and indices, which is what makes
apples-to-apples comparison possible.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import TRADING_DAYS

PERIODS = {"1y": 1, "3y": 3, "5y": 5}


def _offset(years: float) -> pd.DateOffset:
    """Calendar offset; fractional years are converted to whole months (0.5 -> 6 months)."""
    return pd.DateOffset(months=round(years * 12))


def clean(prices: pd.Series) -> pd.Series:
    s = pd.to_numeric(prices, errors="coerce").dropna()
    s = s[s > 0]
    s.index = pd.to_datetime(s.index)
    return s[~s.index.duplicated(keep="last")].sort_index()


def daily_returns(prices: pd.Series) -> pd.Series:
    return clean(prices).pct_change().dropna()


def _value_on_or_before(s: pd.Series, when: pd.Timestamp, tolerance_days: int = 10):
    """Last value on or before `when`, if one exists within `tolerance_days`."""
    past = s.loc[:when]
    if past.empty or (when - past.index[-1]).days > tolerance_days:
        return None
    return past.iloc[-1]


def cagr(prices: pd.Series, years: float, end: pd.Timestamp | None = None) -> float:
    """Compound annual growth rate over the last `years` years (NaN if history is too short)."""
    s = clean(prices)
    if s.empty:
        return np.nan
    end = end or s.index[-1]
    start_val = _value_on_or_before(s, end - _offset(years))
    end_val = _value_on_or_before(s, end)
    if start_val is None or end_val is None:
        return np.nan
    return (end_val / start_val) ** (1 / years) - 1


def total_return(prices: pd.Series, years: float) -> float:
    s = clean(prices)
    if s.empty:
        return np.nan
    start_val = _value_on_or_before(s, s.index[-1] - _offset(years))
    return np.nan if start_val is None else s.iloc[-1] / start_val - 1


def window(prices: pd.Series, years: float) -> pd.Series:
    s = clean(prices)
    if s.empty:
        return s
    return s.loc[s.index[-1] - _offset(years):]


def volatility(prices: pd.Series, years: float = 3) -> float:
    """Annualised standard deviation of daily returns."""
    r = daily_returns(window(prices, years))
    return r.std() * np.sqrt(TRADING_DAYS) if len(r) > 20 else np.nan


def downside_deviation(prices: pd.Series, years: float = 3, mar: float = 0.0) -> float:
    r = daily_returns(window(prices, years))
    if len(r) <= 20:
        return np.nan
    daily_mar = (1 + mar) ** (1 / TRADING_DAYS) - 1
    downside = np.minimum(r - daily_mar, 0)
    return np.sqrt((downside ** 2).mean()) * np.sqrt(TRADING_DAYS)


def sharpe(prices: pd.Series, rf: float, years: float = 3) -> float:
    """(CAGR - risk-free rate) / volatility. Return earned per unit of total risk."""
    vol = volatility(prices, years)
    ret = cagr(prices, years)
    return (ret - rf) / vol if vol and not np.isnan(vol) and not np.isnan(ret) else np.nan


def sortino(prices: pd.Series, rf: float, years: float = 3) -> float:
    """Like Sharpe, but only penalises falls below the risk-free rate."""
    dd = downside_deviation(prices, years, mar=rf)
    ret = cagr(prices, years)
    return (ret - rf) / dd if dd and not np.isnan(dd) and not np.isnan(ret) else np.nan


def max_drawdown(prices: pd.Series, years: float | None = None) -> dict:
    """Largest peak-to-trough fall, with the dates it happened and whether it recovered."""
    s = clean(prices) if years is None else window(prices, years)
    if len(s) < 2:
        return {"max_drawdown": np.nan, "peak_date": None, "trough_date": None, "recovered": None}
    running_peak = s.cummax()
    dd = s / running_peak - 1
    trough = dd.idxmin()
    peak = s.loc[:trough].idxmax()
    recovered = bool((s.loc[trough:] >= s.loc[peak]).any())
    return {"max_drawdown": float(dd.min()), "peak_date": peak.date(),
            "trough_date": trough.date(), "recovered": recovered}


def beta_alpha(prices: pd.Series, benchmark: pd.Series, rf: float, years: float = 3) -> dict:
    """Beta (sensitivity to the market), correlation and Jensen's alpha (annualised)."""
    a = daily_returns(window(prices, years))
    b = daily_returns(window(benchmark, years))
    joined = pd.concat([a, b], axis=1, join="inner").dropna()
    if len(joined) < 60:
        return {"beta": np.nan, "correlation": np.nan, "alpha": np.nan}
    ra, rb = joined.iloc[:, 0], joined.iloc[:, 1]
    beta = ra.cov(rb) / rb.var()
    corr = ra.corr(rb)
    rf_d = (1 + rf) ** (1 / TRADING_DAYS) - 1
    alpha_daily = (ra - rf_d).mean() - beta * (rb - rf_d).mean()
    return {"beta": beta, "correlation": corr, "alpha": alpha_daily * TRADING_DAYS}


def rolling_cagr(prices: pd.Series, years: float = 1) -> pd.Series:
    """CAGR for every possible holding period of `years` length (daily start dates)."""
    s = clean(prices)
    if s.empty:
        return pd.Series(dtype=float)
    # Use calendar offsets so irregular NAV dates (holidays) are handled correctly.
    starts = s.index[s.index <= s.index[-1] - _offset(years)]
    if len(starts) == 0:
        return pd.Series(dtype=float)
    targets = starts + _offset(years)
    pos = s.index.searchsorted(targets, side="right") - 1
    end_dates = s.index[pos]
    ok = (targets - end_dates).days <= 10
    start_vals = s.loc[starts].to_numpy()
    end_vals = s.to_numpy()[pos]
    vals = (end_vals / start_vals) ** (1 / years) - 1
    return pd.Series(vals[ok], index=starts[ok], dtype=float)


def rolling_summary(prices: pd.Series, years: float = 3) -> dict:
    r = rolling_cagr(prices, years)
    if r.empty:
        return {f"roll{years:g}y_avg": np.nan, f"roll{years:g}y_min": np.nan,
                f"roll{years:g}y_max": np.nan, f"roll{years:g}y_pct_positive": np.nan}
    return {f"roll{years:g}y_avg": r.mean(), f"roll{years:g}y_min": r.min(),
            f"roll{years:g}y_max": r.max(), f"roll{years:g}y_pct_positive": (r > 0).mean()}


def full_profile(prices: pd.Series, rf: float, benchmark: pd.Series | None = None) -> dict:
    """Every metric for one security, ready to become a row in a comparison table."""
    s = clean(prices)
    row: dict = {
        "start_date": s.index[0].date() if not s.empty else None,
        "last_date": s.index[-1].date() if not s.empty else None,
        "last_value": s.iloc[-1] if not s.empty else np.nan,
        "history_years": (s.index[-1] - s.index[0]).days / 365.25 if len(s) > 1 else 0,
    }
    for label, yrs in PERIODS.items():
        row[f"cagr_{label}"] = cagr(s, yrs)
    row["return_6m"] = total_return(s, 0.5)
    row["volatility_3y"] = volatility(s, 3)
    row["sharpe_3y"] = sharpe(s, rf, 3)
    row["sortino_3y"] = sortino(s, rf, 3)
    mdd = max_drawdown(s, 5)
    row["max_drawdown_5y"] = mdd["max_drawdown"]
    row["drawdown_recovered"] = mdd["recovered"]
    row.update(rolling_summary(s, 3))
    if benchmark is not None:
        ba = beta_alpha(s, benchmark, rf, 3)
        row.update({"beta_3y": ba["beta"], "correlation_3y": ba["correlation"],
                    "alpha_3y": ba["alpha"]})
        for label, yrs in (("3y", 3), ("5y", 5)):
            row[f"excess_cagr_{label}"] = cagr(s, yrs) - cagr(benchmark, yrs)
    return row
