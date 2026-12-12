"""Indian equity data: NSE stock lists, prices and company fundamentals.

Sources
- NSE archives: list of all listed equities and the Nifty 50 and Nifty 500 constituents.
- Yahoo Finance via the `yfinance` library: daily prices and key ratios.
  NSE symbols use the '.NS' suffix on Yahoo (RELIANCE -> RELIANCE.NS).
"""

from __future__ import annotations

import io
import time

import pandas as pd
import requests

NSE_EQUITY_LIST_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
NIFTY50_URLS = [
    "https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv",
    "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv",
]
NIFTY500_URLS = [
    "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
    "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv",
]
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"),
    "Accept": "text/csv,*/*",
}

# Yahoo fields we keep, mapped to readable column names.
FUNDAMENTAL_FIELDS = {
    "longName": "company",
    "sector": "sector",
    "industry": "industry",
    "currentPrice": "price",
    "marketCap": "market_cap",
    "trailingPE": "pe",
    "forwardPE": "forward_pe",
    "priceToBook": "pb",
    "returnOnEquity": "roe",
    "returnOnAssets": "roa",
    "debtToEquity": "debt_to_equity",
    "profitMargins": "net_margin",
    "operatingMargins": "operating_margin",
    "revenueGrowth": "revenue_growth",
    "earningsGrowth": "earnings_growth",
    "dividendYield": "dividend_yield",
    "payoutRatio": "payout_ratio",
    "beta": "beta_yahoo",
    "fiftyTwoWeekHigh": "high_52w",
    "fiftyTwoWeekLow": "low_52w",
    "bookValue": "book_value",
    "trailingEps": "eps",
    "sharesOutstanding": "shares_outstanding",
    "heldPercentInsiders": "held_by_promoters_insiders",
    "heldPercentInstitutions": "held_by_institutions",
}


def to_yahoo(symbol: str) -> str:
    s = symbol.strip().upper()
    return s if s.startswith("^") or s.endswith((".NS", ".BO")) else f"{s}.NS"


def _get_csv(url: str, timeout: int = 30) -> pd.DataFrame:
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df.columns = [c.strip() for c in df.columns]
    return df


def fetch_nse_equity_list() -> pd.DataFrame:
    """Every equity listed on NSE (symbol, company name, listing date, ISIN...)."""
    return _get_csv(NSE_EQUITY_LIST_URL)


def fetch_nifty50_constituents() -> pd.DataFrame:
    """Nifty 50 members with their industry. Tries NSE, then niftyindices.com."""
    return _fetch_constituents(NIFTY50_URLS, "Nifty 50", minimum=40)


def fetch_nifty500_constituents() -> pd.DataFrame:
    """Nifty 500 members (about 96% of India's listed market value) with their industry."""
    return _fetch_constituents(NIFTY500_URLS, "Nifty 500", minimum=400)


def _fetch_constituents(urls: list[str], label: str, minimum: int) -> pd.DataFrame:
    last_err: Exception | None = None
    for url in urls:
        try:
            df = _get_csv(url)
            if "Symbol" in df.columns and len(df) >= minimum:     # a truncated file must not shrink the site
                return df
            last_err = RuntimeError(f"{url} returned {len(df)} rows")
        except Exception as err:
            last_err = err
    raise RuntimeError(f"Could not download the {label} list: {last_err}")


def fetch_prices(tickers: list[str], years: int = 6, chunk: int = 100) -> pd.DataFrame:
    """Adjusted daily closing prices, one column per ticker (Yahoo symbols)."""
    import yfinance as yf

    def download(tks: list[str]) -> pd.DataFrame:
        # threads=False: yfinance's shared cache file can lock under threaded downloads.
        data = yf.download(tks, period=f"{years}y", auto_adjust=True,
                           progress=False, group_by="column", threads=False)
        if data.empty:
            return pd.DataFrame()
        close = data["Close"] if isinstance(data.columns, pd.MultiIndex) else data[["Close"]]
        if isinstance(close, pd.Series):
            close = close.to_frame(tks[0])
        if list(close.columns) == ["Close"]:
            close.columns = tks[:1]
        close.index = pd.to_datetime(close.index).tz_localize(None)
        return close

    chunks = [download(tickers[i:i + chunk]) for i in range(0, len(tickers), chunk)]
    chunks = [c for c in chunks if not c.empty]
    close = pd.concat(chunks, axis=1) if chunks else pd.DataFrame()
    close = close.loc[:, ~close.columns.duplicated()]
    missing = [t for t in tickers if t not in close or close[t].dropna().empty]
    if missing:                      # one retry for anything that came back empty
        time.sleep(2)
        retry = download(missing)
        for t in missing:
            if t in retry and not retry[t].dropna().empty:
                close[t] = retry[t]
    if close.empty:
        return close
    return close.sort_index().dropna(how="all")


def collect_statements(symbols: list[str], fetch, budget_seconds: float, pause: float = 0.2,
                       clock=time.monotonic, sleep=time.sleep) -> tuple[dict, int, int]:
    """Income-statement summaries for many companies, stopping at a time budget so a slow Yahoo
    cannot hold up the nightly run. Returns (summaries, failed, skipped_for_time)."""
    start, out, failed = clock(), {}, 0
    for i, sym in enumerate(symbols):
        if clock() - start > budget_seconds:
            return out, failed, len(symbols) - i
        try:
            out[sym] = fetch(sym)
        except Exception:
            failed += 1
        sleep(pause)
    return out, failed, 0


def shares_from_balance_sheet(ticker) -> float | None:
    """Share count from the latest balance sheet, for when the quote data leaves it out."""
    try:
        bs = ticker.balance_sheet
    except Exception:
        return None
    if bs is None or bs.empty:
        return None
    for row in ("Ordinary Shares Number", "Share Issued"):
        if row in bs.index:
            vals = bs.loc[row].dropna()
            if len(vals):
                return float(vals.iloc[0])
    return None


def complete_info(ticker) -> dict:
    """Yahoo quote info, with the share count filled from the balance sheet when missing."""
    try:
        info = dict(ticker.info or {})
    except Exception:
        info = {}
    if not (info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")):
        shares = shares_from_balance_sheet(ticker)
        if shares:
            info["impliedSharesOutstanding"] = shares
            info["_shares_from_balance_sheet"] = True
    return info


def normalise_fundamentals(info: dict) -> dict:
    row = {new: info.get(old) for old, new in FUNDAMENTAL_FIELDS.items()}
    if row.get("shares_outstanding") is None:
        row["shares_outstanding"] = info.get("impliedSharesOutstanding")
    # Yahoo sometimes omits market cap (e.g. RELIANCE, TCS); derive it from price × shares.
    row["market_cap_estimated"] = False
    price = row.get("price") or info.get("regularMarketPrice") or info.get("previousClose")
    if row.get("market_cap") is None and price and row.get("shares_outstanding"):
        row["market_cap"] = price * row["shares_outstanding"]
        row["market_cap_estimated"] = True
    # Yahoo reports debt/equity as a percentage (e.g. 45.2 = 0.452x).
    if row.get("debt_to_equity") is not None:
        row["debt_to_equity"] = row["debt_to_equity"] / 100.0
    # Dividend yield: Yahoo's dividendYield is now in percent (0.43 = 0.43%), so prefer
    # dividend per share ÷ price, then the trailing yield (a fraction), then dividendYield ÷ 100.
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    if info.get("dividendRate") and price:
        row["dividend_yield"] = info["dividendRate"] / price
    elif info.get("trailingAnnualDividendYield") is not None:
        row["dividend_yield"] = info["trailingAnnualDividendYield"]
    elif row.get("dividend_yield") is not None:
        row["dividend_yield"] = row["dividend_yield"] / 100.0
    return row


def fetch_fundamentals(symbols: list[str], pause: float = 0.3) -> pd.DataFrame:
    """Key ratios for each NSE symbol. Missing data is left blank, not guessed."""
    import yfinance as yf

    rows = []
    for sym in symbols:
        ticker = to_yahoo(sym)
        info = complete_info(yf.Ticker(ticker))
        row = normalise_fundamentals(info)
        row["symbol"] = sym.replace(".NS", "").replace(".BO", "")
        rows.append(row)
        time.sleep(pause)
    cols = ["symbol"] + list(FUNDAMENTAL_FIELDS.values()) + ["market_cap_estimated"]
    return pd.DataFrame(rows)[cols]


REVENUE_FALLBACKS = ("Operating Revenue",)


def with_total_revenue(df: pd.DataFrame) -> pd.DataFrame:
    """Yahoo sometimes drops the "Total Revenue" line and reports only "Operating Revenue".
    Fill Total Revenue from it so every caller finds revenue under one name."""
    if df is None or df.empty:
        return df
    for alt in REVENUE_FALLBACKS:
        if alt in df.index:
            df = df.copy()
            total = df.loc["Total Revenue"] if "Total Revenue" in df.index else pd.Series(float("nan"), index=df.columns)
            df.loc["Total Revenue"] = total.combine_first(df.loc[alt])
            break
    return df


STATEMENT_LINES = {"Total Revenue": "revenue", "Operating Income": "operating_income",
                   "Net Income": "net_income", "Diluted EPS": "eps"}
# Annual cash flow and balance sheet lines for the company pages (money in crore, like the income lines).
CASHFLOW_LINES = {"Operating Cash Flow": "operating_cash_flow", "Capital Expenditure": "capex",
                  "Free Cash Flow": "free_cash_flow", "Cash Dividends Paid": "dividends_paid"}
BALANCE_LINES = {"Total Debt": "total_debt", "Stockholders Equity": "equity",
                 "Cash And Cash Equivalents": "cash", "Total Assets": "total_assets"}


def statement_summary(symbol: str) -> dict:
    """Revenue, operating income, net income and EPS by year and by quarter, with reporting currency.

    Money is in crore of the reporting currency (₹ crore for most companies; USD crore for USD reporters).
    """
    import yfinance as yf

    t = yf.Ticker(to_yahoo(symbol))
    try:
        currency = (t.info or {}).get("financialCurrency") or "INR"
    except Exception:
        currency = "INR"
    out = {"symbol": symbol, "currency": currency, "annual": {}, "quarterly": {}}
    for key, attr in (("annual", "income_stmt"), ("quarterly", "quarterly_income_stmt")):
        try:
            df = getattr(t, attr)
            df = with_total_revenue(df)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        for col in list(df.columns)[:5]:
            period = pd.Timestamp(col).strftime("%Y-%m-%d")
            row = {}
            for src, name in STATEMENT_LINES.items():
                if src in df.index and pd.notna(df.at[src, col]):
                    v = float(df.at[src, col])
                    row[name] = v if name == "eps" else v / 1e7
            if row:
                out[key][period] = row
    # Cash flow and balance sheet, annual only: merged into the same yearly rows.
    for attr, lines in (("cashflow", CASHFLOW_LINES), ("balance_sheet", BALANCE_LINES)):
        try:
            df = getattr(t, attr)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        for col in list(df.columns)[:5]:
            period = pd.Timestamp(col).strftime("%Y-%m-%d")
            for src, name in lines.items():
                if src in df.index and pd.notna(df.at[src, col]):
                    out["annual"].setdefault(period, {})[name] = float(df.at[src, col]) / 1e7
            if attr == "balance_sheet":
                for src in ("Ordinary Shares Number", "Share Issued"):     # share count, not scaled
                    if src in df.index and pd.notna(df.at[src, col]):
                        out["annual"].setdefault(period, {})["shares"] = float(df.at[src, col])
                        break
    # Dividends per share by calendar year (₹, as paid), last 7 years.
    try:
        div = t.dividends
    except Exception:
        div = None
    if div is not None and len(div):
        div.index = pd.to_datetime(div.index).tz_localize(None) if getattr(div.index, "tz", None) else pd.to_datetime(div.index)
        by_year = div.groupby(div.index.year).sum()
        out["dividends"] = {str(int(y)): round(float(v), 4) for y, v in by_year.items()
                            if y >= pd.Timestamp.today().year - 7 and v > 0}
    return out
