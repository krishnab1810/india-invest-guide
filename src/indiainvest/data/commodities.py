"""Gold, silver and crude oil in rupees, plus gold and bond ETFs listed on NSE.

International futures prices (USD) are converted at each day's USD/INR rate. Indian retail
gold and silver prices are higher because of import duty and GST; the ETFs track domestic prices.
"""

from __future__ import annotations

import pandas as pd

from . import equity

TROY_OUNCE_GRAMS = 31.1035


def to_rupee_series(prices: pd.DataFrame, fx: str = "INR=X") -> dict[str, pd.Series]:
    """USD futures -> rupee prices in the units Indians quote: gold per 10 g, silver per kg, crude per barrel."""
    out: dict[str, pd.Series] = {}
    if fx not in prices:
        return out
    usdinr = prices[fx].ffill()
    conv = {
        "GC=F": ("Gold (₹ per 10 g)", 10 / TROY_OUNCE_GRAMS),
        "SI=F": ("Silver (₹ per kg)", 1000 / TROY_OUNCE_GRAMS),
        "BZ=F": ("Brent crude (₹ per barrel)", 1.0),
    }
    for ticker, (label, factor) in conv.items():
        if ticker in prices:
            s = (prices[ticker].ffill() * usdinr * factor).dropna()
            if not s.empty:
                out[label] = s
    out["USD/INR"] = usdinr.dropna()
    return out


def fetch(settings: dict, years: int = 6) -> tuple[dict[str, pd.Series], dict[str, pd.Series]]:
    cfg = settings["commodities"]
    tickers = list(cfg["futures"]) + [cfg["fx"]] + list(cfg["etfs"])
    prices = equity.fetch_prices(tickers, years=years)
    rupee = to_rupee_series(prices, cfg["fx"])
    etfs = {name: prices[t].dropna() for t, name in cfg["etfs"].items() if t in prices and prices[t].notna().any()}
    return rupee, etfs
