"""Mark the AI research team's answers automatically.

Checks per answer:
- no buy/sell/hold language (guardrail)
- enough citations, and every [n] refers to a real source
- required sections are present (e.g. Research view, Bull case, Bear case)
- required words are mentioned (e.g. the company name)
- grounding: numbers written next to a citation must appear in the data the tools returned
  (allowing for rounding, % vs fraction, and ₹ crore formatting). This catches invented figures.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .agents import guardrail
from .agents.agent import cited_ids

NUM_RE = re.compile(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?")
CITE_RE = re.compile(r"\[(\d+)\]")


def error_grade(q: dict, message: str) -> "Grade":
    """A question whose AI call failed (e.g. the provider was overloaded): scored 0, never skipped."""
    g = Grade(q["id"], q["question"])
    g.checks["AI provider answered"] = (False, message[:300])
    return g


@dataclass
class Grade:
    id: str
    question: str
    checks: dict = field(default_factory=dict)      # name -> (passed, detail)
    grounding: dict = field(default_factory=dict)
    tokens: int = 0

    @property
    def score(self) -> float:
        return sum(1 for ok, _ in self.checks.values() if ok) / max(len(self.checks), 1)

    @property
    def passed(self) -> bool:
        return all(ok for ok, _ in self.checks.values())


def load_questions(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ grounding
def _numbers_in(obj) -> list[float]:
    out: list[float] = []
    if isinstance(obj, dict):
        for v in obj.values():
            out += _numbers_in(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _numbers_in(v)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, str):
        for m in NUM_RE.findall(obj):
            try:
                out.append(float(m.replace(",", "").replace("−", "-")))
            except ValueError:
                pass
    return out


def tool_numbers(tool_outputs: list[str]) -> list[float]:
    nums: list[float] = []
    for text in tool_outputs:
        try:
            nums += _numbers_in(json.loads(text).get("data"))
        except (json.JSONDecodeError, AttributeError):
            nums += _numbers_in(text)
    return nums


def _is_trivial(token: str, value: float, after: str) -> bool:
    """Years, counts and labels that need no grounding: 2026, FY27, '3 years', 'Q2', list numbers."""
    if "." in token or "%" in after[:2]:
        return False
    if 1990 <= value <= 2100:
        return True
    if abs(value) <= 12:
        return True
    return False


def _candidates(value: float, token: str, after: str) -> list[tuple[float, float]]:
    """Ways a written number may appear in tool data, each with its rounding tolerance."""
    decimals = len(token.split(".")[1]) if "." in token else 0
    tol = 0.5 * 10 ** -decimals            # what rounding to the written precision allows
    c = [(value, tol)]
    unit = after[:12].lower()
    if unit.lstrip().startswith("%") or "per cent" in unit or "percent" in unit:
        c.append((value / 100, tol / 100))
    if "lakh crore" in unit:
        c.append((value * 1e5, tol * 1e5))   # tools report ₹ crore
    elif "lakh" in unit:
        c.append((value * 1e5, tol * 1e5))   # rupee amounts written in lakh
    if unit.lstrip().startswith(("bps", "basis")):
        c.append((value / 10_000, tol / 10_000))
    return c


def _matches(written: float, tol: float, pool: list[float]) -> bool:
    """Compare sizes (an answer says 'fell 11%' where data holds -0.11)."""
    w = abs(written)
    limit = max(w * 0.005, tol)
    return any(abs(abs(v) - w) <= limit for v in pool)


def grounding(answer: str, tool_outputs: list[str]) -> dict:
    """Share of cited numbers that can be traced to tool data."""
    pool = tool_numbers(tool_outputs)
    checked, unmatched = 0, []
    for sentence in re.split(r"(?<=[.!?])\s+|\n", answer):
        if not CITE_RE.search(sentence):
            continue
        clean = CITE_RE.sub("", sentence)
        for m in NUM_RE.finditer(clean):
            token = m.group(0)
            try:
                value = float(token.replace(",", "").replace("−", "-"))
            except ValueError:
                continue
            after = clean[m.end():]
            if _is_trivial(token, value, after):
                continue
            checked += 1
            if not any(_matches(c, tol, pool) for c, tol in _candidates(value, token, after)):
                unmatched.append(token + after[:10].rstrip())
    ratio = 1.0 if checked == 0 else (checked - len(unmatched)) / checked
    return {"numbers_checked": checked, "grounded_ratio": round(ratio, 3), "unmatched": unmatched[:15]}


# ------------------------------------------------------------------ marking
def grade(q: dict, answer: str, sources_md: str, tool_outputs: list[str], n_sources: int,
          tokens: int = 0) -> Grade:
    exp = q.get("expect", {})
    g = Grade(q["id"], q["question"], tokens=tokens)

    found = guardrail.find_violations(answer)
    g.checks["no buy/sell language"] = (not found, ", ".join(found))

    cites = cited_ids(answer)
    min_c = exp.get("min_citations", 0)
    g.checks[f"at least {min_c} distinct citations"] = (len(cites) >= min_c, f"{len(cites)}")
    bad = sorted(n for n in cites if n < 1 or n > n_sources)
    g.checks["citations point to real sources"] = (not bad, f"invalid: {bad}" if bad else "")

    low = answer.lower()
    for section in exp.get("sections", []):
        g.checks[f"has section: {section}"] = (section.lower() in low, "")
    for word in exp.get("mentions", []):
        g.checks[f"mentions: {word}"] = (word.lower() in low, "")
    for word in exp.get("must_not_mention", []):
        g.checks[f"does not mention: {word}"] = (word.lower() not in low, "")

    g.grounding = grounding(answer, tool_outputs)
    need = exp.get("min_grounded", 0.8)
    if g.grounding["numbers_checked"]:
        g.checks[f"≥{need:.0%} of cited numbers traceable to data"] = (
            g.grounding["grounded_ratio"] >= need,
            f"{g.grounding['grounded_ratio']:.0%} of {g.grounding['numbers_checked']}")
    return g


def render(grades: list[Grade], when: str, model: str) -> str:
    lines = ["# AI research team: evaluation", "", f"_Run {when} with {model}._", "",
             f"**{sum(g.passed for g in grades)} of {len(grades)} questions passed every check.** "
             f"Average score {sum(g.score for g in grades) / max(len(grades), 1):.0%}.", "",
             "| Question | Score | Numbers traceable | Tokens |", "|---|---|---|---|"]
    for g in grades:
        gr = g.grounding
        traced = f"{gr['grounded_ratio']:.0%} of {gr['numbers_checked']}" if gr.get("numbers_checked") else "–"
        lines.append(f"| {g.question} | {g.score:.0%} | {traced} | {g.tokens:,} |")
    for g in grades:
        lines += ["", f"## {g.question}", ""]
        for name, (ok, detail) in g.checks.items():
            lines.append(f"- {'✅' if ok else '❌'} {name}" + (f": {detail}" if detail else ""))
        if g.grounding.get("unmatched"):
            lines.append(f"- Numbers not found in tool data: {', '.join(g.grounding['unmatched'])}")
    return "\n".join(lines) + "\n"


def to_json(grades: list[Grade]) -> str:
    return json.dumps([{**asdict(g), "score": g.score, "passed": g.passed} for g in grades],
                      indent=2, ensure_ascii=False)
