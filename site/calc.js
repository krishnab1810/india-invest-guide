// Calculators: SIP, lump sum, and replaying a real fund's NAV history. Runs in the browser.
(function () {
  const $ = (id) => document.getElementById(id);
  const inr = (v) => "₹" + Math.round(v).toLocaleString("en-IN");
  const short = (v) => v >= 1e7 ? `₹${(v / 1e7).toFixed(2)} crore` : v >= 1e5 ? `₹${(v / 1e5).toFixed(2)} lakh` : inr(v);
  const pct = (v) => (v * 100).toFixed(1).replace("-", "−") + "%";
  const num = (id) => parseFloat($(id).value) || 0;

  function sipValue(monthly, years, rate) {
    const i = Math.pow(1 + rate, 1 / 12) - 1, n = Math.round(years * 12);
    return i === 0 ? monthly * n : monthly * ((Math.pow(1 + i, n) - 1) / i) * (1 + i);
  }

  function result(target, rows, note) {
    $(target).innerHTML = '<dl class="facts big">' +
      rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("") + "</dl>" +
      (note ? `<p class="small muted">${note}</p>` : "");
  }

  window.sipCalc = function () {
    const m = num("sip-amt"), y = num("sip-years"), r = num("sip-rate") / 100;
    if (!m || !y) return;
    const fv = sipValue(m, y, r), put = m * Math.round(y * 12);
    result("sip-out", [["You put in", short(put)], ["It could grow to", short(fv)], ["Growth", short(fv - put)]],
      `${inr(m)} a month for ${y} years at a steady ${pct(r)} a year. Real returns go up and down.`);
  };
  window.lumpCalc = function () {
    const a = num("lump-amt"), y = num("lump-years"), r = num("lump-rate") / 100;
    if (!a || !y) return;
    const fv = a * Math.pow(1 + r, y);
    result("lump-out", [["You put in", short(a)], ["It could grow to", short(fv)], ["Growth", short(fv - a)]],
      `${inr(a)} once, left for ${y} years at a steady ${pct(r)} a year.`);
  };
  window.usePreset = function (which) {
    const v = $(`${which}-preset`).value;
    if (!v) return;
    $(`${which}-rate`).value = v;
    which === "sip" ? sipCalc() : lumpCalc();
  };

  // XIRR: the yearly return that makes all cash flows (out = negative) add up to zero.
  function xirr(flows) {
    const t0 = flows[0][0];
    const yrs = flows.map(([d]) => (d - t0) / (365.25 * 864e5));
    const f = (r) => flows.reduce((s, [, c], k) => s + c / Math.pow(1 + r, yrs[k]), 0);
    const df = (r) => flows.reduce((s, [, c], k) => s - yrs[k] * c / Math.pow(1 + r, yrs[k] + 1), 0);
    let r = 0.1;
    for (let k = 0; k < 100; k++) {
      const step = f(r) / df(r);
      r -= step;
      if (r <= -0.99) r = -0.9;
      if (Math.abs(step) < 1e-9) return r;
    }
    return NaN;
  }
  window._xirr = xirr;  // exposed for tests

  function replay(nav, mode, amount, years) {
    const last = nav[nav.length - 1];
    const startDate = new Date(last[0]);
    startDate.setFullYear(startDate.getFullYear() - years);
    const pts = nav.filter(([d]) => new Date(d) >= startDate);
    if (pts.length < 2) return null;
    const buys = mode === "sip" ? pts.slice(0, -1) : [pts[0]];
    let units = 0;
    const flows = [];
    for (const [d, v] of buys) { units += amount / v; flows.push([new Date(d), -amount]); }
    const value = units * last[1];
    flows.push([new Date(last[0]), value]);
    return { invested: amount * buys.length, value, xirr: xirr(flows), from: pts[0][0], to: last[0], n: buys.length };
  }

  let index = null;
  const cache = {};
  async function getJSON(url) {
    if (!cache[url]) cache[url] = fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
    return cache[url];
  }

  async function initHistory() {
    if (!$("hist-form")) return;
    try { index = await getJSON("data/funds.json"); } catch (e) { $("hist-out").textContent = "Fund data could not be loaded."; return; }
    $("fund-list").innerHTML = index.funds.map((f) => `<option value="${f.name.replace(/"/g, "&quot;")}">${f.category}</option>`).join("");
    const pre = new URLSearchParams(location.search).get("fund");
    if (pre) {
      const f = index.funds.find((x) => String(x.code) === pre);
      if (f) { $("hist-fund").value = f.name; document.getElementById("history").scrollIntoView(); histCalc(); }
    }
    $("hist-go").addEventListener("click", histCalc);
  }

  async function histCalc() {
    const name = $("hist-fund").value.trim().toLowerCase();
    const f = index && index.funds.find((x) => x.name.toLowerCase() === name) ||
      index && index.funds.find((x) => x.name.toLowerCase().includes(name));
    if (!f) { $("hist-out").innerHTML = "<p>Choose a fund from the list.</p>"; return; }
    const mode = $("hist-mode").value, amt = num("hist-amt"), yrs = parseInt($("hist-years").value, 10);
    const nav = await getJSON(`data/nav/${f.code}.json`);
    const res = replay(nav, mode, amt, yrs);
    if (!res) { $("hist-out").innerHTML = "<p>This fund doesn't have that much history yet.</p>"; return; }
    const rows = [["Fund", `<a href="funds/${f.code}.html">${f.name}</a>`],
      ["You put in", `${short(res.invested)}${mode === "sip" ? ` (${res.n} months)` : ""}`],
      ["It became", short(res.value)],
      ["Yearly return (XIRR)", isNaN(res.xirr) ? "–" : pct(res.xirr)]];
    if (f.group === "Equity" && index.benchmark && f.code !== index.benchmark) {
      const b = replay(await getJSON(`data/nav/${index.benchmark}.json`), mode, amt, yrs);
      if (b) rows.push(["Same in a Nifty 50 index fund", `${short(b.value)} (${isNaN(b.xirr) ? "–" : pct(b.xirr)} a year)`]);
    }
    const started = new Date(res.from).toLocaleDateString("en-IN", { month: "short", year: "numeric" });
    result("hist-out", rows, `From ${started} using the fund's actual NAVs. XIRR is the yearly return that accounts for when each rupee went in. Past results only.`);
  }

  if ($("sip-out")) sipCalc();
  if ($("lump-out")) lumpCalc();
  initHistory();
})();
