"""The research team: a lead agent that uses tools, briefs specialists and follows skills."""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

from ..analytics.explain import DISCLAIMER
from ..config import ROOT
from . import guardrail
from .llm import LLM
from .tools import REGISTRY, Source, ToolResult, run_tool, to_text

AGENTS_DIR = ROOT / "agents"
SKILLS_DIR = ROOT / "skills"


# --------------------------------------------------------------------------- specs
def parse_front_matter(text: str) -> tuple[dict, str]:
    """Minimal '---' front matter: key: value, with [a, b] lists. Returns (meta, body)."""
    if not text.startswith("---"):
        return {}, text
    _, head, body = text.split("---", 2)
    meta: dict = {}
    for line in head.strip().splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k.strip()] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k.strip()] = v.strip("'\"")
    return meta, body.strip()


@dataclass
class AgentSpec:
    name: str
    label: str
    description: str
    tools: list[str]
    skills: list[str]
    steps: int
    instructions: str


def load_agents(directory: Path = AGENTS_DIR) -> dict[str, AgentSpec]:
    specs = {}
    for path in sorted(directory.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        name = meta.get("name", path.stem)
        specs[name] = AgentSpec(name=name, label=meta.get("label", name),
                                description=meta.get("description", ""),
                                tools=meta.get("tools", []) if isinstance(meta.get("tools"), list) else [],
                                skills=meta.get("skills", []) if isinstance(meta.get("skills"), list) else [],
                                steps=int(meta.get("steps", 15)), instructions=body)
    return specs


def load_skills(directory: Path = SKILLS_DIR) -> dict[str, tuple[str, str]]:
    skills = {}
    for path in sorted(directory.glob("*/SKILL.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        skills[meta.get("name", path.parent.name)] = (meta.get("description", ""), body)
    return skills


def resolve_tools(patterns: list[str]) -> list[str]:
    names = []
    for p in patterns:
        names += [n for n in REGISTRY if fnmatch.fnmatch(n, p)]
    return list(dict.fromkeys(names))


# ------------------------------------------------------------------------- sources
CITE_GROUP_RE = re.compile(r"\[(\d+(?:\s*(?:,|[-\u2013])\s*\d+)*)\]")


def cited_ids(text: str) -> set[int]:
    """Every source number cited in the text: [3], [4, 14], [4,14] and ranges like [5-7]."""
    ids: set[int] = set()
    for group in CITE_GROUP_RE.findall(text):
        for part in re.split(r"\s*,\s*", group):
            m = re.fullmatch(r"(\d+)\s*[-\u2013]\s*(\d+)", part)
            if m and 0 < int(m.group(2)) - int(m.group(1)) < 20:
                ids.update(range(int(m.group(1)), int(m.group(2)) + 1))
            elif part.isdigit():
                ids.add(int(part))
            elif m:
                ids.update((int(m.group(1)), int(m.group(2))))
    return ids


class SourceBook:
    """One numbered source list shared by the lead agent and every specialist."""

    def __init__(self):
        self.sources: list[Source] = []
        self._index: dict[tuple, int] = {}

    def add(self, sources: list[Source]) -> list[int]:
        ids = []
        for s in sources:
            key = (s.title, s.url)
            if key not in self._index:
                self.sources.append(s)
                self._index[key] = len(self.sources)
            ids.append(self._index[key])
        return ids

    def render(self, text: str) -> str:
        cited = cited_ids(text)
        lines = [f"{i}. {s.label()}" for i, s in enumerate(self.sources, 1) if i in cited]
        return "\n".join(lines)


# --------------------------------------------------------------------------- runner
@dataclass
class Event:
    kind: str          # tool, specialist, skill, note
    who: str
    detail: str


@dataclass
class Research:
    question: str
    answer: str
    sources: str
    events: list[Event] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    guardrail_rewrites: int = 0

    def markdown(self, provider: str = "", model: str = "") -> str:
        steps = "\n".join(f"- {e.who}: {e.kind} `{e.detail}`" for e in self.events) or "- (none)"
        meta = f"{provider} / {model}" if provider else ""
        return (f"# {self.question}\n\n_Researched {date.today():%d %b %Y}"
                f"{' with ' + meta if meta else ''}._\n\n> {DISCLAIMER}\n\n{self.answer}\n\n"
                f"## Sources\n\n{self.sources or '_No external sources cited._'}\n\n"
                f"<details markdown='1'><summary>How this was researched</summary>\n\n{steps}\n\n"
                f"Tokens: {self.input_tokens:,} in / {self.output_tokens:,} out.\n</details>\n")


EventHook = Callable[[Event], None]

COMMON_RULES = """
Rules that always apply:
- Today is {today}. Data comes only from your tools; never state a figure from memory. If a tool fails,
  say what is missing rather than guessing.
- Every figure in your answer must carry the citation id(s) the tool returned, like [3]. Figures you
  calculate cite the inputs' ids.
- Indian conventions: ₹, crore and lakh; financial years run April–March (FY26 = Apr 2025–Mar 2026).
- Say "latest price", not "closed at", unless the tool says the figure is a closing price.
- Describe a stock as cheap, expensive or fairly valued against peers or its own history only if a tool
  returned that comparison. If the tool warns the peers are weak, say so. No figure without a citation:
  do not add "approximate" or "historical" numbers from memory.
- Write for a reader with zero finance background: explain each ratio in one plain sentence the first
  time you use it.
- NEVER tell the reader to buy, sell, hold, accumulate, exit or avoid anything; no target prices,
  stop-losses or "how much to invest". Give the evidence and the research view; the decision is theirs.
"""


class Team:
    def __init__(self, llm: LLM, on_event: EventHook | None = None, max_steps: int = 25,
                 agents_dir: Path = AGENTS_DIR, skills_dir: Path = SKILLS_DIR):
        self.llm = llm
        self.on_event = on_event or (lambda e: None)
        self.max_steps = max_steps
        self.agents = load_agents(agents_dir)
        self.skills = load_skills(skills_dir)
        self.book = SourceBook()
        self.events: list[Event] = []
        self.tool_log: list[tuple[str, dict, str]] = []   # every tool call and what the model saw
        self.tokens = [0, 0]

    # -- helpers
    def _emit(self, kind: str, who: str, detail: str) -> None:
        e = Event(kind, who, detail)
        self.events.append(e)
        self.on_event(e)

    def _tool_schemas(self, names: list[str]) -> list[dict]:
        return [REGISTRY[n].schema() for n in names if n in REGISTRY]

    def _skill_text(self, names: list[str]) -> str:
        parts = [f"\n## Method: {n}\n{self.skills[n][1]}" for n in names if n in self.skills]
        return "\n".join(parts)

    def _loop(self, who: str, system: str, tool_names: list[str], user: str, steps: int,
              extra: dict[str, tuple[dict, Callable[[dict], str]]]) -> str:
        schemas = self._tool_schemas(tool_names) + [schema for schema, _ in extra.values()]
        conv = self.llm.conversation(system, schemas, user)
        text = ""
        for step in range(steps):
            turn = conv.send()
            self.tokens[0] += turn.input_tokens
            self.tokens[1] += turn.output_tokens
            text = turn.text
            if not turn.tool_calls:
                return text
            results = []
            for call in turn.tool_calls:
                if call.name in extra:
                    out = extra[call.name][1](call.args)
                elif call.name in tool_names:
                    self._emit("tool", who, f"{call.name}({json.dumps(call.args, ensure_ascii=False)})")
                    res: ToolResult = run_tool(call.name, call.args)
                    out = to_text(res, self.book.add(res.sources))
                    self.tool_log.append((call.name, call.args, out))
                else:
                    out = json.dumps({"error": f"Tool {call.name} is not available to you."})
                results.append((call.id, out))
            if step == steps - 1:
                # Out of steps: tell the model inside the last tool result, so message order stays valid.
                last_id, last_out = results[-1]
                results[-1] = (last_id, last_out + "\n\nSTEP LIMIT REACHED: do not call more tools. "
                               "Write your final answer now from what you have.")
            conv.add_tool_results(results)
        turn = conv.send()
        self.tokens[0] += turn.input_tokens
        self.tokens[1] += turn.output_tokens
        return turn.text or text

    # -- specialists and skills as tools for the lead agent
    def _specialist_tool(self) -> tuple[dict, Callable[[dict], str]]:
        roster = "; ".join(f"{a.name}: {a.description}" for a in self.agents.values() if a.name != "lead")
        schema = {"name": "ask_specialist",
                  "description": f"Brief a specialist agent, who researches in its own context with its "
                                 f"own tools and reports back with citations. Specialists: {roster}",
                  "parameters": {"type": "object", "properties": {
                      "agent": {"type": "string",
                                "enum": [a for a in self.agents if a != "lead"]},
                      "brief": {"type": "string", "description": "What to research, with the symbols, "
                                "scheme codes, periods and any figures they need."}},
                      "required": ["agent", "brief"]}}

        def run(args: dict) -> str:
            spec = self.agents.get(args.get("agent", ""))
            if spec is None or spec.name == "lead":
                return json.dumps({"error": "Unknown specialist."})
            self._emit("specialist", "lead", f"{spec.label}: {args.get('brief', '')[:120]}")
            system = (spec.instructions + "\n" + COMMON_RULES.format(today=date.today())
                      + self._skill_text(spec.skills))
            report = self._loop(spec.label, system, resolve_tools(spec.tools), args.get("brief", ""),
                                spec.steps, extra={})
            return json.dumps({"specialist": spec.label, "report": report})
        return schema, run

    def _skill_tool(self) -> tuple[dict, Callable[[dict], str]]:
        listing = "; ".join(f"{n}: {d}" for n, (d, _) in self.skills.items())
        schema = {"name": "load_skill",
                  "description": f"Load the written method for a known kind of research, then follow it. "
                                 f"Skills: {listing}",
                  "parameters": {"type": "object", "properties": {
                      "name": {"type": "string", "enum": list(self.skills)}}, "required": ["name"]}}

        def run(args: dict) -> str:
            name = args.get("name", "")
            if name not in self.skills:
                return json.dumps({"error": "Unknown skill."})
            self._emit("skill", "lead", name)
            return json.dumps({"skill": name, "method": self.skills[name][1]})
        return schema, run

    # -- public
    def research(self, question: str) -> Research:
        lead = self.agents["lead"]
        system = lead.instructions + "\n" + COMMON_RULES.format(today=date.today())
        extra = {"ask_specialist": self._specialist_tool(), "load_skill": self._skill_tool()}
        answer = self._loop("lead", system, resolve_tools(lead.tools), question, self.max_steps, extra)

        rewrites = 0
        found = guardrail.find_violations(answer)
        if found:
            rewrites = 1
            self._emit("note", "guardrail", f"rewrite requested: {found}")
            conv = self.llm.conversation(
                system, [], "Here is a draft research answer:\n\n" + answer + "\n\n---\n\n"
                + guardrail.REWRITE_PROMPT.format(found=", ".join(found)))
            turn = conv.send()
            self.tokens[0] += turn.input_tokens
            self.tokens[1] += turn.output_tokens
            if turn.text:
                answer = turn.text
            if guardrail.find_violations(answer):
                answer = ("_Note: some wording below was flagged by the automatic check for "
                          "buy/sell language. Read it as analysis, not advice._\n\n" + answer)
        return Research(question, answer, self.book.render(answer), self.events,
                        self.tokens[0], self.tokens[1], rewrites)
