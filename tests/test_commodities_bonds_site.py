"""The Commodities and Bonds website pages: helpers, content and the no-advice rule."""

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from indiainvest.agents import guardrail
from indiainvest.web import charts, commodities_bonds as cb

ROOT = Path(__file__).resolve().parents[1]


def daily(values, start="2020-11-27"):
    return pd.Series(values, index=pd.bdate_range(start, periods=len(values)))


def test_calendar_year_returns_full_and_partial_years():
    idx = pd.bdate_range("2020-12-01", "2023-06-30")
    s = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    out = cb.calendar_year_returns({"X": s})
    assert list(out.columns) == [2021, 2022, 2023]
    assert out.loc["X", 2021] == pytest.approx(
        s.loc[:"2021-12-31"].iloc[-1] / s.loc[:"2020-12-31"].iloc[-1] - 1)
    assert out.loc["X", 2023] == pytest.approx(s.iloc[-1] / s.loc[:"2022-12-31"].iloc[-1] - 1)


def test_calendar_year_returns_skips_year_without_prior_year_end():
    s = pd.Series(range(1, 200), index=pd.bdate_range("2021-06-01", periods=199))   # starts mid-2021
    out = cb.calendar_year_returns({"X": s})
    assert 2021 not in out.columns                     # no value near 31 Dec 2020


def test_weekly_correlations_detects_relationships():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2021-01-01", periods=900)
    base = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 900)), index=idx)
    same = base * 2
    opposite = pd.Series(100 / (base / 100), index=idx)
    noise = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 900)), index=idx)
    short = base.iloc[-100:]                            # under 52 weeks of overlap: left out
    out = cb.weekly_correlations(base, {"same": same, "opposite": opposite, "noise": noise, "short": short})
    assert out["same"][0] == pytest.approx(1.0) and out["opposite"][0] < -0.95
    assert abs(out["noise"][0]) < 0.3 and out["same"][1] == 156
    assert "short" not in out


def test_bond_price_known_values():
    assert cb.bond_price(100, 0.07, 10, 0.07) == pytest.approx(100)
    assert cb.bond_price(100, 0.07, 10, 0.08) == pytest.approx(93.205, abs=0.001)   # textbook value
    assert cb.bond_price(100, 0.07, 10, 0.06) > 100 > cb.bond_price(100, 0.07, 10, 0.08)
    assert cb.bond_price(100, 0.0, 5, 0.0) == pytest.approx(100)
    assert cb.bond_price(100, 0.08, 3, 0.0) == pytest.approx(124)
    # longer bonds react more to the same move in yields
    moves = [abs(cb.bond_price(100, 0.07, y, 0.08) / 100 - 1) for y in (2, 5, 10, 30)]
    assert moves == sorted(moves)


def test_sensitivity_table_longer_bonds_move_more():
    html, rows = cb.sensitivity_table(0.0738)
    assert [r[0] for r in rows] == [2, 5, 10, 30] and html.count("<tr>") == 4
    assert all(down > 0 > up for _, down, up in rows)             # yields fall: price up; yields rise: price down
    assert [r[1] for r in rows] == sorted(r[1] for r in rows)
    assert [abs(r[2]) for r in rows] == sorted(abs(r[2]) for r in rows)


def test_real_yield():
    assert cb.real_yield(0.0738, 0.048) == pytest.approx(0.0258)
    assert cb.real_yield(None, 0.05) is None and cb.real_yield(0.07, float("nan")) is None


def test_rupee_axis_labels():
    assert charts.fmt_value(8446, "rupee") == "₹8,446"
    assert charts.fmt_value(109665, "rupee") == "₹1.10L"
    assert charts.fmt_value(12000, "rupee") == "₹12,000"      # no more "₹0.12L"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_bond_calculator_matches_python_in_node():
    js = (ROOT / "site" / "bonds.js").read_text()
    script = ("const window = {}; const document = {getElementById: () => null};" + js + """
              console.log(JSON.stringify([window._bondPrice(100, 0.07, 10, 0.08), window._bondPrice(100, 0.07, 10, 0.07),
                window._bondPrice(100, 0.08, 3, 0), window._bondPrice(1000, 0.0738, 30, 0.0838)]));""")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout.strip().splitlines()[-1])
    want = [cb.bond_price(100, 0.07, 10, 0.08), 100, 124, cb.bond_price(1000, 0.0738, 30, 0.0838)]
    assert got == pytest.approx(want)


def _build():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    return mod.OUT


def test_site_has_commodities_and_bonds_pages():
    out = _build()
    com, bonds = (out / "commodities.html").read_text(), (out / "bonds.html").read_text()
    for page in ("index.html", "market.html", "stocks.html", "commodities.html", "bonds.html"):
        html = (out / page).read_text()
        assert 'href="commodities.html"' in html and 'href="bonds.html"' in html, page
    assert 'aria-current="page">Commodities' in com and 'aria-current="page">Bonds' in bonds
    # content comes from the data files
    assert "Gold, per 10 g" in com and "Year by year" in com and "2026 so far" in com
    assert "How they move with the share market" in com and com.count("<polyline") >= 6
    assert "10-year government bond yield" in bonds and "Bond funds, from steadiest to bumpiest" in bonds
    assert "Bharat Bond ETF April 2030" in bonds and 'id="bond-calc"' in bonds
    assert (out / "bonds.js").exists()
    # no stray formatting accidents
    for html in (com, bonds):
        assert "nan%" not in html.lower() and "None" not in html and "₹nan" not in html.lower()
        assert "−0.0%" not in html and "₹0.1" not in html
        assert not guardrail.find_violations(html), guardrail.find_violations(html)


def test_pages_degrade_gracefully_without_data():
    empty = {"commodities": pd.DataFrame(), "raw": {}, "bonds": {}, "yields_all": pd.DataFrame(),
             "policy": {}, "cat": pd.DataFrame()}
    assert "not available yet" in cb.commodities_page(empty)
    assert "not available yet" in cb.bonds_page(empty)
