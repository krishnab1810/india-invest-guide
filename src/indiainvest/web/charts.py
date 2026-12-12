"""Small, dependency-free SVG charts for the static website.

Line charts for prices and NAVs (optionally rebased to 100) and grouped bar charts for yearly
figures. Colours come from CSS classes so they follow the site's palette.
"""

from __future__ import annotations

import html
import math
from datetime import datetime

import pandas as pd

SERIES_CLASSES = ["s1", "s2", "s3", "s4"]   # lavender, marigold, ink-soft, gain-green (see style.css)


def weekly(s: pd.Series, years: float | None = 5) -> pd.Series:
    s = s.dropna()
    if s.empty:
        return s
    s.index = pd.to_datetime(s.index)
    if years:
        s = s.loc[s.index[-1] - pd.DateOffset(months=int(years * 12)):]
    w = s.resample("W-FRI").last().dropna()
    if not w.empty and w.index[-1] < s.index[-1]:
        w.loc[s.index[-1]] = s.iloc[-1]        # always end on the latest value
    return w


def nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / max(n - 1, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=raw)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.001:
        ticks.append(round(v, 10))
        v += step
    if ticks[-1] < hi:
        ticks.append(ticks[-1] + step)
    return ticks


def fmt_value(v: float, kind: str) -> str:
    if kind == "pct":
        return f"{v * 100:.1f}%".replace("-0.0%", "0.0%")
    if kind == "rupee":
        if abs(v) >= 1e5:
            return f"₹{v / 1e5:.2f}L"
        return f"₹{v:,.0f}"
    if kind == "index":
        return f"{v:,.0f}"
    return f"{v:,.2f}"


def line_chart(series: dict[str, pd.Series], *, label: str, kind: str = "index", rebase: bool = False,
               width: int = 720, height: int = 280, note: str = "") -> str:
    """Line chart as inline SVG. `kind` sets the axis format: index, rupee, pct or plain."""
    data = {k: v.dropna() for k, v in series.items() if v is not None and not v.dropna().empty}
    if not data:
        return ""
    if rebase:
        start = max(s.index[0] for s in data.values())
        data = {k: (s.loc[start:] / s.loc[start:].iloc[0] * 100) for k, s in data.items()}
        data = {k: s for k, s in data.items() if len(s) > 1}
        if not data:
            return ""
    left, right, top, bottom = 58, 92, 34, 30
    w, h = width - left - right, height - top - bottom
    x0 = min(s.index[0] for s in data.values())
    x1 = max(s.index[-1] for s in data.values())
    span = max((x1 - x0).total_seconds(), 1)
    lo = min(float(s.min()) for s in data.values())
    hi = max(float(s.max()) for s in data.values())
    pad = (hi - lo) * 0.06 or abs(hi) * 0.05 or 1
    # Series that never go above zero (falls from a peak) get a top edge of exactly 0%.
    ticks = nice_ticks(lo - pad, 0.0) if kind == "pct" and hi <= 0 else nice_ticks(lo - pad, hi + pad)
    y_lo, y_hi = ticks[0], ticks[-1]

    def X(t):
        return left + (t - x0).total_seconds() / span * w

    def Y(v):
        return top + (1 - (v - y_lo) / (y_hi - y_lo)) * h

    parts = []
    for tv in ticks:
        y = Y(tv)
        parts.append(f'<line class="grid" x1="{left}" x2="{left + w}" y1="{y:.1f}" y2="{y:.1f}"/>'
                     f'<text class="ytick" x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">'
                     f'{html.escape(fmt_value(tv, "index" if rebase else kind))}</text>')
    if rebase and y_lo < 100 < y_hi:
        parts.append(f'<line class="base100" x1="{left}" x2="{left + w}" y1="{Y(100):.1f}" y2="{Y(100):.1f}"/>')
    for year in range(x0.year + 1, x1.year + 1):
        t = pd.Timestamp(datetime(year, 1, 1))
        if x0 < t < x1:
            x = X(t)
            parts.append(f'<line class="vgrid" x1="{x:.1f}" x2="{x:.1f}" y1="{top}" y2="{top + h}"/>'
                         f'<text class="xtick" x="{x:.1f}" y="{top + h + 18}" text-anchor="middle">{year}</text>')
    legend_x = left
    end_labels = []
    for i, (name, s) in enumerate(data.items()):
        cls = SERIES_CLASSES[i % len(SERIES_CLASSES)]
        pts = " ".join(f"{X(t):.1f},{Y(float(v)):.1f}" for t, v in s.items())
        parts.append(f'<polyline class="line {cls}" points="{pts}"/>')
        last = float(s.iloc[-1])
        end_labels.append([Y(last), cls, fmt_value(last, "index" if rebase else kind)])
        parts.append(f'<rect class="key {cls}" x="{legend_x}" y="8" width="14" height="3"/>'
                     f'<text class="legend" x="{legend_x + 20}" y="14">{html.escape(name)}</text>')
        legend_x += 28 + len(name) * 7.2
    # Keep end labels from overlapping.
    end_labels.sort()
    for j in range(1, len(end_labels)):
        if end_labels[j][0] - end_labels[j - 1][0] < 14:
            end_labels[j][0] = end_labels[j - 1][0] + 14
    for y, cls, text in end_labels:
        parts.append(f'<text class="endlabel {cls}" x="{left + w + 6}" y="{y + 4:.1f}">{html.escape(text)}</text>')

    summary = "; ".join(f"{k}: {fmt_value(float(s.iloc[0]), 'index' if rebase else kind)} to "
                        f"{fmt_value(float(s.iloc[-1]), 'index' if rebase else kind)}" for k, s in data.items())
    aria = f"{label}. {summary}."
    cap = f'<figcaption>{html.escape(note)}</figcaption>' if note else ""
    return (f'<figure class="chart"><svg viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{html.escape(aria)}"><title>{html.escape(label)}</title>{"".join(parts)}</svg>{cap}</figure>')


def bar_chart(categories: list[str], series: dict[str, list[float | None]], *, label: str,
              unit: str = "", width: int = 720, height: int = 250, note: str = "") -> str:
    """Grouped bars, e.g. revenue and net profit by financial year."""
    vals = [v for vs in series.values() for v in vs if v is not None]
    if not categories or not vals:
        return ""
    left, right, top, bottom = 70, 16, 34, 30
    w, h = width - left - right, height - top - bottom
    ticks = nice_ticks(min(0.0, min(vals)), max(vals) * 1.05)
    y_lo, y_hi = ticks[0], ticks[-1]

    def Y(v):
        return top + (1 - (v - y_lo) / (y_hi - y_lo)) * h

    parts = []
    for tv in ticks:
        parts.append(f'<line class="grid" x1="{left}" x2="{left + w}" y1="{Y(tv):.1f}" y2="{Y(tv):.1f}"/>'
                     f'<text class="ytick" x="{left - 8}" y="{Y(tv) + 4:.1f}" text-anchor="end">'
                     f'{html.escape(compact(tv))}</text>')
    group_w = w / len(categories)
    n = len(series)
    bar_w = min(38, group_w * 0.7 / n)
    for gi, cat in enumerate(categories):
        gx = left + gi * group_w + (group_w - bar_w * n) / 2
        for si, (name, vs) in enumerate(series.items()):
            v = vs[gi] if gi < len(vs) else None
            if v is None:
                continue
            x = gx + si * bar_w
            y0, y1 = Y(max(v, 0)), Y(min(v, 0))
            parts.append(f'<rect class="col {SERIES_CLASSES[si]}" x="{x:.1f}" y="{y0:.1f}" '
                         f'width="{bar_w - 3:.1f}" height="{max(y1 - y0, 1):.1f}"><title>{html.escape(name)} '
                         f'{html.escape(cat)}: {html.escape(compact(v))}{html.escape(unit)}</title></rect>')
        parts.append(f'<text class="xtick" x="{left + gi * group_w + group_w / 2:.1f}" y="{top + h + 18}" '
                     f'text-anchor="middle">{html.escape(cat)}</text>')
    lx = left
    for si, name in enumerate(series):
        parts.append(f'<rect class="key {SERIES_CLASSES[si]}" x="{lx}" y="6" width="12" height="10"/>'
                     f'<text class="legend" x="{lx + 18}" y="15">{html.escape(name)}</text>')
        lx += 30 + len(name) * 7.2
    cap = f'<figcaption>{html.escape(note)}</figcaption>' if note else ""
    aria = label + ". " + "; ".join(
        f"{name}: " + ", ".join(f"{c} {compact(v)}" for c, v in zip(categories, vs) if v is not None)
        for name, vs in series.items())
    return (f'<figure class="chart"><svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(aria)}">'
            f'<title>{html.escape(label)}</title>{"".join(parts)}</svg>{cap}</figure>')


def compact(v: float) -> str:
    """Indian-style compact numbers for axis labels: 1,05,722 -> 1.06L, 12,500 -> 12.5K."""
    a = abs(v)
    if a >= 1e5:
        return f"{v / 1e5:.2f}L".replace(".00L", "L")
    if a >= 1e3:
        return f"{v / 1e3:.1f}K".replace(".0K", "K")
    if a >= 10 or a == 0:
        return f"{v:.0f}"
    return f"{v:.2f}"


# ------------------------------------------------------------------ derived series
def drawdown(s: pd.Series) -> pd.Series:
    """How far below its highest value so far the series is: 0 at a new peak, -0.3 when 30% below."""
    s = s.dropna()
    return s / s.cummax() - 1 if not s.empty else s


def rolling_cagr(s: pd.Series, years: int = 3) -> pd.Series:
    """Yearly growth over every `years`-long holding period, indexed by the period's end date (weekly)."""
    s = s.dropna()
    if s.empty:
        return s
    s.index = pd.to_datetime(s.index)
    w = s.resample("W-FRI").last().dropna()
    lag = int(round(52.18 * years))
    if len(w) <= lag:
        return pd.Series(dtype=float)
    return ((w / w.shift(lag)) ** (1 / years) - 1).dropna()


# ------------------------------------------------------------------ scatter
def scatter_chart(points: list[dict], *, label: str, x_label: str, y_label: str, note: str = "",
                  width: int = 720, height: int = 420) -> str:
    """Risk-versus-return style scatter with percentage axes.

    Each point: {"name", "x", "y"} plus optional "cls" (s1-s4 colour), "href", "r" (radius) and
    "show" (print the name next to the dot)."""
    pts = [p for p in points if p.get("x") is not None and p.get("y") is not None
           and not (isinstance(p["x"], float) and math.isnan(p["x"]))
           and not (isinstance(p["y"], float) and math.isnan(p["y"]))]
    if len(pts) < 2:
        return ""
    left, right, top, bottom = 58, 24, 20, 52
    w, h = width - left - right, height - top - bottom
    xs, ys = [float(p["x"]) for p in pts], [float(p["y"]) for p in pts]
    xpad = (max(xs) - min(xs)) * 0.06 or 0.01
    ypad = (max(ys) - min(ys)) * 0.08 or 0.01
    xt = nice_ticks(max(min(xs) - xpad, 0) if min(xs) >= 0 else min(xs) - xpad, max(xs) + xpad)
    yt = nice_ticks(min(ys) - ypad, max(ys) + ypad)

    def X(v):
        return left + (v - xt[0]) / (xt[-1] - xt[0]) * w

    def Y(v):
        return top + (1 - (v - yt[0]) / (yt[-1] - yt[0])) * h

    parts = []
    for tv in yt:
        parts.append(f'<line class="grid" x1="{left}" x2="{left + w}" y1="{Y(tv):.1f}" y2="{Y(tv):.1f}"/>'
                     f'<text class="ytick" x="{left - 8}" y="{Y(tv) + 4:.1f}" text-anchor="end">'
                     f'{html.escape(fmt_value(tv, "pct"))}</text>')
    for tv in xt:
        parts.append(f'<line class="vgrid" x1="{X(tv):.1f}" x2="{X(tv):.1f}" y1="{top}" y2="{top + h}"/>'
                     f'<text class="xtick" x="{X(tv):.1f}" y="{top + h + 18}" text-anchor="middle">'
                     f'{html.escape(fmt_value(tv, "pct"))}</text>')
    if yt[0] < 0 < yt[-1]:
        parts.append(f'<line class="base100" x1="{left}" x2="{left + w}" y1="{Y(0):.1f}" y2="{Y(0):.1f}"/>')
    parts.append(f'<text class="axislabel" x="{left + w / 2:.1f}" y="{height - 8}" text-anchor="middle">'
                 f'{html.escape(x_label)} →</text>'
                 f'<text class="axislabel" transform="translate(14 {top + h / 2:.1f}) rotate(-90)" '
                 f'text-anchor="middle">{html.escape(y_label)} →</text>')
    dots, labels = [], []
    boxes: list[tuple[float, float, float, float]] = []       # occupied areas: dots and placed labels
    coords = [(X(float(p["x"])), Y(float(p["y"])), p) for p in pts]
    for cx, cy, p in coords:
        r = float(p.get("r", 5))
        boxes.append((cx - r, cy - r, cx + r, cy + r))
    for cx, cy, p in coords:
        tip = f'{p["name"]}: {fmt_value(float(p["y"]), "pct")} a year, {fmt_value(float(p["x"]), "pct")} volatility'
        r = float(p.get("r", 5))
        dot = (f'<circle class="dot {p.get("cls", "s1")}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:g}">'
               f'<title>{html.escape(tip)}</title></circle>')
        if p.get("href"):
            dot = f'<a href="{html.escape(p["href"])}">{dot}</a>'
        dots.append(dot)
    # Labels go on top of all dots: try right, left, above and below each dot; skip if all collide.
    for cx, cy, p in sorted(coords, key=lambda c: -float(c[2].get("r", 5))):
        if not p.get("show"):
            continue
        r = float(p.get("r", 5))
        tw, th = len(p["name"]) * 6.3, 12
        for tx, ty in ((cx + r + 4, cy + 4), (cx - r - 4 - tw, cy + 4), (cx - tw / 2, cy - r - 5),
                       (cx - tw / 2, cy + r + 13)):
            box = (tx - 1, ty - th + 2, tx + tw + 1, ty + 3)
            inside = box[0] >= left and box[2] <= left + w and box[1] >= top and box[3] <= top + h
            own = (cx - r, cy - r, cx + r, cy + r)
            hit = any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3])
                      for b in boxes if b != own)
            if inside and not hit:
                labels.append(f'<text class="dotlabel" x="{tx:.1f}" y="{ty:.1f}">{html.escape(p["name"])}</text>')
                boxes.append(box)
                break
    parts += dots + labels
    aria = f"{label}. " + "; ".join(f'{p["name"]} {fmt_value(float(p["y"]), "pct")} return, '
                                    f'{fmt_value(float(p["x"]), "pct")} volatility' for p in pts[:40])
    cap = f'<figcaption>{html.escape(note)}</figcaption>' if note else ""
    return (f'<figure class="chart scatter"><svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(aria)}">'
            f'<title>{html.escape(label)}</title>{"".join(parts)}</svg>{cap}</figure>')
