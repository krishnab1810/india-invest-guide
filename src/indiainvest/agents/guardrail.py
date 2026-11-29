"""Checks that a research answer never tells the reader to buy, sell or hold.

The project's rule: give evidence, valuation, bull and bear cases, risks and what to
watch, and leave the decision to the reader.
"""

from __future__ import annotations

import re

PATTERNS = [
    r"\b(?:i|we)\s+(?:would\s+)?(?:recommend|suggest|advise)\s+(?:you\s+)?(?:to\s+)?"
    r"(?:buy|buying|sell|selling|hold|holding|accumulat\w*|exit\w*|invest\w*|book\w* profits?)",
    r"\b(?:rating|recommendation|verdict|action|call|signal)\s*[:\-–=]\s*\**\s*"
    r"(?:strong\s+)?(?:buy|sell|hold|accumulate|reduce|add|avoid|outperform|underperform)\b",
    r"\b(?:strong\s+)?(?:buy|sell|hold|accumulate)\s+(?:rating|recommendation|call|signal)\b",
    r"\b(?:you|investors?|one)\s+should\s+(?:buy|sell|exit|accumulate|book profits?|add|avoid|"
    r"invest in|stay away)",
    r"\b(?:good|great|right|ideal|bad)\s+time\s+to\s+(?:buy|sell|enter|exit|invest)",
    r"\btarget\s+price\b",
    r"\bstop[\s-]?loss\b",
    r"\b(?:put|allocate|invest)\s+\d+\s?%\s+of\s+(?:your|the)\s+(?:portfolio|money|savings)",
    r"\b(?:is\s+a|looks\s+like\s+a)\s+(?:strong\s+)?(?:buy|sell)\b",
]
_RE = re.compile("|".join(f"(?:{p})" for p in PATTERNS), re.IGNORECASE)


def find_violations(text: str) -> list[str]:
    return sorted({m.group(0).strip() for m in _RE.finditer(text or "")})


REWRITE_PROMPT = (
    "Your answer contains wording that tells the reader what to do with a security: {found}. "
    "This project never gives buy, sell or hold calls, target prices, stop-losses or allocation "
    "amounts. Rewrite the full answer keeping all the evidence and citations, and replace any call with "
    "the research view: valuation, bull case, bear case, key risks and what to watch. Do not mention "
    "that you are rewriting."
)
