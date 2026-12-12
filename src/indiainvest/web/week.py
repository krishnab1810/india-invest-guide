"""'This week': what moved in the last five trading days, rebuilt every night from the same data.

Describes moves only. Lists of gainers and fallers say what happened, not what to do next.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .fmt import esc, indian, num, pct, signed_class, td, td_pct

INDICES = {"^NSEI": "Nifty 50", "^BSESN": "Sensex", "^NSEBANK": "Nifty Bank", "^CRSLDX": "Nifty 500"}


def change(s: pd.Series, days: int) -> float | None:
    """Change from the last close on or before `days` calendar days ago to the latest close."""
    s = s.dropna()
    if len(s) < 2:
        return None
    s.index = pd.to_datetime(s.index)
    past = s.loc[:s.index[-1] - pd.Timedelta(days=days)]
    if past.empty:
        return None
    return float(s.iloc[-1] / past.iloc[-1] - 1)


def stock_moves(prices: pd.DataFrame, names: dict[str, tuple[str, str]], pages: set) -> pd.DataFrame:
    rows = []
    for col in prices.columns:
        if not col.endswith(".NS"):
            continue
        sym = col[:-3]
        if sym not in pages:
            continue
        s = prices[col].dropna()
        if len(s) < 30:
            continue
        s.index = pd.to_datetime(s.index)
        year = s.loc[s.index[-1] - pd.Timedelta(days=365):]
        company, sector = names.get(sym, (sym, ""))
        rows.append({"symbol": sym, "company": company, "sector": sector, "price": float(s.iloc[-1]),
                     "w1": change(s, 7), "m1": change(s, 30),
                     "high52": float(year.max()), "low52": float(year.min())})
    df = pd.DataFrame(rows)
    if not df.empty:
        df["at_high"] = df["price"] >= df["high52"] * 0.999
        df["at_low"] = df["price"] <= df["low52"] * 1.001
    return df


def fund_category_moves(funds: pd.DataFrame, load_nav) -> pd.DataFrame:
    rows = []
    for _, r in funds.iterrows():
        nav = load_nav(int(r["scheme_code"]))
        if nav is None or len(nav) < 30:
            continue
        rows.append({"category": r["category"], "group": r.get("asset_group", ""), "w1": change(nav, 7),
                     "m1": change(nav, 30), "ath": bool(nav.iloc[-1] >= nav.max() * 0.999)})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.groupby(["group", "category"]).agg(funds=("w1", "size"), w1=("w1", "median"), m1=("m1", "median"),
                                                  ath=("ath", "sum")).reset_index()


def _link(sym: str, company: str, depth: str = "") -> str:
    return (f'<a class="block" href="{depth}stocks/{esc(sym)}.html"><strong>{esc(sym)}</strong>'
            f'<div class="small">{esc(company)}</div></a>')


def _mover_table(df: pd.DataFrame, title: str) -> str:
    rows = "".join(f"<tr>{td(r.symbol, _link(r.symbol, r.company), 'name')}{td_pct(r.w1)}{td_pct(r.m1)}"
                   f"{td(r.price, num(r.price, 1))}</tr>" for r in df.itertuples())
    return (f"<div><h3>{esc(title)}</h3><div class='scroll'><table class='compact'><thead><tr><th class='text'>Company</th>"
            f"<th>Week</th><th>Month</th><th>Price ₹</th></tr></thead><tbody>{rows}</tbody></table></div></div>")


def bar_rows(items: list[tuple[str, float]], note: str = "") -> str:
    """Horizontal bars around a zero line, for sector and category moves."""
    if not items:
        return ""
    top = max(abs(v) for _, v in items) or 1
    lis = "".join(
        f'<li><span class="mv-label">{esc(k)}</span><span class="mv-track">'
        f'<span class="mv-bar {"up" if v >= 0 else "down"}" style="--w:{abs(v) / top * 50:.1f}%"></span></span>'
        f'<span class="mv-val {signed_class(v)}">{pct(v)}</span></li>' for k, v in items)
    return f'<ul class="movers">{lis}</ul>' + (f'<p class="small muted">{esc(note)}</p>' if note else "")


def compute(ctx: dict, nav_loader) -> dict:
    raw = ctx["raw"]
    prices = raw["prices"]
    fu = ctx["fund_ratios"]
    names = {}
    if not fu.empty:
        for r in fu.itertuples():
            names[r.symbol] = (r.company if isinstance(r.company, str) else r.symbol,
                               r.sector if isinstance(r.sector, str) else "")
    out = {"indices": [], "stocks": stock_moves(prices, names, ctx["stock_pages"]), "commodities": [],
           "funds": fund_category_moves(ctx["funds"][ctx["funds"]["scheme_code"].isin(ctx["fund_pages"])], nav_loader)
           if not ctx["funds"].empty else pd.DataFrame()}
    for t, name in INDICES.items():
        if t in prices:
            s = prices[t].dropna()
            out["indices"].append((name, float(s.iloc[-1]), change(s, 7), change(s, 30)))
    cp = raw.get("commodity_prices", pd.DataFrame())
    for col in ("Gold (₹ per 10 g)", "Silver (₹ per kg)", "Brent crude (₹ per barrel)", "USD/INR"):
        if col in cp:
            s = cp[col].dropna()
            out["commodities"].append((col, float(s.iloc[-1]), change(s, 7)))
    if "^NSEI" in prices:
        out["as_of"] = pd.to_datetime(prices["^NSEI"].dropna().index[-1])
    return out


def week_page(ctx) -> str:
    w = ctx.get("week")
    if not w or w["stocks"].empty:
        return "<h1>This week</h1><div class='empty'><p>Not enough recent data yet.</p></div>"
    st = w["stocks"].dropna(subset=["w1"])
    as_of = w.get("as_of")
    when = f"Week to {as_of:%d %b %Y}" if as_of is not None else "The last week"
    idx_cards = "".join(
        f'<li><span class="small">{esc(n)}</span><strong>{num(v, 0)}</strong>'
        f'<span class="{signed_class(w1)}">{pct(w1)} this week</span><span class="small muted">{pct(m1)} in a month</span></li>'
        for n, v, w1, m1 in w["indices"] if w1 is not None)
    up = int((st["w1"] > 0).sum())
    breadth = (f"{up} of {len(st)} stocks rose this week ({pct(up / len(st), 0)}). "
               f"{int(st['at_high'].sum())} closed at a 52-week high and {int(st['at_low'].sum())} at a 52-week low.")
    gainers = st.sort_values("w1", ascending=False).head(10)
    fallers = st.sort_values("w1").head(10)
    sectors = st.groupby("sector")["w1"].agg(["median", "size"])
    sectors = sectors[(sectors["size"] >= 3) & (sectors.index != "")].sort_values("median", ascending=False)
    sector_bars = bar_rows([(s, r["median"]) for s, r in sectors.iterrows()],
                           "Median weekly change of the tracked companies in each sector.")
    highs = st[st["at_high"]].head(12)
    lows = st[st["at_low"]].head(12)
    hl = lambda d: ", ".join(f'<a href="stocks/{esc(r.symbol)}.html">{esc(r.symbol)}</a>' for r in d.itertuples()) or "None"
    fund_html = ""
    f = w["funds"]
    if not f.empty:
        eq = f[f["group"] == "Equity"].sort_values("w1", ascending=False)
        fund_html = ("<h2>Mutual fund categories</h2>"
                     + bar_rows([(r.category, r.w1) for r in eq.itertuples() if r.w1 == r.w1],
                                "Median weekly NAV change of the direct-plan funds in each equity category.")
                     + f"<p>{int(f['ath'].sum())} of {int(f['funds'].sum())} funds closed the week at an all-time "
                       "high NAV.</p>")
    com = "".join(f"<tr><td class='text'>{esc(n)}</td><td>{indian(v) if v > 1000 else num(v, 2)}</td>{td_pct(c)}</tr>"
                  for n, v, c in w["commodities"] if c is not None)
    return f"""<h1>This week</h1>
<p class="lede">{esc(when)}: how the market moved, what rose and fell most, and which sectors and fund categories led.
Rebuilt every trading night.</p>
<ul class="week-cards">{idx_cards}</ul>
<p>{esc(breadth)}</p>
<h2>Sectors</h2>
{sector_bars}
<h2>Biggest moves</h2>
<div class="cols">{_mover_table(gainers, "Rose most")}{_mover_table(fallers, "Fell most")}</div>
<p class="small muted">Among the Nifty 500 companies tracked here. A big week often follows company news or results;
one week says little about the years ahead.</p>
<h2>New 52-week highs and lows</h2>
<p><strong>Highs:</strong> {hl(highs)}{" and more" if st['at_high'].sum() > 12 else ""}.</p>
<p><strong>Lows:</strong> {hl(lows)}{" and more" if st['at_low'].sum() > 12 else ""}.</p>
{fund_html}
<h2>Gold, silver, oil and the rupee</h2>
<div class="scroll"><table class="compact"><thead><tr><th class="text"></th><th>Latest</th><th>Week</th></tr></thead>
<tbody>{com}</tbody></table></div>
<p class="disclaimer">Weekly moves are noise as often as news. Nothing here suggests buying or selling.
<a href="market.html">The long-run picture</a>.</p>"""


def home_teaser(ctx) -> str:
    w = ctx.get("week")
    if not w or w["stocks"].empty:
        return ""
    st = w["stocks"].dropna(subset=["w1"])
    nifty = next((x for x in w["indices"] if x[0] == "Nifty 50"), None)
    g = st.sort_values("w1", ascending=False).head(3)
    f = st.sort_values("w1").head(3)
    li = lambda d: "".join(f'<li><a href="stocks/{esc(r.symbol)}.html">{esc(r.symbol)}</a> '
                           f'<span class="{signed_class(r.w1)}">{pct(r.w1)}</span></li>' for r in d.itertuples())
    head = (f"The Nifty 50 moved <span class='{signed_class(nifty[2])}'>{pct(nifty[2])}</span> this week. "
            if nifty and nifty[2] is not None else "")
    return (f'<section class="teaser"><h2>This week</h2><p>{head}{int((st["w1"] > 0).sum())} of {len(st)} stocks rose.</p>'
            f'<div class="cols"><div><h3>Rose most</h3><ul class="plain">{li(g)}</ul></div>'
            f'<div><h3>Fell most</h3><ul class="plain">{li(f)}</ul></div></div>'
            f'<p><a href="week.html">Everything that moved this week →</a></p></section>')
