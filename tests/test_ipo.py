"""IPO page: calculator arithmetic (Python and the browser script agree), page content and wording."""

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from indiainvest.agents import guardrail
from indiainvest.web import ipo

ROOT = Path(__file__).resolve().parents[1]


def test_lot_arithmetic():
    assert ipo.lot_cost(100, 150) == 15_000
    assert ipo.max_retail_lots(100, 150) == 13                       # 13 x 15,000 = 1,95,000 <= 2,00,000
    assert ipo.max_retail_lots(10_000, 30) == 1                      # one lot already above the limit
    r = ipo.listing_result(100, 112, 150, 2)
    assert (r["shares"], r["paid"], r["worth"], r["gain"]) == (300, 30_000, 33_600, 3_600)
    assert r["gain_pct"] == pytest.approx(0.12)
    assert ipo.listing_result(100, 80, 150, 1)["gain"] == -3_000


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_ipo_calculator_matches_python_in_node():
    js = (ROOT / "site" / "ipo.js").read_text()
    script = ("const window = {}; const document = {getElementById: () => null};" + js + """
              const f = window._ipo;
              console.log(JSON.stringify([f.lotCost(100, 150), f.maxRetailLots(100, 150), f.maxRetailLots(10000, 30),
                f.listingResult(100, 112, 150, 2), f.listingResult(100, 80, 150, 1).gain]));""")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    cost, mx, mx1, res, loss = json.loads(out.stdout.strip().splitlines()[-1])
    assert (cost, mx, mx1) == (ipo.lot_cost(100, 150), ipo.max_retail_lots(100, 150), ipo.max_retail_lots(10_000, 30))
    py = ipo.listing_result(100, 112, 150, 2)
    assert (res["shares"], res["paid"], res["worth"], res["gain"]) == (py["shares"], py["paid"], py["worth"], py["gain"])
    assert res["gainPct"] == pytest.approx(py["gain_pct"]) and loss == -3000


def _build():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    return mod.OUT


def test_ipo_page_is_built_linked_searchable_and_neutral():
    out = _build()
    html = (out / "ipo.html").read_text(encoding="utf-8")
    home = (out / "index.html").read_text(encoding="utf-8")
    assert 'aria-current="page">IPOs' in html and 'href="ipo.html"' in home
    assert 'id="ipo-calc"' in html and 'id="where"' in html and (out / "ipo.js").exists()
    assert "https://www.sebi.gov.in/filings/public-issues.html" in html
    assert "No live list here" in html                       # we do not pretend to list open issues
    assert not guardrail.find_violations(html), guardrail.find_violations(html)
    # every in-page link to the Learn glossary and every search entry for IPOs lands on a real anchor
    learn = (out / "learn.html").read_text(encoding="utf-8")
    for key in re.findall(r'learn\.html#(\w+)', html):
        assert f"id='{key}'" in learn or f'id="{key}"' in learn, key
    index = json.loads((out / "search.json").read_text(encoding="utf-8"))
    assert {e[3] for e in index if e[0] in ("IPO", "Tool") and "ipo" in e[3]} >= {"ipo.html", "ipo.html#ipo-calc"}
    assert "ipo.html" in (out / "sitemap.xml").read_text(encoding="utf-8")
