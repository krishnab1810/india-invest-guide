"""Turn the computed tables into a Markdown report that reads well on GitHub."""

from __future__ import annotations

import math

import pandas as pd

from .analytics.explain import DISCLAIMER, explain


def pct(x, digits: int = 1) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x * 100:.{digits}f}%"


def num(x, digits: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x:,.{digits}f}"


def crore(x) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"₹{x / 1e7:,.0f} cr"


def md_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No data._\n"
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |",
             "|" + "|".join("---" for _ in cols) + "|"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in row.tolist()) + " |")
    return "\n".join(lines) + "\n"


def build_report(*, generated_at: str, indices: pd.DataFrame, stocks: pd.DataFrame,
                 fundamentals: pd.DataFrame, funds: pd.DataFrame,
                 cat_summary: pd.DataFrame, asset_cmp: pd.DataFrame,
                 benchmark_name: str | None, status: dict,
                 commodities_df: pd.DataFrame | None = None, bonds_summary: dict | None = None) -> str:
    out = [f"# Indian Equity & Mutual Fund Snapshot\n",
           f"_Last updated: {generated_at} (auto-generated)._\n",
           f"> {DISCLAIMER}\n"]

    problems = {k: v for k, v in status.items() if v != "ok"}
    if problems:
        out.append("**Data issues in this run:** " +
                   "; ".join(f"{k}: {v}" for k, v in problems.items()) + "\n")

    # 1. Market
    out.append("## 1. Market indices\n")
    if not indices.empty:
        t = pd.DataFrame({
            "Index": indices.index,
            "Level": indices["last_value"].map(lambda v: num(v, 0)),
            "1Y": indices["cagr_1y"].map(pct),
            "3Y CAGR": indices["cagr_3y"].map(pct),
            "5Y CAGR": indices["cagr_5y"].map(pct),
            "Volatility": indices["volatility_3y"].map(pct),
            "Worst fall (5Y)": indices["max_drawdown_5y"].map(pct),
        })
        out.append(md_table(t))
        out.append("Index levels exclude dividends, so they understate what investors actually earned "
                   "by roughly 1–1.5% a year.\n")
    else:
        out.append("_Index data unavailable this run._\n")

    # 2. Asset type comparison
    out.append("## 2. Stocks vs mutual funds vs the index\n")
    if not asset_cmp.empty:
        t = asset_cmp.reset_index()
        t = pd.DataFrame({
            "Group": t["group"], "Count": t["count"],
            "1Y": t["cagr_1y"].map(pct), "3Y CAGR": t["cagr_3y"].map(pct),
            "5Y CAGR": t["cagr_5y"].map(pct), "Volatility": t["volatility_3y"].map(pct),
            "Sharpe": t["sharpe_3y"].map(num), "Worst fall (5Y)": t["max_drawdown_5y"].map(pct),
        })
        out.append(md_table(t))
        out.append(explain("sharpe") + "\n\n" + explain("max_drawdown") + "\n")

    # 3. Fund categories
    out.append("## 3. Mutual fund categories (Direct plans, Growth option)\n")
    if not cat_summary.empty:
        t = cat_summary.reset_index()
        cols = {
            "Category": t["category"], "Funds": t["funds"],
            "Median 1Y": t["median_cagr_1y"].map(pct), "Median 3Y": t["median_cagr_3y"].map(pct),
            "Median 5Y": t["median_cagr_5y"].map(pct),
            "Median volatility": t["median_volatility_3y"].map(pct),
        }
        if "pct_beating_benchmark_5y" in t:
            cols["% beating Nifty 50 (3Y)"] = t["pct_beating_benchmark_3y"].map(lambda v: pct(v, 0))
            cols["% beating Nifty 50 (5Y)"] = t["pct_beating_benchmark_5y"].map(lambda v: pct(v, 0))
        out.append(md_table(pd.DataFrame(cols)))
        if benchmark_name:
            out.append(f"Benchmark: **{benchmark_name}** (an index fund, so its returns include dividends "
                       "and a small cost, which makes it a fair yardstick).\n")

    # 4. Top funds per category
    out.append("## 4. Highest-scoring funds in each category\n")
    out.append("Score = average percentile across 3Y and 5Y CAGR, Sharpe, Sortino, worst fall and "
               "consistency of 3-year rolling returns. Funds with under 3 years of history are not scored. "
               "A high score describes the past; it does not predict the future.\n")
    if not funds.empty and "composite_score" in funds:
        for cat, g in funds.dropna(subset=["composite_score"]).groupby("category"):
            top = g.sort_values("composite_score", ascending=False).head(5)
            t = pd.DataFrame({
                "Rank": top["category_rank"].map(lambda v: int(v)),
                "Fund": top["scheme_name"],
                "3Y CAGR": top["cagr_3y"].map(pct), "5Y CAGR": top["cagr_5y"].map(pct),
                "Sharpe": top["sharpe_3y"].map(num), "Worst fall": top["max_drawdown_5y"].map(pct),
                "Score": top["composite_score"].map(lambda v: num(v * 100, 0)),
            })
            out.append(f"### {cat} ({int(g['funds_in_category'].iloc[0])} funds)\n")
            out.append(md_table(t))

    # 5. Stocks
    out.append("## 5. Large-cap stocks: performance\n")
    if not stocks.empty:
        s = stocks.sort_values("cagr_3y", ascending=False)
        t = pd.DataFrame({
            "Stock": s.index, "Price": s["last_value"].map(lambda v: num(v, 1)),
            "1Y": s["cagr_1y"].map(pct), "3Y CAGR": s["cagr_3y"].map(pct),
            "5Y CAGR": s["cagr_5y"].map(pct), "Volatility": s["volatility_3y"].map(pct),
            "Beta": s.get("beta_3y", pd.Series(index=s.index, dtype=float)).map(num),
            "Worst fall (5Y)": s["max_drawdown_5y"].map(pct),
        })
        out.append(md_table(t))
        out.append(explain("beta") + "\n")

    out.append("## 6. Large-cap stocks: valuation vs sector peers\n")
    if not fundamentals.empty:
        f = fundamentals.sort_values(["sector", "symbol"], na_position="last")
        t = pd.DataFrame({
            "Stock": f["symbol"], "Sector": f["sector"].fillna("–"),
            "Mkt cap": f["market_cap"].map(crore),
            "P/E": f["pe"].map(lambda v: num(v, 1)),
            "Sector median P/E": f.get("pe_sector_median", pd.Series(dtype=float)).map(lambda v: num(v, 1)),
            "P/E vs peers": f.get("pe_label", pd.Series(dtype=str)).fillna("n/a"),
            "P/B": f["pb"].map(lambda v: num(v, 1)),
            "ROE": f["roe"].map(pct), "Debt/Equity": f["debt_to_equity"].map(num),
        })
        out.append(md_table(t))
        out.append(explain("pe") + "\n\n" + explain("roe") + "\n\n"
                   "\"Cheaper than peers\" is a description, not a signal to buy: a low P/E can mean "
                   "the market expects slower growth or sees a problem. Peer groups here contain only the "
                   "tracked stocks, so sectors with one or two members are not compared.\n")

    # 7. Commodities and bonds
    if commodities_df is not None and not commodities_df.empty:
        c = commodities_df
        out.append("## 7. Gold, silver, crude and ETFs\n")
        t7 = pd.DataFrame({
            "Asset": c.index, "Price ₹": c["last_value"].map(lambda v: num(v, 0)),
            "1Y": c["cagr_1y"].map(pct), "3Y CAGR": c["cagr_3y"].map(pct), "5Y CAGR": c["cagr_5y"].map(pct),
            "Volatility": c["volatility_3y"].map(pct), "Worst fall (5Y)": c["max_drawdown_5y"].map(pct),
        })
        out.append(md_table(t7))
        out.append("Gold, silver and crude are international prices converted at each day's USD/INR rate, "
                   "before Indian import duty and GST. The ETFs trade on NSE in rupees.\n")
    if bonds_summary:
        rows = [(k, v) for k, v in bonds_summary.items() if isinstance(v, dict) and "latest" in v]
        if rows:
            out.append("## 8. Interest rates\n")
            t8 = pd.DataFrame({
                "Rate": [k for k, _ in rows],
                "Latest": [pct(v["latest"], 2) for _, v in rows],
                "Month": [v["month"] for _, v in rows],
                "Change, 12 months": [("–" if v.get("change_12m") is None else f"{v['change_12m'] * 100:+.2f} pts")
                                      for _, v in rows],
            })
            out.append(md_table(t8))
            out.append("Monthly averages from the OECD via FRED. Rising yields mean new bonds pay more and "
                       "existing bond prices fall.\n")

    out.append("---\nData: AMFI (mutual fund NAVs), mfapi.in (NAV history), NSE (index constituents), "
               "Yahoo Finance via yfinance (prices and ratios), FRED/OECD (interest rates).\n")
    return "\n".join(out)
