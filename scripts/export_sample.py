"""Copy a small slice of data/raw into data/sample so the website can be developed offline.

    python scripts/export_sample.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "sample"
STOCKS = ["RELIANCE.NS", "HDFCBANK.NS", "TCS.NS", "INFY.NS", "ASIANPAINT.NS", "^NSEI", "^BSESN", "^NSEBANK", "^CRSLDX"]


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "nav").mkdir(parents=True)
    prices = pd.read_csv(RAW / "equity_prices.csv", index_col=0)
    prices[[c for c in STOCKS if c in prices]].to_csv(OUT / "equity_prices.csv", float_format="%.4f")
    stm = json.loads((RAW / "statements.json").read_text())
    keep = {s.replace(".NS", "") for s in STOCKS}
    (OUT / "statements.json").write_text(json.dumps({k: v for k, v in stm.items() if k in keep}))
    shutil.copy(RAW / "commodity_prices.csv", OUT / "commodity_prices.csv")
    funds = pd.read_csv(ROOT / "data" / "mutual_funds" / "fund_metrics.csv")
    codes = set(funds.groupby("category").head(3)["scheme_code"].astype(int))
    codes |= {122639, 120716}          # Parag Parikh Flexi Cap; UTI Nifty 50 index fund (benchmark)
    for c in codes:
        f = RAW / "nav" / f"{c}.csv"
        if f.exists():
            shutil.copy(f, OUT / "nav" / f.name)
    print(f"Sample: {len(keep)} price series, {len(list((OUT / 'nav').glob('*.csv')))} funds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
