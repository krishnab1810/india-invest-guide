"""Call every agent tool once with real data and report which work. No AI key needed.

    python scripts/check_tools.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiainvest.agents.tools import REGISTRY, run_tool  # noqa: E402

CASES = [
    ("quote", {"symbol": "RELIANCE"}),
    ("quote", {"symbol": "^NSEI"}),
    ("performance", {"symbol": "HDFCBANK"}),
    ("fundamentals", {"symbol": "TCS"}),
    ("financial_statements", {"symbol": "INFY", "statement": "income"}),
    ("financial_statements", {"symbol": "INFY", "statement": "cashflow", "period": "quarterly"}),
    ("peers", {"symbol": "ICICIBANK"}),
    ("technicals", {"symbol": "ITC"}),
    ("fund_search", {"query": "parag parikh flexi"}),
    ("fund_profile", {"scheme_code": None}),  # filled from fund_search
    ("category_ranking", {"category": "Flexi Cap Fund", "top_n": 3}),
    ("india_policy", {}),
    ("market_indicators", {}),
    ("economic_data", {"indicator": "gdp_growth"}),
    ("commodities", {}),
    ("bond_yields", {}),
    ("category_ranking", {"category": "Liquid Fund", "top_n": 3}),
    ("news_search", {"query": "RBI monetary policy", "days": 14}),
    ("calculate", {"expression": "(1520/1210)**(1/3)-1"}),
    ("dcf", {"fcf": 40000, "growth": 0.1, "terminal_growth": 0.05, "discount_rate": 0.12,
             "net_debt": -50000, "shares": 362, "current_price": 3200}),
]


def main() -> int:
    failures = 0
    scheme = None
    for name, args in CASES:
        if name == "fund_profile":
            args = {"scheme_code": scheme or 122639}
        t0 = time.time()
        res = run_tool(name, args)
        took = time.time() - t0
        if res.error:
            failures += 1
            print(f"FAIL {name} {args} ({took:.1f}s): {res.error}")
            continue
        if name == "fund_search":
            matches = res.data["matches"]
            if len(matches):
                scheme = int(matches.iloc[0]["scheme_code"])
        preview = json.dumps(res.data, default=str)[:300]
        print(f"ok   {name} {args} ({took:.1f}s) sources={len(res.sources)}\n     {preview}")
    tested = {n for n, _ in CASES}
    untested = sorted(set(REGISTRY) - tested)
    if untested:
        print(f"Not covered: {untested}")
    print(f"\n{len(CASES) - failures}/{len(CASES)} tool checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
