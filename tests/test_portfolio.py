"""Private portfolio report: parsing, numbers, and that the wording stays descriptive."""

import numpy as np
import pandas as pd
import pytest

from indiainvest import portfolio
from indiainvest.agents import guardrail


def _prices():
    idx = pd.bdate_range("2021-01-01", "2026-11-27")
    rng = np.random.default_rng(7)
    mk = lambda d: pd.Series(100 * np.exp(np.cumsum(rng.normal(d, 0.012, len(idx)))), index=idx)
    return pd.DataFrame({"AAA.NS": mk(0.0004), "BBB.NS": mk(-0.0002), "^NSEI": mk(0.0003)})


def test_load_holdings_accepts_broker_names_and_merges_duplicate_lines():
    raw = pd.DataFrame({"Instrument": ["aaa.ns", "BBB", "AAA"], "Qty.": ["10", "1,200", 10],
                        "Avg. cost": ["100", "90.5", 120]})
    h = portfolio.load_holdings(raw)
    a = h[h.symbol == "AAA"].iloc[0]
    assert a.quantity == 20 and a.avg_price == pytest.approx(110)          # (10*100 + 10*120) / 20
    assert h[h.symbol == "BBB"].iloc[0].quantity == 1200


def test_load_holdings_explains_missing_columns():
    with pytest.raises(ValueError, match="quantity"):
        portfolio.load_holdings(pd.DataFrame({"symbol": ["A"], "avg_price": [1]}))


def test_analyse_totals_weights_and_missing_symbol():
    p = _prices()
    h = portfolio.load_holdings(pd.DataFrame({"symbol": ["AAA", "BBB", "ZZZ"], "quantity": [10, 20, 5],
                                              "avg_price": [100, 90, 50]}))
    res = portfolio.analyse(h, p, 0.065, p["^NSEI"])
    a, b = (next(r for r in res["rows"] if r.symbol == s) for s in ("AAA", "BBB"))
    assert res["missing"] == ["ZZZ"]
    assert res["value"] == pytest.approx(10 * a.price + 20 * b.price)
    assert res["invested"] == pytest.approx(10 * 100 + 20 * 90)             # missing stock excluded from both
    assert sum(r.weight for r in res["rows"] if r.weight) == pytest.approx(1)
    assert a.pnl_pct == pytest.approx(a.price / 100 - 1)
    assert res["basket"]["start"] and res["basket"]["worst_fall"] < 0


def test_report_is_descriptive_and_has_no_buy_sell_language():
    p = _prices()
    h = portfolio.load_holdings(pd.DataFrame({"symbol": ["AAA", "BBB"], "quantity": [10, 20], "avg_price": [100, 90]}))
    res = portfolio.analyse(h, p, 0.065, p["^NSEI"])
    text = portfolio.render(res, [("IT", 0.6), ("Banks", 0.4)])
    assert "## Totals" in text and "Holding by holding" in text and "| IT | 60.0% |" in text
    assert not guardrail.find_violations(text)
    assert all("sell" not in o.lower() and "reduce" not in o.lower() for o in portfolio.observations(res))


def test_holdings_files_are_git_ignored():
    ignore = (__import__("pathlib").Path(__file__).resolve().parents[1] / ".gitignore").read_text()
    assert "private/" in ignore and "my_holdings*.csv" in ignore
