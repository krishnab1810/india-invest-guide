"""Stock screener and compare tool: two interactive pages that run in the browser.

The build writes compact data files (data/stocks.json, data/fundlist.json); screener.js and compare.js
read them. Every filter and comparison describes past numbers; nothing ranks shares as ones to own.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from .fmt import esc


def _clean(v, digits: int = 4):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, (int, float)):
        return round(float(v), digits)
    return v if isinstance(v, str) and v not in ("nan", "n/a") else None


def stock_records(stocks: pd.DataFrame, ratios: pd.DataFrame, pages: set) -> list[dict]:
    """One row per stock with a page: the numbers the screener filters on."""
    if stocks.empty:
        return []
    df = stocks.merge(ratios, on="symbol", how="left") if not ratios.empty else stocks
    cols = {"symbol": "s", "company": "n", "sector": "sec", "industry": "ind", "last_value": "p",
            "market_cap": "mc", "cagr_1y": "r1", "cagr_3y": "r3", "cagr_5y": "r5", "volatility_3y": "vol",
            "max_drawdown_5y": "dd", "beta_3y": "beta", "pe": "pe", "pb": "pb", "roe": "roe",
            "debt_to_equity": "de", "net_margin": "nm", "dividend_yield": "dy", "pe_label": "pel",
            "pos_52w_range": "pos52"}
    out = []
    for _, r in df.iterrows():
        if r["symbol"] not in pages:
            continue
        rec = {short: _clean(r.get(col)) for col, short in cols.items() if col in df.columns}
        if rec.get("mc") is not None:
            rec["mc"] = round(rec["mc"] / 1e7)          # rupees -> crore
        rec["n"] = rec.get("n") or r["symbol"]
        out.append({k: v for k, v in rec.items() if v is not None})
    return out


def fund_records(funds: pd.DataFrame, pages: set) -> list[dict]:
    cols = {"scheme_code": "c", "scheme_name": "n", "fund_house": "h", "category": "cat", "asset_group": "g",
            "cagr_1y": "r1", "cagr_3y": "r3", "cagr_5y": "r5", "volatility_3y": "vol", "sharpe_3y": "sh",
            "max_drawdown_5y": "dd", "roll3y_pct_positive": "cons", "category_rank": "rank",
            "funds_in_category": "of", "beta_3y": "beta", "alpha_3y": "alpha", "ter_direct": "ter"}
    out = []
    for _, r in funds.iterrows():
        code = int(r["scheme_code"])
        if code not in pages:
            continue
        rec = {short: _clean(r.get(col)) for col, short in cols.items() if col in funds.columns}
        rec["c"] = code
        if rec.get("h"):
            rec["h"] = rec["h"].replace(" Mutual Fund", "")
        for k in ("rank", "of"):
            if rec.get(k) is not None:
                rec[k] = int(rec[k])
        out.append({k: v for k, v in rec.items() if v is not None})
    return out


def write_data(out_dir: Path, stocks: list[dict], funds: list[dict]) -> None:
    (out_dir / "data").mkdir(parents=True, exist_ok=True)
    (out_dir / "data" / "stocks.json").write_text(json.dumps(stocks, separators=(",", ":")), encoding="utf-8")
    (out_dir / "data" / "fundlist.json").write_text(json.dumps(funds, separators=(",", ":")), encoding="utf-8")


# Starting points for the screener. Names describe the numbers, not a view on owning the shares.
PRESETS = [
    ("", "All stocks", {}),
    ("profitable-low-debt", "High ROE, low debt", {"roe_min": 18, "de_max": 0.5}),
    ("steady", "Smoother rides", {"vol_max": 25, "dd_min": -30}),
    ("large", "Largest companies", {"mc_min": 100000}),
    ("cheaper", "P/E below sector median", {"pel": "cheaper than peers"}),
    ("fallen", "Far below 52-week high", {"pos52_max": 20}),
    ("dividends", "Dividend yield 2%+", {"dy_min": 2}),
]

# (key, label, unit, hint) for the numeric filters; min and max inputs for each.
FILTERS = [
    ("r1", "Return, 1 year", "%", "Price change over the last 12 months"),
    ("r3", "Return, 3 years a year", "%", "Yearly growth rate over three years"),
    ("vol", "Volatility", "%", "How much the price swings in a typical year"),
    ("dd", "Worst fall, 5 years", "%", "Biggest fall from a peak; −30 means a 30% fall"),
    ("pe", "P/E", "", "Price for every ₹1 of yearly profit"),
    ("roe", "ROE", "%", "Profit for every ₹100 of shareholders' money"),
    ("de", "Debt / equity", "", "Borrowing compared with shareholders' money"),
    ("dy", "Dividend yield", "%", "Yearly dividend as a share of the price"),
    ("mc", "Market cap", "₹ crore", "Value of all the company's shares"),
    ("pos52", "Position in 52-week range", "%", "0 = at the year's low, 100 = at its high"),
]


def screener_page(ctx) -> str:
    stocks = ctx.get("stock_records") or []
    sectors = sorted({s["sec"] for s in stocks if s.get("sec")})
    presets = "".join(f'<button type="button" class="chip" data-preset="{esc(k)}" '
                      f'data-values="{esc(json.dumps(v))}">{esc(label)}</button>' for k, label, v in PRESETS)
    rows = "".join(
        f'<div class="f-row"><span class="f-label" title="{esc(hint)}">{esc(label)}'
        f'{" <small>(" + esc(unit) + ")</small>" if unit else ""}</span>'
        f'<input type="number" step="any" inputmode="decimal" data-f="{key}_min" placeholder="min" aria-label="{esc(label)} minimum">'
        f'<input type="number" step="any" inputmode="decimal" data-f="{key}_max" placeholder="max" aria-label="{esc(label)} maximum"></div>'
        for key, label, unit, hint in FILTERS)
    opts = "".join(f'<option value="{esc(s)}">{esc(s)}</option>' for s in sectors)
    return f"""<h1>Stock screener</h1>
<p class="lede">Filter all {len(stocks)} stocks by past returns, risk, valuation, profitability and debt. Start from one
of the presets or set your own limits. The results describe the numbers; they are not a list of shares to own.</p>
<div class="presets" role="group" aria-label="Starting points">{presets}</div>
<div class="screener">
<form class="filters" id="screen-form" onsubmit="return false">
<label class="f-row f-wide"><span class="f-label">Sector</span><select data-f="sec"><option value="">All sectors</option>{opts}</select></label>
<label class="f-row f-wide"><span class="f-label">P/E against sector</span><select data-f="pel">
<option value="">Any</option><option>cheaper than peers</option><option>in line with peers</option>
<option>more expensive than peers</option></select></label>
{rows}
<button type="reset" class="btn-reset">Clear all filters</button>
</form>
<div class="results-pane">
<p class="screen-count" aria-live="polite" id="screen-count"></p>
<div class="scroll"><table class="sortable" id="screen-table"><thead><tr>
<th class="text">Company</th><th class="text">Sector</th><th>Market cap (₹ cr)</th><th>1 year</th><th>3 years a year</th>
<th>Volatility</th><th>Worst fall</th><th>P/E</th><th>ROE</th><th>Debt / equity</th><th>Dividend yield</th>
</tr></thead><tbody></tbody></table></div>
<p class="small muted">Click a column to sort. Up to 200 rows are shown; narrow the filters to see the rest.
<a href="#" id="screen-compare" hidden>Compare the first three</a></p>
</div></div>
<p class="disclaimer">A screen only narrows a list by past numbers. Numbers can be stale or wrong, and none of them says
whether a share will do well. <a href="learn.html">What these numbers mean</a>.</p>
<noscript><p>The screener needs JavaScript. The <a href="stocks.html">stocks page</a> has the full table.</p></noscript>
<script src="screener.js" defer></script>"""


def compare_page(ctx) -> str:
    return """<h1>Compare</h1>
<p class="lede">Put two or three stocks or mutual funds side by side: how they grew, how far they fell, and how their
numbers compare. Start typing a name to add one.</p>
<div class="cmp-picker">
<label for="cmp-input" class="f-label">Add a stock or fund</label>
<div class="cmp-add"><input id="cmp-input" type="search" autocomplete="off" placeholder="e.g. TCS, Infosys, Parag Parikh"
aria-controls="cmp-suggest" aria-expanded="false"><ul id="cmp-suggest" class="cmp-suggest" role="listbox" hidden></ul></div>
<ul class="cmp-chosen" id="cmp-chosen" aria-label="Chosen for comparison"></ul>
<p class="small muted" id="cmp-hint">Pick up to three. Stocks and funds can be mixed; both are measured the same way.</p>
</div>
<div id="cmp-out"></div>
<p class="disclaimer">Comparisons describe the past. A higher past return is not a reason to expect one in future.
<a href="learn.html">What these numbers mean</a>.</p>
<noscript><p>The compare tool needs JavaScript.</p></noscript>
<script src="compare.js" defer></script>"""
