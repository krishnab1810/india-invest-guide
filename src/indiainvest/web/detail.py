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
def price_points(s: pd.Series) -> list[list]:
    """Closing prices for the interactive chart: daily for the last 13 months, weekly before that."""
    s = s.dropna()
    if s.empty:
        return []
    s.index = pd.to_datetime(s.index)
    cut = s.index[-1] - pd.DateOffset(months=13)
    older = s.loc[s.index < cut].resample("W-FRI").last().dropna()
    both = pd.concat([older, s.loc[s.index >= cut]])
    return [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in both.items()]


def calendar_returns(s: pd.Series, years: int = 6) -> dict[str, float]:
    """Price change in each calendar year (last close of the year against the year before);
    the latest year is labelled 'YYYY so far'."""
    s = s.dropna()
    if s.empty:
        return {}
    s.index = pd.to_datetime(s.index)
    ends = s.groupby(s.index.year).last()
    out = {}
    for y in ends.index[1:]:
        label = f"{y} so far" if y == s.index[-1].year and s.index[-1].month < 12 else str(y)
        out[label] = float(ends[y] / ends[y - 1] - 1) if (y - 1) in ends.index else None
    out = {k: v for k, v in out.items() if v is not None}
    return dict(list(out.items())[-years:])


def watch_button(key: str) -> str:
    return (f'<button type="button" class="watch" data-watch="{esc(key)}" aria-pressed="false">'
            '<span class="ico" aria-hidden="true">☆</span> <span class="lbl">Add to my list</span></button>')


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
             watch_button(f"s:{sym}"),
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
    after_summary = len(parts)
    if fund is not None:
        parts.append(range_52w(stock.get("last_value"), fund.get("low_52w"), fund.get("high_52w")))

    # Price chart vs Nifty
    if ticker in prices:
        s = weekly(prices[ticker])
        n = weekly(prices["^NSEI"]) if "^NSEI" in prices else None
        parts.append("<h2>Share price</h2>")
        static = line_chart({name: s, "Nifty 50": n}, label=f"{name} share price compared with the Nifty 50",
                            rebase=True, note="Both start at 100 five years ago, so the lines show growth, "
                                              "not price. Weekly closing prices, dividend-adjusted.")
        parts.append(f'<div class="pricechart" data-src="../data/prices/{esc(sym)}.json" '
                     f'data-bench="../data/prices/NIFTY50.json" data-name="{esc(name)}">{static}</div>'
                     '<p class="small muted">Dividend-adjusted closing prices. Pick a range, tick the box to '
                     'compare with the Nifty 50, and move over the chart to read any date. '
                     f'<a href="../compare.html?items=s:{esc(sym)}">Compare with another stock or fund</a>.</p>')
        years = calendar_returns(prices[ticker])
        if len(years) >= 2:
            nyears = calendar_returns(prices["^NSEI"]) if "^NSEI" in prices else {}
            labels = list(years)
            parts.append("<h2>Year by year</h2>")
            parts.append(bar_chart(labels, {name: [round(years[y] * 100, 1) for y in labels],
                                            "Nifty 50": [round(nyears[y] * 100, 1) if y in nyears else None
                                                         for y in labels]},
                                   label=f"{name} price change each calendar year compared with the Nifty 50",
                                   unit="%", note="Price change in each calendar year, in %; the latest year "
                                                  "is the year so far. Good and bad years both happen."))
        parts.append(sip_section(prices[ticker], prices["^NSEI"] if "^NSEI" in prices else None, name,
                                 "Nifty 50"))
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

    st_all = statements.get(sym) or {}
    if ticker in prices:
        parts.append(valuation_history(st_all, prices[ticker], fund, name))
    parts.append(dividends_section(st_all, fund, name))
    parts.append(peers_table(sym, peers, has_page or set(), peer_group or sector))

    # Financials and what stands out
    st = statements.get(sym) or {}
    parts.extend(financials(st, name, sector))
    notes = standouts(stock, fund, st, nifty_row, sector)
    if notes:
        # Shown near the top, right after the summary panel.
        parts.insert(after_summary, notes)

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
    parts.append('<script src="../stockchart.js" defer></script>')
    return "\n".join(p for p in parts if p)


# ------------------------------------------------------------------ funds
def fund_page(row: pd.Series, nav: pd.Series | None, bench: pd.Series | None, bench_name: str,
              cat_row: pd.Series | None, peers: pd.DataFrame, has_page: set) -> str:
    name, group, cat = row["scheme_name"], row.get("asset_group", ""), row["category"]
    house = str(row["fund_house"]).replace(" Mutual Fund", "")
    rank, n = row.get("category_rank"), row.get("funds_in_category")
    parts = [f'<p class="crumbs"><a href="../funds.html">Mutual funds</a></p>',
             f"<h1>{esc(name)}</h1>",
             watch_button(f"f:{int(row['scheme_code'])}"),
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
    ter, ter_med = row.get("ter_direct"), row.get("ter_cat_median")
    if ter is not None and not isnan(ter):
        rel = ""
        if ter_med is not None and not isnan(ter_med):
            rel = (" — about the category median" if abs(ter - ter_med) < 0.0005 else
                   f", {'below' if ter < ter_med else 'above'} the category median of {pct(ter_med, 2)}")
        lines.append(f"It costs {pct(ter, 2)} a year (direct plan){rel}.")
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
                     f'with real past NAVs, or <a href="../compare.html?items=f:{int(row["scheme_code"])}">compare it '
                     "with another fund or stock</a>.</p>")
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

    if nav is not None and not nav.empty:
        parts.append(sip_section(nav, bench if group == "Equity" else None, name, "Nifty 50 index fund",
                                 calc_link=f'<a href="../calculators.html?fund={int(row["scheme_code"])}">Try your '
                                           "own amount and dates</a>."))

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
    parts.append(costs_section(row))
    parts.append("<p class='small muted'>Not shown yet: portfolio holdings and fund manager. "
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


# ------------------------------------------------------------------ financials
LENDERS = ("Financial Services",)        # banks, NBFCs, insurers: debt and cash flow mean something else


def _series(annual: dict, periods: list[str], key: str) -> list[float | None]:
    out = []
    for p in periods:
        v = annual[p].get(key)
        out.append(None if v is None or isnan(v) else float(v))
    return out


def _ratio(a, b):
    return None if a is None or b is None or b == 0 else a / b


def financials(st: dict, name: str, sector: str) -> list[str]:
    annual = st.get("annual") or {}
    if not annual:
        return []
    cur = st.get("currency", "INR")
    unit = "₹ crore" if cur == "INR" else f"{cur} crore"
    lakh_note = (f"In {unit}; L = lakh (1L crore = ₹1 lakh crore)." if cur == "INR"
                 else f"Reported in {cur}, in crore (10 million) {cur}; L = lakh.")
    periods = sorted(annual)[-4:]
    fy = [_fy(p) for p in periods]
    rev, prof = _series(annual, periods, "revenue"), _series(annual, periods, "net_income")
    op = _series(annual, periods, "operating_income")
    out = ["<h2>Revenue and profit</h2>",
           bar_chart(fy, {"Revenue": rev, "Net profit": prof}, label=f"{name} yearly revenue and net profit ({unit})",
                     unit=f" {unit}", note=lakh_note)]
    g_rev = _growth(rev[-1], rev[0], len(periods) - 1)
    g_prof = _growth(prof[-1], prof[0], len(periods) - 1)
    bits = []
    if g_rev is not None:
        bits.append(f"revenue grew {pct(g_rev)} a year")
    if g_prof is not None:
        bits.append(f"net profit {pct(g_prof)} a year")
    if bits:
        out.append(f"<p>From {_fy(periods[0])} to {_fy(periods[-1])}, {' and '.join(bits)}.</p>")

    # Margins
    opm = [_ratio(o, r) for o, r in zip(op, rev)]
    npm = [_ratio(n, r) for n, r in zip(prof, rev)]
    if sum(v is not None for v in npm) >= 2:
        series = {"Net margin": [round(v * 100, 1) if v is not None else None for v in npm]}
        if sector not in LENDERS and sum(v is not None for v in opm) >= 2:
            series = {"Operating margin": [round(v * 100, 1) if v is not None else None for v in opm], **series}
        out += ["<h3>Profit margins</h3>",
                bar_chart(fy, series, label=f"{name} profit margins by year (%)", unit="%",
                          note="Profit as a share of revenue, in %. " + (
                              "Operating margin is profit from the business before interest and tax; net margin "
                              "is what is left for shareholders." if "Operating margin" in series
                              else "Net margin is what is left for shareholders."))]

    # EPS
    eps = _series(annual, periods, "eps")
    if sum(v is not None for v in eps) >= 2:
        out += ["<h3>Earnings per share</h3>",
                bar_chart(fy, {"EPS": eps}, label=f"{name} earnings per share by year",
                          unit=f" {'₹' if cur == 'INR' else cur}",
                          note=f"Net profit divided by the number of shares, in {'₹' if cur == 'INR' else cur}. "
                               "Share price divided by EPS gives the P/E.")]

    # Quarterly
    q = st.get("quarterly") or {}
    if len(q) >= 2:
        qp = sorted(q)[-5:]
        ql = [pd.Timestamp(p).strftime("%b %y") for p in qp]
        qrev, qprof = _series(q, qp, "revenue"), _series(q, qp, "net_income")
        series = {k: v for k, v in (("Revenue", qrev), ("Net profit", qprof)) if any(x is not None for x in v)}
        if series:
            out += ["<h3>Latest quarters</h3>",
                    bar_chart(ql, series, label=f"{name} quarterly revenue and net profit ({unit})", unit=f" {unit}",
                              note=f"Three-month results, in {unit}. Many businesses are seasonal, so compare a "
                                   "quarter with the same quarter a year earlier.")]
        qrows = "".join(f"<tr><td class='text'>{pd.Timestamp(p):%b %Y}</td><td>{indian(q[p]['revenue']) if q[p].get('revenue') else '–'}</td>"
                        f"<td>{indian(q[p]['net_income']) if q[p].get('net_income') else '–'}</td>"
                        f"<td>{num(q[p].get('eps'))}</td></tr>" for p in reversed(qp))
        out.append(f"<div class='scroll'><table class='compact'><thead><tr><th class='text'>Quarter ended</th>"
                   f"<th>Revenue ({unit})</th><th>Net profit ({unit})</th><th>EPS</th></tr></thead><tbody>{qrows}</tbody></table></div>")

    # Cash flow and debt (not meaningful the same way for lenders)
    if sector in LENDERS:
        if any(annual[p].get("operating_cash_flow") is not None for p in periods):
            out.append("<p class='small muted'>Cash flow and debt charts are left out for banks, lenders and "
                       "insurers: borrowing and lending is their business, so these numbers don't mean what they "
                       "do for other companies.</p>")
        return out
    ocf, capex, fcf = (_series(annual, periods, k) for k in ("operating_cash_flow", "capex", "free_cash_flow"))
    if sum(v is not None for v in ocf) >= 2:
        out += ["<h2>Cash flow</h2>",
                bar_chart(fy, {"Cash from operations": ocf,
                               "Spent on assets (capex)": [abs(v) if v is not None else None for v in capex],
                               "Free cash flow": fcf},
                          label=f"{name} cash from operations, capital spending and free cash flow ({unit})",
                          unit=f" {unit}", note=f"{lakh_note} Free cash flow is the cash from running the business "
                                                "minus what was spent on factories, equipment and other assets.")]
        conv = [_ratio(o, n) for o, n in zip(ocf, prof)]
        good = [c for c in conv if c is not None]
        if good:
            avg = sum(good) / len(good)
            out.append(f"<p>Over these years, cash from operations averaged {num(avg, 1)}× net profit. "
                       "Around 1× or more means reported profit has been turning into actual cash.</p>")
    debt, cash, eq = (_series(annual, periods, k) for k in ("total_debt", "cash", "equity"))
    if sum(v is not None for v in debt) >= 2:
        out += ["<h2>Debt and cash</h2>",
                bar_chart(fy, {"Total debt": debt, "Cash": cash},
                          label=f"{name} total debt and cash at each year end ({unit})", unit=f" {unit}",
                          note=f"{lakh_note} Year-end balances. Debt includes lease liabilities where reported.")]
        if debt[-1] is not None and cash[-1] is not None:
            net = debt[-1] - cash[-1]
            de = _ratio(debt[-1], eq[-1])
            line = (f"At the end of {fy[-1]} it had more cash than debt (net cash of {indian(-net)} {unit})."
                    if net < 0 else f"At the end of {fy[-1]}, debt exceeded cash by {indian(net)} {unit}.")
            if de is not None:
                line += f" Debt was {num(de)}× shareholders' equity."
            out.append(f"<p>{line}</p>")
    return out


def standouts(stock: pd.Series, fund: pd.Series | None, st: dict, nifty_row: pd.Series | None, sector: str) -> str:
    """Plain facts that stand out, in two lists. Describes the numbers only; no view on owning the share."""
    good, check = [], []
    f = fund if fund is not None else pd.Series(dtype=object)
    roe, roe_med = f.get("roe"), f.get("roe_sector_median")
    if not isnan(roe) and roe >= 0.15:
        good.append(f"Return on equity of {pct(roe)}" + (f", above its sector's {pct(roe_med)}" if not isnan(roe_med)
                                                         and roe > roe_med else "") + ".")
    c3, n3 = stock.get("cagr_3y"), (nifty_row.get("cagr_3y") if nifty_row is not None else None)
    if not isnan(c3) and not isnan(n3):
        if c3 > n3:
            good.append(f"Share price grew {pct(c3)} a year over three years, ahead of the Nifty 50's {pct(n3)}.")
        elif c3 < n3 - 0.05:
            check.append(f"Share price grew {pct(c3)} a year over three years, behind the Nifty 50's {pct(n3)}.")
    annual = st.get("annual") or {}
    periods = sorted(annual)[-4:]
    rev = _series(annual, periods, "revenue") if periods else []
    prof = _series(annual, periods, "net_income") if periods else []
    g = _growth(rev[-1], rev[0], len(rev) - 1) if len(rev) >= 3 else None
    if g is not None and g >= 0.10:
        good.append(f"Revenue grew {pct(g)} a year from {_fy(periods[0])} to {_fy(periods[-1])}.")
    if len(prof) >= 3 and all(p is not None for p in prof):
        if all(b > a for a, b in zip(prof, prof[1:])):
            good.append(f"Net profit rose every year from {_fy(periods[0])} to {_fy(periods[-1])}.")
        elif prof[-1] < prof[-2]:
            check.append(f"Net profit fell in {_fy(periods[-1])}, from {indian(prof[-2])} to {indian(prof[-1])} crore.")
        if prof[-1] < 0:
            check.append(f"It made a loss in {_fy(periods[-1])}.")
    if sector not in LENDERS and periods:
        fcf = [v for v in _series(annual, periods, "free_cash_flow") if v is not None]
        if len(fcf) >= 3 and all(v > 0 for v in fcf):
            good.append("Free cash flow was positive in every year shown.")
        elif len(fcf) >= 3 and sum(v < 0 for v in fcf) >= 2:
            check.append(f"Free cash flow was negative in {sum(v < 0 for v in fcf)} of the last {len(fcf)} years.")
        last = annual[periods[-1]]
        d, c = last.get("total_debt"), last.get("cash")
        if d is not None and c is not None and c > d:
            good.append("It holds more cash than debt.")
        de = f.get("debt_to_equity")
        if not isnan(de) and de > 1:                      # stored as a ratio (Yahoo's % / 100)
            check.append(f"Debt is {num(de)}× shareholders' equity, which is high for a non-financial company.")
    pe, pe_med = f.get("pe"), f.get("pe_sector_median")
    if not isnan(pe) and not isnan(pe_med) and pe_med > 0 and pe > 1.5 * pe_med:
        check.append(f"P/E of {num(pe, 1)} is well above its sector median of {num(pe_med, 1)}: "
                     "the price already assumes faster growth than its peers.")
    dd = stock.get("max_drawdown_5y")
    if not isnan(dd) and dd < -0.5:
        check.append(f"It has fallen {pct(abs(dd), 0)} from a peak in the last five years.")
    vol = stock.get("volatility_3y")
    if not isnan(vol) and vol > 0.45:
        check.append(f"Price swings are large: volatility of {pct(vol)} a year.")
    if not good and not check:
        return ""
    lst = lambda items: "".join(f"<li>{esc(i)}</li>" for i in items)
    cols = ""
    if good:
        cols += f'<div class="so-col so-good"><h3>Strong points in the numbers</h3><ul>{lst(good)}</ul></div>'
    if check:
        cols += f'<div class="so-col so-check"><h3>Points to look into</h3><ul>{lst(check)}</ul></div>'
    return (f'<h2>What stands out</h2><div class="standouts">{cols}</div>'
            '<p class="small muted">Picked automatically from the numbers on this page. They describe the past and '
            'are not a view on whether to own the share.</p>')


# ------------------------------------------------------------------ SIP returns
def xirr(flows: list[tuple[pd.Timestamp, float]]) -> float | None:
    """Yearly rate that makes the dated cash flows sum to zero (money in negative, out positive)."""
    if len(flows) < 2:
        return None
    t0 = flows[0][0]
    yrs = [(d - t0).days / 365.0 for d, _ in flows]
    amts = [a for _, a in flows]

    def npv(r):
        return sum(a / (1 + r) ** y for a, y in zip(amts, yrs))

    lo, hi = -0.99, 10.0
    if npv(lo) * npv(hi) > 0:
        return None
    for _ in range(200):                      # bisection: slow but never diverges
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def sip_result(prices: pd.Series, years: int, monthly: float = 5000.0) -> dict | None:
    """A monthly SIP on the first trading day of each month for `years` years, valued at the last price."""
    s = prices.dropna()
    if s.empty:
        return None
    s.index = pd.to_datetime(s.index)
    end = s.index[-1]
    start = end - pd.DateOffset(years=years)
    if s.index[0] > start + pd.Timedelta(days=10):
        return None                                    # not enough history
    window = s.loc[s.index > start]
    buys = window.groupby(window.index.to_period("M")).head(1)
    buys = buys.loc[buys.index < end]
    if len(buys) < years * 12 - 1:
        return None
    buys = buys.iloc[-years * 12:]                      # exactly 12 instalments a year
    units = sum(monthly / float(v) for v in buys.values)
    invested = monthly * len(buys)
    value = units * float(s.iloc[-1])
    flows = [(d, -monthly) for d in buys.index] + [(end, value)]
    return {"years": years, "months": len(buys), "invested": invested, "value": value, "xirr": xirr(flows)}


def sip_section(series: pd.Series, bench: pd.Series | None, name: str, bench_name: str, monthly: float = 5000.0,
                calc_link: str = "") -> str:
    rows = ""
    for y in (1, 3, 5):
        r = sip_result(series, y, monthly)
        if r is None:
            continue
        b = sip_result(bench, y, monthly) if bench is not None else None
        bcell = (f"<td>{lakh(b['value'])}</td><td class='{signed_class(b['xirr'])}'>{pct(b['xirr'])}</td>"
                 if b and b["xirr"] is not None else "<td>–</td><td>–</td>") if bench is not None else ""
        rows += (f"<tr><td class='text'>{y} year{'s' if y > 1 else ''}</td><td>{lakh(r['invested'])}</td>"
                 f"<td>{lakh(r['value'])}</td><td class='{signed_class(r['xirr'])}'>{pct(r['xirr'])}</td>{bcell}</tr>")
    if not rows:
        return ""
    bhead = f"<th>{esc(bench_name)}: became</th><th>{esc(bench_name)}: a year</th>" if bench is not None else ""
    return (f"<h2>₹{monthly:,.0f} a month (SIP)</h2>"
            f"<p>What a monthly SIP of ₹{monthly:,.0f} in {esc(name)} would have become, investing on the first "
            "trading day of each month and valued at the latest price.</p>"
            "<div class='scroll'><table class='compact sip'><thead><tr><th class='text'>For the last</th>"
            f"<th>You put in</th><th>It became</th><th>Return a year (XIRR)</th>{bhead}</tr></thead>"
            f"<tbody>{rows}</tbody></table></div>"
            "<p class='small muted'>XIRR is the yearly return that accounts for each instalment going in on a "
            f"different date. Before tax; past results only.{(' ' + calc_link) if calc_link else ''}</p>")


# ------------------------------------------------------------------ valuation history and dividends
def pe_history(st: dict, prices: pd.Series) -> list[tuple[str, float]]:
    """Trailing P/E at each financial year end: market value then / that year's net profit.
    Only for rupee reporters with a share count; loss years are skipped."""
    if st.get("currency", "INR") != "INR":
        return []
    annual = st.get("annual") or {}
    s = prices.dropna()
    if s.empty:
        return []
    s.index = pd.to_datetime(s.index)
    out = []
    for p in sorted(annual):
        row = annual[p]
        ni, sh = row.get("net_income"), row.get("shares")
        d = pd.Timestamp(p)
        if not ni or not sh or ni <= 0 or d < s.index[0]:
            continue
        price = float(s.loc[:d].iloc[-1])
        out.append((_fy(p), price * sh / (ni * 1e7)))
    return out


def valuation_history(st: dict, prices: pd.Series, fund: pd.Series | None, name: str) -> str:
    hist = pe_history(st, prices)
    pe_now = fund.get("pe") if fund is not None else None
    if len(hist) < 2:
        return ""
    labels = [h[0] for h in hist]
    vals = [round(h[1], 1) for h in hist]
    if pe_now is not None and not isnan(pe_now):
        labels.append("Now")
        vals.append(round(float(pe_now), 1))
    avg = sum(h[1] for h in hist) / len(hist)
    line = ""
    if pe_now is not None and not isnan(pe_now):
        rel = ("higher than" if pe_now > avg * 1.1 else "lower than" if pe_now < avg * 0.9 else "close to")
        line = (f"<p>Today's P/E of {num(pe_now, 1)} is {rel} its average of {num(avg, 1)} at the last "
                f"{len(hist)} year-ends. A P/E above its own history means the market is paying more for each "
                "rupee of profit than it used to: it may expect faster growth, or the share may simply cost more.</p>")
    return ("<h2>P/E over time</h2>"
            + bar_chart(labels, {"P/E": vals}, label=f"{name} price-to-earnings ratio at each financial year end",
                        note="Share price at each year end divided by that year's earnings per share. 'Now' uses "
                             "today's price and the latest yearly profit. Prices are dividend-adjusted, so older "
                             "P/Es read slightly low.")
            + line)


def dividends_section(st: dict, fund: pd.Series | None, name: str) -> str:
    div = st.get("dividends") or {}
    if len(div) < 2:
        return ""
    years = sorted(div)[-7:]
    vals = [div[y] for y in years]
    labels = [f"{y} so far" if y == str(pd.Timestamp.today().year) else y for y in years]
    dy = fund.get("dividend_yield") if fund is not None else None
    full = [v for y, v in zip(years, vals) if y != str(pd.Timestamp.today().year)]
    paid_every = len(full) >= 3 and all(v > 0 for v in full)
    bits = []
    if dy is not None and not isnan(dy):
        bits.append(f"At today's price, the last year's dividends are a yield of {pct(dy, 2)}.")
    if paid_every:
        bits.append(f"It paid a dividend in every year from {years[0]} to {full and years[len(full) - 1]}.")
    return ("<h2>Dividends</h2>"
            + bar_chart(labels, {"Dividend per share": vals}, label=f"{name} dividends per share by calendar year (₹)",
                        unit=" ₹", note="Total dividends per share paid in each calendar year, in ₹, by payment "
                                        "date. Special one-off dividends are included.")
            + (f"<p>{' '.join(bits)}</p>" if bits else ""))


# ------------------------------------------------------------------ fund costs
def cost_drag(ter: float, years: int = 10, gross: float = 0.12, amount: float = 1e5) -> float:
    """Rupees a yearly cost takes out of `amount` over `years`, against the same growth with no cost."""
    return amount * ((1 + gross) ** years - (1 + gross - ter) ** years)


def rupees(v: float) -> str:
    return "₹" + indian(round(v, -2))


def costs_section(row: pd.Series) -> str:
    d, g, med = row.get("ter_direct"), row.get("ter_regular"), row.get("ter_cat_median")
    if d is None or isnan(d):
        return ""
    facts = f"<dt>Direct plan (this page)</dt><dd>{pct(d, 2)} a year</dd>"
    if g is not None and not isnan(g):
        facts += f"<dt>Regular plan, same fund</dt><dd>{pct(g, 2)} a year</dd>"
    if med is not None and not isnan(med):
        facts += f"<dt>Median direct plan in the category</dt><dd>{pct(med, 2)} a year</dd>"
    text = (f"On ₹1 lakh growing 12% a year before costs, a {pct(d, 2)} yearly cost adds up to about "
            f"{rupees(cost_drag(d))} over 10 years.")
    if g is not None and not isnan(g) and g > d:
        text += (f" At the regular plan's {pct(g, 2)} it would be about {rupees(cost_drag(g))}: the difference "
                 "pays the distributor.")
    return (f"<h2>What it costs</h2><div class='panel'><dl class='facts'>{facts}</dl>"
            f"<p>{text}</p><p class='small muted'>Total expense ratio as published by AMFI, including GST. It is "
            "taken out of the NAV every day, so every return on this page is already after costs. The 12% is an "
            "illustration, not a forecast.</p></div>")
