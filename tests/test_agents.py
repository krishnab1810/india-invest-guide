"""Agent tests with a scripted fake AI model, so no API key or network is needed."""

import json

import pandas as pd
import pytest

from indiainvest.agents import guardrail
from indiainvest.agents.agent import SourceBook, Team, load_agents, load_skills, parse_front_matter, resolve_tools
from indiainvest.agents.llm import Conversation, LLM, ToolCall, Turn, from_env
from indiainvest.agents.tools import REGISTRY, Source, ToolResult, run_tool, to_text
from indiainvest.agents.tools import compute, market, news


# ------------------------------------------------------------------ fake model
class FakeConversation(Conversation):
    def __init__(self, script, log, system, tools, user):
        self.script, self.log = script, log
        self.tool_names = [t["name"] for t in tools]
        log.append({"system": system, "user": user, "tools": self.tool_names, "results": []})

    def send(self):
        return self.script.pop(0)(self.log[-1]) if callable(self.script[0]) else self.script.pop(0)

    def add_tool_results(self, results):
        self.log[-1]["results"].extend(results)

    def add_user(self, text):
        self.log[-1]["user"] += "\n" + text


class FakeLLM(LLM):
    name, model = "fake", "fake-1"

    def __init__(self, script):
        self.script, self.log = script, []

    def conversation(self, system, tools, user):
        return FakeConversation(self.script, self.log, system, tools, user)


@pytest.fixture
def fake_quote(monkeypatch):
    def q(symbol):
        return ToolResult({"symbol": symbol, "last_close": 1500.0},
                          [Source(f"Yahoo Finance: {symbol}.NS daily prices", f"https://x/{symbol}")])
    monkeypatch.setattr(REGISTRY["quote"], "func", q)
    monkeypatch.setattr(REGISTRY["fundamentals"], "func",
                        lambda symbol: ToolResult({"pe": 20.0}, [Source("Yahoo ratios", "https://y")]))


# ------------------------------------------------------------------ tests
def test_specs_and_skills_load():
    agents = load_agents()
    assert {"lead", "equity", "macro", "quant", "risk", "funds"} <= set(agents)
    for a in agents.values():
        unknown = [t for t in resolve_tools(a.tools) if t not in REGISTRY]
        assert not unknown and resolve_tools(a.tools), a.name
    skills = load_skills()
    assert {"company-snapshot", "full-analysis", "dcf-valuation", "fund-comparison"} <= set(skills)
    for name in sum((a.skills for a in agents.values()), []):
        assert name in skills


def test_front_matter_parsing():
    meta, body = parse_front_matter("---\nname: x\ntools: [a, b_*]\nsteps: 4\n---\nHello")
    assert meta == {"name": "x", "tools": ["a", "b_*"], "steps": "4"}
    assert body == "Hello"


def test_lead_uses_tool_specialist_and_cites(fake_quote):
    script = [
        Turn(tool_calls=[ToolCall("1", "quote", {"symbol": "TCS"})]),
        Turn(tool_calls=[ToolCall("2", "ask_specialist", {"agent": "equity", "brief": "Ratios for TCS"})]),
        # specialist's own conversation
        Turn(tool_calls=[ToolCall("3", "fundamentals", {"symbol": "TCS"})]),
        Turn(text="TCS P/E is 20 [2]."),
        # back to lead
        Turn(text="## Summary\nTCS closed at ₹1,500 [1] with a P/E of 20 [2].\n\n## Research view\n..."),
    ]
    llm = FakeLLM(script)
    res = Team(llm).research("Tell me about TCS")
    assert "₹1,500 [1]" in res.answer
    assert "1. [Yahoo Finance: TCS.NS daily prices" in res.sources
    assert "2. [Yahoo ratios" in res.sources
    kinds = [e.kind for e in res.events]
    assert kinds == ["tool", "specialist", "tool"]
    # specialist got only its own tools, and no ability to brief others
    spec_log = llm.log[1]
    assert "financial_statements" in spec_log["tools"] and "ask_specialist" not in spec_log["tools"]
    assert "NEVER tell the reader to buy" in spec_log["system"]
    md = res.markdown("fake", "fake-1")
    assert md.startswith("# Tell me about TCS") and "## Sources" in md


def test_tools_outside_agent_scope_are_refused(fake_quote):
    script = [Turn(tool_calls=[ToolCall("1", "dcf", {"fcf": 1})]), Turn(text="done")]
    llm = FakeLLM(script)
    Team(llm).research("q")
    assert "not available" in llm.log[0]["results"][0][1]


def test_guardrail_triggers_rewrite(fake_quote):
    script = [Turn(text="Verdict: BUY. Target price ₹2,000."),
              Turn(text="## Research view\nValuation is above peers; bull and bear cases follow.")]
    llm = FakeLLM(script)
    res = Team(llm).research("Should I buy TCS?")
    assert res.guardrail_rewrites == 1
    assert "Research view" in res.answer and "BUY" not in res.answer
    assert "target price" in llm.log[-1]["user"].lower()


def test_step_limit_forces_answer(fake_quote):
    loop = [Turn(tool_calls=[ToolCall(str(i), "quote", {"symbol": "TCS"})]) for i in range(3)]
    llm = FakeLLM(loop + [Turn(text="final")])
    team = Team(llm, max_steps=3)
    assert team.research("q").answer == "final"
    assert "STEP LIMIT REACHED" in llm.log[0]["results"][-1][1]


@pytest.mark.parametrize("text", [
    "Recommendation: Buy", "We recommend buying the stock.", "Our target price is ₹500.",
    "Investors should accumulate on dips", "Now is a good time to buy.", "Rating - SELL",
    "Put 20% of your portfolio in it.", "keep a stop-loss at 400", "It is a strong buy.",
])
def test_guardrail_catches_calls(text):
    assert guardrail.find_violations(text)


@pytest.mark.parametrize("text", [
    "An investor who bought at the top was down 35%.", "Foreign investors were net sellers.",
    "The fund holds 40 stocks.", "Bull case: margins expand.", "buyback of shares",
    "Mutual funds bought ₹10,000 crore of equities.",
])
def test_guardrail_allows_analysis(text):
    assert not guardrail.find_violations(text)


def test_source_book_dedupes_and_renders_only_cited():
    b = SourceBook()
    assert b.add([Source("A", "u1"), Source("B", "u2")]) == [1, 2]
    assert b.add([Source("A", "u1")]) == [1]
    out = b.render("x [2]")
    assert "2. [B](u2)" in out and "A" not in out


def test_run_tool_reports_errors():
    assert "Unknown tool" in run_tool("nope", {}).error
    assert "Bad arguments" in run_tool("calculate", {"wrong": 1}).error
    text = to_text(ToolResult({"v": float("nan"), "d": pd.Timestamp("2026-01-02")}), [4])
    assert json.loads(text) == {"data": {"v": None, "d": "2026-01-02"}, "cite_as": ["[4]"]}


def test_calculator_is_safe_and_exact():
    assert compute.safe_eval("(1331/1000)**(1/3)-1") == pytest.approx(0.1)
    assert compute.safe_eval("2^10") == 1024
    with pytest.raises(ValueError):
        compute.safe_eval("__import__('os').system('ls')")


def test_dcf_matches_hand_calculation():
    out = compute.dcf_value(fcf=100, growth=0.0, years=1, terminal_growth=0.0, discount_rate=0.1,
                            net_debt=0, shares=10)
    # one year of 100 discounted + perpetuity of 100 from year 1 = 100/1.1 + 1000/1.1 = 1000
    assert out["enterprise_value"] == pytest.approx(1000)
    assert out["value_per_share"] == pytest.approx(100)
    res = compute.dcf(fcf=100, growth=0.1, terminal_growth=0.05, discount_rate=0.12, net_debt=50,
                      shares=10, current_price=150)
    lo, hi = res.data["range_value_per_share"]
    assert lo < res.data["base_case"]["value_per_share"] < hi
    with pytest.raises(ValueError):
        compute.dcf_value(100, 0.1, 5, 0.12, 0.10, 0, 1)


def test_news_rss_parsing():
    xml = """<rss><channel>
      <item><title>HDFC Bank Q2 profit rises 10% - The Economic Times</title>
        <link>https://news.example/1</link><pubDate>Tue, 14 Oct 2026 10:00:00 GMT</pubDate>
        <source url="https://economictimes.com">The Economic Times</source></item>
    </channel></rss>"""
    items = news.parse_rss(xml)
    assert items == [{"title": "HDFC Bank Q2 profit rises 10%", "publisher": "The Economic Times",
                      "published": "2026-10-14", "link": "https://news.example/1"}]


def test_news_falls_back_to_publisher_feeds(monkeypatch):
    feed = """<rss><channel><item><title>RBI keeps repo rate unchanged</title>
      <link>https://et.example/1</link><pubDate>{d}</pubDate></item>
      <item><title>Gold prices rise</title><link>https://et.example/2</link><pubDate>{d}</pubDate></item>
    </channel></rss>"""
    from email.utils import format_datetime
    from datetime import datetime, timezone
    xml = feed.format(d=format_datetime(datetime.now(timezone.utc)))

    def fake_get(url, tries=3):
        if "news.google.com" in url:
            raise RuntimeError("503 from news.google.com")
        return xml
    monkeypatch.setattr(news, "_get", fake_get)
    res = news.news_search("RBI repo rate", days=7)
    assert res.data["via"].startswith("publisher feeds")
    titles = [h["title"] for h in res.data["headlines"]]
    assert titles and all("RBI" in t for t in titles)
    assert res.sources[0].title.startswith("The Economic Times")


def test_provider_selection(monkeypatch):
    for k in ("LLM_PROVIDER", "LLM_MODEL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY",
              "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RuntimeError, match="No AI provider"):
        from_env()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    llm = from_env()
    assert llm.name == "anthropic" and llm.model == "claude-sonnet-5-5"
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    g = from_env("google")
    assert g.name == "google" and g.model == "gemini-3.5-flash-lite"
    assert "generativelanguage" in str(g.client.base_url)
    monkeypatch.setenv("OPENAI_API_KEY", "o-test")
    with pytest.raises(RuntimeError, match="LLM_MODEL"):
        from_env("openai")


def test_india_policy_file_is_valid():
    res = run_tool("india_policy", {})
    assert res.error is None
    assert 0 < res.data["rbi"]["repo_rate"] < 0.15
    assert res.sources[0].url.startswith("https://")


# ------------------------------------------------------------------ report-quality fixes (30 Nov)
def test_source_list_includes_grouped_and_ranged_citations():
    from indiainvest.agents.agent import cited_ids
    assert cited_ids("a [4, 14] b [6,11] c [3] d [20-22] e [9–10]") == {3, 4, 6, 9, 10, 11, 14, 20, 21, 22}
    assert cited_ids("no cites, a list [x], and 2026 [") == set()
    b = SourceBook()
    b.add([Source(f"S{i}", f"u{i}") for i in range(1, 7)])
    out = b.render("Growth [2, 5] and margins [3-4].")
    assert [line.split(".")[0] for line in out.splitlines()] == ["2", "3", "4", "5"]


def test_quote_says_when_price_may_not_be_a_close():
    from datetime import datetime
    from indiainvest.agents.tools.market import IST, price_note
    midday = datetime(2026, 11, 30, 13, 30, tzinfo=IST)
    assert "latest price" in price_note("2026-11-30", midday).lower()
    assert price_note("2026-11-30", datetime(2026, 11, 30, 18, 0, tzinfo=IST)).startswith("Closing price")
    assert price_note("2026-11-27", midday).startswith("Closing price")


def _peer_table(rows):
    return pd.DataFrame(rows, columns=["symbol", "sector", "industry", "company", "pe", "pb"])


def test_peers_prefer_same_industry_and_warn_when_there_are_none():
    from indiainvest.agents.tools.market import _choose_peer_basis
    banks = _peer_table([("HDFCBANK", "Financial Services", "Banks", "H", 19, 2.2),
                         ("ICICIBANK", "Financial Services", "Banks", "I", 20, 3.0),
                         ("AXISBANK", "Financial Services", "Banks", "A", 14, 1.9),
                         ("BAJFINANCE", "Financial Services", "Credit Services", "B", 30, 5.0)])
    df, basis, note = _choose_peer_basis(banks, "HDFCBANK")
    assert basis == "industry" and set(df["symbol"]) == {"HDFCBANK", "ICICIBANK", "AXISBANK"}
    assert set(df["sector"]) == {"Banks"} and "same industry" in note

    energy = _peer_table([("RELIANCE", "Energy", "Oil & Gas Refining & Marketing", "R", 22, 2.0),
                          ("ONGC", "Energy", "Oil & Gas E&P", "O", 8, 0.9),
                          ("COALINDIA", "Energy", "Thermal Coal", "C", 7, 3.0)])
    df, basis, note = _choose_peer_basis(energy, "RELIANCE")
    assert basis == "sector" and len(df) == 3 and note.startswith("WARNING") and "extra_symbols" in note


def test_prompt_rules_cover_wording_and_memory_figures():
    from indiainvest.agents.agent import COMMON_RULES
    assert '"latest price", not "closed at"' in COMMON_RULES and "from memory" in COMMON_RULES
