import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from indiainvest.agents import guardrail
from indiainvest.web import charts, detail

ROOT = Path(__file__).resolve().parents[1]


def series(n=1300, drift=0.0004, seed=1, start="2021-01-01"):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    return pd.Series(100 * np.cumprod(1 + rng.normal(drift, 0.01, n)), index=idx)


def test_line_chart_rebased_and_accessible():
    svg = charts.line_chart({"A": series(), "B": series(seed=2)}, label="Test chart", rebase=True)
    assert svg.startswith('<figure class="chart"><svg') and 'role="img"' in svg
    assert svg.count("<polyline") == 2 and "<title>Test chart</title>" in svg
    assert "100 to" in svg            # rebased: aria summary starts at 100


def test_line_chart_empty_input():
    assert charts.line_chart({"A": pd.Series(dtype=float)}, label="x") == ""


def test_bar_chart_and_compact_labels():
    svg = charts.bar_chart(["FY25", "FY26"], {"Revenue": [964693.0, 1057219.0], "Profit": [69648.0, None]},
                           label="Rev")
    assert svg.count('class="col ') == 3
    assert charts.compact(1057219) == "10.57L" and charts.compact(12500) == "12.5K"


def test_nice_ticks_cover_range():
    t = charts.nice_ticks(3.2, 97.5)
    assert t[0] <= 3.2 and t[-1] >= 97.5 and len(t) <= 8


def test_weekly_keeps_latest_value():
    s = series()
    w = charts.weekly(s, 5)
    assert w.iloc[-1] == s.iloc[-1] and len(w) < len(s)


def test_monthly_nav_first_of_month_plus_latest():
    s = series(n=400)
    m = detail.monthly_nav(s)
    assert m[0][0] == "2021-01-01" and m[-1][0] == s.index[-1].strftime("%Y-%m-%d")
    months = [d[:7] for d, _ in m[:-1]]
    assert len(months) == len(set(months))


def _stock_and_fund_pages():
    s = series()
    prices = pd.DataFrame({"TEST.NS": s, "^NSEI": series(seed=3)})
    stock = pd.Series({"symbol": "TEST", "last_value": s.iloc[-1], "last_date": s.index[-1], "cagr_1y": 0.12,
                       "cagr_3y": 0.15, "cagr_5y": 0.11, "volatility_3y": 0.25, "max_drawdown_5y": -0.38,
                       "beta_3y": 1.3})
    fund = pd.Series({"company": "Test Ltd", "sector": "Technology", "pe": 30.0, "pe_sector_median": 24.0,
                      "pe_label": "more expensive than peers", "pb": 6.0, "pb_sector_median": 5.0, "roe": 0.25,
                      "roe_sector_median": 0.2, "market_cap": 2e12, "held_by_promoters_insiders": 0.5,
                      "held_by_institutions": 0.3, "dividend_yield": 0.012, "net_margin": 0.2, "debt_to_equity": 0.1})
    stm = {"TEST": {"currency": "INR", "annual": {"2023-03-31": {"revenue": 900.0, "net_income": 90.0},
                                                  "2026-03-31": {"revenue": 1200.0, "net_income": 150.0}},
                    "quarterly": {"2026-09-30": {"revenue": 320.0, "net_income": 40.0, "eps": 4.1}}}}
    sp = detail.stock_page("TEST", stock, fund, prices, stm, pd.Series({"cagr_3y": 0.09}))
    row = pd.Series({"scheme_code": 1, "scheme_name": "Test Flexi Cap Fund", "fund_house": "Test Mutual Fund",
                     "asset_group": "Equity", "category": "Flexi Cap Fund", "nav": 50.0, "category_rank": 2,
                     "funds_in_category": 40, "history_years": 6, "cagr_1y": 0.05, "cagr_3y": 0.14,
                     "cagr_5y": 0.13, "volatility_3y": 0.12, "sharpe_3y": 0.7, "sortino_3y": 1.0,
                     "max_drawdown_5y": -0.2, "roll3y_pct_positive": 1.0, "beta_3y": 0.8, "alpha_3y": 0.03,
                     "excess_cagr_3y": 0.04})
    cat = pd.Series({"median_cagr_3y": 0.13, "median_cagr_1y": 0.04, "median_volatility_3y": 0.14})
    fp = detail.fund_page(row, series(), series(seed=4), "Nifty 50 index fund", cat,
                          pd.DataFrame([{"scheme_code": 2, "scheme_name": "Other Fund", "category_rank": 1,
                                         "cagr_3y": 0.16, "max_drawdown_5y": -0.22}]), {1, 2})
    return sp, fp


def test_detail_pages_content_and_no_advice():
    sp, fp = _stock_and_fund_pages()
    assert "Test Ltd" in sp and "higher than the median of its sector peers" in sp
    assert "Revenue and profit" in sp and "Who owns it" in sp and "FY26" in sp
    assert "revenue grew" in sp and "₹0.62 lakh" in sp           # worst fall in rupees
    assert "Ranked 2 of 40" in fp and "more than a Nifty 50 index fund" in fp
    assert 'href="2.html"' in fp and "calculators.html?fund=1" in fp
    for html in (sp, fp):
        assert not guardrail.find_violations(html), guardrail.find_violations(html)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_calculator_xirr_in_node():
    js = (ROOT / "site" / "calc.js").read_text()
    script = ("const window = {}; const document = {getElementById: () => null};"
              "const location = {search: ''};" + js.replace("(function () {", "(function () {", 1) +
              """
              const d = (s) => new Date(s);
              // invest 100, get 110 one year later -> 10%
              console.log(JSON.stringify([window._xirr([[d('2024-01-01'), -100], [d('2025-01-01'), 110]]),
                window._xirr([[d('2024-01-01'), -100], [d('2024-07-01'), -100], [d('2025-01-01'), 210]])]));
              """)
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    r1, r2 = json.loads(out.stdout.strip().splitlines()[-1])
    assert abs(r1 - 0.0999) < 0.002 and 0.05 < r2 < 0.08


def test_site_builds_detail_pages_from_sample():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    out = mod.OUT
    assert (out / "stocks" / "RELIANCE.html").exists() and (out / "funds" / "122639.html").exists()
    assert (out / "calculators.html").exists() and (out / "calc.js").exists()
    idx = json.loads((out / "data" / "funds.json").read_text())
    assert idx["benchmark"] == 120716 and any(f["code"] == 122639 for f in idx["funds"])
    assert 'href="stocks/RELIANCE.html"' in (out / "stocks.html").read_text()
    for f in list((out / "stocks").glob("*.html")) + list((out / "funds").glob("*.html"))[:20]:
        assert not guardrail.find_violations(f.read_text()), f.name


def test_stock_with_no_prices_gets_no_page():
    """A new listing can join the index before it trades (Bagmane REIT, Dec 2026): its price column is
    empty and its last_date blank. The site must still build, without a page for it."""
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    bs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bs)
    prices = pd.DataFrame({"AAA.NS": [1.0, 2.0], "NEWCO.NS": [np.nan, np.nan]})
    assert bs.has_prices(prices, "AAA") and not bs.has_prices(prices, "NEWCO")
    assert not bs.has_prices(prices, "MISSING")


def test_drawdown_and_rolling_series():
    s = pd.Series([100.0, 120.0, 90.0, 130.0], index=pd.date_range("2024-01-05", periods=4, freq="W-FRI"))
    dd = charts.drawdown(s)
    assert dd.tolist() == [0.0, 0.0, -0.25, 0.0]
    svg = charts.line_chart({"x": dd}, label="dd", kind="pct")
    assert ">0.0%<" in svg and "-0.0%" not in svg and ">10.0%<" not in svg    # top edge is 0%
    r = charts.rolling_cagr(series(n=1300), 3)
    assert not r.empty and r.index.min() > series(n=1300).index.min() + pd.DateOffset(years=2)


def test_scatter_chart_labels_and_axes():
    pts = [{"name": f"Cat {i}", "x": 0.01 * i, "y": 0.05 + 0.01 * i, "show": True} for i in range(1, 6)]
    svg = charts.scatter_chart(pts, label="Risk and return", x_label="Volatility", y_label="Return")
    assert svg.count("<circle") == 5 and svg.count('class="dotlabel"') >= 3
    assert "-5.0%" not in svg                       # volatility axis never starts below zero
    assert charts.scatter_chart(pts[:1], label="x", x_label="a", y_label="b") == ""


def test_stock_page_range_and_peers():
    sp, _ = _stock_and_fund_pages()
    s = series()
    prices = pd.DataFrame({"TEST.NS": s, "^NSEI": series(seed=3)})
    stock = pd.Series({"symbol": "TEST", "last_value": 150.0, "last_date": s.index[-1]})
    fund = pd.Series({"company": "Test Ltd", "sector": "Technology", "low_52w": 100.0, "high_52w": 200.0})
    peers = pd.DataFrame([{"symbol": "TEST", "company": "Test Ltd", "market_cap": 2e12, "cagr_3y": 0.1},
                          {"symbol": "PEER", "company": "Peer Ltd", "market_cap": 1e12, "cagr_3y": 0.2}])
    page = detail.stock_page("TEST", stock, fund, prices, {}, None, peers=peers, has_page={"PEER", "TEST"},
                             peer_group="Software")
    assert "The last 52 weeks" in page and "left:50.0%" in page and "25.0% below its 52-week high" in page
    assert "Similar companies" in page and 'href="PEER.html"' in page and 'href="TEST.html"' not in page
    assert "Falls from its peak" in page
    assert not guardrail.find_violations(page)


def test_price_points_daily_recent_weekly_older():
    s = series(n=1300)
    pts = detail.price_points(s)
    assert pts[-1][0] == s.index[-1].strftime("%Y-%m-%d")
    recent = [p for p in pts if p[0] >= (s.index[-1] - pd.DateOffset(months=12)).strftime("%Y-%m-%d")]
    assert len(recent) > 200 and len(pts) < 600                # daily for a year, weekly before


def test_calendar_returns():
    idx = pd.to_datetime(["2023-12-29", "2024-06-28", "2024-12-31", "2025-12-31", "2026-06-30"])
    s = pd.Series([100.0, 110.0, 120.0, 90.0, 99.0], index=idx)
    r = detail.calendar_returns(s)
    assert list(r) == ["2024", "2025", "2026 so far"]
    assert abs(r["2024"] - 0.2) < 1e-9 and abs(r["2025"] + 0.25) < 1e-9 and abs(r["2026 so far"] - 0.1) < 1e-9


def _statements(lender=False):
    years = ["2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31"]
    annual = {}
    for i, y in enumerate(years):
        annual[y] = {"revenue": 1000.0 * 1.15 ** i, "operating_income": 200.0 * 1.15 ** i,
                     "net_income": 120.0 * 1.2 ** i, "eps": 10.0 + i, "operating_cash_flow": 150.0 + 10 * i,
                     "capex": -50.0, "free_cash_flow": 100.0 + 10 * i, "total_debt": 100.0, "cash": 300.0,
                     "equity": 900.0}
    return {"currency": "INR", "annual": annual,
            "quarterly": {"2026-06-30": {"revenue": 400.0, "net_income": 50.0},
                          "2026-09-30": {"revenue": 420.0, "net_income": 55.0}}}


def test_financials_sections_and_lender_exception():
    html = "".join(detail.financials(_statements(), "Test Ltd", "Technology"))
    for h in ("Revenue and profit", "Profit margins", "Earnings per share", "Latest quarters", "Cash flow",
              "Debt and cash", "net cash of"):
        assert h in html, h
    bank = "".join(detail.financials(_statements(), "Test Bank", "Financial Services"))
    assert "Cash flow</h2>" not in bank and "Debt and cash" not in bank and "borrowing and lending" in bank
    assert "Operating margin" not in bank


def test_standouts_are_neutral_facts():
    stock = pd.Series({"cagr_3y": 0.20, "max_drawdown_5y": -0.6, "volatility_3y": 0.5})
    fund = pd.Series({"roe": 0.22, "roe_sector_median": 0.15, "pe": 60.0, "pe_sector_median": 25.0,
                      "debt_to_equity": 0.1})
    html = detail.standouts(stock, fund, _statements(), pd.Series({"cagr_3y": 0.08}), "Technology")
    assert "Strong points in the numbers" in html and "Points to look into" in html
    assert "Net profit rose every year" in html and "more cash than debt" in html
    assert "well above its sector median" in html and "fallen 60%" in html
    assert not guardrail.find_violations(html)
    assert detail.standouts(pd.Series(dtype=object), None, {}, None, "") == ""
