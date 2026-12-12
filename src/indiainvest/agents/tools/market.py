"""Equity tools: quotes, performance, fundamentals, financial statements, peers, technicals."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

from ...analytics import metrics, valuation
from ...config import EQUITY_DIR, load_settings
from ...data import equity
from .base import Source, ToolResult, tool

CRORE = 1e7


def reporting_units(currency: str) -> tuple[float, str]:
    """Scale and label for statement figures: ₹ crore for INR, millions for anything else."""
    if currency == "INR":
        return CRORE, "₹ crore (EPS in ₹, shares as count)"
    return 1e6, f"{currency} million (EPS in {currency}, shares as count)"


def _yahoo_source(symbol: str, what: str) -> Source:
    t = equity.to_yahoo(symbol)
    return Source(f"Yahoo Finance: {t} {what}", f"https://finance.yahoo.com/quote/{t}",
                  date.today().isoformat())


def _history(symbol: str, years: int = 6) -> pd.Series:
    prices = equity.fetch_prices([equity.to_yahoo(symbol)], years=years)
    if prices.empty:
        raise ValueError(f"No price history for {symbol}. Check the NSE symbol (e.g. RELIANCE, HDFCBANK).")
    return prices.iloc[:, 0].dropna()


@tool("quote", "Latest price of an NSE stock or index, with day, 1-month and 1-year change and the "
      "52-week range. Use NSE symbols like RELIANCE, TCS, HDFCBANK, or indices ^NSEI (Nifty 50), "
      "^NSEBANK (Nifty Bank), ^CRSLDX (Nifty 500), ^BSESN (BSE Sensex).",
      {"symbol": {"type": "string", "description": "NSE symbol or index ticker"}}, ["symbol"])
def quote(symbol: str) -> ToolResult:
    s = _history(symbol, years=2)
    last = s.iloc[-1]
    yr = s.loc[s.index[-1] - pd.DateOffset(years=1):]
    data = {
        "symbol": symbol.upper(), "last_close": last, "date": s.index[-1],
        "change_1d": last / s.iloc[-2] - 1 if len(s) > 1 else None,
        "change_1m": metrics.total_return(s, 1 / 12),
        "change_1y": metrics.total_return(s, 1),
        "high_52w": yr.max(), "low_52w": yr.min(),
        "pct_below_52w_high": last / yr.max() - 1,
        "price_note": price_note(s.index[-1]),
    }
    return ToolResult(data, [_yahoo_source(symbol, "daily prices")])


IST = timezone(timedelta(hours=5, minutes=30))


def price_note(price_date, now: datetime | None = None) -> str:
    """Tell the writer whether the last price can be called a close. NSE closes at 3:30 pm IST."""
    now = (now or datetime.now(IST)).astimezone(IST)
    d = pd.Timestamp(price_date).date()
    if d == now.date() and (now.hour, now.minute) < (16, 0):
        return (f"This is the latest price on {d:%d %b %Y}; the market may still be open or the day's data "
                "still updating, so do not call it a closing price. Say 'latest price'.")
    return f"Closing price on {d:%d %b %Y}."


@tool("performance", "Return and risk profile from price history: 1/3/5-year CAGR, volatility, Sharpe, "
      "Sortino, worst fall (max drawdown), beta/alpha against the Nifty 50, and consistency of 3-year "
      "rolling returns. Works for stocks and indices.",
      {"symbol": {"type": "string"}}, ["symbol"])
def performance(symbol: str) -> ToolResult:
    rf = load_settings()["risk_free_rate"]
    s = _history(symbol)
    bench = None if symbol.upper() == "^NSEI" else _history("^NSEI")
    row = metrics.full_profile(s, rf, bench)
    row["risk_free_rate_used"] = rf
    row["notes"] = "Prices are dividend-adjusted. Benchmark is the Nifty 50 price index."
    srcs = [_yahoo_source(symbol, "adjusted prices")]
    if bench is not None:
        srcs.append(_yahoo_source("^NSEI", "Nifty 50 prices"))
    return ToolResult(row, srcs)


def _info(symbol: str) -> dict:
    import yfinance as yf
    return equity.complete_info(yf.Ticker(equity.to_yahoo(symbol)))


@tool("fundamentals", "Company profile and key ratios for an NSE stock: sector, market cap, P/E, P/B, ROE, "
      "margins, growth, debt/equity, dividend yield, shares outstanding, total debt and cash, and ownership "
      "(share held by promoters/insiders and by institutions, as reported by Yahoo Finance).",
      {"symbol": {"type": "string"}}, ["symbol"])
def fundamentals(symbol: str) -> ToolResult:
    info = _info(symbol)
    if not (info.get("longName") or info.get("shortName")):
        raise ValueError(f"No company data for {symbol}. Check the NSE symbol.")
    row = equity.normalise_fundamentals(info)
    fin_ccy = info.get("financialCurrency") or "INR"
    fscale, funits = reporting_units(fin_ccy)
    row.update({
        "symbol": symbol.upper(),
        "market_cap_crore_inr": (row.get("market_cap") or np.nan) / CRORE,
        "shares_outstanding_crore": (row.get("shares_outstanding") or np.nan) / CRORE,
        "market_cap_note": ("computed as price × shares"
                            + (" (share count from the latest balance sheet)" if info.get("_shares_from_balance_sheet") else "")
                            if row.get("market_cap_estimated") else ""),
        "financial_currency": fin_ccy,
        "total_debt": (info.get("totalDebt") or np.nan) / fscale,
        "total_cash": (info.get("totalCash") or np.nan) / fscale,
        "debt_and_cash_units": funits.split(" (")[0],
        "earnings_yield": valuation.earnings_yield(row.get("pe")),
        "business_summary": (info.get("longBusinessSummary") or "")[:800],
        "units": "ratios as fractions (0.15 = 15%); price and market cap in ₹",
    })
    row.pop("market_cap", None)
    row.pop("shares_outstanding", None)
    row.pop("market_cap_estimated", None)
    return ToolResult(row, [_yahoo_source(symbol, "company profile and ratios")])


STATEMENT_ROWS = {
    "income": ["Total Revenue", "Gross Profit", "EBITDA", "Operating Income", "Interest Expense",
               "Pretax Income", "Tax Provision", "Net Income", "Diluted EPS"],
    "balance": ["Total Assets", "Total Liabilities Net Minority Interest", "Stockholders Equity",
                "Total Debt", "Net Debt", "Cash And Cash Equivalents", "Working Capital",
                "Ordinary Shares Number"],
    "cashflow": ["Operating Cash Flow", "Capital Expenditure", "Free Cash Flow",
                 "Cash Dividends Paid", "Repurchase Of Capital Stock"],
}
_NO_SCALE = {"Diluted EPS", "Ordinary Shares Number"}


@tool("financial_statements", "Income statement, balance sheet or cash flow for an NSE company, last 4 "
      "years (annual) or 4-5 quarters (quarterly). Money in ₹ crore; EPS in ₹.",
      {"symbol": {"type": "string"},
       "statement": {"type": "string", "enum": ["income", "balance", "cashflow"]},
       "period": {"type": "string", "enum": ["annual", "quarterly"], "default": "annual"}},
      ["symbol", "statement"])
def financial_statements(symbol: str, statement: str, period: str = "annual") -> ToolResult:
    import yfinance as yf
    t = yf.Ticker(equity.to_yahoo(symbol))
    attr = {("income", "annual"): "income_stmt", ("income", "quarterly"): "quarterly_income_stmt",
            ("balance", "annual"): "balance_sheet", ("balance", "quarterly"): "quarterly_balance_sheet",
            ("cashflow", "annual"): "cashflow", ("cashflow", "quarterly"): "quarterly_cashflow"}
    df = getattr(t, attr[(statement, period)])
    if statement == "income":
        df = equity.with_total_revenue(df)
    if df is None or df.empty:
        raise ValueError(f"No {period} {statement} statement available for {symbol}.")
    rows = [r for r in STATEMENT_ROWS[statement] if r in df.index]
    df = df.loc[rows].iloc[:, :5]
    currency = (t.info or {}).get("financialCurrency") or "INR"
    scale, units = reporting_units(currency)
    out = {}
    for col in df.columns:
        label = pd.Timestamp(col).strftime("%Y-%m-%d")
        out[label] = {r: (df.at[r, col] if r in _NO_SCALE else df.at[r, col] / scale) for r in rows}
    data = {"symbol": symbol.upper(), "statement": statement, "period": period,
            "reporting_currency": currency, "units": units, "periods": out}
    if currency != "INR":
        data["warning"] = (f"This company reports in {currency}, not rupees. Convert with USD/INR "
                           "(market_indicators) before comparing with rupee prices or market cap.")
    return ToolResult(data, [_yahoo_source(symbol, f"{period} {statement} statement")])


def _choose_peer_basis(df: pd.DataFrame, sym: str) -> tuple[pd.DataFrame, str, str]:
    """Prefer peers from the same industry; a whole sector can mix very different businesses
    (Yahoo files Reliance with ONGC and Coal India under 'Energy')."""
    df = df.copy()
    ind = df.loc[df["symbol"] == sym, "industry"] if "industry" in df else pd.Series(dtype=object)
    mine = ind.iloc[0] if len(ind) and isinstance(ind.iloc[0], str) else None
    same = df["industry"] == mine if mine else pd.Series(False, index=df.index)
    if same.sum() >= 3:                                   # the stock plus at least two peers
        df["sector"] = df["industry"].fillna(df["sector"])
        return df[same], "industry", f"Peers are from the same industry ({mine})."
    return df, "sector", (
        f"WARNING: fewer than two peers share this stock's industry ({mine or 'unknown'}), so these are "
        "same-sector companies in different businesses and the comparison is weak. Say so in the report, do "
        "not draw a conclusion from the medians, or call `peers` again with extra_symbols for true "
        "competitors.")


@tool("peers", "Compare a stock's valuation and quality ratios with sector peers among the tracked Nifty 500 stocks, "
      "plus any extra symbols you name (useful for mid and small caps).",
      {"symbol": {"type": "string"},
       "extra_symbols": {"type": "array", "items": {"type": "string"},
                         "description": "Other NSE symbols to include as peers"}},
      ["symbol"])
def peers(symbol: str, extra_symbols: list[str] | None = None) -> ToolResult:
    sym = symbol.upper()
    path = EQUITY_DIR / "fundamentals.csv"
    base = pd.read_csv(path) if path.exists() else pd.DataFrame()
    live = equity.fetch_fundamentals([sym] + [s.upper() for s in (extra_symbols or [])], pause=0.2)
    sector = live.loc[live["symbol"] == sym, "sector"].iloc[0] if not live.empty else None
    if not base.empty and sector:
        base = base[(base["sector"] == sector) & (~base["symbol"].isin(live["symbol"]))]
    else:
        base = pd.DataFrame()
    df = pd.concat([live, base[[c for c in live.columns if c in base.columns]]], ignore_index=True)
    df["sector"] = df["sector"].fillna(sector)
    df, basis, note = _choose_peer_basis(df, sym)
    df = valuation.sector_relative(df, min_peers=2)
    cols = ["symbol", "company", "sector", "industry", "pe", "pb", "roe", "net_margin",
            "debt_to_equity", "revenue_growth", "pe_sector_median", "pe_label", "pb_label"]
    table = df[[c for c in cols if c in df.columns]]
    return ToolResult({"sector": sector, "peer_basis": basis, "peers": table,
                       "note": "Peer medians use only the stocks listed here. " + note},
                      [_yahoo_source(sym, "peer ratios"),
                       Source("india-invest-guide: Nifty 50 fundamentals snapshot",
                              "https://github.com/krishnab1810/india-invest-guide/blob/main/data/equity/fundamentals.csv")])


@tool("technicals", "Trend and momentum indicators: 50/200-day moving averages, RSI(14), 3/6/12-month "
      "momentum, distance from 52-week high. Describes how the price has behaved; it does not predict.",
      {"symbol": {"type": "string"}}, ["symbol"])
def technicals(symbol: str) -> ToolResult:
    s = _history(symbol, years=2)
    last = s.iloc[-1]
    sma50, sma200 = s.rolling(50).mean().iloc[-1], s.rolling(200).mean().iloc[-1]
    delta = s.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain.iloc[-1] / loss.iloc[-1]) if loss.iloc[-1] else 100.0
    yr = s.loc[s.index[-1] - pd.DateOffset(years=1):]
    data = {
        "last_close": last, "sma_50": sma50, "sma_200": sma200,
        "above_sma_50": bool(last > sma50), "above_sma_200": bool(last > sma200),
        "golden_cross_state": "50-day above 200-day" if sma50 > sma200 else "50-day below 200-day",
        "rsi_14": rsi,
        "momentum_3m": metrics.total_return(s, 0.25), "momentum_6m": metrics.total_return(s, 0.5),
        "momentum_12m": metrics.total_return(s, 1),
        "pct_from_52w_high": last / yr.max() - 1,
        "volatility_3m_annualised": metrics.daily_returns(s.iloc[-63:]).std() * np.sqrt(252),
    }
    return ToolResult(data, [_yahoo_source(symbol, "daily prices")])
