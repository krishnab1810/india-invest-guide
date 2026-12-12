// Interactive price chart for stock pages: 1M to Max ranges, prices in rupees, hover readout,
// optional comparison with the Nifty 50. Progressive enhancement: the static chart in the page
// stays if this script or the data fails to load.
(function () {
  const RANGES = [["1M", 1 / 12], ["6M", 0.5], ["1Y", 1], ["3Y", 3], ["5Y", 5], ["Max", 99]];
  const NS = "http://www.w3.org/2000/svg";
  const W = 720, H = 300, L = 62, R = 16, T = 16, B = 30;
  const inr = (v) => "₹" + v.toLocaleString("en-IN", { maximumFractionDigits: v < 100 ? 2 : 0 });
  const pct = (v) => (v >= 0 ? "+" : "−") + Math.abs(v * 100).toFixed(1) + "%";
  const fmtDate = (d) => d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  const el = (tag, attrs, parent) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };

  function niceTicks(lo, hi, n) {
    if (hi <= lo) hi = lo + 1;
    const raw = (hi - lo) / (n - 1), mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || raw;
    const out = [];
    for (let v = Math.floor(lo / step) * step; v <= hi + step * 0.001; v += step) out.push(+v.toFixed(10));
    if (out[out.length - 1] < hi) out.push(out[out.length - 1] + step);
    return out;
  }

  async function init(box) {
    let data, bench;
    try {
      const [a, b] = await Promise.all([fetch(box.dataset.src), fetch(box.dataset.bench)]);
      data = (await a.json()).map(([d, v]) => [new Date(d), v]);
      bench = b.ok ? (await b.json()).map(([d, v]) => [new Date(d), v]) : null;
    } catch (e) {
      return;                                   // keep the static chart
    }
    if (!data || data.length < 2) return;
    const name = box.dataset.name;
    box.innerHTML = "";
    const bar = document.createElement("div");
    bar.className = "pc-bar";
    const btns = document.createElement("div");
    btns.className = "pc-ranges";
    btns.setAttribute("role", "group");
    btns.setAttribute("aria-label", "Time range");
    const cmpLabel = document.createElement("label");
    cmpLabel.className = "pc-compare";
    cmpLabel.innerHTML = '<input type="checkbox"> Compare with Nifty 50';
    const cmp = cmpLabel.querySelector("input");
    if (!bench) cmpLabel.hidden = true;
    const summary = document.createElement("p");
    summary.className = "pc-summary";
    summary.setAttribute("aria-live", "polite");
    bar.append(btns, cmpLabel);
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: "pc-svg" });
    const tip = document.createElement("div");
    tip.className = "pc-tip";
    tip.hidden = true;
    const wrap = document.createElement("div");
    wrap.className = "pc-wrap";
    wrap.append(svg, tip);
    box.append(bar, summary, wrap);

    let range = 1, current = [];
    RANGES.forEach(([label, yrs]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.setAttribute("aria-pressed", yrs === range);
      b.addEventListener("click", () => {
        range = yrs;
        btns.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
        draw();
      });
      btns.appendChild(b);
    });
    cmp.addEventListener("change", draw);

    function slice(series, start) {
      return series.filter(([d]) => d >= start);
    }

    function draw() {
      svg.textContent = "";
      const end = data[data.length - 1][0];
      const start = new Date(end);
      start.setMonth(start.getMonth() - Math.round(range * 12));
      const s = slice(data, start);
      if (s.length < 2) return;
      const compare = cmp.checked && bench;
      // In compare mode both lines start at 100; otherwise the stock in rupees.
      const base = s[0][1];
      const lines = [{ cls: "s1", pts: compare ? s.map(([d, v]) => [d, (v / base) * 100]) : s, label: name }];
      if (compare) {
        const b = slice(bench, s[0][0]);
        if (b.length > 1) lines.push({ cls: "s2", pts: b.map(([d, v]) => [d, (v / b[0][1]) * 100]), label: "Nifty 50" });
      }
      const all = lines.flatMap((l) => l.pts.map((p) => p[1]));
      let lo = Math.min(...all), hi = Math.max(...all);
      const pad = (hi - lo) * 0.06 || hi * 0.05 || 1;
      const ticks = niceTicks(lo - pad, hi + pad, 5);
      lo = ticks[0]; hi = ticks[ticks.length - 1];
      const x0 = s[0][0].getTime(), x1 = end.getTime();
      const X = (d) => L + ((d.getTime() - x0) / Math.max(x1 - x0, 1)) * (W - L - R);
      const Y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
      ticks.forEach((tv) => {
        el("line", { class: "grid", x1: L, x2: W - R, y1: Y(tv), y2: Y(tv) }, svg);
        el("text", { class: "ytick", x: L - 8, y: Y(tv) + 4, "text-anchor": "end" }, svg).textContent =
          compare ? tv.toFixed(0) : inr(tv);
      });
      // x labels: years for long ranges, months for short ones
      const spanDays = (x1 - x0) / 864e5;
      const marks = [];
      const d = new Date(s[0][0]);
      d.setDate(1);
      while (d <= end) {
        d.setMonth(d.getMonth() + 1);
        if (spanDays > 800 ? d.getMonth() === 0 : spanDays > 200 ? d.getMonth() % 3 === 0 : true) marks.push(new Date(d));
      }
      marks.filter((m) => m > s[0][0] && m < end).forEach((m) => {
        const x = X(m);
        el("line", { class: "vgrid", x1: x, x2: x, y1: T, y2: H - B }, svg);
        el("text", { class: "xtick", x, y: H - B + 18, "text-anchor": "middle" }, svg).textContent =
          spanDays > 800 ? m.getFullYear() : m.toLocaleDateString("en-IN", { month: "short" }) +
          (m.getMonth() === 0 ? " " + String(m.getFullYear()).slice(2) : "");
      });
      if (compare && lo < 100 && hi > 100) el("line", { class: "base100", x1: L, x2: W - R, y1: Y(100), y2: Y(100) }, svg);
      lines.forEach((l) => {
        el("polyline", { class: `line ${l.cls}`, points: l.pts.map(([d, v]) => `${X(d).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") }, svg);
      });
      const cross = el("line", { class: "pc-cross", x1: 0, x2: 0, y1: T, y2: H - B, visibility: "hidden" }, svg);
      const dots = lines.map((l) => el("circle", { class: `dot ${l.cls}`, r: 4, visibility: "hidden" }, svg));
      current = lines;

      const chg = s[s.length - 1][1] / s[0][1] - 1;
      const label = RANGES.find((r) => r[1] === range)[0];
      let text = `${inr(s[s.length - 1][1])} on ${fmtDate(end)}: ${pct(chg)} over ${label === "Max" ? "the full history shown" : label.replace("M", " month").replace("Y", " year") + (label.match(/^[3-9]|^[1-9]\d/) ? "s" : "")}.`;
      if (lines[1]) {
        const b = lines[1].pts;
        text += ` The Nifty 50 moved ${pct(b[b.length - 1][1] / b[0][1] - 1)}.`;
      }
      summary.textContent = text;
      svg.setAttribute("aria-label", `${name} price chart. ${text}`);

      function show(evt) {
        const rect = svg.getBoundingClientRect();
        const px = ((evt.clientX - rect.left) / rect.width) * W;
        const t = x0 + ((px - L) / (W - L - R)) * (x1 - x0);
        const pick = (pts) => pts.reduce((a, b) => (Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a));
        const p = pick(lines[0].pts);
        const x = X(p[0]);
        cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible");
        let html = `<strong>${fmtDate(p[0])}</strong>`;
        lines.forEach((l, i) => {
          const q = i === 0 ? p : pick(l.pts);
          dots[i].setAttribute("cx", X(q[0])); dots[i].setAttribute("cy", Y(q[1])); dots[i].setAttribute("visibility", "visible");
          const value = compare ? `${q[1].toFixed(1)} (${pct(q[1] / 100 - 1)})` : inr(q[1]);
          html += `<br><span class="key-dot ${l.cls}"></span>${l.label}: ${value}`;
        });
        tip.innerHTML = html;
        tip.hidden = false;
        const left = (x / W) * rect.width;
        tip.style.left = Math.min(Math.max(left - 80, 0), rect.width - 170) + "px";
      }
      function hide() {
        cross.setAttribute("visibility", "hidden");
        dots.forEach((d) => d.setAttribute("visibility", "hidden"));
        tip.hidden = true;
      }
      svg.onpointermove = show;
      svg.onpointerdown = show;
      svg.onpointerleave = hide;
    }
    draw();
  }

  document.querySelectorAll(".pricechart[data-src]").forEach(init);
})();
