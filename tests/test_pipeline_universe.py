"""The stock universe: Nifty 500 with fallbacks, chunked price downloads, and a time budget for statements."""

import sys
import types

import pandas as pd
import pytest

from indiainvest.data import equity


def _members(n):
    return pd.DataFrame({"Company Name": [f"Co {i}" for i in range(n)], "Industry": ["X"] * n,
                         "Symbol": [f"S{i}" for i in range(n)]})


def test_nifty500_list_is_used_and_a_truncated_file_is_refused(monkeypatch):
    monkeypatch.setattr(equity, "_get_csv", lambda url: _members(500))
    assert len(equity.fetch_nifty500_constituents()) == 500
    monkeypatch.setattr(equity, "_get_csv", lambda url: _members(60))      # cut off mid-download
    with pytest.raises(RuntimeError, match="Nifty 500"):
        equity.fetch_nifty500_constituents()
    monkeypatch.setattr(equity, "_get_csv", lambda url: _members(50))
    assert len(equity.fetch_nifty50_constituents()) == 50


def test_second_source_is_tried_when_the_first_fails(monkeypatch):
    calls = []

    def get(url):
        calls.append(url)
        if "nsearchives" in url:
            raise OSError("blocked")
        return _members(500)
    monkeypatch.setattr(equity, "_get_csv", get)
    assert len(equity.fetch_nifty500_constituents()) == 500 and len(calls) == 2


def test_prices_are_downloaded_in_chunks_and_joined(monkeypatch):
    seen = []
    idx = pd.date_range("2026-01-01", periods=3)

    def download(tks, **kw):
        seen.append(list(tks))
        return pd.DataFrame({("Close", t): [1.0, 2.0, 3.0] for t in tks}, index=idx).rename_axis(columns=["P", "T"])
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=download))
    tickers = [f"S{i}.NS" for i in range(250)]
    out = equity.fetch_prices(tickers, years=1, chunk=100)
    assert [len(c) for c in seen] == [100, 100, 50] and list(out.columns) == tickers


def test_statement_collection_stops_at_its_time_budget():
    t = {"now": 0.0}
    clock = lambda: t["now"]

    def fetch(sym):
        t["now"] += 10
        if sym == "BAD":
            raise ValueError("no data")
        return {"sym": sym}
    out, failed, skipped = equity.collect_statements(["A", "BAD", "B", "C", "D"], fetch, budget_seconds=25,
                                                     pause=0, clock=clock, sleep=lambda s: None)
    assert list(out) == ["A", "B"] and failed == 1 and skipped == 2       # budget ran out before C
    out, failed, skipped = equity.collect_statements(["A", "B"], fetch, budget_seconds=1000, pause=0,
                                                     clock=clock, sleep=lambda s: None)
    assert (len(out), failed, skipped) == (2, 0, 0)
