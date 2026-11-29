"""News headlines from Google News (India edition)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import requests

from .base import Source, ToolResult, tool

RSS_URL = "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"


def parse_rss(xml_text: str, limit: int = 12) -> list[dict]:
    root = ET.fromstring(xml_text)
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        source_el = item.find("source")
        publisher = source_el.text.strip() if source_el is not None and source_el.text else ""
        if publisher and title.endswith(f" - {publisher}"):
            title = title[: -len(publisher) - 3]
        pub = item.findtext("pubDate")
        try:
            published = parsedate_to_datetime(pub).strftime("%Y-%m-%d") if pub else ""
        except (TypeError, ValueError):
            published = ""
        items.append({"title": title, "publisher": publisher, "published": published,
                      "link": (item.findtext("link") or "").strip()})
        if len(items) >= limit:
            break
    return items


@tool("news_search", "Recent Indian business news headlines for a company, sector or topic "
      "(e.g. 'HDFC Bank results', 'RBI policy', 'auto sector sales'). Headlines only: treat them as "
      "leads, and say when a claim comes from a headline.",
      {"query": {"type": "string"}, "days": {"type": "integer", "default": 30}},
      ["query"], group="news")
def news_search(query: str, days: int = 30) -> ToolResult:
    q = quote_plus(f"{query} when:{int(days)}d")
    resp = requests.get(RSS_URL.format(q=q), timeout=30,
                        headers={"User-Agent": "Mozilla/5.0 (india-invest-guide)"})
    resp.raise_for_status()
    items = parse_rss(resp.text)
    sources = [Source(f"{i['publisher']}: {i['title']}", i["link"], i["published"]) for i in items]
    return ToolResult({"query": query, "headlines": items}, sources)
