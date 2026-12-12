import pandas as pd

from indiainvest.agents import guardrail
from indiainvest.data import mutual_funds as mf
from indiainvest.web import detail, tax, week


def _steady(rate=0.12, start="2019-01-01", end="2026-12-10"):
    idx = pd.bdate_range(start, end)
    return pd.Series([(1 + rate) ** ((d - idx[0]).days / 365) for d in idx], index=idx)


def test_sip_xirr_recovers_steady_growth():
    s = _steady()
    for years in (1, 3, 5):
        r = detail.sip_result(s, years)
        assert r["months"] == years * 12
        assert abs(r["xirr"] - 0.12) < 0.002


def test_sip_needs_enough_history():
    assert detail.sip_result(_steady(start="2025-06-01"), 3) is None


def test_sip_section_on_page_is_neutral():
    html = detail.sip_section(_steady(), _steady(0.10), "X Fund", "Nifty 50")
    assert "XIRR" in html and "Nifty 50" in html
    assert not guardrail.find_violations(html)


def test_pe_history_and_dividends():
    st = {"currency": "INR", "annual": {"2024-03-31": {"net_income": 100.0, "shares": 1e8},
                                       "2025-03-31": {"net_income": 200.0, "shares": 1e8}},
          "dividends": {"2023": 2.0, "2024": 3.0, "2025": 3.5}}
    prices = pd.Series(100.0, index=pd.bdate_range("2023-01-01", "2026-01-01"))
    hist = detail.pe_history(st, prices)
    # market cap 1e10 / profit (100 crore = 1e9) -> 10; then 5
    assert [round(v, 1) for _, v in hist] == [10.0, 5.0]
    html = detail.valuation_history(st, prices, pd.Series({"pe": 8.0}), "X") + detail.dividends_section(st, None, "X")
    assert "P/E over time" in html and "Dividends" in html
    assert not guardrail.find_violations(html)


def test_expense_ratio_matching():
    funds = pd.DataFrame({"scheme_code": [1, 2], "scheme_name": ["Parag Parikh Flexi Cap Fund", "Unknown Fund"]})
    ter = pd.DataFrame({"Scheme Name": ["Parag Parikh Flexi Cap Fund"], "Direct Plan - Total TER (%)": [0.68],
                        "Regular Plan - Total TER (%)": [1.29]})
    out = mf.match_expense_ratios(funds, ter)
    assert out.to_dict("records") == [{"scheme_code": 1, "ter_direct": 0.0068, "ter_regular": 0.0129}]


def test_costs_section():
    row = pd.Series({"ter_direct": 0.0068, "ter_regular": 0.0129, "ter_cat_median": 0.0091})
    html = detail.costs_section(row)
    assert "0.68%" in html and "1.29%" in html and "distributor" in html
    assert detail.costs_section(pd.Series({"ter_direct": float("nan")})) == ""


def test_week_change():
    s = pd.Series([100.0, 100, 100, 100, 100, 110], index=pd.date_range("2026-12-01", periods=6))
    assert abs(week.change(s, 5) - 0.10) < 1e-9


def test_tax_page_rates_and_words():
    assert tax.RULES["equity"] == {"long_after_months": 12, "stcg": 0.20, "ltcg": 0.125, "exempt": 125000}
    html = tax.tax_page({})
    assert "tax.js" in html and "1.25 lakh" in html
    assert not guardrail.find_violations(html)
