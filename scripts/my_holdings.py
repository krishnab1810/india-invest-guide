#!/usr/bin/env python
"""Private portfolio report on your own computer.

    python scripts/my_holdings.py my_holdings.csv

The CSV needs three columns: symbol, quantity, avg_price (other common names such as qty, avg or
average_price also work). Example:

    symbol,quantity,avg_price
    RELIANCE,10,1280.50
    TCS,5,3950

The report is written to private/ (ignored by git). Nothing is uploaded; only price data is downloaded.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indiainvest import portfolio  # noqa: E402
from indiainvest.config import load_settings  # noqa: E402
from indiainvest.data import equity  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="your holdings file")
    ap.add_argument("--no-sectors", action="store_true", help="skip the sector breakdown (faster)")
    args = ap.parse_args()

    holdings = portfolio.load_holdings(pd.read_csv(args.csv))
    print(f"Read {len(holdings)} holdings. Downloading prices...")
    tickers = [equity.to_yahoo(s) for s in holdings["symbol"]] + ["^NSEI"]
    prices = equity.fetch_prices(tickers, years=6)
    if prices.empty:
        print("Could not download prices. Check your internet connection and try again.")
        return 1
    bench = prices["^NSEI"].dropna() if "^NSEI" in prices else None
    res = portfolio.analyse(holdings, prices, load_settings()["risk_free_rate"], bench)

    sectors = None
    if not args.no_sectors:
        print("Looking up sectors...")
        try:
            sectors = portfolio.sector_mix(res["rows"], equity.fetch_fundamentals(list(holdings["symbol"]), pause=0.2))
        except Exception as err:        # sectors are a nice-to-have
            print(f"Skipped sectors ({type(err).__name__}).")

    out_dir = ROOT / "private"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"portfolio_report_{date.today():%Y-%m-%d}.md"
    out.write_text(portfolio.render(res, sectors), encoding="utf-8")
    print(f"Done. Report saved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
