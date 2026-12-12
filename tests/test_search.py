"""Site-wide search: the index, the sitemap, and that every result points at a real page."""

import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

from indiainvest.web import search_index

ROOT = Path(__file__).resolve().parents[1]


def _build():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    return mod.OUT


def test_index_from_built_site_points_at_real_pages():
    out = _build()
    index = json.loads((out / "search.json").read_text(encoding="utf-8"))
    kinds = {e[0] for e in index}
    assert {"Stock", "Fund", "Commodity", "Bond", "Term", "Tool"} <= kinds
    for kind, title, sub, url, keywords in index:
        assert title and url
        page = out / url.split("#")[0]
        assert page.exists(), url
        if "#" in url:
            assert f'id="{url.split("#")[1]}"' in page.read_text(encoding="utf-8") \
                or f"id='{url.split('#')[1]}'" in page.read_text(encoding="utf-8"), url


def test_every_page_has_search_box_and_script():
    out = _build()
    for rel in ("index.html", "bonds.html", "stocks/RELIANCE.html"):
        f = out / rel
        if not f.exists():
            continue
        html = f.read_text(encoding="utf-8")
        depth = rel.count("/")
        assert 'id="site-search"' in html and f'data-base="{"../" * depth}"' in html
        assert f'src="{"../" * depth}search.js"' in html
    assert (out / "search.js").exists() and (out / "robots.txt").exists()


def test_sitemap_is_valid_xml_and_lists_pages():
    out = _build()
    root = ET.fromstring((out / "sitemap.xml").read_text(encoding="utf-8"))
    locs = [e.text for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert search_index.SITE_URL + "bonds.html" in locs and len(locs) == len(set(locs))
    assert all("#" not in u for u in locs)
    assert "Sitemap: " + search_index.SITE_URL + "sitemap.xml" in (out / "robots.txt").read_text()


def test_index_skips_pages_that_were_not_built():
    ctx = {"fund_ratios": pd.DataFrame({"symbol": ["TCS", "XYZ"], "company": ["Tata Consultancy", "Xyz"],
                                        "sector": ["IT", "IT"]}),
           "stock_pages": {"TCS"},
           "funds": pd.DataFrame({"scheme_code": [1, 2], "scheme_name": ["A Fund", "B Fund"],
                                  "category": ["Flexi Cap Fund"] * 2, "fund_house": ["H"] * 2}),
           "fund_pages": {1}}
    titles = [e[1] for e in search_index.build_index(ctx)]
    assert "Tata Consultancy (TCS)" in titles and "A Fund" in titles
    assert not any("Xyz" in t or t == "B Fund" for t in titles)


def test_sensex_is_tracked_charted_and_searchable():
    import json
    from indiainvest.agents.tools.macro import MARKET_TICKERS
    from indiainvest.agents.tools import REGISTRY
    cfg = json.loads((ROOT / "config" / "settings.json").read_text())
    assert cfg["indices"]["^BSESN"] == "Sensex" and "^NSEI" in cfg["indices"]
    assert MARKET_TICKERS["^BSESN"] == "Sensex" and "^BSESN" in REGISTRY["quote"].description
    assert any("sensex" in kw for *_, kw in search_index.TOPICS)

    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    idx = pd.bdate_range("2021-12-01", "2026-11-27")
    prices = pd.DataFrame({t: pd.Series(range(100, 100 + len(idx)), index=idx, dtype=float)
                           for t in ("^NSEI", "^BSESN", "^NSEBANK", "^CRSLDX")})
    html = mod.market_charts({"raw": {"prices": prices}})
    assert "Sensex" in html


def test_sitemap_escapes_ampersand_symbols():
    import xml.etree.ElementTree as ET
    from indiainvest.web import search_index
    xml = search_index.sitemap(["index.html", "stocks/M&M.html"])
    ET.fromstring(xml)                                  # must parse
    assert "stocks/M%26M.html" in xml
