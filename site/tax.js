// Capital-gains tax estimate for one sale. Rules come from the page (tax.py RULES).
(function () {
  const form = document.getElementById("tax-form");
  if (!form) return;
  const R = JSON.parse(document.getElementById("tax-rules").textContent);
  const $ = (id) => document.getElementById(id);
  const rs = (v) => "₹" + Math.round(v).toLocaleString("en-IN");
  const today = new Date();
  const iso = (d) => d.toISOString().slice(0, 10);
  $("tx-sell").value = iso(today);
  $("tx-buy").value = iso(new Date(today.getFullYear() - 2, today.getMonth(), today.getDate()));

  // "More than N months": long-term if the sale is after the same date N months later.
  function isLong(buy, sell, months) {
    const edge = new Date(buy);
    edge.setMonth(edge.getMonth() + months);
    return sell > edge;
  }

  function calc() {
    const kind = $("tx-kind").value;
    const buy = new Date($("tx-buy").value), sell = new Date($("tx-sell").value);
    const cost = +$("tx-cost").value || 0, value = +$("tx-value").value || 0;
    const used = +$("tx-used").value || 0, slab = +$("tx-slab").value;
    const out = $("tax-out");
    if (isNaN(buy) || isNaN(sell) || sell < buy) { out.innerHTML = "<p>Check the dates: the sale must come after the purchase.</p>"; return; }
    const gain = value - cost;
    if (gain <= 0) {
      out.innerHTML = `<p class="big">A loss of ${rs(-gain)}: no tax on this sale.</p><p>A loss can be set against other gains this year, or carried forward for eight years if you file your return on time.</p>`;
      return;
    }
    let long = false, rate = slab, exempt = 0, label;
    if (kind === "equity") {
      long = isLong(buy, sell, R.equity.long_after_months);
      if (long) { rate = R.equity.ltcg; exempt = Math.max(0, R.equity.exempt - used); }
      else rate = R.equity.stcg;
    } else if (kind === "debt") {
      rate = slab;
    } else {
      long = isLong(buy, sell, R[kind].long_after_months);
      rate = long ? R[kind].ltcg : slab;
    }
    label = kind === "debt" ? "taxed at your slab rate, however long it was held" : long ? "long-term" : "short-term";
    const exemptUsed = Math.min(gain, exempt);
    const taxable = gain - exemptUsed;
    const tax = taxable * rate, cess = tax * R.cess;
    out.innerHTML =
      `<p class="big">Estimated tax: <strong>${rs(tax + cess)}</strong></p>` +
      `<dl class="facts"><dt>Gain</dt><dd>${rs(gain)} (${label})</dd>` +
      (exemptUsed ? `<dt>Tax-free under the ₹1.25 lakh limit</dt><dd>${rs(exemptUsed)}</dd>` : "") +
      `<dt>Taxed</dt><dd>${rs(taxable)} at ${(rate * 100).toFixed(1).replace(".0", "")}%</dd>` +
      `<dt>Tax + 4% cess</dt><dd>${rs(tax)} + ${rs(cess)}</dd>` +
      `<dt>You keep</dt><dd>${rs(value - tax - cess)} of ${rs(value)}</dd></dl>` +
      (kind === "equity" && !long ? `<p class="small">Held 12 months or less. Had it been held more than 12 months, this gain would count as long-term.</p>` : "");
  }
  form.addEventListener("input", calc);
  form.addEventListener("change", calc);
  calc();
})();
