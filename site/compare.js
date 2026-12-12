// Compare up to three stocks or funds: a growth chart (₹1 lakh, common start date) and a side-by-side
// table. Choices live in the address (?items=s:TCS,f:122639) so a comparison can be shared.
(function () {
  const input = document.getElementById("cmp-input");
  if (!input) return;
  const suggest = document.getElementById("cmp-suggest");
  const chosenEl = document.getElementById("cmp-chosen");
  const out = document.getElementById("cmp-out");
  const MAX = 3, NS = "http://www.w3.org/2000/svg";
  const COLORS = ["s1", "s2", "s4"];
  let all = [], chosen = [], range = 3, active = -1;

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v, d = 1) => (v == null ? "–" : (v * 100).toFixed(d).replace("-", "−") + "%");
  const num = (v, d = 2) => (v == null ? "–" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const lakh = (v) => "₹" + (v / 1e5).toFixed(2) + " lakh";
  const sign = (v) => (v == null ? "" : v > 0 ? "pos" : v < 0 ? "neg" : "");
  const key = (it) => `${it.kind}:${it.id}`;

  Promise.all([fetch("data/stocks.json").then((r) => r.json()), fetch("data/fundlist.json").then((r) => r.json())])
    .then(([stocks, funds]) => {
      all = stocks.map((s) => ({ kind: "s", id: s.s, name: s.n, sub: `${s.s} · ${s.sec || "Stock"}`, d: s,
                                 hay: (s.s + " " + s.n).toLowerCase() }))
        .concat(funds.map((f) => ({ kind: "f", id: String(f.c), name: f.n, sub: `${f.h || ""} · ${f.cat}`, d: f,
                                    hay: (f.n + " " + (f.h || "") + " " + f.cat).toLowerCase() })));
      const q = new URLSearchParams(location.search).get("items");
      if (q) q.split(",").forEach((k) => { const it = all.find((a) => key(a) === k); if (it) add(it, false); });
      paint();
    })
    .catch(() => { out.innerHTML = "<p>The lists could not be loaded. Try reloading the page.</p>"; });

  // ---------------- picking
  function find(q) {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    const exact = q.trim().toUpperCase();
    return all.filter((a) => words.every((w) => a.hay.includes(w)) && !chosen.some((c) => key(c) === key(a)))
      .sort((a, b) => (b.id === exact) - (a.id === exact) || (a.kind === "s" ? -1 : 1) - (b.kind === "s" ? -1 : 1))
      .slice(0, 8);
  }
  function showSuggest() {
    const hits = chosen.length >= MAX ? [] : find(input.value);
    active = -1;
    suggest.innerHTML = hits.map((h, i) => `<li role="option" id="cmp-o${i}" data-k="${esc(key(h))}"><span class="kind">${h.kind === "s" ? "Stock" : "Fund"}</span>` +
      `<span class="t">${esc(h.name)}</span><span class="s">${esc(h.sub)}</span></li>`).join("");
    suggest.hidden = !hits.length;
    input.setAttribute("aria-expanded", String(!!hits.length));
  }
  function add(it, redraw = true) {
    if (chosen.length >= MAX || chosen.some((c) => key(c) === key(it))) return;
    chosen.push(it);
    if (redraw) paint();
  }
  input.addEventListener("input", showSuggest);
  input.addEventListener("keydown", (e) => {
    const items = suggest.querySelectorAll("li");
    if (e.key === "ArrowDown" && items.length) { e.preventDefault(); active = (active + 1) % items.length; }
    else if (e.key === "ArrowUp" && items.length) { e.preventDefault(); active = (active - 1 + items.length) % items.length; }
    else if (e.key === "Enter" && items.length) { e.preventDefault(); pick(items[Math.max(active, 0)].dataset.k); return; }
    else if (e.key === "Escape") { suggest.hidden = true; return; }
    else return;
    items.forEach((li, i) => li.toggleAttribute("aria-selected", i === active));
    input.setAttribute("aria-activedescendant", active >= 0 ? `cmp-o${active}` : "");
  });
  suggest.addEventListener("mousedown", (e) => {
    const li = e.target.closest("li");
    if (li) { e.preventDefault(); pick(li.dataset.k); }
  });
  input.addEventListener("blur", () => setTimeout(() => { suggest.hidden = true; }, 100));
  function pick(k) {
    const it = all.find((a) => key(a) === k);
    if (it) add(it);
    input.value = "";
    suggest.hidden = true;
    input.focus();
  }
  chosenEl.addEventListener("click", (e) => {
    const b = e.target.closest("[data-remove]");
    if (!b) return;
    chosen = chosen.filter((c) => key(c) !== b.dataset.remove);
    paint();
  });

  // ---------------- output
  async function series(it) {
    if (!it.points) {
      const url = it.kind === "s" ? `data/prices/${encodeURIComponent(it.id)}.json` : `data/nav/${it.id}.json`;
      try { it.points = (await (await fetch(url)).json()).map(([d, v]) => [new Date(d), v]); }
      catch (e) { it.points = []; }
    }
    return it.points;
  }

  async function paint() {
    chosenEl.innerHTML = chosen.map((c, i) => `<li class="${COLORS[i]}"><span class="key-dot ${COLORS[i]}"></span>` +
      `<a href="${c.kind === "s" ? "stocks/" + encodeURIComponent(c.id) : "funds/" + c.id}.html">${esc(c.name)}</a>` +
      `<button type="button" data-remove="${esc(key(c))}" aria-label="Remove ${esc(c.name)}">×</button></li>`).join("");
    input.disabled = chosen.length >= MAX;
    input.placeholder = chosen.length >= MAX ? "Remove one to add another" : "e.g. TCS, Infosys, Parag Parikh";
    history.replaceState(null, "", chosen.length ? "?items=" + encodeURIComponent(chosen.map(key).join(",")) : location.pathname);
    if (chosen.length < 2) {
      out.innerHTML = chosen.length ? "<p class='muted'>Add one more to compare.</p>" : examples();
      return;
    }
    await Promise.all(chosen.map(series));
    out.innerHTML = `<h2>What ₹1 lakh became</h2><div class="pc-bar"><div class="pc-ranges" role="group" aria-label="Time range">` +
      [1, 3, 5].map((y) => `<button type="button" data-y="${y}" aria-pressed="${y === range}">${y}Y</button>`).join("") +
      `</div></div><p class="pc-summary" id="cmp-summary" aria-live="polite"></p><div class="pc-wrap"><svg class="pc-svg" viewBox="0 0 720 300" role="img" id="cmp-svg"></svg></div>` +
      table();
    out.querySelectorAll("[data-y]").forEach((b) => b.addEventListener("click", () => {
      range = +b.dataset.y;
      out.querySelectorAll("[data-y]").forEach((x) => x.setAttribute("aria-pressed", x === b));
      chart();
    }));
    chart();
  }

  function examples() {
    const ex = [["TCS vs Infosys", "s:TCS,s:INFY"], ["HDFC Bank vs ICICI Bank", "s:HDFCBANK,s:ICICIBANK"],
                ["Nifty 50 index fund vs a flexi cap fund", "f:120716,f:122639"]];
    return "<p class='muted'>Try one of these:</p><ul class='chips-list'>" +
      ex.map(([t, k]) => `<li><a class="chip" href="?items=${encodeURIComponent(k)}">${t}</a></li>`).join("") + "</ul>";
  }

  function chart() {
    const svg = document.getElementById("cmp-svg");
    svg.textContent = "";
    const ends = chosen.map((c) => c.points[c.points.length - 1]?.[0]).filter(Boolean);
    if (!ends.length) return;
    const end = new Date(Math.min(...ends));
    const want = new Date(end); want.setFullYear(want.getFullYear() - range);
    // common start: the latest first date among the chosen, if it is after the wanted start
    const firsts = chosen.map((c) => c.points[0]?.[0]).filter(Boolean);
    const start = new Date(Math.max(want, ...firsts));
    const lines = chosen.map((c, i) => {
      const pts = c.points.filter(([d]) => d >= start && d <= end);
      return pts.length > 1 ? { c, cls: COLORS[i], pts: pts.map(([d, v]) => [d, (v / pts[0][1]) * 1e5]) } : null;
    }).filter(Boolean);
    if (!lines.length) return;
    const W = 720, H = 300, L = 70, R = 16, T = 14, B = 30;
    const vals = lines.flatMap((l) => l.pts.map((p) => p[1]));
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const step = niceStep((hi - lo) / 4 || 1e4);
    lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const x0 = start.getTime(), x1 = end.getTime();
    const X = (d) => L + ((d.getTime() - x0) / Math.max(x1 - x0, 1)) * (W - L - R);
    const Y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
    const el = (tag, a) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); svg.appendChild(e); return e; };
    for (let v = lo; v <= hi + 1; v += step) {
      el("line", { class: "grid", x1: L, x2: W - R, y1: Y(v), y2: Y(v) });
      el("text", { class: "ytick", x: L - 8, y: Y(v) + 4, "text-anchor": "end" }).textContent = "₹" + (v / 1e5).toFixed(2) + "L";
    }
    for (let y = start.getFullYear() + 1; y <= end.getFullYear(); y++) {
      const d = new Date(y, 0, 1);
      if (d > start && d < end) {
        el("line", { class: "vgrid", x1: X(d), x2: X(d), y1: T, y2: H - B });
        el("text", { class: "xtick", x: X(d), y: H - B + 18, "text-anchor": "middle" }).textContent = y;
      }
    }
    if (lo < 1e5 && hi > 1e5) el("line", { class: "base100", x1: L, x2: W - R, y1: Y(1e5), y2: Y(1e5) });
    lines.forEach((l) => el("polyline", { class: `line ${l.cls}`, points: l.pts.map(([d, v]) => `${X(d).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") }));
    const when = start.toLocaleDateString("en-IN", { month: "short", year: "numeric" });
    const text = `₹1 lakh invested in ${when}: ` + lines.map((l) => `${l.c.name} ${lakh(l.pts[l.pts.length - 1][1])}`).join("; ") + ".";
    document.getElementById("cmp-summary").textContent = text;
    svg.setAttribute("aria-label", "Growth of ₹1 lakh. " + text);
    const short = lines.length < chosen.length || start > want;
    if (short) document.getElementById("cmp-summary").textContent += " Starts later because not all have that much history.";
  }
  function niceStep(raw) {
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  }

  function table() {
    const anyS = chosen.some((c) => c.kind === "s"), anyF = chosen.some((c) => c.kind === "f");
    const rows = [
      ["Type", (c) => (c.kind === "s" ? `Stock · ${esc(c.d.sec || "")}` : `Fund · ${esc(c.d.cat)}`)],
      ["Return, 1 year", (c) => `<span class="${sign(c.d.r1)}">${pct(c.d.r1)}</span>`],
      ["Return, 3 years a year", (c) => `<span class="${sign(c.d.r3)}">${pct(c.d.r3)}</span>`],
      ["Return, 5 years a year", (c) => `<span class="${sign(c.d.r5)}">${pct(c.d.r5)}</span>`],
      ["Volatility", (c) => pct(c.d.vol)],
      ["Worst fall, 5 years", (c) => pct(c.d.dd, 0)],
      ["Beta (vs Nifty 50)", (c) => num(c.d.beta)],
    ];
    if (anyS) rows.push(
      ["Market cap", (c) => (c.d.mc != null ? "₹" + c.d.mc.toLocaleString("en-IN") + " cr" : "–")],
      ["P/E", (c) => num(c.d.pe, 1)], ["P/B", (c) => num(c.d.pb, 1)], ["ROE", (c) => pct(c.d.roe)],
      ["Debt / equity", (c) => num(c.d.de)], ["Dividend yield", (c) => pct(c.d.dy, 2)]);
    if (anyF) rows.push(
      ["Sharpe ratio", (c) => num(c.d.sh)], ["Consistency (3-year periods that made money)", (c) => pct(c.d.cons, 0)],
      ["Rank in category", (c) => (c.d.rank ? `${c.d.rank} of ${c.d.of}` : "–")],
      ["Cost a year (expense ratio)", (c) => pct(c.d.ter, 2)]);
    const head = chosen.map((c, i) => `<th scope="col"><span class="key-dot ${COLORS[i]}"></span>${esc(c.name)}</th>`).join("");
    const body = rows.map(([label, f]) => `<tr><th scope="row" class="text">${label}</th>` +
      chosen.map((c) => `<td>${c.kind === "s" && /Sharpe|Consistency|Rank|Cost/.test(label) ||
        c.kind === "f" && /Market cap|P\/E|P\/B|ROE|Debt|Dividend/.test(label) ? "–" : f(c)}</td>`).join("") + "</tr>").join("");
    return `<h2>Side by side</h2><div class="scroll"><table class="metrics cmp-table"><thead><tr><th></th>${head}</tr></thead><tbody>${body}</tbody></table></div>` +
      `<p class="small muted">Stocks are measured on price; funds on NAV after costs. <a href="learn.html">What these numbers mean</a>.</p>`;
  }
})();
