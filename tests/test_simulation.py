import pandas as pd

from indiainvest import simulation as sim
from indiainvest.agents.tools import Source, ToolResult

SRC = [Source("test source", "https://example.com")]


def fake_run_tool(canned):
    def run(name, args):
        if name not in canned:
            return ToolResult(None, error=f"{name} unavailable")
        return ToolResult(canned[name], SRC)
    return run


def snapshot_data(price=100.0, profile_price=101.0, mcap=1010.0, shares=10.0):
    return {
        "quote": {"last_close": price},
        "fundamentals": {"price": profile_price, "market_cap_crore_inr": mcap,
                         "shares_outstanding_crore": shares, "pe": 20.0, "company": "Test Ltd",
                         "sector": "Energy"},
        "peers": {"peers": pd.DataFrame([{"symbol": "RELIANCE", "pe_label": "in line with peers"},
                                         {"symbol": "ONGC", "pe_label": "cheaper than peers"}])},
        "news_search": {"headlines": [{"title": "x"}]},
    }


def test_snapshot_passes_with_consistent_data(monkeypatch):
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(snapshot_data()))
    r = sim.run_all(["snapshot"])[0]
    assert r.passed, [c for c in r.checks if not c.passed]
    assert r.highlights["pe_vs_peers"] == "in line with peers"
    assert len(r.steps) == 4


def test_snapshot_catches_inconsistent_market_cap(monkeypatch):
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(snapshot_data(mcap=5000.0)))
    r = sim.run_all(["snapshot"])[0]
    assert not r.passed
    failed = [c.name for c in r.checks if not c.passed]
    assert "market cap ≈ price × shares (±10%)" in failed


def test_missing_market_cap_fails_but_computed_passes(monkeypatch):
    data = snapshot_data()
    data["fundamentals"].update(market_cap_crore_inr=None, shares_outstanding_crore=None)
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(data))
    assert not sim.run_all(["snapshot"])[0].passed
    data = snapshot_data(mcap=1000.0)
    data["fundamentals"]["market_cap_note"] = "computed as price × shares"
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(data))
    assert sim.run_all(["snapshot"])[0].passed


def test_tool_error_aborts_scenario_and_is_reported(monkeypatch):
    data = snapshot_data()
    del data["peers"]
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(data))
    r = sim.run_all(["snapshot"])[0]
    assert not r.passed and "peers" in r.aborted
    md = sim.render([r], "now")
    assert "0 of 1 scenarios passed" in md and "Stopped" in md


def test_news_outage_is_only_a_warning(monkeypatch):
    data = snapshot_data()
    del data["news_search"]
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(data))
    r = sim.run_all(["snapshot"])[0]
    assert r.passed and not r.aborted
    assert any(c.name == "news_search available" and c.level == "warn" for c in r.checks)


def test_warnings_do_not_fail(monkeypatch):
    data = snapshot_data()
    data["news_search"] = {"headlines": []}
    monkeypatch.setattr(sim, "run_tool", fake_run_tool(data))
    r = sim.run_all(["snapshot"])[0]
    assert r.passed
    assert any(c.level == "warn" and not c.passed for c in r.checks)


def test_every_scenario_runs_offline_without_crashing(monkeypatch):
    """With every tool failing, each scenario must stop cleanly, never crash."""
    monkeypatch.setattr(sim, "run_tool", fake_run_tool({}))
    results = sim.run_all()
    assert len(results) == len(sim.SCENARIOS)
    assert all(not r.passed for r in results)
    assert sim.to_json(results).startswith("[")
