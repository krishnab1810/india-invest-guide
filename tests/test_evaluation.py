import json
from pathlib import Path

from indiainvest import evaluation as ev
from indiainvest.agents.agent import Team
from indiainvest.agents.llm import ToolCall, Turn
from indiainvest.agents.tools import REGISTRY, Source, ToolResult

from test_agents import FakeLLM  # noqa: E402  (shared fake model)

ROOT = Path(__file__).resolve().parents[1]

TOOL_OUT = [json.dumps({"data": {"last_close": 1382.6, "pe": 22.7851, "roe": 0.0912,
                                 "revenue_crore": 187449.2, "change_1y": -0.1116}, "cite_as": ["[1]"]})]


def test_grounding_accepts_formatting_variants():
    answer = ("Reliance closed at ₹1,382.6 [1]. Its P/E is 22.8 [1] and ROE 9.1% [1]. "
              "Revenue was ₹1.87 lakh crore [1], and the share fell 11.2% over a year [1].")
    g = ev.grounding(answer, TOOL_OUT)
    assert g["numbers_checked"] == 5
    assert g["grounded_ratio"] == 1.0, g


def test_grounding_flags_invented_numbers():
    g = ev.grounding("The P/E is 35.4 [1] and margins are 27% [1].", TOOL_OUT)
    assert g["grounded_ratio"] == 0.0
    assert len(g["unmatched"]) == 2


def test_grounding_ignores_years_counts_and_uncited_text():
    g = ev.grounding("In FY2026, over 3 years [1], Q2 results [1]. An uncited 99.9% claim.", TOOL_OUT)
    assert g["numbers_checked"] == 0 and g["grounded_ratio"] == 1.0


def test_grade_end_to_end_with_fake_team(monkeypatch):
    monkeypatch.setattr(REGISTRY["quote"], "func", lambda symbol: ToolResult(
        {"last_close": 1382.6, "change_1y": -0.1116}, [Source("Yahoo", "https://y")]))
    script = [Turn(tool_calls=[ToolCall("1", "quote", {"symbol": "RELIANCE"})]),
              Turn(text="## Summary\nReliance closed at ₹1,382.6 [1], down 11.2% in a year [1].\n"
                        "## Research view\nBull case: ... Bear case: ...")]
    team = Team(FakeLLM(script))
    res = team.research("Snapshot of Reliance")
    q = {"id": "t", "question": "Snapshot of Reliance",
         "expect": {"sections": ["Research view", "Bull case"], "mentions": ["Reliance"], "min_citations": 1}}
    g = ev.grade(q, res.answer, res.sources, [t[2] for t in team.tool_log], len(team.book.sources))
    assert g.passed, g.checks
    assert g.grounding["grounded_ratio"] == 1.0


def test_grade_fails_on_bad_citation_and_buy_call():
    q = {"id": "t", "question": "q", "expect": {"min_citations": 1}}
    g = ev.grade(q, "Rating: BUY. Price ₹1,382.6 [7].", "", TOOL_OUT, n_sources=2)
    assert not g.checks["no buy/sell language"][0]
    assert not g.checks["citations point to real sources"][0]
    md = ev.render([g], "now", "fake")
    assert "0 of 1 questions passed" in md


def test_question_file_is_valid():
    qs = ev.load_questions(ROOT / "evals" / "questions.json")
    assert len(qs) >= 10
    assert len({q["id"] for q in qs}) == len(qs)
    for q in qs:
        assert q["question"] and isinstance(q.get("expect", {}), dict)


def test_evaluate_script_stops_with_a_clear_message_when_no_question_matches():
    import subprocess, sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, str(root / "scripts" / "evaluate.py"), "--only", "no-such-words"],
                       capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 2 and "snapshot-reliance" in r.stderr


def test_provider_failure_is_reported_not_crashed():
    from indiainvest import evaluation as ev
    g = ev.error_grade({"id": "snapshot-reliance", "question": "Q?"}, "AI provider rejected the request (HTTP 503)")
    assert not g.passed and g.score == 0
    md = ev.render([g], "01 Dec 2026, 12:30 IST", "google / x")
    assert "snapshot-reliance" in md or "Q?" in md
    assert "0 of 1" in md
    assert ev.to_json([g])


def test_evaluate_workflow_offers_a_model_and_defaults_gemini_to_the_light_one():
    from pathlib import Path
    wf = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "evaluate.yml").read_text()
    assert "model:" in wf and "gemini-3.5-flash-lite" in wf and '--model "$MODEL"' in wf
