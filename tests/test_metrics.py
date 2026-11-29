import numpy as np
import pandas as pd
import pytest

from indiainvest.analytics import metrics


def growth_series(annual: float, years: float = 6, start="2020-01-01") -> pd.Series:
    """Business-day series compounding smoothly at `annual` per year."""
    idx = pd.bdate_range(start, periods=int(252 * years))
    t = (idx - idx[0]).days / 365.25
    return pd.Series(100 * (1 + annual) ** t, index=idx)


def test_cagr_matches_constant_growth():
    s = growth_series(0.12)
    for yrs in (1, 3, 5):
        assert metrics.cagr(s, yrs) == pytest.approx(0.12, abs=0.003)


def test_cagr_nan_when_history_too_short():
    s = growth_series(0.10, years=2)
    assert np.isnan(metrics.cagr(s, 5))


def test_smooth_series_has_near_zero_volatility_and_no_drawdown():
    s = growth_series(0.10)
    assert metrics.volatility(s) < 0.01
    assert metrics.max_drawdown(s)["max_drawdown"] == pytest.approx(0, abs=1e-9)


def test_max_drawdown_detects_fall_and_recovery():
    idx = pd.bdate_range("2022-01-03", periods=5)
    s = pd.Series([100, 120, 60, 90, 130], index=idx)
    dd = metrics.max_drawdown(s)
    assert dd["max_drawdown"] == pytest.approx(-0.5)
    assert dd["peak_date"] == idx[1].date()
    assert dd["trough_date"] == idx[2].date()
    assert dd["recovered"] is True


def test_beta_of_leveraged_copy_is_two():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2021-01-01", periods=900)
    r = rng.normal(0.0005, 0.01, len(idx))
    bench = pd.Series(100 * np.cumprod(1 + r), index=idx)
    lev = pd.Series(100 * np.cumprod(1 + 2 * r), index=idx)
    out = metrics.beta_alpha(lev, bench, rf=0.06)
    assert out["beta"] == pytest.approx(2.0, abs=1e-6)
    assert out["correlation"] == pytest.approx(1.0, abs=1e-9)


def test_rolling_cagr_constant_growth():
    s = growth_series(0.08, years=5)
    r = metrics.rolling_cagr(s, 3)
    assert len(r) > 400
    assert r.mean() == pytest.approx(0.08, abs=0.003)
    assert metrics.rolling_summary(s, 3)["roll3y_pct_positive"] == 1.0


def test_sharpe_sign():
    up = growth_series(0.20) * (1 + 0.001 * np.sin(np.arange(252 * 6)))
    assert metrics.sharpe(up, rf=0.06) > 0
    down = growth_series(-0.05) * (1 + 0.001 * np.sin(np.arange(252 * 6)))
    assert metrics.sharpe(down, rf=0.06) < 0


def test_full_profile_has_expected_keys():
    s = growth_series(0.1)
    row = metrics.full_profile(s, 0.06, benchmark=growth_series(0.08))
    for k in ("cagr_1y", "cagr_3y", "cagr_5y", "volatility_3y", "sharpe_3y",
              "max_drawdown_5y", "beta_3y", "excess_cagr_5y", "roll3y_avg"):
        assert k in row
