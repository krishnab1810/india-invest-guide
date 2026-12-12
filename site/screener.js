// Stock screener: filters data/stocks.json in the browser. Filter values typed in % are stored as
// fractions in the data, so they are divided by 100 before comparing.
(function () {
  const form = document.getElementById("screen-form");
  if (!form) return;
  const tbody = document.querySelector("#screen-table tbody");
  const count = document.getElementById("screen-count");
  const cmpLink = document.getElementById("screen-compare");
  const PCT = new Set(["r1", "r3", "r5", "vol", "dd", "roe", "dy", "pos52", "nm"]);
  const LIMIT = 200;
  let stocks = [];

  const pct = (v, d = 1) => (v == null ? "–" : (v * 100).toFixed(d).replace("-", "−") + "%");
  const num = (v, d = 1) => (v == null ? "–" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const cls = (v) => (v == null ? "" : v > 0 ? "pos" : v < 0 ? "neg" : "");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const td = (v, text, c = "") => `<td class="${c}" data-v="${v == null ? "" : v}">${text}</td>`;

  function values() {
    const v = {};
    form.querySelectorAll("[data-f]").forEach((el) => { if (el.value !== "") v[el.dataset.f] = el.value; });
    return v;
  }

  function matches(s, v) {
    for (const [k, raw] of Object.entries(v)) {
      if (k === "sec") { if (s.sec !== raw) return false; continue; }
      if (k === "pel") { if (s.pel !== raw) return false; continue; }
      const m = k.match(/^(.+)_(min|max)$/);
      if (!m) continue;
      const field = m[1];
      let limit = parseFloat(raw);
      if (isNaN(limit)) continue;
      if (PCT.has(field)) limit /= 100;
      const x = s[field];
      if (x == null) return false;                       // no number: it can't pass a limit
      if (m[2] === "min" ? x < limit : x > limit) return false;
    }
    return true;
  }

  function render() {
    const v = values();
    const hits = stocks.filter((s) => matches(s, v));
    hits.sort((a, b) => (b.mc || 0) - (a.mc || 0));
    count.textContent = `${hits.length} of ${stocks.length} stocks match` + (hits.length > LIMIT ? `; showing the ${LIMIT} largest` : "");
    tbody.innerHTML = hits.slice(0, LIMIT).map((s) =>
      `<tr><td class="name" data-v="${esc(s.s)}"><a class="block" href="stocks/${encodeURIComponent(s.s)}.html"><strong>${esc(s.s)}</strong><div class="small">${esc(s.n)}</div></a></td>` +
      td(s.sec || "", esc(s.sec || "–"), "text") +
      td(s.mc, s.mc == null ? "–" : s.mc.toLocaleString("en-IN")) +
      td(s.r1, pct(s.r1), cls(s.r1)) + td(s.r3, pct(s.r3), cls(s.r3)) +
      td(s.vol, pct(s.vol)) + td(s.dd, pct(s.dd, 0)) + td(s.pe, num(s.pe)) +
      td(s.roe, pct(s.roe)) + td(s.de, num(s.de, 2)) + td(s.dy, pct(s.dy, 2)) + "</tr>").join("");
    const top = hits.slice(0, 3).map((s) => "s:" + s.s);
    cmpLink.hidden = top.length < 2;
    cmpLink.href = "compare.html?items=" + encodeURIComponent(top.join(","));
    // remember filters in the address so a screen can be shared
    const q = new URLSearchParams(v).toString();
    history.replaceState(null, "", q ? "?" + q : location.pathname);
  }

  function apply(preset) {
    form.reset();
    Object.entries(preset).forEach(([k, val]) => {
      const el = form.querySelector(`[data-f="${k}"]`);
      if (el) el.value = val;
    });
    render();
  }

  document.querySelectorAll("[data-preset]").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll("[data-preset]").forEach((x) => x.setAttribute("aria-pressed", x === b));
    apply(JSON.parse(b.dataset.values));
  }));
  form.addEventListener("input", () => {
    document.querySelectorAll("[data-preset]").forEach((x) => x.setAttribute("aria-pressed", "false"));
    render();
  });
  form.addEventListener("reset", () => setTimeout(render, 0));

  fetch("data/stocks.json").then((r) => r.json()).then((data) => {
    stocks = data;
    const start = Object.fromEntries(new URLSearchParams(location.search));
    if (Object.keys(start).length) apply(start); else render();
  }).catch(() => { count.textContent = "The stock list could not be loaded. Try reloading the page."; });
})();
