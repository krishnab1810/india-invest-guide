"""Number and date formatting shared by every page (Indian conventions)."""

from __future__ import annotations

import html
import math
import re
from datetime import datetime

def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def pct(x, digits=1, signed=False) -> str:
    if isnan(x):
        return "–"
    s = f"{x * 100:+.{digits}f}%" if signed else f"{x * 100:.{digits}f}%"
    return s.replace("-", "−")


def pts(x) -> str:
    """Change in a rate, in percentage points."""
    return "–" if isnan(x) else f"{x * 100:+.2f} points".replace("-", "−")


def num(x, digits=2) -> str:
    return "–" if isnan(x) else f"{x:,.{digits}f}".replace("-", "−")


def indian(n: float) -> str:
    """12345678 -> 1,23,45,678 (Indian digit grouping)."""
    s = f"{abs(int(round(n)))}"
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = f"{head},{tail}"
    return ("−" if n < 0 else "") + s


def lakh(rupees: float) -> str:
    return f"₹{rupees / 1e5:.2f} lakh"


def crore(rupees) -> str:
    return "–" if isnan(rupees) else f"₹{indian(rupees / 1e7)} cr"


def nice_date(s: str) -> str:
    """'2026-10-07' -> '7 Oct 2026'; '2026-08' -> 'Aug 2026'; '2026-12-02 to 2026-12-04' -> '2–4 Dec 2026'."""
    s = (s or "").strip()
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})", s)
    if m:
        a, b = (datetime.strptime(x, "%Y-%m-%d") for x in m.groups())
        if (a.year, a.month) == (b.year, b.month):
            return f"{a.day}–{b.day} {b:%b %Y}"
        return f"{nice_date(m.group(1))} – {nice_date(m.group(2))}"
    for fmt, out in (("%Y-%m-%d", "{d.day} {d:%b %Y}"), ("%Y-%m", "{d:%b %Y}")):
        try:
            d = datetime.strptime(s, fmt)
            return out.format(d=d)
        except ValueError:
            pass
    return s


def signed_class(x) -> str:
    return "" if isnan(x) else ("pos" if x > 0 else "neg" if x < 0 else "")


def td(value, text=None, cls="", raw=None) -> str:
    v = "" if isnan(raw if raw is not None else value) else (raw if raw is not None else value)
    shown = text if text is not None else esc(value)
    return f'<td class="{cls}" data-v="{esc(v)}">{shown}</td>'


def td_pct(x, signed_color=True, digits=1) -> str:
    return td(x, pct(x, digits), signed_class(x) if signed_color else "")


