"""Run the evaluation questions through the AI research team and mark the answers.

    python scripts/evaluate.py                    # all questions (needs an API key)
    python scripts/evaluate.py --only snapshot macro

Writes reports/evals/<date>.md and .json. Each question costs AI tokens; start with --only.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indiainvest import evaluation as ev  # noqa: E402
from indiainvest.agents.agent import Team  # noqa: E402
from indiainvest.agents.llm import from_env  # noqa: E402
from indiainvest.config import REPORTS_DIR  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", nargs="*", help="Question ids containing these words")
    ap.add_argument("--provider")
    ap.add_argument("--model")
    args = ap.parse_args()

    questions = ev.load_questions(ROOT / "evals" / "questions.json")
    if args.only:
        questions = [q for q in questions if any(k in q["id"] for k in args.only)]
    if not questions:
        ids = ", ".join(q["id"] for q in ev.load_questions(ROOT / "evals" / "questions.json"))
        print(f"No question matches {args.only}. Use words from these ids: {ids}", file=sys.stderr)
        return 2
    llm = from_env(args.provider, args.model)
    out = REPORTS_DIR / "evals"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(IST)

    grades = []
    for q in questions:
        print(f"→ {q['question']}", flush=True)
        team = Team(llm)
        try:
            res = team.research(q["question"])
        except RuntimeError as err:          # provider overloaded or rejected the request
            print(f"  FAILED: {err}", flush=True)
            grades.append(ev.error_grade(q, str(err)))
            continue
        (out / "answers").mkdir(exist_ok=True)
        (out / "answers" / f"{q['id']}.md").write_text(res.markdown(llm.name, llm.model), encoding="utf-8")
        g = ev.grade(q, res.answer, res.sources, [t[2] for t in team.tool_log], len(team.book.sources),
                     res.input_tokens + res.output_tokens)
        print(f"  score {g.score:.0%}", flush=True)
        grades.append(g)

    md = ev.render(grades, stamp.strftime("%d %b %Y, %H:%M IST"), f"{llm.name} / {llm.model}")
    (out / f"{stamp:%Y-%m-%d}.md").write_text(md, encoding="utf-8")
    (out / f"{stamp:%Y-%m-%d}.json").write_text(ev.to_json(grades), encoding="utf-8")
    print(md)
    return 0 if all(g.passed for g in grades) else 1


if __name__ == "__main__":
    sys.exit(main())
