// IPO calculator: cost of a lot, most lots a retail bid can hold, and the result at a listing price.
(function () {
  const $ = (id) => document.getElementById(id);
  const RETAIL_LIMIT = 200000;
  const rupee = (v) => "₹" + Math.round(v).toLocaleString("en-IN");
  const pct = (v) => (v * 100).toFixed(1).replace("-", "−") + "%";
  const num = (id) => parseFloat($(id).value);

  function lotCost(price, lot) { return price * lot; }
  function maxRetailLots(price, lot, limit) { return Math.max(1, Math.floor((limit || RETAIL_LIMIT) / lotCost(price, lot))); }
  function listingResult(issue, listed, lot, lots) {
    const shares = lot * lots, paid = shares * issue, worth = shares * listed;
    return { shares: shares, paid: paid, worth: worth, gain: worth - paid, gainPct: listed / issue - 1 };
  }
  window._ipo = { lotCost: lotCost, maxRetailLots: maxRetailLots, listingResult: listingResult };

  window.ipoCalc = function () {
    const out = $("ipo-out");
    if (!out) return;
    const price = num("ipo-price"), lot = num("ipo-lot"), lots = num("ipo-lots"), listed = num("ipo-list");
    if (!(price > 0) || !(lot >= 1) || !(lots >= 1) || !(listed >= 0)) {
      out.innerHTML = '<p class="small muted">Enter a price above zero, a lot size and lots of at least 1, and a listing price of zero or more.</p>';
      return;
    }
    const cost = lotCost(price, lot), maxLots = maxRetailLots(price, lot);
    const r = listingResult(price, listed, Math.floor(lot), Math.floor(lots));
    const sign = r.gain > 0 ? "+" : r.gain < 0 ? "−" : "";
    out.innerHTML = '<dl class="facts big">' +
      `<dt>One lot costs</dt><dd>${rupee(cost)}</dd>` +
      `<dt>Most lots a retail bid can hold</dt><dd>${maxLots} <span class="muted small">(${rupee(maxLots * cost)} of the ₹2,00,000 limit${cost > RETAIL_LIMIT ? "; one lot is already above the limit" : ""})</span></dd>` +
      `<dt>Paid for ${r.shares.toLocaleString("en-IN")} shares</dt><dd>${rupee(r.paid)}</dd>` +
      `<dt>Worth at the listing price</dt><dd>${rupee(r.worth)}</dd>` +
      `<dt>Difference</dt><dd>${sign}${rupee(Math.abs(r.gain))} <span class="muted small">(${pct(r.gainPct)})</span></dd>` +
      "</dl>";
  };
  if ($("ipo-out")) window.ipoCalc();
})();
