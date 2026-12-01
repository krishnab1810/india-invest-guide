"""Private portfolio report: any NSE stocks, run on your own computer.

Your holdings stay in a local CSV and the report is written to the git-ignored `private/` folder,
so nothing about your portfolio reaches the public repository or website.

It describes the portfolio (value, profit or loss, how concentrated it is, how each stock has behaved).
It never says what to buy, sell or hold.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from .agents import guardrail
from .analytics import metrics
from .web.fmt import indian, pct

ALIASES = {
    "symbol": ("symbol", "stock", "ticker", "instrument", "scrip", "name"),
    "quantity": ("quantity", "qty", "shares", "units"),
    "avg_price": ("avg_price", "avg", "average_price", "avg_cost", "buy_price", "average_cost", "cost"),
    "buy_date": ("buy_date", "date", "purchase_date", "bought_on"),
}


def load_holdings(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise a broker export or hand-made sheet into symbol / quantity / avg_price (/ buy_date)."""
    cols = {re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_"): c for c in df.columns}
    out = {}
    for key, names in ALIASES.items():
        hit = next((cols[n] for n in names if n in cols), None)
        if hit is not None:
            out[key] = df[hit]
    missing = [k for k in ("symbol", "quantity", "avg_price") if k not in out]
    if missing:
        raise ValueError(f"The CSV needs columns for: {', '.join(missing)} "
                         f"(accepted names: {', '.join(n for k in missing for n in ALIASES[k][:3])}).")
    h = pd.DataFrame(out)
    h["symbol"] = h["symbol"].astype(str).str.strip().str.upper().str.replace(r"\.(NS|BO)$", "", regex=True)
    for c in ("quantity", "avg_price"):
        h[c] = pd.to_numeric(h[c].astype(str).str.replace(",", ""), errors="coerce")
    h = h.dropna(subset=["symbol", "quantity", "avg_price"])
    h = h[(h["quantity"] > 0) & (h["symbol"] != "")]
    # the same stock on two lines (e.g. two buy dates): add quantities, average the price by cost
    h = h.assign(cost=h["quantity"] * h["avg_price"])
    merged = h.groupby("symbol", sort=False, as_index=False).agg(quantity=("quantity", "sum"), cost=("cost", "sum"))
    merged["avg_price"] = merged["cost"] / merged["quantity"]
    merged = merged[["symbol", "quantity", "avg_price"]]
    return merged


@dataclass
class Row:
    symbol: str
    quantity: float
    avg_price: float
    price: float | None
    invested: float
    value: float | None
    pnl_pct: float | None
    weight: float | None
    ret_1y: float | None
    cagr_3y: float | None
    vol_3y: float | None
    worst_fall: float | None
    beta: float | None
    below_high: float | None


def _num(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)


def analyse(holdings: pd.DataFrame, prices: pd.DataFrame, rf: float, bench: pd.Series | None) -> dict:
    """Per-stock rows and portfolio totals. `prices` has Yahoo tickers (SYMBOL.NS) as columns."""
    rows: list[Row] = []
    series = {}
    for _, h in holdings.iterrows():
        sym = h["symbol"]
        col = f"{sym}.NS"
        s = metrics.clean(prices[col]) if col in prices and not prices[col].dropna().empty else None
        if s is None or len(s) < 2:
            rows.append(Row(sym, h["quantity"], h["avg_price"], None, h["quantity"] * h["avg_price"],
                            None, None, None, None, None, None, None, None, None))
            continue
        series[sym] = s
        prof = metrics.full_profile(s, rf, bench)
        last = float(s.iloc[-1])
        yr = metrics.window(s, 1)
        rows.append(Row(sym, h["quantity"], h["avg_price"], last, h["quantity"] * h["avg_price"],
                        h["quantity"] * last, last / h["avg_price"] - 1, None,
                        _num(metrics.total_return(s, 1)), _num(prof["cagr_3y"]), _num(prof["volatility_3y"]),
                        _num(prof["max_drawdown_5y"]), _num(prof.get("beta_3y")),
                        _num(last / yr.max() - 1)))
    value = sum(r.value for r in rows if r.value is not None)
    for r in rows:
        r.weight = r.value / value if r.value is not None and value else None
    rows.sort(key=lambda r: -(r.value or 0))

    result: dict = {"rows": rows, "value": value, "invested": sum(r.invested for r in rows if r.value is not None),
                    "missing": [r.symbol for r in rows if r.value is None]}
    result["pnl"] = result["value"] - result["invested"]
    # How today's basket would have behaved: today's quantities held through the past, so it shows risk, not your history.
    if series:
        qty = {r.symbol: r.quantity for r in rows if r.symbol in series}
        wide = pd.concat({k: v for k, v in series.items()}, axis=1).sort_index().ffill().dropna()
        if len(wide) > 60:
            basket = sum(wide[k] * qty[k] for k in wide.columns)
            result["basket"] = {
                "days": len(wide), "start": wide.index[0].date(),
                "ret_1y": _num(metrics.total_return(basket, 1)),
                "vol_3y": _num(metrics.volatility(basket, 3)),
                "worst_fall": _num(metrics.max_drawdown(basket, 5)["max_drawdown"]),
                "bench_1y": _num(metrics.total_return(bench, 1)) if bench is not None else None,
                "bench_vol_3y": _num(metrics.volatility(bench, 3)) if bench is not None else None,
                "bench_worst_fall": _num(metrics.max_drawdown(bench, 5)["max_drawdown"]) if bench is not None else None,
            }
    return result


def observations(res: dict) -> list[str]:
    """Plain facts about the portfolio. Descriptions only; never what to do."""
    rows = [r for r in res["rows"] if r.value is not None]
    out = []
    if not rows:
        return out
    w = sorted((r.weight for r in rows), reverse=True)
    out.append(f"The largest holding, {rows[0].symbol}, is {pct(rows[0].weight)} of the portfolio's value; "
               f"the top 5 together are {pct(sum(w[:5]))}.")
    small = [r for r in rows if r.weight < 0.01]
    if small:
        out.append(f"{len(small)} of {len(rows)} holdings are each under 1% of the value (together "
                   f"{pct(sum(r.weight for r in small))}), so a move in any one of them barely changes the total.")
    deep = [r for r in rows if r.below_high is not None and r.below_high <= -0.30]
    if deep:
        out.append("Trading more than 30% below their 52-week high: "
                   + ", ".join(f"{r.symbol} ({pct(r.below_high)})" for r in deep) + ".")
    lag = [r for r in rows if r.ret_1y is not None and res.get("basket") and res["basket"]["bench_1y"] is not None
           and r.ret_1y < res["basket"]["bench_1y"]]
    if lag and res.get("basket"):
        out.append(f"{len(lag)} of {len(rows)} holdings returned less than the Nifty 50 over the past year "
                   f"({pct(res['basket']['bench_1y'], signed=True)}).")
    loss = [r for r in rows if r.pnl_pct < 0]
    out.append(f"{len(loss)} of {len(rows)} holdings are below your average buying price; "
               f"{len(rows) - len(loss)} are at or above it.")
    return out


def sector_mix(rows: list[Row], fundamentals: pd.DataFrame) -> list[tuple[str, float]]:
    sec = dict(zip(fundamentals["symbol"], fundamentals["sector"])) if not fundamentals.empty else {}
    mix: dict[str, float] = {}
    for r in rows:
        if r.value is not None:
            mix[sec.get(r.symbol) or "Unknown"] = mix.get(sec.get(r.symbol) or "Unknown", 0) + r.value
    total = sum(mix.values())
    return sorted(((k, v / total) for k, v in mix.items()), key=lambda kv: -kv[1]) if total else []


def render(res: dict, sectors: list[tuple[str, float]] | None = None, as_of: date | None = None) -> str:
    as_of = as_of or date.today()
    rows = res["rows"]
    L = [f"# My portfolio: research report ({as_of:%d %b %Y})", "",
         "> Private file. Describes the portfolio from public price data. It is educational analysis, not "
         "investment advice, and says nothing about whether to buy, sell or hold.", "",
         "## Totals", "",
         f"- Value now: **₹{indian(res['value'])}**, from ₹{indian(res['invested'])} invested "
         f"(**{pct(res['pnl'] / res['invested'], signed=True) if res['invested'] else '–'}**, "
         f"₹{indian(res['pnl'])}).",
         f"- Holdings priced: {len([r for r in rows if r.value is not None])} of {len(rows)}."]
    if res["missing"]:
        L.append(f"- No price history found for: {', '.join(res['missing'])} (check the symbol spelling).")
    b = res.get("basket")
    if b:
        L += ["", "## How today's basket has behaved", "",
              f"If you had held today's quantities all along (since {b['start']:%d %b %Y}), the basket would have "
              "behaved like this. It shows risk, not your own buy-date history.", "",
              "| | Your basket | Nifty 50 |", "|---|---:|---:|",
              f"| 1-year return | {pct(b['ret_1y'], signed=True)} | {pct(b['bench_1y'], signed=True)} |",
              f"| Volatility (3 years, a year's typical swing) | {pct(b['vol_3y'])} | {pct(b['bench_vol_3y'])} |",
              f"| Worst fall (5 years) | {pct(b['worst_fall'])} | {pct(b['bench_worst_fall'])} |"]
    obs = observations(res)
    if obs:
        L += ["", "## What stands out", ""] + [f"- {o}" for o in obs]
    if sectors:
        L += ["", "## Where the money sits (by sector)", "",
              "| Sector | Share of value |", "|---|---:|"] + [f"| {k} | {pct(v)} |" for k, v in sectors]
    L += ["", "## Holding by holding", "",
          "| Stock | Qty | Avg cost | Price | Value (₹) | Profit/loss | Weight | 1-yr | 3-yr a year | Volatility | Worst fall (5y) | Beta | vs 52-wk high |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        if r.value is None:
            L.append(f"| {r.symbol} | {r.quantity:g} | {r.avg_price:,.2f} | – | – | – | – | – | – | – | – | – | – |")
            continue
        beta = f"{r.beta:.2f}".replace("-", "−") if r.beta is not None else "–"
        L.append(f"| {r.symbol} | {r.quantity:g} | {r.avg_price:,.2f} | {r.price:,.2f} | {indian(r.value)} | "
                 f"{pct(r.pnl_pct, signed=True)} | {pct(r.weight)} | {pct(r.ret_1y, signed=True)} | "
                 f"{pct(r.cagr_3y, signed=True)} | {pct(r.vol_3y)} | "
                 f"{pct(r.worst_fall)} | {beta} | {pct(r.below_high, signed=True)} |")
    L += ["", "### Reading the table", "",
          "- **Volatility**: how much the price typically swings in a year. Higher means a bumpier ride.",
          "- **Worst fall**: the biggest drop from a peak in the past 5 years.",
          "- **Beta**: 1.0 moves like the Nifty 50; above 1 swings more, below 1 swings less.",
          "- **vs 52-wk high**: how far the price is below its highest level in the past year.",
          "", "Prices are adjusted for dividends and splits, from Yahoo Finance. They can be delayed or wrong."]
    text = "\n".join(L) + "\n"
    found = guardrail.find_violations(text)
    if found:
        raise RuntimeError(f"Report wording tripped the buy/sell check: {found}")
    return text
