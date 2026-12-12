"""Builds the site-wide search index (search.json) and sitemap.xml.

Each entry is [kind, title, subtitle, url, keywords]. Stocks and funds are listed only when
their detail page was built, so every search result opens a real page.
"""

from __future__ import annotations

import pandas as pd

from indiainvest.analytics.explain import GLOSSARY

from .site import SITE

SITE_URL = SITE["url"] or "https://example.invalid/"

# Pages and things people look for that have no detail page of their own.
TOPICS = [
    ("Tool", "Tax on investment gains", "LTCG, STCG and a tax calculator", "tax.html",
     "tax ltcg stcg capital gains 12.5 20 1.25 lakh exemption calculator debt fund slab income tax"),
    ("Page", "This week in the market", "Gainers, fallers, sectors and 52-week highs", "week.html",
     "this week weekly gainers losers top movers market today sectors 52 week high low"),
    ("Page", "My list", "Your starred stocks and funds", "mylist.html", "watchlist my list favourites starred saved"),
    ("Tool", "Stock screener", "Filter stocks by return, risk, P/E, ROE and debt", "screener.html",
     "screener screen filter scan stocks low pe high roe debt free dividend"),
    ("Tool", "Compare stocks and funds", "Two or three side by side", "compare.html",
     "compare comparison versus vs side by side"),
    ("Commodity", "Gold", "Price in ₹ per 10 g, returns and risk", "commodities.html",
     "gold bullion sona yellow metal gold etf gold bees"),
    ("Commodity", "Silver", "Price in ₹ per kg, returns and risk", "commodities.html", "silver chandi"),
    ("Commodity", "Crude oil (Brent)", "Price in ₹ per barrel", "commodities.html", "brent crude oil petrol"),
    ("Commodity", "Rupee (USD/INR)", "Dollar-rupee exchange rate", "commodities.html",
     "dollar usd inr currency forex exchange rate"),
    ("Commodity", "Nippon India Gold BeES", "Gold ETF traded on the exchange", "commodities.html",
     "gold etf goldbees"),
    ("Bond", "India 10-year government bond", "Yield, history and what it means", "bonds.html",
     "g-sec gsec yield government security 10y treasury"),
    ("Bond", "3-month rate", "Short-term government rate", "bonds.html", "t-bill treasury bill short term rate"),
    ("Bond", "Bond price calculator", "How a change in yield moves a bond's price", "bonds.html#bond-calc",
     "bond calculator price yield coupon"),
    ("Bond", "Bharat Bond ETF", "Target-maturity bond ETF", "bonds.html", "bharat bond etf target maturity"),
    ("Bond", "Debt funds by category", "Liquid, short duration, gilt and more", "bonds.html",
     "debt fund liquid gilt short duration corporate bond fund fd alternative"),
    ("IPO", "How IPOs work in India", "Steps, who can bid, mainboard versus SME", "ipo.html",
     "ipo initial public offering new issue listing primary market sme mainboard"),
    ("IPO", "What to read in an IPO prospectus", "RHP checklist: objects, financials, valuation, lock-ins", "ipo.html",
     "rhp drhp prospectus red herring"),
    ("Tool", "IPO lot size and listing-gain calculator", "Cost of a lot and the result at a listing price",
     "ipo.html#ipo-calc", "ipo lot calculator listing gain allotment"),
    ("Market", "Nifty 50 and Sensex", "Index levels, returns and risk", "market.html",
     "nifty 50 sensex bse nse index indices bank nifty midcap smallcap"),
    ("Market", "Sensex (BSE 30)", "India's other headline index", "market.html", "sensex bse 30 bombay"),
    ("Market", "RBI repo rate and inflation", "Policy rate, inflation and growth", "market.html",
     "rbi repo rate policy mpc inflation cpi gdp"),
    ("Tool", "SIP calculator", "What a monthly investment could have grown to", "calculators.html",
     "sip monthly investment calculator"),
    ("Tool", "Lump-sum calculator", "What a one-time investment could have grown to", "calculators.html",
     "lumpsum lump sum calculator"),
    ("Tool", "Fund history (XIRR) calculator", "Replay a real fund's past NAVs", "calculators.html",
     "xirr return calculator fund history"),
    ("Page", "Research reports", "Reports written by the AI research team", "research.html", "ai report analysis"),
    ("Page", "About and methodology", "Where the data comes from and how numbers are worked out", "about.html",
     "method methodology sources disclaimer"),
]


def _text(v) -> str:
    return v if isinstance(v, str) else ""


def build_index(ctx: dict) -> list[list[str]]:
    out: list[list[str]] = []
    ratios = ctx["fund_ratios"]
    names = {}
    if not ratios.empty and "symbol" in ratios:
        for _, r in ratios.iterrows():
            names[r["symbol"]] = (_text(r.get("company")), _text(r.get("sector")))
    for sym in sorted(ctx["stock_pages"]):
        company, sector = names.get(sym, ("", ""))
        out.append(["Stock", f"{company or sym} ({sym})", sector or "Share",
                    f"stocks/{sym}.html", f"{sym} {company} {sector}".lower()])
    funds = ctx["funds"]
    if not funds.empty:
        for _, r in funds.iterrows():
            code = int(r["scheme_code"])
            if code in ctx["fund_pages"]:
                out.append(["Fund", _text(r["scheme_name"]),
                            " · ".join(x for x in (_text(r.get("category")), _text(r.get("fund_house"))) if x),
                            f"funds/{code}.html",
                            f"{r['scheme_name']} {_text(r.get('fund_house'))} {_text(r.get('category'))}".lower()])
    for kind, title, sub, url, kw in TOPICS:
        out.append([kind, title, sub, url, kw])
    for key, (title, text) in GLOSSARY.items():
        out.append(["Term", title, text.split(". ")[0].rstrip(".") + ".", f"learn.html#{key}", key.replace("_", " ")])
    return out


def sitemap(urls: list[str]) -> str:
    # Percent-encode each path ("stocks/M&M.html" -> "stocks/M%26M.html") so the XML stays valid.
    from urllib.parse import quote
    rows = "".join(f"<url><loc>{SITE_URL}{quote(u, safe='/#')}</loc></url>" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>')


def robots() -> str:
    return f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n"
