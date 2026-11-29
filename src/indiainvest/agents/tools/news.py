"""Indian business news headlines: Google News (India edition), with publisher feeds as fallback."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import requests

from .base import Source, ToolResult, tool

RSS_URL = "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) india-invest-guide"}

# Used when Google News is unavailable: headlines are filtered by the query's words.
FALLBACK_FEEDS = {
    "The Economic Times": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "Mint": "https://www.livemint.com/rss/markets",
    "Business Standard": "https://www.business-standard.com/rss/markets-106.rss",
    "Moneycontrol": "https://www.moneycontrol.com/rss/latestnews.xml",
}


def parse_rss(xml_text: str, limit: int = 12, default_publisher: str = "") -> list[dict]:
    root = ET.fromstring(xml_text)
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        source_el = item.find("source")
        publisher = source_el.text.strip() if source_el is not None and source_el.text else default_publisher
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


def _get(url: str, tries: int = 3) -> str:
    last: Exception | None = None
    for i in range(tries):
        try:
            resp = requests.get(url, timeout=20, headers=HEADERS)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"{resp.status_code} from {url.split('/')[2]}")
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as err:
            last = err
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(str(last))


def matches_query(title: str, query: str) -> bool:
    words = [w.lower() for w in query.split() if len(w) > 2]
    t = title.lower()
    return any(w in t for w in words) if words else True


def _recent(item: dict, days: int) -> bool:
    if not item["published"]:
        return True
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    return item["published"] >= cutoff


def fallback_headlines(query: str, days: int, limit: int = 12) -> list[dict]:
    found = []
    for name, url in FALLBACK_FEEDS.items():
        try:
            items = parse_rss(_get(url, tries=2), limit=100, default_publisher=name)
        except Exception:
            continue
        found += [i for i in items if matches_query(i["title"], query) and _recent(i, days)]
    found.sort(key=lambda i: i["published"], reverse=True)
    return found[:limit]


@tool("news_search", "Recent Indian business news headlines for a company, sector or topic "
      "(e.g. 'HDFC Bank results', 'RBI policy', 'auto sector sales'). Headlines only: treat them as "
      "leads, and say when a claim comes from a headline.",
      {"query": {"type": "string"}, "days": {"type": "integer", "default": 30}},
      ["query"], group="news")
def news_search(query: str, days: int = 30) -> ToolResult:
    note = ""
    try:
        q = quote_plus(f"{query} when:{int(days)}d")
        items = parse_rss(_get(RSS_URL.format(q=q)))
        via = "Google News"
    except Exception as err:
        items = fallback_headlines(query, int(days))
        via = "publisher feeds (Google News unavailable)"
        note = f"Google News failed ({err}); searched Economic Times, Mint, Business Standard and Moneycontrol feeds."
        if not items:
            raise RuntimeError(f"No news source reachable or no matching headlines. {note}")
    sources = [Source(f"{i['publisher']}: {i['title']}", i["link"], i["published"]) for i in items]
    data = {"query": query, "via": via, "headlines": items}
    if note:
        data["note"] = note
    return ToolResult(data, sources)
