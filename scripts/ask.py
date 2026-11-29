"""Ask the AI research team a question about Indian stocks, mutual funds or the economy.

    python scripts/ask.py "Full analysis of HDFC Bank"
    python scripts/ask.py "Compare Parag Parikh Flexi Cap and HDFC Flexi Cap"
    python scripts/ask.py --interactive

Needs an API key in the environment, e.g. ANTHROPIC_API_KEY (see README).
The report is saved to reports/research/.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiainvest.agents.agent import Event, Team  # noqa: E402
from indiainvest.agents.llm import from_env  # noqa: E402
from indiainvest.config import REPORTS_DIR  # noqa: E402


def slug(text: str, n: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:n].rstrip("-") or "research"


def show(e: Event) -> None:
    icon = {"tool": "·", "specialist": "→", "skill": "★", "note": "!"}.get(e.kind, "-")
    print(f"  {icon} {e.who}: {e.detail[:140]}", flush=True)


def ask(question: str, provider: str | None, model: str | None, out_dir: Path) -> Path:
    llm = from_env(provider, model)
    print(f"Researching with {llm.name} / {llm.model} ...", flush=True)
    team = Team(llm, on_event=show)
    result = team.research(question)
    md = result.markdown(llm.name, llm.model)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{date.today():%Y-%m-%d}-{slug(question)}.md"
    path.write_text(md, encoding="utf-8")
    print("\n" + md)
    print(f"Saved to {path}")
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="?", help="Your research question")
    ap.add_argument("--provider", help="anthropic, openai, google, openrouter or ollama")
    ap.add_argument("--model", help="Model name for the provider")
    ap.add_argument("--interactive", action="store_true", help="Ask several questions in a row")
    ap.add_argument("--out", default=str(REPORTS_DIR / "research"))
    args = ap.parse_args()

    out = Path(args.out)
    if args.interactive:
        print("India research team. Type a question, or 'quit'.")
        while True:
            try:
                q = input("\n? ").strip()
            except EOFError:
                break
            if q.lower() in {"quit", "exit", "q"}:
                break
            if q:
                ask(q, args.provider, args.model, out)
        return 0
    if not args.question:
        ap.print_help()
        return 2
    ask(args.question, args.provider, args.model, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
