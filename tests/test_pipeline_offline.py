"""Run the whole update pipeline with fake data sources, so it can be tested offline."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from indiainvest import config
from indiainvest.data import bonds, commodities, equity, mutual_funds as mf

ROOT = Path(__file__).resolve().parents[1]


def _walk(seed: int, n: int = 252 * 6, drift: float = 0.0005) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return 100 * np.cumprod(1 + rng.normal(drift, 0.012, n))


def test_pipeline_end_to_end(tmp_path, monkeypatch):
    # Redirect every output folder into a temp directory.
    for name, sub in [("DATA_DIR", "data"), ("RAW_DIR", "data/raw"), ("EQUITY_DIR", "data/equity"),
                      ("MF_DIR", "data/mutual_funds"), ("COMPARE_DIR", "data/comparison"),
                      ("REPORTS_DIR", "reports")]:
        monkeypatch.setattr(config, name, tmp_path / sub)

    idx = pd.bdate_range(end="2026-11-27", periods=252 * 6)
    syms = ["AAA", "BBB", "CCC"]

    members = lambda: pd.DataFrame({"Symbol": syms, "Company Name": ["A Ltd", "B Ltd", "C Ltd"],
                                    "Industry": ["IT", "IT", "Banks"]})
    # Both lists are faked so the test never reaches the real NSE, even when the machine is online (CI).
    monkeypatch.setattr(equity, "fetch_nifty500_constituents", members)
    monkeypatch.setattr(equity, "fetch_nifty50_constituents", members)

    def fake_prices(tickers, years=6):
        return pd.DataFrame({t: _walk(i) for i, t in enumerate(tickers)}, index=idx)
    monkeypatch.setattr(equity, "fetch_prices", fake_prices)

    monkeypatch.setattr(equity, "fetch_fundamentals", lambda symbols: pd.DataFrame({
        "symbol": symbols, "sector": ["Technology", "Technology", None],
        **{c: [20.0, 30.0, 10.0] for c in ["pe", "pb", "price", "high_52w"]},
        **{c: [0.2, 0.1, 0.15] for c in ["roe", "net_margin", "debt_to_equity", "low_52w"]},
        "market_cap": [1e12, 2e12, 3e12]}))

    monkeypatch.setattr(equity, "statement_summary", lambda sym: {
        "symbol": sym, "currency": "INR", "quarterly": {},
        "annual": {"2026-03-31": {"revenue": 1000.0, "net_income": 100.0}, "2025-03-31": {"revenue": 900.0}}})

    master = pd.DataFrame({
        "scheme_code": [1, 2, 3, 4, 99],
        "scheme_name": ["Fund One Direct Growth", "Fund Two Direct Growth", "Fund Three Direct Growth",
                        "Liquid One Direct Growth", "UTI Nifty 50 Index Fund Direct Growth"],
        "fund_house": ["X", "Y", "Z", "L", "UTI"], "structure": ["Open Ended"] * 5,
        "asset_class": ["Equity Scheme"] * 3 + ["Debt Scheme", "Other Scheme"],
        "category": ["Large Cap Fund", "Large Cap Fund", "Mid Cap Fund", "Liquid Fund", "Index Funds"],
        "plan": ["Direct"] * 5, "option": ["Growth"] * 5, "nav": [10.0] * 5,
        "nav_date": [pd.Timestamp("2026-11-27")] * 5})
    monkeypatch.setattr(mf, "fetch_amfi_nav_master", lambda: master)
    monkeypatch.setattr(mf, "fetch_nav_history",
                        lambda code, session=None: pd.Series(_walk(code + 10), index=idx))

    monkeypatch.setattr(commodities, "fetch", lambda settings, years=6: (
        {"Gold (₹ per 10 g)": pd.Series(_walk(7), index=idx)}, {"SBI Gold ETF": pd.Series(_walk(8), index=idx)}))
    months = pd.date_range("2016-01-01", "2026-10-01", freq="MS")
    monkeypatch.setattr(bonds, "fetch_series", lambda sid: pd.Series(0.07, index=months, name=sid))

    spec = importlib.util.spec_from_file_location("update_data", ROOT / "scripts" / "update_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr("sys.argv", ["update_data.py"])
    assert mod.main() == 0

    report = (tmp_path / "reports" / "market_snapshot.md").read_text()
    assert "Large Cap Fund" in report and "AAA" in report and "Nifty 50" in report
    funds = pd.read_csv(tmp_path / "data/mutual_funds/fund_metrics.csv")
    assert set(funds["scheme_code"]) == {1, 2, 3, 4}
    assert dict(zip(funds["scheme_code"], funds["asset_group"]))[4] == "Debt"
    cat = pd.read_csv(tmp_path / "data/mutual_funds/category_summary.csv").set_index("category")
    assert pd.isna(cat.loc["Liquid Fund", "pct_beating_benchmark_3y"])
    assert not pd.isna(cat.loc["Large Cap Fund", "pct_beating_benchmark_3y"])
    assert (tmp_path / "data/commodities/metrics.csv").exists()
    assert (tmp_path / "data/bonds/india_yields.csv").exists()
    assert "Gold" in report and "Interest rates" in report
    assert json.loads((tmp_path / "data/raw/statements.json").read_text())["AAA"]["annual"]
    assert (tmp_path / "data/raw/commodity_prices.csv").exists()
    assert (tmp_path / "data/comparison/asset_types.csv").exists()
    status = json.loads((tmp_path / "data/last_updated.json").read_text())["status"]
    assert status["equity_prices"] == "ok" and status["amfi_master"] == "ok"


def test_site_builds_from_committed_data():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    for page in ("index", "funds", "stocks", "market", "research", "learn", "about"):
        html = (mod.OUT / f"{page}.html").read_text()
        assert "<main>" in html and "not a recommendation to buy" in html
    assert mod.indian(123456789) == "12,34,56,789"
    assert mod.nice_date("2026-12-02 to 2026-12-04") == "2–4 Dec 2026"
