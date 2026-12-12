import json

import pandas as pd

from indiainvest.agents import guardrail
from indiainvest.web import tools


def test_stock_records_units_and_pages_only():
    stocks = pd.DataFrame([{"symbol": "AAA", "last_value": 100.0, "cagr_1y": 0.1, "cagr_3y": float("nan")},
                           {"symbol": "BBB", "last_value": 50.0, "cagr_1y": -0.2}])
    ratios = pd.DataFrame([{"symbol": "AAA", "company": "Aaa Ltd", "sector": "Tech", "market_cap": 2.5e11,
                            "roe": 0.2, "debt_to_equity": 0.3, "pe_label": "n/a"}])
    recs = tools.stock_records(stocks, ratios, {"AAA"})
    assert len(recs) == 1
    r = recs[0]
    assert r["s"] == "AAA" and r["n"] == "Aaa Ltd" and r["mc"] == 25000        # crore
    assert "r3" not in r and "pel" not in r                                    # blanks dropped


def test_fund_records():
    funds = pd.DataFrame([{"scheme_code": 1, "scheme_name": "X Flexi Cap Fund", "fund_house": "X Mutual Fund",
                           "category": "Flexi Cap Fund", "asset_group": "Equity", "cagr_3y": 0.12,
                           "category_rank": 3.0, "funds_in_category": 40.0}])
    r = tools.fund_records(funds, {1})[0]
    assert r == {"c": 1, "n": "X Flexi Cap Fund", "h": "X", "cat": "Flexi Cap Fund", "g": "Equity",
                 "r3": 0.12, "rank": 3, "of": 40}


def test_presets_use_known_filters_and_neutral_words():
    known = {f"{k}_{m}" for k, *_ in tools.FILTERS for m in ("min", "max")} | {"sec", "pel"}
    for _, label, values in tools.PRESETS:
        assert set(values) <= known, (label, values)
    html = tools.screener_page({"stock_records": [{"s": "AAA", "sec": "Tech"}]}) + tools.compare_page({})
    assert not guardrail.find_violations(html)
    assert 'src="screener.js"' in html and 'src="compare.js"' in html


def test_site_writes_screener_and_compare(tmp_path):
    tools.write_data(tmp_path, [{"s": "AAA"}], [{"c": 1}])
    assert json.loads((tmp_path / "data" / "stocks.json").read_text()) == [{"s": "AAA"}]
    assert json.loads((tmp_path / "data" / "fundlist.json").read_text()) == [{"c": 1}]
