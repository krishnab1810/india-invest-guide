"""Macro tools: RBI policy, market-wide indicators, long-run economic data."""

from __future__ import annotations

import json
from datetime import date

import requests

from ...analytics import metrics
from ...config import DATA_DIR
from ...data import equity
from .base import Source, ToolResult, tool

MARKET_TICKERS = {
    "^NSEI": "Nifty 50", "^BSESN": "Sensex", "^NSEBANK": "Nifty Bank", "^CRSLDX": "Nifty 500",
    "^INDIAVIX": "India VIX (expected volatility)", "INR=X": "USD/INR",
    "BZ=F": "Brent crude (USD/bbl)", "GC=F": "Gold (USD/oz)", "^TNX": "US 10-year yield (%)",
}

WORLD_BANK = {
    "gdp_growth": ("NY.GDP.MKTP.KD.ZG", "Real GDP growth (annual %)"),
    "cpi_inflation": ("FP.CPI.TOTL.ZG", "CPI inflation (annual %)"),
    "gdp_per_capita_usd": ("NY.GDP.PCAP.CD", "GDP per capita (current US$)"),
    "current_account_pct_gdp": ("BN.CAB.XOKA.GD.ZS", "Current account balance (% of GDP)"),
    "govt_debt_pct_gdp": ("GC.DOD.TOTL.GD.ZS", "Central government debt (% of GDP)"),
    "unemployment": ("SL.UEM.TOTL.ZS", "Unemployment (% of labour force)"),
}


@tool("india_policy", "RBI policy rates and stance, latest CPI inflation, RBI's inflation and GDP "
      "projections, and the next MPC meeting date. Hand-maintained from RBI releases; check its as_of "
      "date and use news_search if a newer MPC decision may exist.",
      {}, group="macro")
def india_policy() -> ToolResult:
    facts = json.loads((DATA_DIR / "macro" / "india_policy.json").read_text(encoding="utf-8"))
    facts.pop("_comment", None)
    srcs = [Source(facts["rbi"]["source"], facts["rbi"]["source_url"], facts["as_of"])]
    return ToolResult(facts, srcs)


@tool("market_indicators", "Market-wide gauges: Nifty 50, Sensex, Nifty Bank, Nifty 500, India VIX, USD/INR, "
      "Brent crude, gold and the US 10-year yield, with 1-month and 1-year changes.",
      {}, group="macro")
def market_indicators() -> ToolResult:
    prices = equity.fetch_prices(list(MARKET_TICKERS), years=2)
    out = {}
    for t, name in MARKET_TICKERS.items():
        if t not in prices:
            continue
        s = prices[t].dropna()
        if s.empty:
            continue
        out[name] = {"last": s.iloc[-1], "date": s.index[-1],
                     "change_1m": metrics.total_return(s, 1 / 12),
                     "change_1y": metrics.total_return(s, 1)}
    return ToolResult(out, [Source("Yahoo Finance: index, currency and commodity prices",
                                   "https://finance.yahoo.com", date.today().isoformat())])


@tool("economic_data", "Long-run annual data for India from the World Bank (last ~10 years): "
      f"one of {sorted(WORLD_BANK)}. Annual and lagged by a year or more; use india_policy for the latest.",
      {"indicator": {"type": "string", "enum": sorted(WORLD_BANK)}}, ["indicator"], group="macro")
def economic_data(indicator: str) -> ToolResult:
    code, label = WORLD_BANK[indicator]
    url = f"https://api.worldbank.org/v2/country/IND/indicator/{code}?format=json&per_page=12"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    payload = resp.json()
    rows = payload[1] if isinstance(payload, list) and len(payload) > 1 and payload[1] else []
    series = {r["date"]: r["value"] for r in rows if r.get("value") is not None}
    return ToolResult({"indicator": label, "country": "India", "values_by_year": series},
                      [Source(f"World Bank: {label}, India",
                              f"https://data.worldbank.org/indicator/{code}?locations=IN")])


@tool("commodities", "Gold (₹ per 10 g), silver (₹ per kg) and Brent crude (₹ per barrel) at international "
      "prices converted to rupees, plus gold, bond and liquid ETFs on NSE: latest price and 1/3/5-year "
      "returns, volatility and worst fall. Excludes Indian import duty and GST.",
      {}, group="macro")
def commodities_tool() -> ToolResult:
    from ...config import load_settings
    from ...data import commodities as com
    settings = load_settings()
    rupee, etfs = com.fetch(settings, years=6)
    out = {}
    for name, s in {**rupee, **etfs}.items():
        p = metrics.full_profile(s, settings["risk_free_rate"])
        out[name] = {k: p[k] for k in ("last_value", "last_date", "cagr_1y", "cagr_3y", "cagr_5y",
                                       "volatility_3y", "max_drawdown_5y")}
    return ToolResult(out, [Source("Yahoo Finance: gold, silver and Brent futures, USD/INR, NSE ETFs",
                                   "https://finance.yahoo.com", date.today().isoformat())])


@tool("bond_yields", "India's 10-year government bond yield and 3-month interbank rate (monthly, OECD via "
      "FRED): latest, change over 3 and 12 months, 5-year range, the term spread, and the last 24 months.",
      {}, group="macro")
def bond_yields() -> ToolResult:
    from ...config import load_settings
    from ...data import bonds
    series_cfg = load_settings()["bonds"]["series"]
    ys = {name: bonds.fetch_series(sid) for sid, name in series_cfg.items()}
    data = bonds.summary(ys)
    data["last_24_months"] = {name: {d.strftime("%Y-%m"): v for d, v in s.iloc[-24:].items()}
                              for name, s in ys.items()}
    data["units"] = "fractions (0.0738 = 7.38%)"
    srcs = [Source(f"FRED (OECD): {name}, India", bonds.FRED_PAGE.format(sid=sid))
            for sid, name in series_cfg.items()]
    return ToolResult(data, srcs)
