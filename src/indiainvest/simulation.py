"""Simulate the research team's data work without an AI model.

Each scenario follows the tool steps a research skill prescribes, on real securities, and
checks the results: values in sensible ranges, sources attached, and numbers from different
tools agreeing with each other. This proves the data layer before any AI tokens are spent.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any, Callable

import pandas as pd

from .agents.tools import run_tool
from .agents.tools.base import _clean


class StepFailed(Exception):
    pass


@dataclass
class Step:
    tool: str
    args: dict
    ok: bool
    seconds: float
    sources: int = 0
    error: str = ""


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""
    level: str = "error"     # "error" fails the run; "warn" is reported only


@dataclass
class ScenarioResult:
    name: str
    skill: str
    description: str
    steps: list[Step] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    highlights: dict = field(default_factory=dict)
    aborted: str = ""

    @property
    def passed(self) -> bool:
        return not self.aborted and all(c.passed for c in self.checks if c.level == "error")


class Sim:
    """Context handed to each scenario: call tools, record checks and highlights."""

    def __init__(self, result: ScenarioResult):
        self.r = result

    def call(self, tool: str, **args) -> Any:
        t0 = time.time()
        res = run_tool(tool, args)
        step = Step(tool, args, res.error is None, round(time.time() - t0, 2), len(res.sources),
                    res.error or "")
        self.r.steps.append(step)
        if res.error:
            raise StepFailed(f"{tool}: {res.error}")
        if tool not in ("calculate", "dcf") and not res.sources:
            self.check(f"{tool} returns a source", False, "no source attached")
        return res.data

    def try_call(self, tool: str, **args) -> Any:
        """For optional data (e.g. news): a failure becomes a warning instead of stopping the scenario."""
        try:
            return self.call(tool, **args)
        except StepFailed as err:
            self.check(f"{tool} available", False, str(err)[:160], level="warn")
            return None

    def check(self, name: str, cond: bool, detail: str = "", level: str = "error") -> bool:
        self.r.checks.append(Check(name, bool(cond), detail, level))
        return bool(cond)

    def note(self, **kv) -> None:
        self.r.highlights.update(_clean(kv))


def _num(x) -> float | None:
    try:
        f = float(x)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def close(a, b, rel: float) -> bool:
    a, b = _num(a), _num(b)
    return a is not None and b is not None and b != 0 and abs(a / b - 1) <= rel


def _records(x) -> list[dict]:
    if isinstance(x, pd.DataFrame):
        return x.to_dict(orient="records")
    return list(x or [])


# ------------------------------------------------------------------ scenarios
def company_snapshot(s: Sim, symbol: str = "RELIANCE") -> None:
    q = s.call("quote", symbol=symbol)
    f = s.call("fundamentals", symbol=symbol)
    p = s.call("peers", symbol=symbol)
    n = s.try_call("news_search", query=f"{f.get('company') or symbol} share", days=30) or {"headlines": []}
    price = _num(q["last_close"])
    s.check("price is positive", price and price > 0, f"₹{price}")
    s.check("quote and profile prices agree (±5%)", close(q["last_close"], f.get("price"), 0.05),
            f"quote ₹{price:.1f} vs profile ₹{_num(f.get('price'))}")
    mcap, shares = _num(f.get("market_cap_crore_inr")), _num(f.get("shares_outstanding_crore"))
    s.check("market cap available", mcap is not None,
            f"₹{mcap:,.0f} cr" + (" (computed from price × shares)" if f.get("market_cap_note") else "")
            if mcap else "neither market cap nor share count supplied")
    if mcap and shares and not f.get("market_cap_note"):
        s.check("market cap ≈ price × shares (±10%)", close(mcap, price * shares, 0.10),
                f"₹{mcap:,.0f} cr vs ₹{price * shares:,.0f} cr")
    pe = _num(f.get("pe"))
    s.check("P/E is blank or positive", pe is None or pe > 0, f"P/E {pe}")
    rows = _records(p["peers"])
    s.check("peer table includes the company", any(r.get("symbol") == symbol for r in rows),
            f"{len(rows)} rows")
    s.check("news found", len(n["headlines"]) > 0, f"{len(n['headlines'])} headlines", level="warn")
    promo = _num(f.get("held_by_promoters_insiders"))
    s.check("ownership data present", promo is not None and 0 <= promo <= 1, f"{promo}", level="warn")
    s.note(price=price, pe=pe, market_cap_crore=mcap, sector=f.get("sector"), peers=len(rows),
           held_by_promoters_insiders=promo, held_by_institutions=f.get("held_by_institutions"),
           pe_vs_peers=next((r.get("pe_label") for r in rows if r.get("symbol") == symbol), None))


def full_analysis(s: Sim, symbol: str = "HDFCBANK") -> None:
    s.call("quote", symbol=symbol)
    f = s.call("fundamentals", symbol=symbol)
    inc = s.call("financial_statements", symbol=symbol, statement="income")
    qinc = s.call("financial_statements", symbol=symbol, statement="income", period="quarterly")
    bal = s.call("financial_statements", symbol=symbol, statement="balance")
    perf = s.call("performance", symbol=symbol)
    tech = s.call("technicals", symbol=symbol)
    pol = s.call("india_policy")
    mkt = s.call("market_indicators")
    s.check("at least 3 annual income statements", len(inc["periods"]) >= 3, f"{len(inc['periods'])}")
    s.check("quarterly results available", len(qinc["periods"]) >= 2, f"{len(qinc['periods'])}")
    s.check("balance sheet available", len(bal["periods"]) >= 2, f"{len(bal['periods'])}")
    latest = inc["periods"][sorted(inc["periods"])[-1]]
    ni = _num(latest.get("Net Income"))
    s.check("latest net income present", ni is not None, f"{ni}")
    s.check("statement currency stated", bool(inc.get("reporting_currency")), inc.get("reporting_currency", ""))
    beta = _num(perf.get("beta_3y"))
    s.check("beta in a plausible range (0–3)", beta is not None and 0 < beta < 3, f"{beta}")
    s.check("5-year history available", _num(perf.get("cagr_5y")) is not None, "")
    rsi = _num(tech.get("rsi_14"))
    s.check("RSI between 0 and 100", rsi is not None and 0 <= rsi <= 100, f"{rsi}")
    usd = (mkt.get("USD/INR") or {}).get("last")
    s.check("USD/INR plausible (60–130)", usd and 60 < usd < 130, f"{usd}")
    s.check("RBI repo rate plausible (2–10%)", 0.02 < pol["rbi"]["repo_rate"] < 0.10, f"{pol['rbi']['repo_rate']}")
    s.note(net_income_latest=ni, units=inc.get("units"), cagr_3y=perf.get("cagr_3y"), beta_3y=beta,
           max_drawdown_5y=perf.get("max_drawdown_5y"), rsi_14=rsi, roe=f.get("roe"), pb=f.get("pb"))


def dcf_chain(s: Sim, symbol: str = "ASIANPAINT") -> None:
    """The dcf-valuation skill end to end, with the assumptions an analyst would document."""
    f = s.call("fundamentals", symbol=symbol)
    cf = s.call("financial_statements", symbol=symbol, statement="cashflow")
    inc = s.call("financial_statements", symbol=symbol, statement="income")
    s.check("reports in INR", cf.get("reporting_currency") == "INR", cf.get("reporting_currency", ""))
    years = sorted(cf["periods"])
    fcfs = [_num(cf["periods"][y].get("Free Cash Flow")) for y in years]
    fcfs = [x for x in fcfs if x is not None]
    s.check("free cash flow history (≥3 years)", len(fcfs) >= 3, f"{fcfs}")
    if len(fcfs) < 3:
        raise StepFailed("not enough free cash flow history for a DCF")
    fcf = sum(fcfs[-3:]) / 3
    s.check("average free cash flow positive", fcf > 0, f"₹{fcf:,.0f} cr")
    revs = [(y, _num(inc["periods"][y].get("Total Revenue"))) for y in sorted(inc["periods"])]
    revs = [(y, r) for y, r in revs if r]
    s.check("revenue history (≥2 years)", len(revs) >= 2, f"{len(revs)} years with revenue")
    if len(revs) < 2:
        raise StepFailed("Yahoo returned too few years of revenue to estimate growth")
    n_years = len(revs) - 1
    cagr = s.call("calculate", expression=f"({revs[-1][1]}/{revs[0][1]})**(1/{n_years})-1")["result"]
    growth = min(max(cagr, 0.04), 0.15)
    beta = _num(f.get("beta_yahoo")) or 1.0
    cost_of_equity = 0.07 + beta * 0.065          # 10y G-sec ~7% + beta × India equity risk premium ~6.5%
    net_debt = (_num(f.get("total_debt")) or 0) - (_num(f.get("total_cash")) or 0)
    shares = _num(f.get("shares_outstanding_crore"))
    price = _num(f.get("price"))
    d = s.call("dcf", fcf=fcf, growth=growth, terminal_growth=0.05, discount_rate=cost_of_equity,
               net_debt=net_debt, shares=shares, current_price=price)
    base = d["base_case"]["value_per_share"]
    lo, hi = d["range_value_per_share"]
    s.check("DCF value per share positive", base > 0, f"₹{base:,.0f}")
    s.check("sensitivity range brackets the base case", lo <= base <= hi, f"₹{lo:,.0f}–₹{hi:,.0f}")
    s.check("terminal value under 90% of total", d["base_case"]["terminal_share_of_value"] < 0.9,
            f"{d['base_case']['terminal_share_of_value']:.0%}", level="warn")
    s.note(avg_fcf_3y_crore=fcf, revenue_cagr=cagr, growth_used=growth, beta=beta,
           cost_of_equity=cost_of_equity, net_debt_crore=net_debt, value_per_share=base,
           range=[lo, hi], price=price, price_vs_value=d.get("price_vs_base_value"))


def usd_reporter(s: Sim, symbol: str = "INFY") -> None:
    inc = s.call("financial_statements", symbol=symbol, statement="income")
    mkt = s.call("market_indicators")
    f = s.call("fundamentals", symbol=symbol)
    ccy = inc.get("reporting_currency")
    s.check("reporting currency detected", ccy in ("USD", "INR"), ccy or "")
    s.check("warning given when not INR", ccy == "INR" or "warning" in inc, inc.get("warning", "")[:60])
    revs = [_num(inc["periods"][p].get("Total Revenue")) for p in sorted(inc["periods"])]
    revs = [r for r in revs if r is not None]       # the newest column can be blank
    s.check("revenue available", bool(revs), "")
    if not revs:
        raise StepFailed("Yahoo returned no revenue figures")
    usdinr = (mkt.get("USD/INR") or {}).get("last")
    rev = revs[-1]
    if usdinr is None and ccy == "USD":
        raise StepFailed("USD/INR rate unavailable")
    rev_cr = rev * usdinr / 10 if ccy == "USD" else rev
    s.check("converted revenue is large-cap scale (> ₹10,000 cr)", rev_cr and rev_cr > 10_000, f"₹{rev_cr:,.0f} cr")
    mcap = _num(f.get("market_cap_crore_inr"))
    ps = mcap / rev_cr if mcap and rev_cr else None
    s.check("price-to-sales plausible (0.2–30)", ps and 0.2 < ps < 30, f"{ps}")
    s.note(reporting_currency=ccy, revenue_reported=rev, usd_inr=usdinr, revenue_inr_crore=rev_cr,
           market_cap_crore=mcap, price_to_sales=ps)


def fund_comparison(s: Sim, queries=("parag parikh flexi", "hdfc flexi cap")) -> None:
    from .config import MF_DIR
    profiles = []
    for q in queries:
        m = _records(s.call("fund_search", query=q)["matches"])
        if not s.check(f"fund found: {q}", len(m) > 0, f"{len(m)} matches"):
            continue
        prof = s.call("fund_profile", scheme_code=int(m[0]["scheme_code"]))
        profiles.append(prof)
        b = _num(prof.get("beta_3y"))
        s.check(f"{q}: beta plausible (0.3–1.5)", b is not None and 0.3 < b < 1.5, f"{b}")
    rank = s.call("category_ranking", category="Flexi Cap Fund", top_n=5)
    s.check("ranking returns funds", len(_records(rank["top"])) > 0, "")
    if len(profiles) == 2:
        s.check("both funds in the same category", profiles[0].get("category") == profiles[1].get("category"),
                f"{profiles[0].get('category')} / {profiles[1].get('category')}")
    rk = pd.read_csv(MF_DIR / "fund_metrics.csv") if (MF_DIR / "fund_metrics.csv").exists() else pd.DataFrame()
    for prof in profiles:
        name = prof.get("scheme_name", "")
        row = rk[rk["scheme_name"] == name] if not rk.empty else rk
        if len(row):
            diff = abs(_num(prof["cagr_3y"]) - _num(row.iloc[0]["cagr_3y"]))
            s.check(f"live profile matches nightly ranking: {name} (3Y CAGR within 1 pt)", diff < 0.01,
                    f"difference {diff * 100:.2f} pts")
    s.note(funds=[{"name": p.get("scheme_name"), "cagr_3y": p.get("cagr_3y"), "cagr_5y": p.get("cagr_5y"),
                   "sharpe_3y": p.get("sharpe_3y"), "max_drawdown_5y": p.get("max_drawdown_5y"),
                   "category_rank": p.get("category_rank")} for p in profiles])


def macro_outlook(s: Sim) -> None:
    pol = s.call("india_policy")
    mkt = s.call("market_indicators")
    gdp = s.call("economic_data", indicator="gdp_growth")
    cpi = s.call("economic_data", indicator="cpi_inflation")
    n = s.try_call("news_search", query="RBI monetary policy", days=14) or {"headlines": []}
    nm = pol["rbi"].get("next_meeting", "")
    end = nm.split(" to ")[-1] if nm else ""
    try:
        stale = date.fromisoformat(end) < date.today()
    except ValueError:
        stale = False
    s.check("RBI policy file is current (next meeting not yet passed)", not stale,
            f"next meeting {nm}; update data/macro/india_policy.json after it" if stale else nm, level="warn")
    s.check("at least 5 years of GDP data", len(gdp["values_by_year"]) >= 5, f"{len(gdp['values_by_year'])}")
    s.check("at least 5 years of CPI data", len(cpi["values_by_year"]) >= 5, f"{len(cpi['values_by_year'])}")
    for name in ("Nifty 50", "India VIX (expected volatility)", "USD/INR", "Brent crude (USD/bbl)"):
        s.check(f"market gauge present: {name}", name in mkt, "")
    s.check("RBI news found", len(n["headlines"]) > 0, f"{len(n['headlines'])}", level="warn")
    latest_gdp = sorted(gdp["values_by_year"].items())[-1] if gdp["values_by_year"] else None
    s.note(repo_rate=pol["rbi"]["repo_rate"], stance=pol["rbi"]["stance"], next_meeting=nm,
           cpi_latest=pol["inflation"]["cpi_latest"], gdp_latest_year=latest_gdp,
           india_vix=(mkt.get("India VIX (expected volatility)") or {}).get("last"),
           brent=(mkt.get("Brent crude (USD/bbl)") or {}).get("last"),
           top_headline=(n["headlines"][0]["title"] if n["headlines"] else None))


def sector_review(s: Sim, symbol: str = "HDFCBANK",
                  extras=("BANKBARODA", "PNB", "FEDERALBNK", "IDFCFIRSTB")) -> None:
    p = s.call("peers", symbol=symbol, extra_symbols=list(extras))
    rows = _records(p["peers"])
    s.check("at least 6 banks compared", len(rows) >= 6, f"{len(rows)}")
    with_pb = [r for r in rows if _num(r.get("pb"))]
    s.check("P/B available for most banks", len(with_pb) >= 0.8 * len(rows), f"{len(with_pb)}/{len(rows)}")
    s.check("sector identified", bool(p.get("sector")), p.get("sector") or "")
    s.note(sector=p.get("sector"), banks=[{"symbol": r.get("symbol"), "pb": r.get("pb"), "roe": r.get("roe"),
                                           "pb_label": r.get("pb_label")} for r in rows])


def gold_and_bonds(s: Sim) -> None:
    c = s.call("commodities")
    b = s.call("bond_yields")
    gold = c.get("Gold (₹ per 10 g)", {})
    s.check("gold price in rupees per 10 g is plausible (₹30,000–₹3,00,000)",
            gold.get("last_value") and 30_000 < gold["last_value"] < 300_000, f"₹{gold.get('last_value')}")
    etf = c.get("Nippon India Gold BeES (gold ETF)") or {}
    s.check("gold ETF has 3 years of history", _num(etf.get("cagr_3y")) is not None, "")
    if _num(gold.get("cagr_3y")) is not None and _num(etf.get("cagr_3y")) is not None:
        diff = abs(gold["cagr_3y"] - etf["cagr_3y"])
        s.check("gold ETF and international gold in ₹ agree over 3 years (within 4 pts a year)", diff < 0.04,
                f"{diff * 100:.1f} pts")
    ten = b.get("10-year government bond yield", {})
    s.check("10-year G-sec yield plausible (4–10%)", ten.get("latest") and 0.04 < ten["latest"] < 0.10,
            f"{ten.get('latest')}")
    s.check("bond data is recent (within 6 months)",
            ten.get("month") and ten["month"] >= (date.today().replace(day=1) - pd.DateOffset(months=6)).strftime("%Y-%m"),
            ten.get("month", ""), level="warn")
    debt = s.call("category_ranking", category="Liquid Fund", top_n=3)
    summ = debt.get("category_summary") or {}
    vol = summ.get("median_volatility_3y")
    s.check("liquid funds are steady (median volatility under 2%)", vol is not None and vol < 0.02, f"{vol}")
    s.note(gold_per_10g=gold.get("last_value"), gold_cagr_3y=gold.get("cagr_3y"), etf_cagr_3y=etf.get("cagr_3y"),
           gsec_10y=ten.get("latest"), gsec_month=ten.get("month"), term_spread=b.get("term_spread", {}).get("latest"),
           liquid_median_cagr_1y=summ.get("median_cagr_1y"))


SCENARIOS: list[tuple[str, str, str, Callable[[Sim], None]]] = [
    ("Company snapshot: Reliance", "company-snapshot", "Quote, profile, peers and news for one company.",
     company_snapshot),
    ("Full analysis data: HDFC Bank", "full-analysis", "Statements, performance, technicals and macro for a bank.",
     full_analysis),
    ("DCF valuation: Asian Paints", "dcf-valuation", "Free cash flow → growth → cost of equity → DCF with sensitivity.",
     dcf_chain),
    ("USD reporter: Infosys", "full-analysis", "Statements reported in USD, converted to rupees.", usd_reporter),
    ("Fund comparison: Parag Parikh vs HDFC Flexi Cap", "fund-comparison", "Search, profile and rank two funds.",
     fund_comparison),
    ("India macro outlook", "india-macro-outlook", "RBI, inflation, growth, market gauges and news.", macro_outlook),
    ("Gold, bonds and debt funds", "india-macro-outlook",
     "Gold in rupees vs gold ETFs, government bond yields, liquid funds.", gold_and_bonds),
    ("Sector review: banks", "sector-review", "Valuation and quality across Nifty and mid-cap banks.", sector_review),
]


def run_all(selected: list[str] | None = None) -> list[ScenarioResult]:
    out = []
    for name, skill, desc, fn in SCENARIOS:
        if selected and not any(k.lower() in name.lower() for k in selected):
            continue
        r = ScenarioResult(name, skill, desc)
        try:
            fn(Sim(r))
        except StepFailed as err:
            r.aborted = str(err)
        except Exception as err:  # a scenario bug should be reported, not crash the run
            r.aborted = f"{type(err).__name__}: {err}"
        out.append(r)
    return out


def render(results: list[ScenarioResult], when: str | None = None) -> str:
    when = when or datetime.now().strftime("%d %b %Y %H:%M")
    passed = sum(r.passed for r in results)
    lines = [f"# Research simulation", "",
             f"_Run {when}. Real data, no AI model: each scenario follows a research skill's data steps "
             f"and checks the results._", "",
             f"**{passed} of {len(results)} scenarios passed.**", "",
             "| Scenario | Skill | Result | Tool calls | Checks passed | Warnings |", "|---|---|---|---|---|---|"]
    for r in results:
        errs = [c for c in r.checks if c.level == "error"]
        warns = [c for c in r.checks if c.level == "warn" and not c.passed]
        status = "pass" if r.passed else "FAIL"
        lines.append(f"| {r.name} | {r.skill} | {status} | {len(r.steps)} | "
                     f"{sum(c.passed for c in errs)}/{len(errs)} | {len(warns)} |")
    for r in results:
        lines += ["", f"## {r.name}", "", r.description, ""]
        if r.aborted:
            lines.append(f"**Stopped:** {r.aborted}\n")
        for c in r.checks:
            mark = "✅" if c.passed else ("⚠️" if c.level == "warn" else "❌")
            lines.append(f"- {mark} {c.name}" + (f": {c.detail}" if c.detail else ""))
        if r.highlights:
            lines += ["", "<details><summary>Key numbers</summary>", "", "```json",
                      json.dumps(r.highlights, indent=2, ensure_ascii=False, default=str), "```", "</details>"]
        slow = [st for st in r.steps if not st.ok]
        for st in slow:
            lines.append(f"- tool error in `{st.tool}`: {st.error}")
    return "\n".join(lines) + "\n"


def to_json(results: list[ScenarioResult]) -> str:
    return json.dumps([{**asdict(r), "passed": r.passed} for r in results], indent=2, default=str,
                      ensure_ascii=False)
