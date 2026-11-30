"""The Commodities and Bonds pages of the website.

Everything here is built from data the nightly refresh already produces: gold, silver, crude and
USD/INR in rupees, two NSE ETFs, India's 10-year and 3-month rates, and the debt fund categories.
Pure helpers (calendar-year returns, correlations, bond maths) are kept separate from the HTML so
they can be tested on their own.
"""

from __future__ import annotations

import pandas as pd

from .charts import line_chart, weekly
from .fmt import esc, indian, isnan, nice_date, num, pct, pts, signed_class, td, td_pct

GOLD = "Gold (₹ per 10 g)"
SILVER = "Silver (₹ per kg)"
BRENT = "Brent crude (₹ per barrel)"
FX = "USD/INR"
GOLD_ETF = "Nippon India Gold BeES (gold ETF)"
BOND_ETF = "Bharat Bond ETF April 2030"
NIFTY = "Nifty 50"


# ------------------------------------------------------------------ pure helpers
def calendar_year_returns(series: dict[str, pd.Series]) -> pd.DataFrame:
    """Return for each calendar year (last column: the year so far) as a table of fractions.

    A year is only included when the series has a value close to the previous 31 December, so a
    series that starts mid-year never gets a part-year figure disguised as a full year.
    """
    rows: dict[str, dict[int, float]] = {}
    for name, s in series.items():
        s = s.dropna().sort_index()
        if len(s) < 2:
            continue
        s.index = pd.to_datetime(s.index)
        row: dict[int, float] = {}
        for year in range(s.index[0].year + 1, s.index[-1].year + 1):
            prev, cur = s.loc[:f"{year - 1}-12-31"], s.loc[:f"{year}-12-31"]
            if prev.empty or cur.empty:
                continue
            if prev.index[-1] < pd.Timestamp(f"{year - 1}-12-31") - pd.Timedelta(days=10):
                continue
            row[year] = float(cur.iloc[-1] / prev.iloc[-1] - 1)
        rows[name] = row
    return pd.DataFrame(rows).T.sort_index(axis=1) if rows else pd.DataFrame()


def weekly_correlations(base: pd.Series, others: dict[str, pd.Series], weeks: int = 156
                        ) -> dict[str, tuple[float, int]]:
    """Correlation of weekly returns with `base` over the last `weeks` weeks: {name: (corr, weeks_used)}."""
    def wk(s: pd.Series) -> pd.Series:
        s = s.dropna()
        s.index = pd.to_datetime(s.index)
        return s.resample("W-FRI").last().dropna().pct_change().dropna()

    b = wk(base)
    out: dict[str, tuple[float, int]] = {}
    for name, s in others.items():
        df = pd.concat([b, wk(s)], axis=1, join="inner").dropna().tail(weeks)
        if len(df) >= 52:
            out[name] = (float(df.iloc[:, 0].corr(df.iloc[:, 1])), len(df))
    return out


def bond_price(face: float, coupon: float, years: float, yield_rate: float, freq: int = 2) -> float:
    """Price of a plain coupon bond. Rates are fractions (0.07 = 7%); India's G-secs pay twice a year."""
    n = round(years * freq)
    if n <= 0:
        return face
    c, r = face * coupon / freq, yield_rate / freq
    if r == 0:
        return c * n + face
    disc = (1 + r) ** -n
    return c * (1 - disc) / r + face * disc


def real_yield(nominal: float | None, inflation: float | None) -> float | None:
    """Yield minus inflation, as a simple difference of two rates."""
    if nominal is None or inflation is None or isnan(nominal) or isnan(inflation):
        return None
    return nominal - inflation


# ------------------------------------------------------------------ small HTML pieces
def stat(label: str, value: str, sub: str = "", alt: bool = False) -> str:
    return (f'<li class="stat{" alt" if alt else ""}"><span class="k">{esc(label)}</span>'
            f'<span class="v">{value}</span><span class="s">{sub}</span></li>')


def fall(x) -> str:
    """A fall as a percentage, without the odd-looking "−0.0%" for moves too small to show."""
    if isnan(x):
        return "–"
    return "0.0%" if abs(x) < 0.0005 else pct(x, 1)


def money(v) -> str:
    return "–" if isnan(v) else "₹" + indian(v)


def _row(c: pd.DataFrame, name: str):
    if c.empty or "asset" not in c:
        return None
    hit = c[c["asset"] == name]
    return hit.iloc[0] if len(hit) else None


def _disclaimer() -> str:
    return ('<p class="disclaimer">Educational analysis only. Nothing here tells you to buy or sell; '
            'past returns do not predict future returns. <a href="about.html#method">How the numbers '
            'are calculated</a>.</p>')


def _year_label(df: pd.DataFrame, series_last: pd.Timestamp | None) -> dict[int, str]:
    labels = {int(y): str(y) for y in df.columns}
    if series_last is not None and len(df.columns) and int(df.columns[-1]) == series_last.year \
            and series_last < pd.Timestamp(f"{series_last.year}-12-24"):
        labels[series_last.year] = f"{series_last.year} so far"
    return labels


# ------------------------------------------------------------------ commodities
def commodities_page(ctx: dict) -> str:
    c = ctx.get("commodities", pd.DataFrame())
    raw = ctx.get("raw", {})
    com, prices = raw.get("commodity_prices", pd.DataFrame()), raw.get("prices", pd.DataFrame())
    if c.empty:
        return ("<h1>Commodities</h1><div class='empty'><p>Commodity data is not available yet. It appears "
                "here after the next nightly data refresh.</p></div>")
    gold, silver, brent, fx = (_row(c, n) for n in (GOLD, SILVER, BRENT, FX))
    geld = _row(c, GOLD_ETF)
    last = pd.to_datetime(c["last_date"]).max() if "last_date" in c else None

    tiles = []
    if gold is not None:
        tiles.append(stat("Gold, per 10 g", money(gold["last_value"]),
                          f"{pct(gold['cagr_1y'], 1, True)} over 1 year; {pct(gold['cagr_3y'], 1, True)} a year over 3"))
    if silver is not None:
        tiles.append(stat("Silver, per kg", money(silver["last_value"]),
                          f"{pct(silver['cagr_1y'], 1, True)} over 1 year; {pct(silver['cagr_3y'], 1, True)} a year over 3"))
    if brent is not None:
        tiles.append(stat("Brent crude, per barrel", money(brent["last_value"]),
                          f"{pct(brent['cagr_1y'], 1, True)} over 1 year; {pct(brent['cagr_3y'], 1, True)} a year over 3", True))
    if fx is not None:
        tiles.append(stat("Rupees per US dollar", num(fx["last_value"], 2),
                          f"{pct(fx['cagr_1y'], 1, True)} over 1 year (higher = weaker rupee)", True))

    kind_order = {"Commodity in ₹": 0, "Currency": 1, "ETF on NSE": 2}
    trows = []
    for _, r in c.assign(_o=c["kind"].map(kind_order).fillna(9)).sort_values(["_o"], kind="stable").iterrows():
        if r["asset"] == BOND_ETF:
            continue                                   # shown on the Bonds page
        if r["kind"] == "Currency":
            price = num(r["last_value"], 2)
        elif r["last_value"] >= 1000:
            price = money(r["last_value"])
        else:
            price = "₹" + num(r["last_value"], 2)
        trows.append(
            f"<tr><td class='name'>{esc(r['asset'])}</td>"
            f"{td(r['last_value'], price)}{td_pct(r['cagr_1y'])}{td_pct(r['cagr_3y'])}{td_pct(r['cagr_5y'])}"
            f"{td_pct(r['volatility_3y'], False)}{td_pct(r['max_drawdown_5y'], False, 0)}"
            f"{td_pct(r['roll3y_pct_positive'], False, 0)}</tr>")

    series = {n: com[n] for n in (GOLD, SILVER, BRENT, FX, GOLD_ETF) if n in com}
    if "^NSEI" in prices:
        series[NIFTY] = prices["^NSEI"]
    cal = calendar_year_returns(series)
    cal_html = ""
    if not cal.empty:
        labels = _year_label(cal, last)
        head = "".join(f"<th>{esc(labels[int(y)])}</th>" for y in cal.columns)
        body = "".join(
            f"<tr><td class='name'>{esc(name)}</td>"
            + "".join(td_pct(None if pd.isna(r[y]) else float(r[y])) for y in cal.columns) + "</tr>"
            for name, r in cal.iterrows())
        cal_html = f"""<h2>Year by year</h2>
<div class="scroll"><table class="sortable"><thead><tr><th class="text">Asset</th>{head}</tr></thead>
<tbody>{body}</tbody></table></div>
<p class="small muted">Change from the last trading day of the previous year to the last of each year. No single year
predicts the next: compare how differently each asset behaved from year to year.</p>"""

    charts = []
    g = {n: weekly(com[n], None) for n in (GOLD, SILVER) if n in com}
    if "^NSEI" in prices:
        g[NIFTY] = weekly(prices["^NSEI"], None)
    if g:
        charts.append("<h3>Gold and silver against shares</h3>" + line_chart(
            g, label="Gold and silver in rupees compared with the Nifty 50", rebase=True,
            note="All start at 100. International gold and silver converted to rupees; Nifty 50 price index."))
    if GOLD in com:
        charts.append("<h3>Gold in rupees</h3>" + line_chart(
            {GOLD: weekly(com[GOLD], None)}, label="Gold price in rupees per 10 grams", kind="rupee",
            note="Rupee price per 10 g before import duty and GST. L = lakh (₹1,00,000)."))
    if GOLD in com and GOLD_ETF in com:
        gap = ""
        if gold is not None and geld is not None:
            gap = (f" Over the last year the two differ: {pct(gold['cagr_1y'], 1, True)} for the converted international "
                   f"price against {pct(geld['cagr_1y'], 1, True)} for the ETF. We have not yet pinned down why; domestic "
                   f"duty and GST, timing and tracking differences can all open gaps.")
        charts.append("<h3>Gold price against a gold ETF</h3>" + line_chart(
            {GOLD: weekly(com[GOLD], None), GOLD_ETF.replace(" (gold ETF)", ""): weekly(com[GOLD_ETF], None)},
            label="Gold price in rupees compared with Nippon India Gold BeES", rebase=True,
            note="Both start at 100." + gap))
    if BRENT in com:
        charts.append("<h3>Crude oil</h3>" + line_chart(
            {"Brent crude": weekly(com[BRENT], None)}, label="Brent crude oil in rupees per barrel", kind="rupee",
            note="India imports most of its oil, so crude in rupees feeds into fuel prices and inflation."))
    if FX in com:
        charts.append("<h3>The rupee</h3>" + line_chart(
            {"Rupees per US dollar": weekly(com[FX], None)}, label="US dollar to rupee exchange rate", kind="plain",
            note="A higher line means a weaker rupee: imports cost more, exporters earn more."))

    corr_html = ""
    if "^NSEI" in prices:
        others = {n: com[n] for n in (GOLD, SILVER, BRENT, FX, GOLD_ETF) if n in com}
        cr = weekly_correlations(prices["^NSEI"], others)
        if cr:
            rows = "".join(f"<tr><td class='name'>{esc(n)}</td>{td(v, num(v, 2))}"
                           f"<td>{w} weeks</td></tr>" for n, (v, w) in cr.items())
            corr_html = f"""<h2>How they move with the share market</h2>
<p>Correlation runs from −1 (always opposite) to +1 (always together). Here it compares weekly changes in each asset
with weekly changes in the Nifty 50 over the last three years.</p>
<div class="scroll"><table class="sortable compact"><thead><tr><th class="text">Asset</th><th>Correlation with Nifty 50</th>
<th>Based on</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small muted">A low number means the two have tended to move independently, which is why people mix asset
types. It describes the past three years only; relationships change, especially in a crisis.</p>"""

    vol = ""
    if gold is not None and silver is not None and brent is not None:
        vol = (f" Over three years silver swung {pct(silver['volatility_3y'], 0)} in a typical year against "
               f"{pct(gold['volatility_3y'], 0)} for gold and {pct(brent['volatility_3y'], 0)} for crude, and fell as much as "
               f"{pct(abs(silver['max_drawdown_5y']), 0)} from a peak in five years.")
    stamp = f" Prices as of {esc(nice_date(last.strftime('%Y-%m-%d')))}." if last is not None else ""

    return f"""<h1>Commodities</h1>
<p class="lede">Gold, silver and crude oil, in the rupees Indians actually quote them, plus the rupee itself and a
gold ETF. How each has performed, how bumpy the ride was, and how they have moved compared with shares.</p>
<ul class="stats">{''.join(tiles)}</ul>
<h2>How each has done</h2>
<div class="scroll"><table class="sortable"><thead><tr><th class="text">Asset</th>
<th>Latest</th><th>1 year</th><th>3 years a year</th><th>5 years a year</th>
<th title="How much it swings in a typical year">Volatility</th>
<th title="Biggest fall from a peak, last 5 years">Worst fall</th>
<th title="Share of all 3-year holding periods that made money">Consistency</th></tr></thead>
<tbody>{''.join(trows)}</tbody></table></div>
<p class="small muted">Gold, silver and crude are international prices converted at each day's USD/INR rate, before
Indian import duty and GST, so shop prices are higher. The ETF trades on NSE in rupees.{stamp}
<a href="learn.html">What these numbers mean</a>.</p>
{cal_html}
<h2>Five years in charts</h2>
{''.join(charts)}
{corr_html}
<h2>What moves each one</h2>
<div class="cols">
<div><h3>Gold</h3><p>Often demanded when people are worried about the economy, inflation or the dollar, and it pays no
interest or dividends, so higher interest rates can weigh on it. For Indians it also moves with the rupee: a weaker rupee
lifts the rupee price even if the dollar price is flat.</p></div>
<div><h3>Silver</h3><p>Part precious metal, part industrial metal (electronics, solar panels), so it follows both gold's
mood and factory demand.{esc(vol)}</p></div>
<div><h3>Crude oil</h3><p>Set by global supply and demand, production decisions by oil-producing countries and
geopolitics. India imports most of its oil, so a rise in crude in rupees tends to raise fuel and transport costs, and
pressures inflation and the rupee.</p></div>
<div><h3>The rupee</h3><p>Reflects trade, capital flows and interest-rate gaps with the US. A weaker rupee makes imports
such as oil and gold dearer in rupee terms.</p></div>
</div>
<h2>Not shown yet</h2>
<p class="muted">Sovereign gold bonds, digital gold, domestic (Indian) spot prices with duty and GST, and commodities
such as copper or natural gas. These need data sources we have not added.</p>
{_disclaimer()}"""


# ------------------------------------------------------------------ bonds
DEBT_NOTES = {
    "Overnight Fund": "Lends for one day at a time",
    "Liquid Fund": "Very short loans, up to 91 days",
    "Money Market Fund": "Short loans, up to one year",
    "Short Duration Fund": "Bonds that mature in roughly 1–3 years",
    "Corporate Bond Fund": "Mostly highly rated company bonds",
    "Banking and PSU Fund": "Bonds of banks, public-sector firms and public financial institutions",
    "Dynamic Bond": "Manager moves between short and long bonds",
    "Gilt Fund": "Government bonds of any maturity",
}


def sensitivity_table(yield_rate: float) -> tuple[str, list[tuple[int, float, float]]]:
    """Price of a ₹100 bond (coupon = today's yield) if yields fall or rise by one percentage point."""
    rows = []
    for years in (2, 5, 10, 30):
        p0 = bond_price(100, yield_rate, years, yield_rate)
        down = bond_price(100, yield_rate, years, max(yield_rate - 0.01, 0.0)) / p0 - 1
        up = bond_price(100, yield_rate, years, yield_rate + 0.01) / p0 - 1
        rows.append((years, down, up))
    html = "".join(
        f"<tr><td class='text'>{y} years</td>{td(d, pct(d, 1, True), signed_class(d))}"
        f"{td(u, pct(u, 1, True), signed_class(u))}</tr>" for y, d, u in rows)
    return html, rows


def bonds_page(ctx: dict) -> str:
    b = ctx.get("bonds", {})
    ten = b.get("10-year government bond yield")
    three = b.get("3-month interbank rate")
    spread = b.get("term_spread")
    policy = ctx.get("policy", {})
    rbi, infl = policy.get("rbi", {}), policy.get("inflation", {})
    c = ctx.get("commodities", pd.DataFrame())
    raw = ctx.get("raw", {})
    com = raw.get("commodity_prices", pd.DataFrame())
    ys = ctx.get("yields_all", pd.DataFrame())
    if not ten and ys.empty:
        return ("<h1>Bonds</h1><div class='empty'><p>Bond data is not available yet. It appears here after the "
                "next nightly data refresh.</p></div>")

    tiles = []
    if ten:
        tiles.append(stat("10-year government bond yield", pct(ten["latest"], 2),
                          f"{esc(nice_date(ten['month']))}; {pts(ten.get('change_12m'))} over 12 months"))
    if three:
        tiles.append(stat("3-month interbank rate", pct(three["latest"], 2),
                          f"{esc(nice_date(three['month']))}; {pts(three.get('change_12m'))} over 12 months", True))
    if spread:
        tiles.append(stat("Gap between the two", f"{spread['latest'] * 100:.2f} points",
                          "10-year minus 3-month; negative has often come before slowdowns"))
    if rbi.get("repo_rate") is not None:
        tiles.append(stat("RBI repo rate", pct(rbi["repo_rate"], 2),
                          f"{esc(rbi.get('stance', '').capitalize())}; next meeting {esc(nice_date(rbi.get('next_meeting', '')))}", True))
    ry = real_yield(ten["latest"] if ten else None, infl.get("cpi_latest"))
    if ry is not None:
        tiles.append(stat("10-year yield after inflation", pct(ry, 2),
                          f"10-year yield ({esc(nice_date(ten['month']))}) minus CPI inflation "
                          f"({esc(nice_date(infl.get('cpi_latest_month', '')))})"))

    ranges = ""
    if ten or three:
        rr = []
        for k, v in (("10-year government bond yield", ten), ("3-month interbank rate", three)):
            if v:
                rr.append(f"<tr><td class='name'>{esc(k)}</td>{td(v['latest'], pct(v['latest'], 2))}"
                          f"{td(v.get('change_3m'), pts(v.get('change_3m')))}"
                          f"{td(v.get('change_12m'), pts(v.get('change_12m')))}"
                          f"{td(v['low_5y'], pct(v['low_5y'], 2))}{td(v['high_5y'], pct(v['high_5y'], 2))}</tr>")
        ranges = f"""<div class="scroll"><table class="sortable compact"><thead><tr><th class="text">Rate</th><th>Latest</th>
<th>Change, 3 months</th><th>Change, 12 months</th><th>5-year low</th><th>5-year high</th></tr></thead>
<tbody>{''.join(rr)}</tbody></table></div>
<p class="small muted">Monthly averages from OECD data republished by <a href="https://fred.stlouisfed.org/series/INDIRLTLT01STM">FRED</a>.
Real-time yields on the day differ, and the series is published with a delay.</p>"""

    charts = []
    if not ys.empty:
        charts.append("<h3>Ten years of interest rates</h3>" + line_chart(
            {col: ys[col] for col in ys.columns}, label="India 10-year government bond yield and 3-month rate",
            kind="pct", note="Monthly averages. When the 10-year line sits well above the 3-month line, longer loans "
                             "pay more than short ones; when the lines meet or cross, that has often been read as a sign "
                             "that rates may fall or growth may slow."))

    etf = _row(c, BOND_ETF)
    etf_html = ""
    if etf is not None:
        etf_chart = ""
        if BOND_ETF in com:
            etf_chart = line_chart({BOND_ETF: weekly(com[BOND_ETF], None)}, label="Bharat Bond ETF April 2030 price",
                                   kind="index", note="Price per unit on NSE, in rupees.")
        etf_html = f"""<h2>A bond ETF: Bharat Bond ETF April 2030</h2>
<p>A fund listed on NSE that holds a basket of high-rated bonds, mostly issued by public-sector companies, that all
mature in April 2030 (per the fund's own description; check the scheme documents). Its price still moves with yields, but
less as the maturity date gets closer.</p>
<ul class="stats">
{stat('Latest price', '₹' + num(etf['last_value'], 2), esc(nice_date(str(etf['last_date'])[:10])))}
{stat('Return: 1 / 3 / 5 years', f"{pct(etf['cagr_1y'], 1)} / {pct(etf['cagr_3y'], 1)} / {pct(etf['cagr_5y'], 1)}", 'The 3- and 5-year figures are per year; price only')}
{stat('Typical yearly swing', pct(etf['volatility_3y'], 1), f"Worst fall in 5 years {pct(etf['max_drawdown_5y'], 1)}", True)}
</ul>
{etf_chart}"""

    debt = ctx.get("cat", pd.DataFrame())
    debt_html = ""
    if not debt.empty and "asset_group" in debt:
        d = debt[debt["asset_group"] == "Debt"].sort_values("median_volatility_3y")
        if not d.empty:
            drows = "".join(
                f"<tr><td class='name'>{esc(r['category'])}</td><td class='text wrapcell'>{esc(DEBT_NOTES.get(r['category'], ''))}</td>"
                f"{td(r['funds'], int(r['funds']))}{td_pct(r['median_cagr_1y'])}{td_pct(r['median_cagr_3y'])}"
                f"{td_pct(r['median_cagr_5y'])}{td_pct(r['median_volatility_3y'], False)}"
                f"{td(r['median_max_drawdown_5y'], fall(r['median_max_drawdown_5y']))}</tr>" for _, r in d.iterrows())
            story = ""
            g = d[d["category"] == "Gilt Fund"]
            liq = d[d["category"] == "Liquid Fund"]
            if len(g) and len(liq) and ten and ten.get("change_12m") is not None:
                story = (f"<p>Look at the last year: the 10-year yield moved {pts(ten['change_12m'])}, and the typical gilt "
                         f"fund returned {pct(g.iloc[0]['median_cagr_1y'], 1)} against {pct(liq.iloc[0]['median_cagr_1y'], 1)} "
                         f"for the typical liquid fund. Funds that hold longer bonds are more sensitive to yield changes.</p>")
            debt_html = f"""<h2>Bond funds, from steadiest to bumpiest</h2>
{story}<div class="scroll"><table class="sortable"><thead><tr><th class="text">Category</th><th class="text">Holds</th>
<th>Funds</th><th>1 year</th><th>3 years a year</th><th>5 years a year</th><th>Volatility</th><th>Worst fall</th></tr></thead>
<tbody>{drows}</tbody></table></div>
<p class="small muted">Median of direct-plan, growth-option funds in each SEBI category. Sorted by volatility.
Every fund is on the <a href="funds.html">mutual funds page</a>.</p>"""

    base_y = ten["latest"] if ten else 0.07
    sens, _ = sensitivity_table(base_y)
    coupon_default = round(base_y * 100, 2)

    return f"""<h1>Bonds</h1>
<p class="lede">A bond is a loan that pays interest. This page tracks what the Indian government and banks pay to
borrow, what that did to bond prices and bond funds, and lets you see how a bond's price reacts when yields move.</p>
<ul class="stats">{''.join(tiles)}</ul>
{ranges}
<h2>Interest rates over time</h2>
{''.join(charts)}
<h2>Why bond prices move the other way</h2>
<p>A bond's coupon is fixed when it is issued. If new bonds start paying more, older ones with lower coupons become less
attractive, so their prices fall until their yield matches the market; if new bonds pay less, older ones rise. The longer
a bond has left to run, the bigger the move. For a ₹100 bond whose coupon equals today's {pct(base_y, 2)} 10-year yield:</p>
<div class="scroll"><table class="compact"><thead><tr><th class="text">Time to maturity</th>
<th>Price change if yields fall 1 point</th><th>Price change if yields rise 1 point</th></tr></thead>
<tbody>{sens}</tbody></table></div>
<p class="small muted">Calculated with semi-annual coupons, as Indian government bonds pay. Simplified: ignores tax and
the day-count details of real bonds.</p>
<section class="calc" id="bond-calc">
<h2>Bond price calculator</h2>
<form class="calc-form" oninput="bondCalc()" onsubmit="return false">
<label>Face value (₹)<input type="number" id="bond-face" value="100" min="1" step="1"></label>
<label>Coupon, a year (%)<input type="number" id="bond-coupon" value="{coupon_default}" min="0" max="30" step="0.01"></label>
<label>Years to maturity<input type="number" id="bond-years" value="10" min="0.5" max="40" step="0.5"></label>
<label>Market yield (%)<input type="number" id="bond-yield" value="{coupon_default}" min="0" max="30" step="0.01"></label>
</form>
<div id="bond-out" class="calc-out" aria-live="polite"></div>
<p class="small muted">Starts with today's 10-year yield as both coupon and yield, so the price begins at face value.
Change the yield to see what happens.</p>
</section>
{etf_html}
{debt_html}
<h2>Not shown yet</h2>
<p class="muted">Corporate bond yields and credit spreads, treasury bill and state development loan yields, sovereign
gold bond prices, bank fixed deposit rates, and individual bond ratings. These need data sources we have not added.</p>
{_disclaimer()}
<script src="bonds.js"></script>"""
