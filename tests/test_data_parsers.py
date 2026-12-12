import pandas as pd

from indiainvest.data import equity, mutual_funds as mf

AMFI_SAMPLE = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date

Open Ended Schemes(Equity Scheme - Large Cap Fund)

Alpha Mutual Fund

100001;INF000A01011;-;Alpha Bluechip Fund - Direct Plan - Growth;85.1234;27-Nov-2026
100002;INF000A01029;INF000A01037;Alpha Bluechip Fund - Direct Plan - IDCW;25.5000;27-Nov-2026
100003;INF000A01045;-;Alpha Bluechip Fund - Regular Plan - Growth;78.0000;27-Nov-2026

Beta Mutual Fund

100010;INF000B01010;-;Beta Large Cap Fund - Direct Growth;140.50;27-Nov-2026

Open Ended Schemes(Equity Scheme - ELSS)

Alpha Mutual Fund

100020;INF000A02019;-;Alpha Tax Saver Fund - Direct Plan - Growth;60.00;27-Nov-2026

Close Ended Schemes(Equity Scheme - ELSS)

Gamma Mutual Fund

100030;INF000C01018;-;Gamma Tax Plan Series 1 - Direct - Growth;30.00;27-Nov-2026

Open Ended Schemes(Other Scheme - Index Funds)

UTI Mutual Fund

120716;INF789F1AUX6;-;UTI Nifty 50 Index Fund - Growth Option- Direct;170.00;27-Nov-2026
"""


def test_parse_amfi_structure_and_categories():
    df = mf.parse_amfi_nav_text(AMFI_SAMPLE)
    assert len(df) == 7
    row = df.set_index("scheme_code").loc[100001]
    assert row["category"] == "Large Cap Fund"
    assert row["asset_class"] == "Equity Scheme"
    assert row["structure"] == "Open Ended"
    assert row["fund_house"] == "Alpha Mutual Fund"
    assert row["nav"] == 85.1234
    assert row["nav_date"] == pd.Timestamp("2026-11-27")
    assert df.set_index("scheme_code").loc[100010, "fund_house"] == "Beta Mutual Fund"


def test_plan_and_option_classification():
    assert mf.classify_plan("X Fund - Direct Plan - Growth") == ("Direct", "Growth")
    assert mf.classify_plan("X Fund - Direct Plan - IDCW") == ("Direct", "IDCW")
    assert mf.classify_plan("X Fund - Regular Plan - Growth") == ("Regular", "Growth")


def test_select_funds_keeps_open_ended_direct_growth_only():
    df = mf.parse_amfi_nav_text(AMFI_SAMPLE)
    sel = mf.select_funds(df, ["Large Cap Fund", "ELSS"])
    assert sorted(sel["scheme_code"]) == [100001, 100010, 100020]


def test_find_fund_by_words():
    df = mf.parse_amfi_nav_text(AMFI_SAMPLE)
    hit = mf.find_fund(df, "UTI Nifty 50 Index Fund")
    assert hit is not None and hit["scheme_code"] == 120716
    assert mf.find_fund(df, "nonexistent fund") is None


def test_parse_mfapi_json_sorts_and_cleans():
    payload = {"meta": {"scheme_code": 100001},
               "data": [{"date": "27-11-2026", "nav": "85.12"},
                        {"date": "26-11-2026", "nav": "84.90"},
                        {"date": "25-11-2026", "nav": "0.0"}]}
    s = mf.parse_mfapi_json(payload)
    assert list(s.index) == [pd.Timestamp("2026-11-26"), pd.Timestamp("2026-11-27")]
    assert s.iloc[-1] == 85.12


def test_yahoo_symbol_mapping():
    assert equity.to_yahoo("reliance") == "RELIANCE.NS"
    assert equity.to_yahoo("^NSEI") == "^NSEI"
    assert equity.to_yahoo("TCS.NS") == "TCS.NS"


def test_normalise_fundamentals_units():
    row = equity.normalise_fundamentals({"debtToEquity": 45.0, "dividendYield": 1.2,
                                         "trailingPE": 25.0})
    assert row["debt_to_equity"] == 0.45
    assert row["dividend_yield"] == 0.012
    assert row["pe"] == 25.0
    assert row["pb"] is None
    dy = equity.normalise_fundamentals({"dividendYield": 0.43, "dividendRate": 5.94, "currentPrice": 1382.6})
    assert abs(dy["dividend_yield"] - 0.0043) < 1e-4
    assert equity.normalise_fundamentals({"dividendYield": 0.43})["dividend_yield"] == 0.0043
    est = equity.normalise_fundamentals({"currentPrice": 100.0, "impliedSharesOutstanding": 5e7})
    assert est["market_cap"] == 5e9 and est["market_cap_estimated"] is True
    given = equity.normalise_fundamentals({"currentPrice": 100.0, "marketCap": 7e9, "sharesOutstanding": 5e7})
    assert given["market_cap"] == 7e9 and given["market_cap_estimated"] is False


NEW_FORMAT_SAMPLE = """Scheme Code;ISIN Div Payout/ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date

Open Ended Schemes(Equity Schemes - ELSS- Tax Saver Fund)

Axis Mutual Fund

120503;INF846K01EW2;-;Axis ELSS Tax Saver Fund;Direct;Growth;95.12;27-Nov-2026
112323;INF846K01164;-;Axis ELSS Tax Saver Fund;Regular;Growth;88.00;27-Nov-2026
120504;INF846K01EX0;INF846K01EY8;Axis ELSS Tax Saver Fund;Direct;IDCW;40.00;27-Nov-2026
"""


def test_parse_new_format_with_plan_and_option_columns():
    df = mf.parse_amfi_nav_text(NEW_FORMAT_SAMPLE).set_index("scheme_code")
    assert df.loc[120503, "plan"] == "Direct" and df.loc[120503, "option"] == "Growth"
    assert df.loc[112323, "plan"] == "Regular"
    assert df.loc[120504, "option"] == "IDCW"
    assert df.loc[120503, "nav"] == 95.12
    assert df.loc[120503, "nav_date"] == pd.Timestamp("2026-11-27")
    assert df.loc[120503, "category"] == "ELSS"
    assert df.loc[120503, "asset_class"] == "Equity Scheme"
    sel = mf.select_funds(df.reset_index(), ["ELSS"])
    assert list(sel["scheme_code"]) == [120503]


def test_shares_filled_from_balance_sheet():
    class FakeTicker:
        info = {"currentPrice": 100.0}
        balance_sheet = pd.DataFrame({"2026-03-31": [4e7]}, index=["Ordinary Shares Number"])
    info = equity.complete_info(FakeTicker())
    assert info["impliedSharesOutstanding"] == 4e7 and info["_shares_from_balance_sheet"]
    row = equity.normalise_fundamentals(info)
    assert row["market_cap"] == 4e9 and row["market_cap_estimated"]


def test_total_revenue_filled_from_operating_revenue():
    """Yahoo dropped "Total Revenue" for many Indian companies in Dec 2026, leaving "Operating Revenue"."""
    cols = pd.to_datetime(["2026-03-31", "2025-03-31"])
    only_op = pd.DataFrame({cols[0]: [100.0, 10.0], cols[1]: [90.0, 9.0]}, index=["Operating Revenue", "Net Income"])
    assert equity.with_total_revenue(only_op).loc["Total Revenue"].tolist() == [100.0, 90.0]
    both = pd.DataFrame({cols[0]: [120.0, 100.0], cols[1]: [float("nan"), 90.0]},
                        index=["Total Revenue", "Operating Revenue"])
    assert equity.with_total_revenue(both).loc["Total Revenue"].tolist() == [120.0, 90.0]   # keeps real totals
