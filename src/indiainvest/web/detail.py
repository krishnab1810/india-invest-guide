"""One page per stock and per mutual fund: charts, numbers and plain-English notes.

Every sentence here describes what the data shows. Nothing tells the reader to buy or sell.
"""

from __future__ import annotations

import pandas as pd

from ..analytics import metrics
from ..analytics.explain import GLOSSARY
from .charts import bar_chart, drawdown, line_chart, rolling_cagr, weekly
from .fmt import crore, esc, indian, isnan, lakh, num, pct, signed_class


def _short(key: str) -> str:
    """First sentence of a glossary entry, as a one-line meaning."""
    return GLOSSARY[key][1].split(". ")[0].rstrip(".") + "."


def _fy(period: str) -> str:
    """'2026-03-31' -> 'FY26'; other year-ends -> 'Dec 2025'."""
    d = pd.Timestamp(period)
    if d.month == 3:
        return f"FY{d.year % 100:02d}"
    return d.strftime("%b %Y")


def _growth(new, old, years: int) -> float | None:
    if new is None or old is None or old <= 0 or new <= 0 or years <= 0:
        return None
    return (new / old) ** (1 / years) - 1


def _fall_in_rupees(dd) -> str:
    if isnan(dd):
        return ""
    return f"At that low point, ₹1 lakh invested at the peak would have been worth {lakh(1e5 * (1 + dd))}."


def _metric_row(label: str, value: str, meaning: str, cls: str = "") -> str:
    return f'<tr><th scope="row" class="text">{esc(label)}</th><td class="{cls}">{value}</td><td class="text meaning">{esc(meaning)}</td></tr>'


# ------------------------------------------------------------------ stocks
def range_52w(price, low, high) -> str:
    """Where today's price sits between its 52-week low and high, as a small bar."""
    if any(isnan(v) for v in (price, low, high)) or high <= low:
        return ""
    pos = min(max((price - low) / (high - low), 0), 1)
    below_high, above_low = price / high - 1, price / low - 1
    return (f'<h2>The last 52 weeks</h2>'
            f'<div class="range52" role="img" aria-label="52-week low ₹{num(low, 2)}, high ₹{num(high, 2)}, '
            f'last close ₹{num(price, 2)}"><span class="lo">Low<br><strong>₹{num(low, 2)}</strong></span>'
            f'<span class="track"><span class="mark" style="left:{pos * 100:.1f}%"></span></span>'
            f'<span class="hi">High<br><strong>₹{num(high, 2)}</strong></span></div>'
            f'<p>The last close is {pct(abs(below_high))} below its 52-week high and {pct(above_low)} above its low.</p>')


def peers_table(sym: str, peers: pd.DataFrame, has_page: set, group: str) -> str:
    """Similar companies, largest first, with the stock itself highlighted."""
    if peers is None or len(peers) < 2:
        return ""
    rows = ""
    for _, p in peers.iterrows():
        psym = p["symbol"]
        company = p.get("company") if isinstance(p.get("company"), str) else psym
        me = psym == sym
        name = esc(company) if me or psym not in has_page else f'<a href="{esc(psym)}.html">{esc(company)}</a>'
        rows += (f'<tr{" class=me" if me else ""}><td class="text name">{name}'
                 f'<div class="small muted">{esc(psym)}</div></td>'
                 f'<td>{crore(p.get("market_cap"))}</td>'
                 f'<td class="{signed_class(p.get("cagr_1y"))}">{pct(p.get("cagr_1y"))}</td>'
                 f'<td class="{signed_class(p.get("cagr_3y"))}">{pct(p.get("cagr_3y"))}</td>'
                 f'<td>{num(p.get("pe"), 1)}</td><td>{pct(p.get("roe"))}</td>'
                 f'<td>{pct(p.get("max_drawdown_5y"), 0)}</td></tr>')
    return (f"<h2>Similar companies</h2><p>The largest tracked companies in {esc(group)}, "
            "by market value. The highlighted row is this company.</p>"
            "<div class='scroll'><table class='compact peers'><thead><tr><th class='text'>Company</th>"
            "<th>Market cap</th><th>1 year</th><th>3 years a year</th><th>P/E</th><th>ROE</th>"
            f"<th>Worst fall</th></tr></thead><tbody>{rows}</tbody></table></div>")


def stock_page(sym: str, stock: pd.Series, fund: pd.Series | None, prices: pd.DataFrame,
               statements: dict, nifty_row: pd.Series | None, peers: pd.DataFrame | None = None,
               has_page: set | None = None, peer_group: str = "") -> str:
    name = (fund.get("company") if fund is not None and isinstance(fund.get("company"), str) else None) or sym
    sector = fund.get("sector") if fund is not None and isinstance(fund.get("sector"), str) else ""
    ticker = f"{sym}.NS"
    parts = [f'<p class="crumbs"><a href="../stocks.html">Stocks</a></p>',
             f"<h1>{esc(name)}</h1>",
             f'<p class="lede">{esc(sym)} on NSE{", " + esc(sector) if sector else ""}. '
             f'Last close ₹{num(stock["last_value"], 2)} on {esc(pd.Timestamp(stock["last_date"]).strftime("%d %b %Y"))}.</p>']

    # Plain-English summary
    lines = []
    c3, n3 = stock.get("cagr_3y"), (nifty_row.get("cagr_3y") if nifty_row is not None else None)
    if not isnan(c3):
        comp = f", against {pct(n3)} for the Nifty 50 index" if not isnan(n3) else ""
        lines.append(f"Over the last three years the share price grew {pct(c3)} a year{comp}.")
    if not isnan(stock.get("max_drawdown_5y")):
        lines.append(f"Its worst fall in five years was {pct(stock['max_drawdown_5y'], 0)}. "
                     + _fall_in_rupees(stock["max_drawdown_5y"]))
    beta = stock.get("beta_3y")
    if not isnan(beta):
        feel = "more" if beta > 1.1 else "less" if beta < 0.9 else "about as much as"
        lines.append(f"With a beta of {num(beta)}, it has tended to move {feel}"
                     f"{' than' if feel != 'about as much as' else ''} the overall market.")
    if fund is not None and isinstance(fund.get("pe_label"), str) and fund["pe_label"] not in ("n/a", "nan"):
        rel = {"cheaper than peers": "lower than", "in line with peers": "close to",
               "more expensive than peers": "higher than"}.get(fund["pe_label"])
        if rel:
            lines.append(f"Its P/E of {num(fund['pe'], 1)} is {rel} the median of its sector peers "
                         f"({num(fund['pe_sector_median'], 1)}).")
    parts.append('<div class="panel summary">' + "".join(f"<p>{l}</p>" for l in lines) + "</div>")
    if fund is not None:
        parts.append(range_52w(stock.get("last_value"), fund.get("low_52w"), fund.get("high_52w")))

    # Price chart vs Nifty
    if ticker in prices:
        s = weekly(prices[ticker])
        n = weekly(prices["^NSEI"]) if "^NSEI" in prices else None
        parts.append("<h2>Price over five years</h2>")
        parts.append(line_chart({name: s, "Nifty 50": n}, label=f"{name} share price compared with the Nifty 50",
                                rebase=True, note="Both start at 100 five years ago, so the lines show growth, "
                                                  "not price. Weekly closing prices, dividend-adjusted."))
        dd = {name: drawdown(s), "Nifty 50": drawdown(n) if n is not None else None}
        if not dd[name].empty and dd[name].min() < -0.02:
            parts.append("<h2>Falls from its peak</h2>")
            parts.append(line_chart(dd, label=f"How far {name} was below its previous high, compared with the Nifty 50",
                                    kind="pct", note="0% means the price was at a new high. −30% means it was 30% "
                                                     "below its highest price so far. Deep, long dips are what "
                                                     "test an investor's patience."))

    # Key numbers
    rows = [
        _metric_row("Return, 1 year", pct(stock.get("cagr_1y")), "Price change over the last 12 months.",
                    signed_class(stock.get("cagr_1y"))),
        _metric_row("Return, 3 years a year", pct(c3), _short("cagr"), signed_class(c3)),
        _metric_row("Return, 5 years a year", pct(stock.get("cagr_5y")), "", signed_class(stock.get("cagr_5y"))),
        _metric_row("Volatility", pct(stock.get("volatility_3y")), _short("volatility")),
        _metric_row("Worst fall, 5 years", pct(stock.get("max_drawdown_5y"), 0), _short("max_drawdown")),
        _metric_row("Beta", num(beta), _short("beta")),
    ]
    if fund is not None:
        rows += [
            _metric_row("Market cap", crore(fund.get("market_cap")), "The value of all the company's shares together."),
            _metric_row("P/E", num(fund.get("pe"), 1), _short("pe")),
            _metric_row("P/B", num(fund.get("pb"), 1), _short("pb")),
            _metric_row("ROE", pct(fund.get("roe")), _short("roe")),
            _metric_row("Net profit margin", pct(fund.get("net_margin")), "Profit kept from every ₹100 of sales."),
            _metric_row("Debt to equity", num(fund.get("debt_to_equity")), _short("debt_to_equity")),
            _metric_row("Dividend yield", pct(fund.get("dividend_yield"), 2), "Yearly dividend as a share of the price."),
        ]
    parts.append('<h2>Key numbers</h2><div class="scroll"><table class="metrics"><tbody>' + "".join(rows)
                 + "</tbody></table></div>")

    # Valuation vs sector
    if fund is not None and not isnan(fund.get("pe_sector_median")):
        vrows = ""
        for key, label in (("pe", "P/E"), ("pb", "P/B"), ("roe", "ROE")):
            med = fund.get(f"{key}_sector_median")
            val = fund.get(key)
            show = pct if key == "roe" else (lambda v: num(v, 1))
            vrows += f"<tr><td class='text'>{label}</td><td>{show(val)}</td><td>{show(med)}</td></tr>"
        parts.append(f"<h2>Compared with its sector</h2><p>Medians of the tracked companies in {esc(sector)}. "
                     "A higher P/E than peers can reflect faster expected growth or a pricier share; the "
                     "numbers alone don't say which.</p><table class='compact'><thead><tr><th class='text'>Measure</th>"
                     f"<th>{esc(sym)}</th><th>Sector median</th></tr></thead><tbody>{vrows}</tbody></table>")

    parts.append(peers_table(sym, peers, has_page or set(), peer_group or sector))

    # Revenue and profit
    st = statements.get(sym) or {}
    annual = st.get("annual") or {}
    if annual:
        periods = sorted(annual)[-4:]
        cur = st.get("currency", "INR")
        unit = "₹ crore" if cur == "INR" else f"{cur} crore"
        rev = [annual[p].get("revenue") for p in periods]
        prof = [annual[p].get("net_income") for p in periods]
        parts.append("<h2>Revenue and profit</h2>")
        parts.append(bar_chart([_fy(p) for p in periods], {"Revenue": rev, "Net profit": prof},
                               label=f"{name} yearly revenue and net profit ({unit})", unit=f" {unit}",
                               note=f"In {unit}; L = lakh (1L crore = ₹1 lakh crore)." if cur == "INR"
                               else f"Reported in {cur}, in crore (10 million) {cur}; L = lakh."))
        g_rev = _growth(rev[-1], rev[0], len(periods) - 1)
        g_prof = _growth(prof[-1], prof[0], len(periods) - 1)
        bits = []
        if g_rev is not None:
            bits.append(f"revenue grew {pct(g_rev)} a year")
        if g_prof is not None:
            bits.append(f"net profit {pct(g_prof)} a year")
        if bits:
            parts.append(f"<p>From {_fy(periods[0])} to {_fy(periods[-1])}, {' and '.join(bits)}.</p>")
        q = st.get("quarterly") or {}
        if q:
            qp = sorted(q)[-5:]
            qrows = "".join(f"<tr><td class='text'>{pd.Timestamp(p):%b %Y}</td><td>{indian(q[p]['revenue']) if q[p].get('revenue') else '–'}</td>"
                            f"<td>{indian(q[p]['net_income']) if q[p].get('net_income') else '–'}</td>"
                            f"<td>{num(q[p].get('eps'))}</td></tr>" for p in reversed(qp))
            parts.append(f"<h3>Latest quarters</h3><div class='scroll'><table class='compact'><thead><tr><th class='text'>Quarter ended</th>"
                         f"<th>Revenue ({unit})</th><th>Net profit ({unit})</th><th>EPS</th></tr></thead><tbody>{qrows}</tbody></table></div>")

    # Ownership
    if fund is not None and not isnan(fund.get("held_by_promoters_insiders")):
        pr = fund["held_by_promoters_insiders"]
        inst = fund.get("held_by_institutions")
        other = 1 - pr - (inst if not isnan(inst) else 0)
        parts.append(f"""<h2>Who owns it</h2>
<div class="ownership" role="img" aria-label="Promoters and insiders {pct(pr)}, institutions {pct(inst)}, others {pct(other)}">
<span class="own s1" style="flex:{max(pr, 0):.4f}"></span><span class="own s2" style="flex:{max(inst if not isnan(inst) else 0, 0):.4f}"></span><span class="own s3" style="flex:{max(other, 0):.4f}"></span></div>
<dl class="facts own-key"><dt><span class="dot s1"></span>Promoters and insiders</dt><dd>{pct(pr)}</dd>
<dt><span class="dot s2"></span>Institutions (funds, insurers, foreign investors)</dt><dd>{pct(inst)}</dd>
<dt><span class="dot s3"></span>Everyone else</dt><dd>{pct(other)}</dd></dl>
<p class="small muted">A snapshot from Yahoo Finance. The official quarterly shareholding pattern is filed on NSE and BSE.</p>""")

    if fund is not None and isinstance(fund.get("pe_label"), str):
        parts.append('<p class="small muted">Valuation labels compare numbers; they are not a view on whether to own the share.</p>')
    return "\n".join(parts)


# ------------------------------------------------------------------ funds
def fund_page(row: pd.Series, nav: pd.Series | None, bench: pd.Series | None, bench_name: str,
              cat_row: pd.Series | None, peers: pd.DataFrame, has_page: set) -> str:
    name, group, cat = row["scheme_name"], row.get("asset_group", ""), row["category"]
    house = str(row["fund_house"]).replace(" Mutual Fund", "")
    rank, n = row.get("category_rank"), row.get("funds_in_category")
    parts = [f'<p class="crumbs"><a href="../funds.html">Mutual funds</a></p>',
             f"<h1>{esc(name)}</h1>",
             f'<p class="lede">{esc(house)} Mutual Fund. {esc(group)} fund, SEBI category: {esc(cat)}. '
             f'Direct plan, growth option. NAV ₹{num(row["nav"], 4)}.</p>']

    lines = []
    if not isnan(rank):
        lines.append(f"Ranked {int(rank)} of {int(n)} funds in its category on returns, risk and consistency "
                     "over three and five years.")
    elif row.get("history_years", 0) < 3:
        lines.append("Less than three years old, so it is not ranked yet.")
    c3 = row.get("cagr_3y")
    if not isnan(c3) and cat_row is not None:
        lines.append(f"It returned {pct(c3)} a year over three years; the median {esc(cat.lower())} returned "
                     f"{pct(cat_row['median_cagr_3y'])}.")
    if group == "Equity" and not isnan(row.get("excess_cagr_3y")):
        ex = row["excess_cagr_3y"]
        lines.append(f"That is {pct(abs(ex))} a year {'more' if ex > 0 else 'less'} than a Nifty 50 index fund.")
    if not isnan(row.get("max_drawdown_5y")):
        lines.append(f"Its worst fall in five years was {pct(row['max_drawdown_5y'], 0)}. "
                     + _fall_in_rupees(row["max_drawdown_5y"]))
    if not isnan(row.get("roll3y_pct_positive")):
        lines.append(f"{pct(row['roll3y_pct_positive'], 0)} of all three-year holding periods made money.")
    parts.append('<div class="panel summary">' + "".join(f"<p>{l}</p>" for l in lines) + "</div>")

    if nav is not None and not nav.empty:
        series = {"This fund": weekly(nav, 5)}
        title = "What ₹1 lakh became"
        if bench is not None and group == "Equity":
            series["Nifty 50 index fund"] = weekly(bench, 5)
        start = max(s.index[0] for s in series.values())
        series = {k: s.loc[start:] / s.loc[start:].iloc[0] * 1e5 for k, s in series.items()}
        parts.append(f"<h2>{title}</h2>")
        parts.append(line_chart(series, label=f"Growth of ₹1 lakh in {name}", kind="rupee",
                                note="₹1 lakh invested five years ago (or at launch, if later). Weekly NAVs; "
                                     "the fund's costs are already deducted from NAV."))
        parts.append(f'<p><a href="../calculators.html?fund={int(row["scheme_code"])}">Try a monthly SIP in this fund</a> '
                     "with real past NAVs.</p>")
        bname = "Nifty 50 index fund"
        dd = {"This fund": drawdown(series["This fund"])}
        if bname in series:
            dd[bname] = drawdown(series[bname])
        if dd["This fund"].min() < -0.02:
            parts.append("<h2>Falls from its peak</h2>")
            parts.append(line_chart(dd, label=f"How far {name} was below its previous high", kind="pct",
                                    note="0% means the NAV was at a new high. −20% means ₹1 lakh at the "
                                         "previous high had become ₹0.80 lakh."))
        roll = {"This fund": rolling_cagr(nav, 3)}
        if bench is not None and group == "Equity":
            roll[bname] = rolling_cagr(bench, 3).loc[lambda s: s.index >= roll["This fund"].index.min()] \
                if not roll["This fund"].empty else None
        if len(roll["This fund"]) > 26:
            last5 = roll["This fund"].index[-1] - pd.DateOffset(years=5)
            roll = {k: v.loc[v.index >= last5] for k, v in roll.items() if v is not None}
            parts.append("<h2>Every three-year stretch</h2>")
            parts.append(line_chart(roll, label=f"Yearly return of {name} over each three-year holding period",
                                    kind="pct", note="Each point is the yearly return of someone who invested "
                                                     "three years before that date and held on. A line that stays "
                                                     "above 0% means no three-year holder lost money."))

    med = (lambda k: cat_row.get(f"median_{k}") if cat_row is not None else None)
    rows = [
        ("Return, 1 year", "cagr_1y", pct, "Change in NAV over the last 12 months."),
        ("Return, 3 years a year", "cagr_3y", pct, _short("cagr")),
        ("Return, 5 years a year", "cagr_5y", pct, ""),
        ("Volatility", "volatility_3y", pct, _short("volatility")),
        ("Sharpe ratio", "sharpe_3y", num, _short("sharpe")),
        ("Sortino ratio", "sortino_3y", num, _short("sortino")),
        ("Worst fall, 5 years", "max_drawdown_5y", lambda v: pct(v, 0), _short("max_drawdown")),
        ("Consistency", "roll3y_pct_positive", lambda v: pct(v, 0), "Share of all 3-year holding periods that made money."),
    ]
    if group == "Equity":
        rows += [("Beta", "beta_3y", num, _short("beta")), ("Alpha", "alpha_3y", pct, _short("alpha"))]
    trs = ""
    for label, key, f, meaning in rows:
        m = med(key)
        colour = signed_class(row.get(key)) if key in ("cagr_1y", "cagr_3y", "cagr_5y", "alpha_3y") else ""
        trs += (f'<tr><th scope="row" class="text">{esc(label)}</th><td class="{colour}">'
                f'{f(row.get(key))}</td><td>{f(m) if m is not None and not isnan(m) else "–"}</td>'
                f'<td class="text meaning">{esc(meaning)}</td></tr>')
    parts.append("<h2>Key numbers</h2><div class='scroll'><table class='metrics'><thead><tr><th></th><th>This fund</th>"
                 f"<th>Category median</th><th></th></tr></thead><tbody>{trs}</tbody></table></div>")

    if not peers.empty:
        prow = ""
        for _, p in peers.iterrows():
            code = int(p["scheme_code"])
            nm = esc(p["scheme_name"])
            link = f'<a href="{code}.html">{nm}</a>' if code in has_page and code != int(row["scheme_code"]) else nm
            prow += (f"<tr><td>{int(p['category_rank'])}</td><td class='text name'>{link}</td>"
                     f"<td class='{signed_class(p['cagr_3y'])}'>{pct(p['cagr_3y'])}</td>"
                     f"<td>{pct(p['max_drawdown_5y'], 0)}</td></tr>")
        parts.append(f"<h2>Highest-scoring funds in {esc(cat)}</h2><div class='scroll'><table class='compact'><thead>"
                     "<tr><th>Rank</th><th class='text'>Fund</th><th>3 years a year</th><th>Worst fall</th></tr></thead>"
                     f"<tbody>{prow}</tbody></table></div>")
    parts.append("<p class='small muted'>Not shown yet: expense ratio, portfolio holdings and fund manager. "
                 "Check the fund's factsheet on the fund house's website for these.</p>")
    return "\n".join(parts)


def monthly_nav(nav: pd.Series, years: int = 10) -> list[list]:
    """First available NAV of each month, for the calculators: [["2021-01-01", 12.34], ...]."""
    s = nav.dropna()
    s = s.loc[s.index[-1] - pd.DateOffset(years=years):]
    m = s.groupby(s.index.to_period("M")).head(1)
    out = [[d.strftime("%Y-%m-%d"), round(float(v), 4)] for d, v in m.items()]
    if out and out[-1][0] != s.index[-1].strftime("%Y-%m-%d"):
        out.append([s.index[-1].strftime("%Y-%m-%d"), round(float(s.iloc[-1]), 4)])
    return out
