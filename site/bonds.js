// Bond price calculator: price of a coupon bond at a given yield, and what a one-point move in yields does.
(function () {
  const $ = (id) => document.getElementById(id);
  const rupee = (v) => "₹" + v.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const pct = (v, d) => (v * 100).toFixed(d === undefined ? 1 : d).replace("-", "−") + "%";
  const signed = (v) => (v > 0 ? "+" : "") + pct(v);
  const num = (id) => parseFloat($(id).value);

  // Plain coupon bond, rates as fractions (0.07 = 7%), coupons paid `freq` times a year (Indian G-secs: twice).
  function bondPrice(face, coupon, years, yieldRate, freq) {
    freq = freq || 2;
    const n = Math.round(years * freq);
    if (n <= 0) return face;
    const c = face * coupon / freq, r = yieldRate / freq;
    if (r === 0) return c * n + face;
    const disc = Math.pow(1 + r, -n);
    return c * (1 - disc) / r + face * disc;
  }
  window._bondPrice = bondPrice;

  window.bondCalc = function () {
    const out = $("bond-out");
    if (!out) return;
    const face = num("bond-face"), coupon = num("bond-coupon") / 100, years = num("bond-years"), y = num("bond-yield") / 100;
    if (!(face > 0) || !(years >= 0.5) || !(coupon >= 0) || !(y >= 0)) {
      out.innerHTML = '<p class="small muted">Enter a face value above zero, years of at least 0.5, and rates of zero or more.</p>';
      return;
    }
    const p0 = bondPrice(face, coupon, years, y);
    const yDown = Math.max(y - 0.01, 0), yUp = y + 0.01;
    const down = bondPrice(face, coupon, years, yDown), up = bondPrice(face, coupon, years, yUp);
    out.innerHTML = '<dl class="facts big">' +
      `<dt>Price at ${pct(y, 2)} yield</dt><dd>${rupee(p0)} <span class="muted small">(${Math.abs(p0 - face) < 0.005 ? "equal to" : p0 > face ? "premium to" : "discount to"} face value of ${rupee(face)})</span></dd>` +
      `<dt>If yields fall to ${pct(yDown, 2)}</dt><dd>${rupee(down)} <span class="muted small">(${signed(down / p0 - 1)})</span></dd>` +
      `<dt>If yields rise to ${pct(yUp, 2)}</dt><dd>${rupee(up)} <span class="muted small">(${signed(up / p0 - 1)})</span></dd>` +
      "</dl>" +
      '<p class="small muted">Semi-annual coupons. A bond held to maturity returns its face value regardless of the price in between.</p>';
  };
  if ($("bond-out")) window.bondCalc();
})();
