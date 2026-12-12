"""Render site/og.png (the link-preview image) from site/og-src/card.html.

Needs Playwright, which the site build does not:  pip install playwright && playwright install chromium
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1200, "height": 630})
    page.goto((ROOT / "site" / "og-src" / "card.html").as_uri())
    page.wait_for_timeout(500)
    page.screenshot(path=str(ROOT / "site" / "og.png"))
    browser.close()
print("wrote site/og.png")
