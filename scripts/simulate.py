"""Simulate the research team's data work on real securities, without an AI model.

    python scripts/simulate.py                  # all scenarios
    python scripts/simulate.py --only dcf fund  # some scenarios

Writes reports/simulation/latest.md (readable) and latest.json. Exit code 1 if any scenario fails.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiainvest.config import REPORTS_DIR  # noqa: E402
from indiainvest.simulation import render, run_all, to_json  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", nargs="*", help="Run scenarios whose name contains these words")
    args = ap.parse_args()
    results = run_all(args.only)
    when = datetime.now(IST).strftime("%d %b %Y, %H:%M IST")
    out = REPORTS_DIR / "simulation"
    out.mkdir(parents=True, exist_ok=True)
    md = render(results, when)
    (out / "latest.md").write_text(md, encoding="utf-8")
    (out / "latest.json").write_text(to_json(results), encoding="utf-8")
    print(md)
    return 0 if all(r.passed for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
