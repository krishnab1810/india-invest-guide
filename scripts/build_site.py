"""Build the static website into _site/ from the data files and research reports.

    python scripts/build_site.py
    python -m http.server -d _site 8000     # preview at http://localhost:8000

GitHub Pages publishes _site/ automatically (see .github/workflows/pages.yml).
"""

from __future__ import annotations

import html
import json
import math
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import markdown
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indiainvest.analytics.explain import DISCLAIMER, GLOSSARY  # noqa: E402

DATA = ROOT / "data"
OUT = ROOT / "_site"
IST = timezone(timedelta(hours=5, minutes=30))

LEGAL = [("about.html", "About"), ("disclaimer.html", "Disclaimer"), ("privacy.html", "Privacy"), ("terms.html", "Terms")]

NAV = [("funds.html", "Mutual funds"), ("stocks.html", "Stocks"),
       ("screener.html", "Screener"), ("compare.html", "Compare"), ("week.html", "This week"),
       ("commodities.html", "Commodities"), ("bonds.html", "Bonds"), ("ipo.html", "IPOs"), ("market.html", "Market"), ("calculators.html", "Calculators"), ("research.html", "Research"),
       ("learn.html", "Learn")]


from indiainvest.web import commodities_bonds, detail, ipo, legal, search_index, tax, tools, week
from indiainvest.web.site import SITE, analytics_snippet, brand_html, contact_html, credit_html, verify_meta  # noqa: E402
from indiainvest.web.charts import line_chart, scatter_chart, weekly  # noqa: E402
from indiainvest.web.fmt import (  # noqa: E402
    crore, esc, indian, isnan, lakh, nice_date, num, pct, pts, signed_class, td, td_pct)


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


# ------------------------------------------------------------------ layout
def page(filename: str, title: str, body: str, updated: str, depth: int = 0, description: str = "",
         path: str | None = None) -> str:
    up = "../" * depth
    nav = "".join(
        f'<li><a href="{up}{href}"{" aria-current=\"page\"" if href == filename else ""}>{label}</a></li>'
        for href, label in NAV)
    desc = esc(description or "Indian stocks and mutual funds, explained from public data for "
                              "investors starting from zero.")
    path = path or (filename if depth == 0 else "")
    site_url = SITE["url"]
    share = ""
    if site_url and path:
        share = (f'<link rel="canonical" href="{esc(site_url + path)}">\n'
                 f'<meta property="og:url" content="{esc(site_url + path)}">\n')
    social = (f'<meta property="og:site_name" content="{esc(SITE["name"])}">\n'
              f'<meta property="og:title" content="{esc(title)} | {esc(SITE["name"])}">\n'
              f'<meta property="og:description" content="{desc}">\n'
              '<meta property="og:type" content="website">\n<meta property="og:locale" content="en_IN">\n'
              '<meta name="twitter:card" content="summary_large_image">\n')
    if site_url:
        social += (f'<meta property="og:image" content="{esc(site_url)}og.png">\n'
                   '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
                   f'<meta property="og:image:alt" content="{esc(SITE["name"])}: Indian stocks and mutual funds, explained">\n')
    legal_links = " · ".join(f'<a href="{up}{h}">{l}</a>' for h, l in LEGAL)
    contact = contact_html()
    return f"""<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | {esc(SITE["name"])}</title>
<meta name="description" content="{desc}">
{('<meta name="author" content="' + esc(SITE["designer"]) + '">' + chr(10)) if SITE["designer"] else ""}{share}{social}<link rel="preload" href="{up}fonts/mukta-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<script>try{{document.documentElement.dataset.theme=localStorage.getItem("iig-theme")||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")}}catch(e){{}}</script>
<link rel="stylesheet" href="{up}style.css">{verify_meta()}
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' fill='%231c2340'/><text x='16' y='23' font-size='20' text-anchor='middle' fill='%23e3a21a' font-family='Georgia'>₹</text></svg>">
</head>
<body>
<header class="site-head"><div class="wrap">
<a class="brand" href="{up}index.html">{brand_html()}</a>
<nav aria-label="Main"><ul class="nav">{nav}</ul></nav>
<a class="mylist-link" href="{up}mylist.html">★ My list <span data-watch-count></span></a>
<form id="site-search" class="search" role="search" data-base="{up}" autocomplete="off">
<input type="search" placeholder="Search stocks, funds, gold, bonds…  ( / )" aria-label="Search the whole site" aria-expanded="false" aria-controls="search-results">
<div class="results" id="search-results" hidden></div></form>
</div></header>
<main><div class="wrap">
{body}
</div></main>
<footer class="site-foot"><div class="wrap">
<p>{esc(DISCLAIMER)}</p>
<p>Data last updated {esc(updated)}. {legal_links}{" · " + contact if contact else ""}</p>
{credit_html()}
<p><button type="button" class="theme-toggle" data-theme-toggle>Dark mode</button></p>
</div></footer>
<script src="{up}app.js"></script>
<script src="{up}search.js"></script>
<script src="{up}watchlist.js"></script>
{analytics_snippet()}
</body>
</html>
"""


NOT_FOUND = """<div class="prose"><h1>Page not found</h1>
<p class="lede">That page does not exist, or it has moved.</p>
<p>Try the search box at the top (press <strong>/</strong>), or go to the <a href="index.html">home page</a>,
<a href="funds.html">mutual funds</a> or <a href="stocks.html">stocks</a>.</p></div>"""


MYLIST = """<h1>My list</h1>
<p class="lede">Stocks and funds you have starred, with their latest numbers. Your list is kept only in this browser
on this device: there is no account, and nothing is sent to us.</p>
<div id="mylist"><p class="muted">Loading…</p></div>
<p class="small muted">Clearing your browser's site data empties the list.</p>"""


def with_costs(funds: pd.DataFrame, ter: pd.DataFrame) -> pd.DataFrame:
    """Add ter_direct / ter_regular and each fund's category median cost."""
    if funds.empty:
        return funds
    if ter.empty:
        funds["ter_direct"] = funds["ter_regular"] = float("nan")
    else:
        funds = funds.merge(ter, on="scheme_code", how="left")
    funds["ter_cat_median"] = funds.groupby("category")["ter_direct"].transform("median")
    return funds


def disclaimer_box() -> str:
    return (f'<p class="disclaimer">Educational analysis only. Nothing here tells you to buy or sell; '
            f'past returns do not predict future returns. <a href="about.html#method">How the numbers '
            f'are calculated</a>.</p>')


# ------------------------------------------------------------------ pages
def hero(cat: pd.DataFrame, funds: pd.DataFrame, indices: pd.DataFrame) -> str:
    if "asset_group" in cat:
        cat = cat[cat["asset_group"] == "Equity"]
    if "asset_group" in funds:
        funds = funds[funds["asset_group"] == "Equity"]
    items = []
    if not cat.empty:
        for _, r in cat.dropna(subset=["median_cagr_3y"]).iterrows():
            items.append((r["category"], f"typical of {int(r['funds'])} funds", r["median_cagr_3y"], False))
    bench = None
    if not funds.empty and "excess_cagr_3y" in funds:
        b = (funds["cagr_3y"] - funds["excess_cagr_3y"]).dropna()
        if len(b):
            bench = float(b.median())
            items.append(("Nifty 50 index fund", "the benchmark, dividends included", bench, True))
    if not items:
        return ""
    items.sort(key=lambda t: t[2], reverse=True)
    vals = [1e5 * (1 + c) ** 3 for _, _, c, _ in items]
    # Bars show the gain on top of the ₹1 lakh, so differences between categories are visible.
    top_gain = max(max(v - 1e5 for v in vals), 1.0)
    span = 82.0  # % of the track the longest bar uses; the rest holds the amount label
    base_left = ((1e5 * (1 + bench) ** 3 - 1e5) / top_gain * span) if bench is not None else None
    lis = []
    for i, ((label, sub, c, is_index), v) in enumerate(zip(items, vals)):
        w = max(v - 1e5, 0) / top_gain * span
        cls = "bar index" if is_index else "bar"
        line = f'<span class="baseline" style="--b:{base_left:.2f}" aria-hidden="true"></span>' \
            if base_left is not None else ""
        lis.append(f'<li style="--i:{i}"><span class="label">{esc(label)}<small>{esc(sub)}</small></span>'
                   f'<span class="bar-track">{line}<span class="{cls}" style="--w:{w:.2f}"></span>'
                   f'<span class="amt">{lakh(v)}</span></span></li>')
    beat = int((cat["pct_beating_benchmark_3y"] > 0.5).sum()) if "pct_beating_benchmark_3y" in cat else 0
    best = items[0]
    lede = (f"Over the last three years, ₹1 lakh in a Nifty 50 index fund grew to "
            f"{lakh(1e5 * (1 + bench) ** 3)}. " if bench is not None else "")
    lede += (f"The typical {best[0].lower()} turned it into {lakh(vals[0])}. "
             f"In {beat} of {len(cat)} equity fund categories, most funds beat the index.")
    return f"""<section class="hero">
<h2>What ₹1 lakh became in three years</h2>
<p class="lede">{esc(lede)}</p>
<ul class="rupee-bars" aria-label="Value of ₹1 lakh after three years">{''.join(lis)}</ul>
<p class="rupee-note">Bar length shows the gain on top of the ₹1 lakh. Direct-plan, growth-option funds;
median fund in each SEBI category. The dashed line marks the Nifty 50 index fund. Higher returns came with bigger falls along the way: see
<a href="funds.html">each fund's worst fall</a>.</p>
</section>"""


def market_strip(indices: pd.DataFrame, policy: dict) -> str:
    rows = "".join(
        f"<tr><td>{esc(r['index'])}</td><td>{num(r['last_value'], 0)}</td>{td_pct(r['cagr_1y'])}"
        f"{td_pct(r['cagr_3y'])}</tr>" for _, r in indices.iterrows())
    rbi = policy.get("rbi", {})
    infl = policy.get("inflation", {})
    rbi_block = ""
    if rbi:
        rbi_block = f"""<div><h3>RBI policy</h3><dl class="facts">
<dt>Repo rate</dt><dd>{pct(rbi.get('repo_rate'), 2)}</dd>
<dt>Stance</dt><dd>{esc(rbi.get('stance', '').capitalize())}</dd>
<dt>CPI inflation</dt><dd>{pct(infl.get('cpi_latest'))} ({esc(nice_date(infl.get('cpi_latest_month', '')))})</dd>
<dt>Next meeting</dt><dd>{esc(nice_date(rbi.get('next_meeting', '')))}</dd>
</dl><p class="small muted">As of {esc(nice_date(policy.get('as_of', '')))}. <a href="{esc(rbi.get('source_url', ''))}">RBI source</a></p></div>"""
    return f"""<section class="panel"><div class="cols">
<div><h3>Market indices</h3><div class="scroll"><table><thead><tr><th class="text">Index</th><th>Level</th><th>1 year</th>
<th>3 years a year</th></tr></thead><tbody>{rows}</tbody></table></div></div>
{rbi_block}</div></section>"""


def research_items(depth: int = 0) -> list[dict]:
    out = []
    for p in sorted((ROOT / "reports" / "research").glob("*.md"), reverse=True):
        text = p.read_text(encoding="utf-8")
        m = re.search(r"^# (.+)$", text, re.M)
        title = m.group(1).strip() if m else p.stem
        d = re.match(r"(\d{4}-\d{2}-\d{2})", p.name)
        out.append({"path": p, "slug": p.stem, "title": title, "date": d.group(1) if d else "", "text": text})
    return out


def research_list(items: list[dict], limit: int | None = None) -> str:
    if not items:
        return "<div class='empty'><p>No research reports have been published yet. Check back soon.</p></div>"
    lis = "".join(f'<li><a href="research/{esc(i["slug"])}.html">{esc(i["title"])}</a>'
                  f'<div class="small muted">{esc(i["date"])}</div></li>' for i in items[:limit])
    return f'<ul class="report-list">{lis}</ul>'


ICONS = {   # simple 24px line icons, drawn in currentColor
    "funds": '<path d="M4 19V9m5 10V5m5 14v-7m5 7V8"/>',
    "stocks": '<path d="M3 17l5-5 4 4 8-9"/><path d="M15 7h5v5"/>',
    "commodities": '<circle cx="12" cy="12" r="8"/><path d="M12 7v10M9.5 9.5h4a1.75 1.75 0 010 3.5h-3a1.75 1.75 0 000 3.5h4"/>',
    "bonds": '<rect x="4" y="5" width="16" height="14" rx="2"/><path d="M8 10h8M8 14h5"/>',
    "ipo": '<path d="M12 3l2.5 5 5.5.8-4 3.9.9 5.5L12 15.6 7.1 18.2l.9-5.5-4-3.9 5.5-.8z"/>',
    "calculators": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8M8 12h2M14 12h2M8 16h2M14 16h2"/>',
    "research": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    "learn": '<path d="M4 6l8-3 8 3-8 3z"/><path d="M7 8v5c0 1.7 2.2 3 5 3s5-1.3 5-3V8"/>',
}


def icon(name: str) -> str:
    return (f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


def cover_line(prices: pd.DataFrame) -> str:
    """The Nifty 50's real five-year path, drawn faintly across the cover as decoration."""
    if "^NSEI" not in prices:
        return ""
    s = weekly(prices["^NSEI"], 5)
    if len(s) < 10:
        return ""
    lo, hi = float(s.min()), float(s.max())
    n = len(s) - 1
    pts = " ".join(f"{i / n * 1200:.1f},{(1 - (float(v) - lo) / (hi - lo or 1)) * 150 + 20:.1f}"
                   for i, v in enumerate(s.values))
    return (f'<svg class="cover-line" viewBox="0 0 1200 190" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{pts}"/><polygon points="0,190 {pts} 1200,190"/></svg>')


def cover(ctx) -> str:
    nstocks, nfunds = len(ctx["stock_pages"]), len(ctx["fund_pages"])
    ncat = ctx["cat"]["category"].nunique() if not ctx["cat"].empty else 0
    tiles = [(f"{nstocks:,}", "stocks covered"), (f"{nfunds:,}", "mutual funds tracked"),
             (str(ncat), "SEBI fund categories")]
    idx = ctx["indices"].set_index("index") if not ctx["indices"].empty else pd.DataFrame()
    if "Nifty 50" in idx.index:
        r = idx.loc["Nifty 50"]
        tiles.append((num(r["last_value"], 0), f"Nifty 50, {pct(r['cagr_1y'])} in a year"))
    repo = ctx["policy"].get("rbi", {}).get("repo_rate")
    if repo is not None:
        tiles.append((pct(repo, 2), "RBI repo rate"))
    tiles_html = "".join(f'<li><strong>{esc(v)}</strong><span>{esc(k)}</span></li>' for v, k in tiles)
    sig = (f'<p class="signature">Designed by <span>{esc(SITE["designer"])}</span></p>'
           if SITE["designer"] else "")
    return f"""<section class="cover">
{cover_line(ctx["raw"]["prices"])}
<div class="cover-inner">
<p class="eyebrow">Free · No login · Updated every trading night</p>
<h1>Indian stocks and mutual funds, <em>explained.</em></h1>
<p class="cover-lede">Returns, risk and worst falls for every Nifty 500 company and every direct-plan fund, with
each number told in plain English. No tips, no ads, no jargon left unexplained.</p>
<div class="cover-actions">
<button type="button" class="cover-search" data-focus-search>{icon("research")}<span>Search any stock or fund…</span><kbd>/</kbd></button>
<a class="btn" href="stocks.html">Explore stocks</a><a class="btn ghost" href="compare.html">Compare side by side</a>
</div>
<ul class="cover-stats">{tiles_html}</ul>
{sig}
</div>
</section>"""


SECTIONS = [
    ("funds", "funds.html", "Mutual funds", "Every direct-plan equity, debt and hybrid fund, ranked on returns, "
     "risk and consistency within its SEBI category."),
    ("stocks", "stocks.html", "Stocks", "About 500 of India's largest companies: performance, worst falls, "
     "financials, and how each is priced against its sector."),
    ("commodities", "commodities.html", "Commodities", "Gold, silver and crude oil in rupees, year by year, "
     "and how they moved compared with shares."),
    ("bonds", "bonds.html", "Bonds", "India's interest rates, what rising yields do to bond prices, and a "
     "calculator to try it."),
    ("ipo", "ipo.html", "IPOs", "How an IPO works in India, mainboard versus SME, and a lot-size and "
     "listing-gain calculator."),
    ("calculators", "calculators.html", "Calculators", "SIP and lump-sum calculators, and a replay of a real "
     "fund's past NAVs."),
    ("research", "research.html", "Research", "Reports by an AI research team that cites every number and "
     "sets out the bull and bear case."),
    ("learn", "learn.html", "Learn", "Plain-English explanations of every number on the site, from CAGR to "
     "drawdown."),
]


def home(ctx) -> str:
    body = cover(ctx)
    body += hero(ctx["cat"], ctx["funds"], ctx["indices"])
    body += market_strip(ctx["indices"], ctx["policy"])
    body += week.home_teaser(ctx)
    cards = "".join(f'<li><a class="card" href="{h}">{icon(k)}<strong>{esc(t)}</strong><span>{esc(d)}</span></a></li>'
                    for k, h, t, d in SECTIONS)
    body += f'<h2>Explore the site</h2><ul class="cards">{cards}</ul>'
    body += "<h2>Latest research</h2>" + research_list(ctx["research"], 5)
    body += disclaimer_box()
    return body


def funds_page(ctx) -> str:
    f = ctx["funds"]
    cat = ctx["cat"].set_index("category") if not ctx["cat"].empty else pd.DataFrame()
    if f.empty:
        return "<h1>Mutual funds</h1><div class='empty'><p>Fund data is not available yet.</p></div>"
    order = {"Equity": 0, "Hybrid": 1, "Debt": 2}
    if len(cat) and "asset_group" in cat:
        cat = cat.assign(_o=cat["asset_group"].map(order).fillna(9)).sort_values(
            ["_o", "median_cagr_3y"], ascending=[True, False])
    cats = list(cat.index) if len(cat) else sorted(f["category"].unique())
    group_notes = {
        "Equity": "Invest mainly in shares. Highest long-run growth, biggest falls.",
        "Debt": "Lend to the government, banks and companies. Steadier, lower returns; compare with FD rates.",
        "Hybrid": "Mix shares, bonds and sometimes gold. In between equity and debt on both return and risk.",
    }
    tabs = []
    current_group = None
    for c in cats:
        r = cat.loc[c] if c in cat.index else None
        group = r.get("asset_group") if r is not None and "asset_group" in cat else None
        if isinstance(group, str) and group != current_group:
            current_group = group
            tabs.append(f'<li class="tab-group" role="presentation" title="{esc(group_notes.get(group, ""))}">'
                        f'{esc(group)}</li>')
        note = ""
        if r is not None:
            note = f"{int(r['funds'])} funds. Median return {pct(r['median_cagr_3y'])} a year over 3 years"
            if not isnan(r.get("pct_beating_benchmark_3y")):
                note += (f"; {pct(r.get('pct_beating_benchmark_3y'), 0)} beat the Nifty 50 index fund over 3 years "
                         f"and {pct(r.get('pct_beating_benchmark_5y'), 0)} over 5 years.")
            else:
                note += (f", with median volatility of {pct(r['median_volatility_3y'])}. "
                         + group_notes.get(group, ""))
        tabs.append(f'<li><button type="button" role="tab" data-value="{esc(c.lower())}" '
                    f'data-note="{esc(note)}">{esc(c)}</button></li>')
    cat_chart = ""
    if len(cat) and {"median_volatility_3y", "median_cagr_3y"} <= set(cat.columns):
        cls = {"Equity": "s1", "Hybrid": "s2", "Debt": "s4"}
        cat_chart = scatter_chart(
            [{"name": c, "x": r["median_volatility_3y"], "y": r["median_cagr_3y"],
              "cls": cls.get(r.get("asset_group"), "s3"), "show": True} for c, r in cat.iterrows()],
            label="Fund categories: typical three-year return against typical volatility",
            x_label="Volatility (how much the NAV swings)", y_label="Return, 3 years a year",
            note="Each dot is a category's median fund. Purple: equity. Yellow: hybrid. Green: debt. "
                 "Higher returns have come with bigger swings; past results, not a forecast.")
    rows = []
    for _, r in f.iterrows():
        rank = r["category_rank"]
        rows.append(
            f'<tr data-cat="{esc(str(r["category"]).lower())}">'
            f'{td(r["scheme_name"], link_fund(ctx, r), "name")}'
            f'{td(r["fund_house"], esc(str(r["fund_house"]).replace(" Mutual Fund", "")), "text")}'
            f'{td(rank, "–" if isnan(rank) else str(int(rank)))}'
            f'{td_pct(r["cagr_1y"])}{td_pct(r["cagr_3y"])}{td_pct(r["cagr_5y"])}'
            f'{td_pct(r["volatility_3y"], False)}{td(r["sharpe_3y"], num(r["sharpe_3y"]))}'
            f'{td_pct(r["max_drawdown_5y"], False, 0)}'
            f'{td_pct(r["roll3y_pct_positive"], False, 0)}'
            f'{td(r.get("ter_direct"), pct(r.get("ter_direct"), 2))}'
            f'{td(r["composite_score"], "–" if isnan(r["composite_score"]) else num(r["composite_score"] * 100, 0))}'
            "</tr>")
    return f"""<h1>Mutual funds</h1>
<p class="lede">Direct-plan, growth-option equity, debt and hybrid funds, measured the same way so they can be
compared fairly. Pick a category, then sort any column.</p>
<details class="chart-toggle"><summary>Return and risk of every category</summary>{cat_chart}</details>
<ul class="tabs" role="tablist" aria-label="Fund category" data-controls="cat-filter" data-note="cat-note">{''.join(tabs)}</ul>
<input type="hidden" id="cat-filter" data-filter-for="funds" data-field="cat">
<p id="cat-note" class="muted"></p>
<div class="table-tools"><label>Search funds<input type="search" data-filter-for="funds" placeholder="e.g. parag, hdfc, axis"></label>
<span class="count" data-count-for="funds"></span></div>
<div class="scroll"><table class="sortable" id="funds"><thead><tr>
<th class="text">Fund</th><th class="text">Fund house</th><th title="Rank by score within the category">Rank</th>
<th>1 year</th><th title="Compound annual growth rate">3 years a year</th><th>5 years a year</th>
<th title="How much it swings in a typical year">Volatility</th><th title="Return per unit of risk">Sharpe</th>
<th title="Biggest fall from a peak, last 5 years">Worst fall</th>
<th title="Share of all 3-year holding periods that made money">Consistency</th>
<th title="Total expense ratio of the direct plan, a year">Cost</th><th>Score</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p class="small muted">Score is the average percentile within the category across 3- and 5-year returns,
Sharpe, Sortino, worst fall and consistency. Funds with under 3 years of history are not scored.
Cost is the direct plan's total expense ratio, already taken out of the NAV and so of the returns shown.
Not shown yet: holdings. <a href="learn.html">What these numbers mean</a>.</p>
{disclaimer_box()}"""


def sector_overview(df: pd.DataFrame) -> str:
    """Median return, risk and valuation per sector, as a chart and a table."""
    if "sector" not in df or df["sector"].dropna().empty:
        return ""
    g = df.dropna(subset=["sector"]).groupby("sector").agg(
        n=("symbol", "count"), r1=("cagr_1y", "median"), r3=("cagr_3y", "median"), vol=("volatility_3y", "median"),
        dd=("max_drawdown_5y", "median"), pe=("pe", "median"), roe=("roe", "median")).sort_values("r3", ascending=False)
    g = g[g["n"] >= 3]
    if g.empty:
        return ""
    chart = scatter_chart([{"name": s, "x": r.vol, "y": r.r3, "show": True, "r": 4 + min(r.n, 80) ** 0.5}
                           for s, r in g.iterrows()],
                          label="Sectors: typical three-year return against typical volatility",
                          x_label="Volatility (how much prices swing)", y_label="Return, 3 years a year",
                          note="Each dot is a sector: the median company's yearly return over three years and "
                               "its volatility. Bigger dots have more companies. Up and to the left is a "
                               "smoother ride for the return; this describes the past, not the future.")
    rows = "".join(
        f"<tr><td class='text'><button type='button' class='linkish' data-set-filter='stocks' data-field='sector' "
        f"data-value='{esc(s.lower())}'>{esc(s)}</button></td><td>{int(r.n)}</td>"
        f"{td_pct(r.r1)}{td_pct(r.r3)}{td_pct(r.vol, False)}{td_pct(r.dd, False, 0)}"
        f"<td>{num(r.pe, 1)}</td>{td_pct(r.roe, False)}</tr>" for s, r in g.iterrows())
    return f"""<h2>Sectors at a glance</h2>
{chart}
<div class="scroll"><table class="sortable compact" id="sectors"><thead><tr><th class="text">Sector</th><th>Companies</th>
<th>1 year</th><th>3 years a year</th><th>Volatility</th><th>Worst fall</th><th>P/E</th><th>ROE</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="small muted">Medians of the tracked companies in each sector. Pick a sector to filter the full list below.</p>
<h2 id="all-stocks">All stocks</h2>"""


def stocks_page(ctx) -> str:
    s, fu = ctx["stocks"], ctx["fund_ratios"]
    if s.empty:
        return "<h1>Stocks</h1><div class='empty'><p>Stock data is not available yet.</p></div>"
    df = s.merge(fu, on="symbol", how="left") if not fu.empty else s
    sectors = sorted(df["sector"].dropna().unique()) if "sector" in df else []
    opts = "".join(f'<option value="{esc(x.lower())}">{esc(x)}</option>' for x in sectors)
    rows = []
    for _, r in df.sort_values("symbol").iterrows():
        label = str(r.get("pe_label", "") or "")
        tag_cls = "cheap" if label.startswith("cheaper") else "dear" if label.startswith("more") else ""
        tag = f'<span class="tag {tag_cls}">{esc(label.replace(" than peers", "").replace(" with peers", ""))}</span>' \
            if label and label != "nan" and label != "n/a" else "–"
        company = r.get("company") if isinstance(r.get("company"), str) else ""
        rows.append(
            f'<tr data-sector="{esc(str(r.get("sector", "")).lower())}">'
            f'{td(r["symbol"], link_stock(ctx, r["symbol"], company), "name")}'
            f'{td(r.get("sector"), esc(r.get("sector") if isinstance(r.get("sector"), str) else "–"), "text")}'
            f'{td(r["last_value"], num(r["last_value"], 1))}'
            f'{td_pct(r["cagr_1y"])}{td_pct(r["cagr_3y"])}{td_pct(r["cagr_5y"])}'
            f'{td_pct(r["volatility_3y"], False)}{td(r.get("beta_3y"), num(r.get("beta_3y")))}'
            f'{td_pct(r["max_drawdown_5y"], False, 0)}'
            f'{td(r.get("pe"), num(r.get("pe"), 1))}{td(r.get("pe_sector_median"), num(r.get("pe_sector_median"), 1))}'
            f'{td(label, tag, "text", raw=label if label not in ("nan", "n/a") else None)}'
            f'{td_pct(r.get("roe"), False)}{td(r.get("debt_to_equity"), num(r.get("debt_to_equity")))}'
            "</tr>")
    return f"""<h1>Stocks</h1>
<p class="lede">About 500 of India’s largest listed companies (the Nifty 500): past returns, how rough the ride was, and how their price compares
with sector peers. "Cheaper than peers" describes the price; it is not a reason to buy.</p>
<p><a class="btn small-btn" href="screener.html">Open the screener</a> <a class="btn ghost-dark small-btn" href="compare.html">Compare stocks</a></p>
{sector_overview(df)}
<div class="table-tools"><label>Sector<select data-filter-for="stocks" data-field="sector">
<option value="">All sectors</option>{opts}</select></label>
<label>Search<input type="search" data-filter-for="stocks" placeholder="e.g. bank, TCS"></label>
<span class="count" data-count-for="stocks"></span></div>
<div class="scroll"><table class="sortable" id="stocks"><thead><tr>
<th class="text">Company</th><th class="text">Sector</th><th>Price ₹</th><th>1 year</th><th>3 years a year</th>
<th>5 years a year</th><th title="How much it swings in a typical year">Volatility</th>
<th title="1 = moves with the Nifty 50">Beta</th><th title="Biggest fall from a peak, last 5 years">Worst fall</th>
<th title="Price to earnings">P/E</th><th>Sector P/E</th><th class="text">P/E vs peers</th>
<th title="Return on equity">ROE</th><th>Debt / equity</th>
</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p class="small muted">Prices are dividend-adjusted closing prices. Peer comparisons use the Nifty 500
members of each sector. Debt/equity is not meaningful for banks. <a href="learn.html">What these numbers mean</a>.</p>
{disclaimer_box()}"""


def market_page(ctx) -> str:
    idx, policy, asset = ctx["indices"], ctx["policy"], ctx["asset"]
    rows = "".join(
        f"<tr><td>{esc(r['index'])}</td>{td(r['last_value'], num(r['last_value'], 0))}{td_pct(r['cagr_1y'])}"
        f"{td_pct(r['cagr_3y'])}{td_pct(r['cagr_5y'])}{td_pct(r['volatility_3y'], False)}"
        f"{td_pct(r['max_drawdown_5y'], False, 0)}</tr>" for _, r in idx.iterrows())
    arows = "".join(
        f"<tr><td class='name'>{esc(r['group'])}</td>{td(r['count'], int(r['count']))}{td_pct(r['cagr_1y'])}"
        f"{td_pct(r['cagr_3y'])}{td_pct(r['cagr_5y'])}{td_pct(r['volatility_3y'], False)}"
        f"{td(r['sharpe_3y'], num(r['sharpe_3y']))}{td_pct(r['max_drawdown_5y'], False, 0)}</tr>"
        for _, r in asset.iterrows())
    rbi, infl, growth = policy.get("rbi", {}), policy.get("inflation", {}), policy.get("growth", {})
    return f"""<h1>Market</h1>
<p class="lede">The big picture: how the main indices have done, what the Reserve Bank of India is doing,
and how stocks and mutual funds compare as groups.</p>
{market_charts(ctx)}
<h2>Indices</h2>
<div class="scroll"><table class="sortable"><thead><tr><th class="text">Index</th><th>Level</th><th>1 year</th>
<th>3 years a year</th><th>5 years a year</th><th>Volatility</th><th>Worst fall</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="small muted">Index levels exclude dividends, which add roughly 1–1.5% a year for investors.</p>
<h2>Interest rates and inflation</h2>
<div class="panel"><div class="cols"><dl class="facts">
<dt>Repo rate</dt><dd>{pct(rbi.get('repo_rate'), 2)}</dd>
<dt>Policy stance</dt><dd>{esc(rbi.get('stance', '').capitalize())}</dd>
<dt>Next RBI meeting</dt><dd>{esc(nice_date(rbi.get('next_meeting', '')))}</dd>
</dl><dl class="facts">
<dt>CPI inflation</dt><dd>{pct(infl.get('cpi_latest'))} ({esc(nice_date(infl.get('cpi_latest_month', '')))})</dd>
<dt>RBI inflation target</dt><dd>{pct(infl.get('inflation_target'), 0)}</dd>
<dt>RBI forecast, inflation FY27</dt><dd>{pct(infl.get('rbi_cpi_projection_fy27'))}</dd>
<dt>RBI forecast, GDP growth FY27</dt><dd>{pct(growth.get('rbi_real_gdp_projection_fy27'))}</dd>
</dl></div>
<p>{esc(rbi.get('last_decision', ''))}</p>
<p class="small muted">As of {esc(nice_date(policy.get('as_of', '')))}. Source: <a href="{esc(rbi.get('source_url', ''))}">{esc(rbi.get('source', ''))}</a>.</p></div>
<p>The repo rate is the rate at which the RBI lends to banks. When it rises, loans and fixed deposits
usually get dearer, which tends to cool spending and inflation; when it falls, the reverse.</p>
{commodities_section(ctx)}
{bonds_section(ctx)}
<h2>Stocks vs mutual funds vs the index</h2>
<div class="scroll"><table class="sortable"><thead><tr><th class="text">Group</th><th>Count</th><th>1 year</th>
<th>3 years a year</th><th>5 years a year</th><th>Volatility</th><th>Sharpe</th><th>Worst fall</th></tr></thead>
<tbody>{arows}</tbody></table></div>
<p class="small muted">Medians. Individual stocks swing far more than diversified funds: compare the worst-fall column.</p>
{disclaimer_box()}"""


def commodities_section(ctx) -> str:
    c = ctx.get("commodities", pd.DataFrame())
    if c.empty:
        return ""
    rows = "".join(
        f"<tr><td class='name'>{esc(r['asset'])}</td>{td(r['last_value'], '₹' + indian(r['last_value']) if not isnan(r['last_value']) else '–')}"
        f"{td_pct(r['cagr_1y'])}{td_pct(r['cagr_3y'])}{td_pct(r['cagr_5y'])}{td_pct(r['volatility_3y'], False)}"
        f"{td_pct(r['max_drawdown_5y'], False, 0)}</tr>" for _, r in c.iterrows())
    return f"""<h2>Gold, silver, crude and ETFs</h2>
<div class="scroll"><table class="sortable"><thead><tr><th class="text">Asset</th><th>Price</th><th>1 year</th>
<th>3 years a year</th><th>5 years a year</th><th>Volatility</th><th>Worst fall</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="small muted">Gold, silver and crude are international prices converted at each day's USD/INR rate,
before Indian import duty and GST, so shop prices are higher. The ETFs trade on NSE in rupees.
<a href="commodities.html">More on the commodities page</a>.</p>"""


def bonds_section(ctx) -> str:
    b = ctx.get("bonds", {})
    rows = [(k, v) for k, v in b.items() if isinstance(v, dict) and "latest" in v and k != "term_spread"]
    if not rows:
        return ""
    items = "".join(
        f"<dt>{esc(k.capitalize())}</dt><dd>{pct(v['latest'], 2)} <span class='muted small'>"
        f"({esc(nice_date(v['month']))}; {pts(v.get('change_12m'))} over 12 months)</span></dd>"
        for k, v in rows)
    spread = b.get("term_spread")
    if spread:
        items += f"<dt>Gap between the two</dt><dd>{pct(spread['latest'], 2)}</dd>"
    urls = (b.get("source") or {}).get("urls", [])
    link = f' Source: <a href="{esc(urls[0])}">OECD via FRED</a>.' if urls else ""
    return f"""<h2>Bond yields</h2>
<div class="panel"><dl class="facts">{items}</dl>
<p class="small muted">Monthly averages.{link} When yields rise, newly issued bonds pay more and the prices of
existing bonds (and debt funds holding them) fall; when yields fall, the reverse.
<a href="bonds.html">More on the bonds page</a>.</p></div>"""


def link_fund(ctx, r) -> str:
    code = int(r["scheme_code"])
    if code in ctx.get("fund_pages", set()):
        return f'<a href="funds/{code}.html">{esc(r["scheme_name"])}</a>'
    return esc(r["scheme_name"])


def has_prices(prices, sym: str) -> bool:
    """True if the stock has at least one price; new listings can appear in the index before they trade."""
    col = f"{sym}.NS"
    return col in prices and not prices[col].dropna().empty


def link_stock(ctx, sym: str, company: str) -> str:
    inner = f"<strong>{esc(sym)}</strong><div class=small>{esc(company)}</div>"
    if sym in ctx.get("stock_pages", set()):
        return f'<a class="block" href="stocks/{esc(sym)}.html">{inner}</a>'
    return inner


def market_charts(ctx) -> str:
    raw = ctx.get("raw", {})
    prices, com = raw.get("prices", pd.DataFrame()), raw.get("commodity_prices", pd.DataFrame())
    out = []
    idx = {name: weekly(prices[t]) for t, name in (("^NSEI", "Nifty 50"), ("^BSESN", "Sensex"),
                                                     ("^NSEBANK", "Nifty Bank"), ("^CRSLDX", "Nifty 500")) if t in prices}
    if idx:
        out.append("<h3>Share market indices</h3>")
        out.append(line_chart(idx, label="Nifty 50, Sensex, Nifty Bank and Nifty 500 over five years", rebase=True,
                              note="All start at 100 five years ago. Price indices, excluding dividends."))
    gold = {k: weekly(com[k]) for k in ("Gold (₹ per 10 g)", "Silver (₹ per kg)", "Nifty 50") if k in com}
    if "^NSEI" in prices and gold:
        gold["Nifty 50"] = weekly(prices["^NSEI"])
    if gold:
        out.append("<h3>Gold and silver</h3>")
        out.append(line_chart(gold, label="Gold and silver in rupees compared with the Nifty 50", rebase=True,
                              note="All start at 100. International gold and silver converted to rupees."))
    if "Brent crude (₹ per barrel)" in com:
        out.append("<h3>Crude oil</h3>")
        out.append(line_chart({"Brent crude": weekly(com["Brent crude (₹ per barrel)"])},
                              label="Brent crude oil in rupees per barrel", kind="rupee",
                              note="India imports most of its oil, so crude in rupees feeds into fuel prices and inflation."))
    if "USD/INR" in com:
        out.append("<h3>The rupee</h3>")
        out.append(line_chart({"Rupees per US dollar": weekly(com["USD/INR"])}, label="US dollar to rupee exchange rate",
                              kind="plain", note="A higher line means a weaker rupee: imports cost more, exporters earn more."))
    y = ctx.get("yields", pd.DataFrame())
    if not y.empty:
        out.append("<h3>Interest rates</h3>")
        out.append(line_chart({c: y[c] for c in y.columns}, label="India 10-year government bond yield and 3-month rate",
                              kind="pct", note="Monthly averages, OECD via FRED. A narrowing gap between the two lines "
                                               "has often been read as a sign of slower growth or coming rate cuts."))
    if not out:
        return ""
    return "<h2>Five years in charts</h2>" + "".join(out)


def calculators_page(ctx) -> str:
    cat = ctx["cat"]
    presets = []
    if not cat.empty:
        for g in ("Equity", "Hybrid", "Debt"):
            sub = cat[cat.get("asset_group") == g] if "asset_group" in cat else cat
            for _, r in sub.iterrows():
                v = r.get("median_cagr_5y")
                if not isnan(v):
                    presets.append((f"{r['category']} (median, 5 years)", round(float(v) * 100, 1)))
    opts = "".join(f'<option value="{v}">{esc(n)}: {v}% a year</option>' for n, v in presets)
    has_data = bool(ctx.get("fund_pages"))
    hist = ""
    if has_data:
        hist = """<section class="calc" id="history">
<h2>What if I had invested in a real fund?</h2>
<p>Uses each fund's actual NAVs. Investments go in on the first trading day of each month.</p>
<form class="calc-form" id="hist-form" onsubmit="return false">
<label class="wide">Fund<input type="search" id="hist-fund" list="fund-list" placeholder="Type a fund name, e.g. parag parikh" autocomplete="off"></label>
<datalist id="fund-list"></datalist>
<label>Way of investing<select id="hist-mode"><option value="sip">Monthly SIP</option><option value="lump">One lump sum</option></select></label>
<label>Amount (₹)<input type="number" id="hist-amt" value="10000" min="100" step="100"></label>
<label>Starting<select id="hist-years"><option value="1">1 year ago</option><option value="3" selected>3 years ago</option><option value="5">5 years ago</option><option value="10">10 years ago</option></select></label>
<button type="button" id="hist-go">Calculate</button>
</form>
<div id="hist-out" class="calc-out" aria-live="polite"></div>
</section>"""
    return f"""<h1>Calculators</h1>
<p class="lede">See how regular investing adds up. The first two use a steady return you choose; the third
replays a real fund's past NAVs. None of them predict what will happen next.</p>
<p>Selling? See <a href="tax.html">how gains are taxed</a>, with a tax calculator.</p>
<section class="calc" id="sip">
<h2>SIP growth</h2>
<form class="calc-form" oninput="sipCalc()" onsubmit="return false">
<label>Every month (₹)<input type="number" id="sip-amt" value="5000" min="100" step="100"></label>
<label>For (years)<input type="number" id="sip-years" value="10" min="1" max="40"></label>
<label>Return a year (%)<input type="number" id="sip-rate" value="10" min="0" max="30" step="0.1"></label>
<label class="wide">Or use a category's past median<select id="sip-preset" onchange="usePreset('sip')"><option value="">Choose a category</option>{opts}</select></label>
</form>
<div id="sip-out" class="calc-out" aria-live="polite"></div>
</section>
<section class="calc" id="lump">
<h2>One-time investment</h2>
<form class="calc-form" oninput="lumpCalc()" onsubmit="return false">
<label>Invest once (₹)<input type="number" id="lump-amt" value="100000" min="100" step="1000"></label>
<label>For (years)<input type="number" id="lump-years" value="10" min="1" max="40"></label>
<label>Return a year (%)<input type="number" id="lump-rate" value="10" min="0" max="30" step="0.1"></label>
<label class="wide">Or use a category's past median<select id="lump-preset" onchange="usePreset('lump')"><option value="">Choose a category</option>{opts}</select></label>
</form>
<div id="lump-out" class="calc-out" aria-live="polite"></div>
</section>
{hist}
<p class="small muted">Results ignore taxes, exit loads and inflation. Past medians describe what happened, not
what will happen. ₹1 lakh = ₹1,00,000; ₹1 crore = ₹1,00,00,000.</p>
<script src="calc.js"></script>"""


def learn_page(ctx) -> str:
    items = "".join(f"<dt id='{k}'>{esc(t)}</dt><dd>{esc(d)}</dd>" for k, (t, d) in GLOSSARY.items())
    return f"""<div class="prose"><h1>Learn</h1>
<p class="lede">Every number on this site, explained for someone who has never invested.</p>
<p>Also: <a href="tax.html">how gains are taxed</a>, with a calculator, and <a href="week.html">what moved this week</a>.</p>
<h2>What you can invest in</h2>
<dl class="glossary">
<dt>Shares (equity)</dt><dd>A small piece of a company. If the company grows its profits, the share
usually becomes worth more, and it may pay dividends. Highest growth potential, highest risk. Traded on NSE and BSE.</dd>
<dt>Mutual funds</dt><dd>A fund manager pools money from many investors and buys many stocks or bonds.
One unit's price is the NAV, set once a day. The simplest way to spread your risk.</dd>
<dt>Bonds</dt><dd>A loan to the government or a company that pays fixed interest and returns your money
at the end. Steadier than shares, lower growth.</dd>
<dt>Commodities</dt><dd>Physical goods like gold, silver and crude oil. Indians often hold gold through
gold ETFs or sovereign gold bonds.</dd>
</dl>
<p>The one idea everything else builds on: higher potential return comes with higher risk. SEBI, the
market regulator, makes the rules that protect investors.</p>
<h2>The numbers, explained</h2>
<dl class="glossary">{items}</dl></div>"""


def research_page(ctx) -> str:
    return f"""<div class="prose"><h1>Research</h1>
<p class="lede">Reports written by an AI research team: a lead researcher who briefs specialists in
company analysis, the economy, price history, risk and mutual funds. Every figure links to its source,
and every report ends with the bull case, the bear case and what to watch. None of it is a recommendation.</p>
{research_list(ctx["research"])}</div>"""


def about_page(ctx) -> str:
    return f"""<div class="prose"><h1>About this project</h1>
<p class="lede">{esc(SITE["name"])} turns public data about Indian stocks and mutual funds into
plain-English analysis for people starting from zero.</p>
<h2>How it works</h2>
<p>Every night the site downloads fresh data from AMFI, mfapi.in, NSE and Yahoo Finance, computes the
same set of return and risk measures for every stock, fund and index, and rebuilds this website. The
update runs automatically, so the figures you see are never more than a day old.</p>
<p>On top of the data sits an AI research team. A lead agent plans each question, follows a written
research method, and briefs five specialists (equity, macro, quant, risk and mutual funds), each with
its own data tools. Every number in a report carries a citation, and an automatic check rewrites any
answer that slips into buy or sell language.</p>
<h2 id="method">How the numbers are calculated</h2>
<ul>
<li>Returns are compound annual growth rates (CAGR) over 1, 3 and 5 years, from daily prices or NAVs.</li>
<li>Volatility is the annualised standard deviation of daily returns over 3 years.</li>
<li>Sharpe ratio uses a risk-free rate of {pct(ctx['rf'], 1)}, close to the 91-day treasury bill yield.</li>
<li>Worst fall is the largest peak-to-trough decline over 5 years.</li>
<li>Consistency is the share of all possible 3-year holding periods that made money.</li>
<li>Funds are compared with a Nifty 50 index fund, which includes dividends, rather than the price
index, which leaves them out and would flatter active funds.</li>
<li>Funds with under 3 years of history are not ranked, so a fund that only lived through a rising market cannot top a table.</li>
<li>Peer valuation compares a stock's P/E with the median of the tracked companies in its sector.</li>
</ul>
<h2>What this site will not do</h2>
<p>It never tells anyone to buy, sell or hold a security, and it gives no target prices or allocation
amounts. In India, recommendations on specific securities are regulated by SEBI. This site is a
research and learning tool: the decision always stays with the reader.</p>
<h2>Data sources</h2>
<p><a href="https://www.amfiindia.com">AMFI</a> (mutual fund NAVs), <a href="https://www.mfapi.in">mfapi.in</a>
(NAV history), <a href="https://www.nseindia.com">NSE</a> (index members), Yahoo Finance (prices and company
ratios, gold, silver, crude and ETFs), <a href="https://www.rbi.org.in">RBI</a> (policy rates),
<a href="https://fred.stlouisfed.org">FRED</a> (OECD bond yields for India), <a href="https://data.worldbank.org">World Bank</a>
(long-run economic data) and Google News (headlines).</p>
<h2>Credits</h2>
<p>The agent design is inspired by the TradingAgents research project by Tauric Research
(Xiao et al., 2024, <a href="https://arxiv.org/abs/2412.20138">arXiv:2412.20138</a>). This website is a
separate implementation for Indian securities only.</p>
{('<p>' + esc(SITE["owner_line"]) + '</p>') if SITE["owner_line"] else ''}
<p>Please read the <a href="disclaimer.html">Disclaimer</a>, <a href="privacy.html">Privacy</a> and
<a href="terms.html">Terms</a> pages.{(' Contact: ' + contact_html() + '.') if SITE["contact_email"] else ''}</p></div>"""


def report_page(item: dict) -> str:
    md = markdown.Markdown(extensions=["tables", "fenced_code", "md_in_html", "sane_lists"])
    body = md.convert(item["text"])
    body = body.replace("<table", '<div class="scroll"><table').replace("</table>", "</table></div>")   # wide tables scroll on phones
    return f'<article class="report prose">{body}</article><p><a href="../research.html">All research</a></p>'


# ------------------------------------------------------------------ build
def load_raw() -> dict:
    """Full raw data from the nightly refresh (data/raw), or the committed sample (data/sample)."""
    base = DATA / "raw" if (DATA / "raw" / "equity_prices.csv").exists() else DATA / "sample"
    raw = {"base": base, "prices": pd.DataFrame(), "commodity_prices": pd.DataFrame(), "statements": {}}
    if (base / "equity_prices.csv").exists():
        raw["prices"] = pd.read_csv(base / "equity_prices.csv", index_col=0, parse_dates=True)
    if (base / "commodity_prices.csv").exists():
        raw["commodity_prices"] = pd.read_csv(base / "commodity_prices.csv", index_col=0, parse_dates=True)
    if (base / "statements.json").exists():
        raw["statements"] = json.loads((base / "statements.json").read_text())
    return raw


def load_nav(base: Path, code: int) -> pd.Series | None:
    f = base / "nav" / f"{code}.csv"
    if not f.exists():
        return None
    s = pd.read_csv(f, index_col=0, parse_dates=True).iloc[:, 0].dropna()
    return s if not s.empty else None


def similar_companies(universe: pd.DataFrame, sym: str, n: int = 8) -> tuple[pd.DataFrame, str]:
    """Up to n of the largest companies in the same industry (or sector, if the industry is small),
    always including the company itself."""
    if universe.empty or sym not in set(universe["symbol"]):
        return pd.DataFrame(), ""
    me = universe[universe["symbol"] == sym].iloc[0]
    for col in ("industry", "sector"):
        key = me.get(col)
        if isinstance(key, str):
            same = universe[universe[col] == key]
            if len(same) >= 3 or col == "sector":
                break
    else:
        return pd.DataFrame(), ""
    same = same.sort_values("market_cap", ascending=False, na_position="last")
    top = same.head(n)
    if sym not in set(top["symbol"]):
        top = pd.concat([same.head(n - 1), same[same["symbol"] == sym]])
    return top, key


def build_details(ctx: dict, updated: str) -> int:
    raw = ctx["raw"]
    base, prices = raw["base"], raw["prices"]
    count = 0
    # Stocks
    (OUT / "stocks").mkdir(exist_ok=True)
    fu = ctx["fund_ratios"].set_index("symbol") if not ctx["fund_ratios"].empty else pd.DataFrame()
    universe = ctx["stocks"].merge(ctx["fund_ratios"], on="symbol", how="left") \
        if not ctx["fund_ratios"].empty else pd.DataFrame()
    nifty = ctx["indices"].set_index("index").loc["Nifty 50"] if not ctx["indices"].empty and \
        "Nifty 50" in set(ctx["indices"]["index"]) else None
    (OUT / "data" / "prices").mkdir(parents=True, exist_ok=True)
    if "^NSEI" in prices:
        (OUT / "data" / "prices" / "NIFTY50.json").write_text(json.dumps(detail.price_points(prices["^NSEI"])))
    for _, s in ctx["stocks"].iterrows():
        sym = s["symbol"]
        if not has_prices(prices, sym) or pd.isna(s.get("last_date")):
            continue          # e.g. a new listing with no trading history yet
        (OUT / "data" / "prices" / f"{sym}.json").write_text(json.dumps(detail.price_points(prices[f"{sym}.NS"])))
        f = fu.loc[sym] if sym in fu.index else None
        name = f.get("company") if f is not None and isinstance(f.get("company"), str) else sym
        peers, group = similar_companies(universe, sym)
        body = detail.stock_page(sym, s, f, prices, raw["statements"], nifty, peers=peers,
                                 has_page=ctx["stock_pages"], peer_group=group)
        (OUT / "stocks" / f"{sym}.html").write_text(
            page("stocks.html", f"{name} ({sym})", body, updated, depth=1, path=f"stocks/{sym}.html",
                 description=f"{name}: share price history, returns, valuation versus sector peers, revenue and profit."),
            encoding="utf-8")
        count += 1
    # Funds
    (OUT / "funds").mkdir(exist_ok=True)
    (OUT / "data" / "nav").mkdir(parents=True, exist_ok=True)
    funds = ctx["funds"]
    cat = ctx["cat"].set_index("category") if not ctx["cat"].empty else pd.DataFrame()
    bench_code = 120716                     # UTI Nifty 50 Index Fund - Direct Growth (the funds' benchmark)
    bench = load_nav(base, bench_code)
    if bench is None:
        bench_code = None
    index = []
    for _, r in funds.iterrows():
        code = int(r["scheme_code"])
        nav = load_nav(base, code)
        if nav is None:
            continue
        ctx["fund_pages"].add(code)
        index.append({"code": code, "name": r["scheme_name"], "category": r["category"],
                      "group": r.get("asset_group", "")})
        (OUT / "data" / "nav" / f"{code}.json").write_text(json.dumps(detail.monthly_nav(nav)))
    if bench is not None:
        (OUT / "data" / "nav" / f"{bench_code}.json").write_text(json.dumps(detail.monthly_nav(bench)))
    for _, r in funds.iterrows():
        code = int(r["scheme_code"])
        if code not in ctx["fund_pages"]:
            continue
        peers = funds[(funds["category"] == r["category"]) & funds["category_rank"].notna()] \
            .sort_values("category_rank").head(5)
        body = detail.fund_page(r, load_nav(base, code), bench, "Nifty 50 index fund",
                                cat.loc[r["category"]] if r["category"] in cat.index else None, peers, ctx["fund_pages"])
        (OUT / "funds" / f"{code}.html").write_text(
            page("funds.html", r["scheme_name"], body, updated, depth=1, path=f"funds/{code}.html",
                 description=f"{r['scheme_name']}: returns, risk, worst fall and rank in its category."),
            encoding="utf-8")
        count += 1
    (OUT / "data" / "funds.json").write_text(json.dumps(
        {"benchmark": bench_code, "funds": sorted(index, key=lambda x: x["name"])}))
    return count


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "research").mkdir(parents=True)
    for asset in ("style.css", "app.js", "calc.js", "bonds.js", "ipo.js", "search.js", "og.png", "stockchart.js", "screener.js",
                  "compare.js", "watchlist.js", "tax.js"):
        shutil.copy(ROOT / "site" / asset, OUT / asset)
    shutil.copytree(ROOT / "site" / "fonts", OUT / "fonts")

    status = json.loads((DATA / "last_updated.json").read_text()) if (DATA / "last_updated.json").exists() else {}
    updated = status.get("updated_at", datetime.now(IST).strftime("%d %b %Y"))
    policy_path = DATA / "macro" / "india_policy.json"
    settings = json.loads((ROOT / "config" / "settings.json").read_text())
    fu = read_csv(DATA / "equity" / "fundamentals.csv")
    yields = read_csv(DATA / "bonds" / "india_yields.csv")
    if not yields.empty:
        yields = yields.set_index(pd.to_datetime(yields.iloc[:, 0])).iloc[:, 1:]
    yields_all = yields
    if not yields.empty:
        yields = yields.loc[yields.index >= yields.index.max() - pd.DateOffset(years=5)]
    ctx = {
        "funds": with_costs(read_csv(DATA / "mutual_funds" / "fund_metrics.csv"),
                            read_csv(DATA / "mutual_funds" / "expense_ratios.csv")),
        "cat": read_csv(DATA / "mutual_funds" / "category_summary.csv"),
        "stocks": read_csv(DATA / "equity" / "stock_metrics.csv"),
        "fund_ratios": fu,
        "indices": read_csv(DATA / "equity" / "index_metrics.csv"),
        "asset": read_csv(DATA / "comparison" / "asset_types.csv"),
        "policy": json.loads(policy_path.read_text()) if policy_path.exists() else {},
        "research": research_items(),
        "rf": settings.get("risk_free_rate", 0.065),
        "commodities": read_csv(DATA / "commodities" / "metrics.csv"),
        "bonds": json.loads((DATA / "bonds" / "summary.json").read_text())
        if (DATA / "bonds" / "summary.json").exists() else {},
        "yields": yields,
        "yields_all": yields_all,
        "raw": load_raw(),
        "fund_pages": set(),
        "stock_pages": set(),
    }
    ctx["stock_pages"] = {s for s in ctx["stocks"].get("symbol", []) if has_prices(ctx["raw"]["prices"], s)}
    details = build_details(ctx, updated)
    ctx["week"] = week.compute(ctx, lambda code: load_nav(ctx["raw"]["base"], code))
    ctx["stock_records"] = tools.stock_records(ctx["stocks"], ctx["fund_ratios"], ctx["stock_pages"])
    tools.write_data(OUT, ctx["stock_records"], tools.fund_records(ctx["funds"], ctx["fund_pages"]))
    pages = {
        "index.html": ("Indian stocks and mutual funds, explained", home),
        "funds.html": ("Mutual funds", funds_page),
        "stocks.html": ("Stocks", stocks_page),
        "screener.html": ("Stock screener", tools.screener_page),
        "compare.html": ("Compare stocks and funds", tools.compare_page),
        "week.html": ("This week in the market", week.week_page),
        "mylist.html": ("My list", lambda ctx: MYLIST),
        "tax.html": ("Tax on investment gains", tax.tax_page),
        "commodities.html": ("Commodities", commodities_bonds.commodities_page),
        "bonds.html": ("Bonds", commodities_bonds.bonds_page),
        "ipo.html": ("IPOs", ipo.ipo_page),
        "market.html": ("Market", market_page),
        "calculators.html": ("Calculators", calculators_page),
        "research.html": ("Research", research_page),
        "learn.html": ("Learn", learn_page),
        "disclaimer.html": ("Disclaimer", legal.disclaimer_page),
        "privacy.html": ("Privacy", legal.privacy_page),
        "terms.html": ("Terms", legal.terms_page),
        "about.html": ("About", about_page),
    }
    descriptions = {
        "tax.html": "How gains on Indian shares and mutual funds are taxed for 2026-27, in plain words, "
                    "with a capital gains tax calculator.",
        "week.html": "What moved in Indian markets this week: indices, sectors, biggest gainers and fallers, "
                     "52-week highs and lows, and mutual fund categories.",
        "screener.html": "Filter about 500 Indian stocks by returns, volatility, worst fall, P/E, ROE, debt and "
                         "dividend yield. Free, no login.",
        "compare.html": "Compare two or three Indian stocks or mutual funds side by side: growth of ₹1 lakh, "
                        "returns, risk and valuation.",
        "commodities.html": "Gold, silver and crude oil in rupees, the rupee and a gold ETF: returns, risk, "
                            "year-by-year performance and how they move with Indian shares.",
        "bonds.html": "India's 10-year government bond yield and 3-month rate, how yields move bond prices, "
                      "bond funds by category, and a bond price calculator.",
        "ipo.html": "How IPOs work in India: the steps, who can bid, mainboard versus SME, what to read in the "
                    "prospectus, and a lot-size and listing-day calculator.",
    }
    for name, (title, fn) in pages.items():
        (OUT / name).write_text(page(name, title, fn(ctx), updated, description=descriptions.get(name, "")),
                                encoding="utf-8")
    for item in ctx["research"]:
        (OUT / "research" / f"{item['slug']}.html").write_text(
            page("research.html", item["title"], report_page(item), updated, depth=1,
                 path=f"research/{item['slug']}.html"), encoding="utf-8")
    (OUT / "404.html").write_text(page("404.html", "Page not found", NOT_FOUND, updated, path=""), encoding="utf-8")
    index = search_index.build_index(ctx)
    (OUT / "search.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    urls = sorted({e[3].split("#")[0] for e in index} | set(pages) | {f"research/{i['slug']}.html" for i in ctx["research"]})
    (OUT / "sitemap.xml").write_text(search_index.sitemap(urls), encoding="utf-8")
    (OUT / "robots.txt").write_text(search_index.robots(), encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    print(f"Built {len(pages) + len(ctx['research'])} pages, {details} stock and fund pages "
          f"(data from {ctx['raw']['base'].name}) into {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
