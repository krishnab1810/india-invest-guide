"""Refresh all data, compute metrics and rebuild the report.

Run from the repo root:
    python scripts/update_data.py            # everything
    python scripts/update_data.py --skip-mf  # equities only (faster)

GitHub Actions runs this every weekday night (see .github/workflows/update-data.yml).
Each section is independent: if one source is down, the others still update.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiainvest import config  # noqa: E402
from indiainvest.analytics import compare, valuation  # noqa: E402
from indiainvest.data import bonds, commodities, equity, mutual_funds as mf  # noqa: E402
from indiainvest.report import build_report  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def log(msg: str) -> None:
    print(f"[{datetime.now(IST):%H:%M:%S}] {msg}", flush=True)


def update_equities(settings: dict, status: dict) -> dict:
    rf = settings["risk_free_rate"]
    eq = settings["equity"]
    years = settings["history_years"]
    out = {"stocks": pd.DataFrame(), "indices": pd.DataFrame(), "fundamentals": pd.DataFrame()}

    # Universe
    universe = None
    if eq.get("use_nifty50_constituents"):
        # Try the wider list first, then the Nifty 50, then the fixed watchlist.
        order = [("nifty500", equity.fetch_nifty500_constituents), ("nifty50", equity.fetch_nifty50_constituents)]
        if eq.get("universe", "nifty500") == "nifty50":
            order = order[1:]
        for label, fetch in order:
            try:
                members = fetch()
                universe = pd.DataFrame({"symbol": members["Symbol"].str.strip(),
                                         "company": members.get("Company Name"),
                                         "nse_industry": members.get("Industry")})
                universe = universe.drop_duplicates("symbol").reset_index(drop=True)
                status["stock_list"] = f"{label} ok ({len(universe)} stocks)"
                break
            except Exception as err:
                status["stock_list"] = f"{label} failed ({type(err).__name__}); trying the next list"
        else:
            status["stock_list"] = "fell back to watchlist"
    if universe is None:
        universe = pd.DataFrame({"symbol": eq["watchlist"]})
    extra = [s for s in eq.get("extra_symbols", []) if s not in set(universe["symbol"])]
    if extra:
        universe = pd.concat([universe, pd.DataFrame({"symbol": extra})], ignore_index=True)
    universe.to_csv(config.EQUITY_DIR / "universe.csv", index=False)
    symbols = universe["symbol"].tolist()
    log(f"Equity universe: {len(symbols)} stocks")

    # Prices
    index_map = settings["indices"]
    tickers = [equity.to_yahoo(s) for s in symbols] + list(index_map)
    prices = equity.fetch_prices(tickers, years=years)
    if prices.empty:
        raise RuntimeError("no prices returned by Yahoo Finance")
    prices.to_csv(config.RAW_DIR / "equity_prices.csv")
    log(f"Prices: {prices.shape[1]} series, {len(prices)} days")

    bench = prices.get("^NSEI")
    stock_series = {s: prices[equity.to_yahoo(s)] for s in symbols if equity.to_yahoo(s) in prices}
    stocks = compare.profile_many(stock_series, rf, bench)
    stocks.index.name = "symbol"
    stocks.to_csv(float_format="%.6f", path_or_buf=config.EQUITY_DIR / "stock_metrics.csv")

    idx_series = {name: prices[t] for t, name in index_map.items() if t in prices}
    indices = compare.profile_many(idx_series, rf)
    indices.index.name = "index"
    indices.to_csv(float_format="%.6f", path_or_buf=config.EQUITY_DIR / "index_metrics.csv")
    status["equity_prices"] = "ok"
    out.update(stocks=stocks, indices=indices)

    # Fundamentals
    try:
        fund = equity.fetch_fundamentals(symbols)
        if "nse_industry" in universe:
            fund = fund.merge(universe[["symbol", "nse_industry"]], on="symbol", how="left")
            fund["sector"] = fund["sector"].fillna(fund["nse_industry"])
        fund = valuation.sector_relative(fund)
        fund["earnings_yield"] = fund["pe"].apply(valuation.earnings_yield)
        fund["pos_52w_range"] = fund.apply(
            lambda r: valuation.position_in_52w_range(r["price"], r["low_52w"], r["high_52w"]), axis=1)
        fund.to_csv(float_format="%.6f", path_or_buf=config.EQUITY_DIR / "fundamentals.csv", index=False)
        filled = fund["pe"].notna().sum()
        status["fundamentals"] = "ok" if filled else "no ratios returned"
        out["fundamentals"] = fund
        log(f"Fundamentals: P/E available for {filled}/{len(fund)}")
    except Exception as err:
        status["fundamentals"] = f"failed ({type(err).__name__})"
        traceback.print_exc()

    # Income statement summaries for the website's company pages (kept out of git, see data/raw).
    stmts, missing, skipped = equity.collect_statements(symbols, equity.statement_summary,
                                                        budget_seconds=eq.get("statements_budget_minutes", 40) * 60)
    (config.RAW_DIR / "statements.json").write_text(json.dumps(stmts), encoding="utf-8")
    status["statements"] = ("ok" if not (missing or skipped)
                            else f"{missing} companies missing, {skipped} skipped for time")
    log(f"Statements: {len(stmts)} companies ({missing} failed, {skipped} skipped for time)")
    return out


def update_mutual_funds(settings: dict, status: dict) -> dict:
    rf = settings["risk_free_rate"]
    mfs = settings["mutual_funds"]
    out = {"funds": pd.DataFrame(), "cat_summary": pd.DataFrame(),
           "benchmark_name": None, "bench_row": None}

    master = mf.fetch_amfi_nav_master()
    master.to_csv(config.RAW_DIR / "amfi_nav_master.csv", index=False)
    status["amfi_master"] = "ok"
    log(f"AMFI master: {len(master)} schemes")

    # How many schemes AMFI lists in each category: useful on its own, and for checking parsing.
    (master.groupby(["structure", "asset_class", "category", "plan", "option"], dropna=False)
     .size().rename("schemes").reset_index()
     .to_csv(config.MF_DIR / "amfi_category_counts.csv", index=False))

    groups = {"Equity": mfs["categories"], "Debt": mfs.get("debt_categories", []),
              "Hybrid": mfs.get("hybrid_categories", [])}
    group_of = {c.lower(): g for g, cats in groups.items() for c in cats}
    tracked = mf.select_funds(master, [c for cats in groups.values() for c in cats])
    tracked["asset_group"] = tracked["category"].str.lower().map(group_of)
    log(f"Tracking {len(tracked)} direct-growth funds in {tracked['category'].nunique()} categories")
    if tracked.empty:
        sample = master.head(5)[["scheme_name", "structure", "category", "plan", "option"]]
        raise RuntimeError(f"no funds matched the configured categories; sample rows:\n{sample}")

    bench_info = mf.find_fund(master, mfs["benchmark_fund_query"])
    codes = tracked["scheme_code"].tolist()
    if bench_info is not None:
        codes.append(int(bench_info["scheme_code"]))

    nav_dir = config.RAW_DIR / "nav"
    nav_dir.mkdir(parents=True, exist_ok=True)
    navs: dict[int, pd.Series] = {}
    failures = 0
    session = requests.Session()

    def get(code: int):
        time.sleep(mfs.get("request_pause_seconds", 0.2))
        return code, mf.fetch_nav_history(code, session=session)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(get, c) for c in dict.fromkeys(codes)]
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                code, s = fut.result()
                if not s.empty:
                    navs[code] = s
                    s.to_csv(nav_dir / f"{code}.csv", header=["nav"])
            except Exception:
                failures += 1
            if i % 50 == 0:
                log(f"  NAV histories: {i}/{len(futures)}")
    status["nav_history"] = "ok" if failures == 0 else f"{failures} funds failed to download"

    bench = None
    if bench_info is not None and int(bench_info["scheme_code"]) in navs:
        bench = navs[int(bench_info["scheme_code"])]
        out["benchmark_name"] = bench_info["scheme_name"]
        out["bench_row"] = compare.profile_many({"bench": bench}, rf).iloc[0].to_dict()

    series = {c: navs[c] for c in tracked["scheme_code"] if c in navs}
    prof = compare.profile_many(series, rf, bench)
    prof.index.name = "scheme_code"
    meta = tracked.set_index("scheme_code")[["scheme_name", "fund_house", "asset_group", "category", "nav", "nav_date"]]
    funds = meta.join(prof, how="inner").reset_index()
    funds = compare.rank_within_category(funds)
    funds = funds.sort_values(["asset_group", "category", "category_rank"], na_position="last")
    funds.to_csv(float_format="%.6f", path_or_buf=config.MF_DIR / "fund_metrics.csv", index=False)

    # Expense ratios (kept from the last good download if today's fails).
    try:
        ter = mf.match_expense_ratios(funds, mf.fetch_expense_ratios(session))
        if len(ter) < len(funds) * 0.5:
            raise ValueError(f"only {len(ter)} of {len(funds)} funds matched")
        ter.to_csv(config.MF_DIR / "expense_ratios.csv", index=False, float_format="%.6f")
        status["expense_ratios"] = "ok"
        log(f"Expense ratios: {len(ter)}/{len(funds)} funds")
    except Exception as err:
        status["expense_ratios"] = f"failed ({type(err).__name__}); kept previous"
        traceback.print_exc()

    cat = compare.category_summary(funds, out["bench_row"])
    cat.insert(0, "asset_group", cat.index.str.lower().map(group_of))
    # Only equity funds are fairly compared with the Nifty 50.
    for col in [c for c in cat.columns if c.startswith("pct_beating_benchmark")]:
        cat.loc[cat["asset_group"] != "Equity", col] = float("nan")
    cat = cat.sort_values(["asset_group", "median_cagr_3y"], ascending=[True, False])
    cat.to_csv(float_format="%.6f", path_or_buf=config.MF_DIR / "category_summary.csv")
    out.update(funds=funds, cat_summary=cat)
    return out


def update_commodities_bonds(settings: dict, status: dict) -> dict:
    rf = settings["risk_free_rate"]
    out = {"commodities": pd.DataFrame(), "bonds": {}}
    cdir, bdir = config.DATA_DIR / "commodities", config.DATA_DIR / "bonds"
    cdir.mkdir(parents=True, exist_ok=True)
    bdir.mkdir(parents=True, exist_ok=True)
    try:
        rupee, etfs = commodities.fetch(settings, settings["history_years"])
        series = {**rupee, **etfs}
        pd.DataFrame(series).to_csv(config.RAW_DIR / "commodity_prices.csv", float_format="%.4f")
        prof = compare.profile_many(series, rf)
        prof.index.name = "asset"
        prof.insert(0, "kind", ["Currency" if k == "USD/INR" else "Commodity in ₹" if k in rupee else "ETF on NSE"
                                for k in prof.index])
        prof.to_csv(float_format="%.6f", path_or_buf=cdir / "metrics.csv")
        status["commodities"] = "ok"
        out["commodities"] = prof
        log(f"Commodities: {len(prof)} series")
    except Exception as err:
        status["commodities"] = f"failed ({type(err).__name__})"
        traceback.print_exc()
    try:
        ys = {}
        for sid, name in settings["bonds"]["series"].items():
            ys[name] = bonds.fetch_series(sid)
        hist = pd.DataFrame(ys)
        hist = hist.loc[hist.index >= hist.index.max() - pd.DateOffset(years=10)]
        hist.index.name = "month"
        hist.to_csv(bdir / "india_yields.csv", float_format="%.5f")
        summ = bonds.summary(ys)
        summ["source"] = {"title": "OECD via FRED (Federal Reserve Bank of St. Louis)",
                          "urls": [bonds.FRED_PAGE.format(sid=s) for s in settings["bonds"]["series"]]}
        (bdir / "summary.json").write_text(json.dumps(summ, indent=2), encoding="utf-8")
        status["bonds"] = "ok"
        out["bonds"] = summ
        latest = ", ".join(f"{k} {v['latest']:.2%}" for k, v in summ.items() if "latest" in v)
        log(f"Bond yields: {latest}")
    except Exception as err:
        status["bonds"] = f"failed ({type(err).__name__})"
        traceback.print_exc()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-equity", action="store_true")
    ap.add_argument("--skip-mf", action="store_true")
    ap.add_argument("--skip-macro", action="store_true", help="skip commodities and bonds")
    args = ap.parse_args()

    settings = config.load_settings()
    config.ensure_dirs()
    status: dict[str, str] = {}
    eq_out = {"stocks": pd.DataFrame(), "indices": pd.DataFrame(), "fundamentals": pd.DataFrame()}
    mf_out = {"funds": pd.DataFrame(), "cat_summary": pd.DataFrame(), "benchmark_name": None}

    if not args.skip_equity:
        try:
            eq_out = update_equities(settings, status)
        except Exception as err:
            status["equity_prices"] = f"failed ({type(err).__name__}: {err})"
            traceback.print_exc()
    if not args.skip_mf:
        try:
            mf_out = update_mutual_funds(settings, status)
        except Exception as err:
            status["mutual_funds"] = f"failed ({type(err).__name__}: {err})"
            traceback.print_exc()

    cb_out = {"commodities": pd.DataFrame(), "bonds": {}}
    if not args.skip_macro:
        cb_out = update_commodities_bonds(settings, status)

    asset_cmp = compare.asset_type_comparison(eq_out["stocks"], mf_out["funds"], eq_out["indices"])
    if not asset_cmp.empty:
        asset_cmp.to_csv(float_format="%.6f", path_or_buf=config.COMPARE_DIR / "asset_types.csv")

    now = datetime.now(IST).strftime("%d %b %Y, %H:%M IST")
    report = build_report(generated_at=now, indices=eq_out["indices"], stocks=eq_out["stocks"],
                          fundamentals=eq_out["fundamentals"], funds=mf_out["funds"],
                          cat_summary=mf_out["cat_summary"], asset_cmp=asset_cmp,
                          benchmark_name=mf_out["benchmark_name"], status=status,
                          commodities_df=cb_out["commodities"], bonds_summary=cb_out["bonds"])
    (config.REPORTS_DIR / "market_snapshot.md").write_text(report, encoding="utf-8")
    (config.DATA_DIR / "last_updated.json").write_text(
        json.dumps({"updated_at": now, "status": status}, indent=2), encoding="utf-8")

    log(f"Status: {status}")
    everything_failed = eq_out["stocks"].empty and mf_out["funds"].empty
    return 1 if everything_failed else 0


if __name__ == "__main__":
    sys.exit(main())
