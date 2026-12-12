"""Launch basics: one place to rename the site, no GitHub wording, legal pages, share tags, self-hosted fonts."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from indiainvest.agents import guardrail
from indiainvest.web import legal, site

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def built():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    return mod.OUT


def _public_text(out: Path) -> str:
    text = ""
    for f in out.rglob("*"):
        if f.suffix in {".html", ".js", ".css", ".json", ".xml", ".txt"}:
            text += f.read_text(encoding="utf-8", errors="ignore")
    return text.replace(site.SITE["url"], "")               # the web address itself is set in config/site.json


def test_no_github_or_personal_references_on_the_website(built):
    text = _public_text(built).lower()
    assert "github" not in text and "krishnab" not in text


def test_legal_pages_exist_and_are_linked_everywhere(built):
    for name in ("disclaimer.html", "privacy.html", "terms.html", "404.html"):
        assert (built / name).exists(), name
    pages = ["index.html", "bonds.html", "404.html"] + [str(p.relative_to(built)) for p in
             list((built / "stocks").glob("*.html"))[:1] + list((built / "funds").glob("*.html"))[:1]]
    for rel in pages:
        html = (built / rel).read_text(encoding="utf-8")
        up = "../" * rel.count("/")
        for target in ("disclaimer.html", "privacy.html", "terms.html"):
            assert f'href="{up}{target}"' in html, (rel, target)


def test_disclaimer_says_what_a_regulator_would_look_for(built):
    d = " ".join((built / "disclaimer.html").read_text(encoding="utf-8").split())
    for phrase in ("not investment advice", "not a SEBI-registered investment adviser or research analyst",
                   "Mutual fund investments are subject to market risks", "target prices",
                   "can contain mistakes", "Past performance"):
        assert phrase in d, phrase


def test_every_page_is_free_of_buy_sell_language(built):
    for f in built.rglob("*.html"):
        found = guardrail.find_violations(f.read_text(encoding="utf-8"))
        assert not found, (f.name, found)


def test_share_tags_canonical_and_no_outside_fonts(built):
    html = (built / "bonds.html").read_text(encoding="utf-8")
    assert f'<link rel="canonical" href="{site.SITE["url"]}bonds.html">' in html
    for tag in ("og:title", "og:description", "og:url", "og:site_name", "twitter:card"):
        assert tag in html, tag
    assert "fonts.googleapis" not in html and "fonts.gstatic" not in html
    css = (built / "style.css").read_text(encoding="utf-8")
    files = re.findall(r"url\((fonts/[^)]+)\)", css)
    assert len(files) == 8 and all((built / f).exists() for f in files)
    assert (built / "fonts" / "OFL-Mukta.txt").exists()


def test_rename_is_one_config_edit(tmp_path):
    cfg = tmp_path / "site.json"
    cfg.write_text(json.dumps({"name": "Paisa Pehle Research", "url": "https://example.in",
                               "contact_email": "hello@example.in", "goatcounter_code": "paisa"}))
    loaded = site.load(cfg)
    assert loaded["url"] == "https://example.in/" and loaded["name"] == "Paisa Pehle Research"
    original = dict(site.SITE)
    try:
        site.SITE.update(loaded)
        assert site.brand_html() == "Paisa Pehle <span>Research</span>"
        assert 'data-goatcounter="https://paisa.goatcounter.com/count"' in site.analytics_snippet()
        assert "GoatCounter" in legal.privacy_page({}) and "hello@example.in" in legal.terms_page({})
        site.SITE["goatcounter_code"] = ""
        assert site.analytics_snippet() == "" and "do not currently run any analytics" in legal.privacy_page({})
    finally:
        site.SITE.clear()
        site.SITE.update(original)


def test_pages_have_link_preview_image():
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("build_site", root / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    html = mod.page("index.html", "Home", "<h1>x</h1>", "today")
    assert 'property="og:image"' in html and "og.png" in html and "summary_large_image" in html
    assert (root / "site" / "og.png").exists()


def test_designer_credit_on_every_page():
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("build_site", root / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    html = mod.page("stocks.html", "Stocks", "<h1>x</h1>", "today")
    assert 'class="credit"' in html and "Krishna Umesh Boob" in html
    assert '<meta name="author" content="Krishna Umesh Boob">' in html
