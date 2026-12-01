"""IPO guide page: how Indian IPOs work, what to read, and a lot-size and listing-gain calculator.

There is no live list of open or upcoming IPOs here on purpose: no open, official data feed for it is
included in this project's sources, and a stale list would mislead. The page points to the official places
that show live issues instead.
"""

from __future__ import annotations

import math

RETAIL_LIMIT = 200_000          # a retail bid may be up to ₹2 lakh at the cut-off price


# ---- the same arithmetic as site/ipo.js (tested against it) ----
def lot_cost(price: float, lot_size: int) -> float:
    return price * lot_size


def max_retail_lots(price: float, lot_size: int, limit: float = RETAIL_LIMIT) -> int:
    """Most lots a retail bid can hold within the limit; at least 1 when a single lot is already above it."""
    return max(1, math.floor(limit / lot_cost(price, lot_size)))


def listing_result(issue_price: float, listing_price: float, lot_size: int, lots: int) -> dict:
    shares = lot_size * lots
    paid, worth = shares * issue_price, shares * listing_price
    return {"shares": shares, "paid": paid, "worth": worth, "gain": worth - paid,
            "gain_pct": listing_price / issue_price - 1}


def _disclaimer() -> str:
    return ('<p class="disclaimer">Educational information only. Nothing here tells you to apply for or avoid any '
            'IPO. Rules and limits change: each issue\'s own prospectus states its exact terms.</p>')


def ipo_page(ctx: dict) -> str:
    return f"""<div class="prose"><h1>IPOs</h1>
<p class="lede">How a company's first public share sale works in India, who can take part, what to read before
anyone decides, and a calculator for the arithmetic.</p>

<div class="note"><p><strong>No live list here.</strong> We have no open, official feed of IPOs that are open or
coming up, and an out-of-date list would do more harm than good. For live issues use the official pages in
<a href="#where">Where to look</a>.</p></div>

<h2>What an IPO is</h2>
<p>An initial public offering (IPO) is the first time a company sells its shares to the public. Afterwards the
shares trade on the stock exchange like any other. The money can go to the company (a <strong>fresh issue</strong>),
to existing owners who are selling part of their holding (an <strong>offer for sale, OFS</strong>), or both.
This matters: in a pure OFS the company receives nothing.</p>

<h2>Step by step</h2>
<div class="scroll"><table class="data textual">
<thead><tr><th>Stage</th><th>What happens</th></tr></thead>
<tbody>
<tr><td>Draft prospectus (DRHP)</td><td>The company files its draft with SEBI, the market regulator, and it is made public for comments.</td></tr>
<tr><td>SEBI observations</td><td>SEBI reviews the draft and may ask for changes before the company can go ahead.</td></tr>
<tr><td>Final prospectus (RHP) and price band</td><td>The company announces a price band (a range, for example ₹95 to ₹100), the lot size and the dates.</td></tr>
<tr><td>Anchor round</td><td>One working day before opening, large institutions buy a part of the shares at a fixed price.</td></tr>
<tr><td>Bidding window</td><td>The issue is open for at least 3 working days. You bid through your broker or bank app; the money is blocked in your account, not paid yet (ASBA, via UPI).</td></tr>
<tr><td>Allotment</td><td>If there are more bids than shares, retail applicants are chosen by lottery. Money for unallotted bids is unblocked. Allotment status can be checked on the registrar's website.</td></tr>
<tr><td>Listing</td><td>Shares start trading on the exchange within 3 working days of the issue closing.</td></tr>
</tbody></table></div>

<h2>Who can bid, and how much</h2>
<div class="scroll"><table class="data textual">
<thead><tr><th>Category</th><th>Who</th><th>Typical share of the issue*</th></tr></thead>
<tbody>
<tr><td>Retail individual investors</td><td>Individuals bidding up to ₹2,00,000 in total</td><td>at least 35%</td></tr>
<tr><td>Non-institutional investors</td><td>Individuals, firms and trusts bidding above ₹2,00,000</td><td>at least 15%</td></tr>
<tr><td>Qualified institutional buyers</td><td>Mutual funds, insurers, banks, foreign funds</td><td>up to 50%, part of it kept for anchor investors</td></tr>
</tbody></table></div>
<p class="small muted">*Common split for a profitable company; each issue's prospectus gives the real split.
A bid is made in whole <strong>lots</strong>. SEBI's rules keep the cost of one lot at the top of the price band
at roughly ₹14,000 to ₹15,000 for mainboard issues.</p>

<h2>Mainboard and SME issues</h2>
<div class="scroll"><table class="data textual">
<thead><tr><th></th><th>Mainboard</th><th>SME platform</th></tr></thead>
<tbody>
<tr><td>Company size</td><td>Larger, established companies</td><td>Small companies; the exchanges run separate SME platforms</td></tr>
<tr><td>Minimum bid</td><td>About ₹14,000 to ₹15,000</td><td>Usually much higher, often over ₹1,00,000</td></tr>
<tr><td>Trading after listing</td><td>Usually liquid</td><td>Often thin: fewer buyers and sellers, so prices can jump and it can be hard to sell</td></tr>
<tr><td>Disclosure and track record</td><td>More</td><td>Less; read the risk factors with extra care</td></tr>
</tbody></table></div>

<h2>What to read in the prospectus</h2>
<p>The RHP is long, but a few parts do most of the work. This list is about understanding the company, not a signal either way.</p>
<ul>
<li><strong>Objects of the issue:</strong> what will the money be used for? Repaying debt, building capacity and
acquisitions say different things about the business.</li>
<li><strong>Fresh issue versus OFS:</strong> how much goes to the company and how much to the sellers.</li>
<li><strong>Three years of restated financials:</strong> sales, profit, cash flow and debt. Is profit real cash, or only on paper?</li>
<li><strong>Valuation:</strong> the P/E at the top of the price band, set beside listed companies in the same line of business.</li>
<li><strong>Promoter holding:</strong> before and after the issue, and any promoter pledges.</li>
<li><strong>Risk factors and litigation:</strong> especially customer concentration, regulatory cases and related-party deals.</li>
<li><strong>Who the anchor investors are:</strong> shown in the anchor allotment notice.</li>
<li><strong>Lock-ins:</strong> anchor shares are locked for 30 days (half) and 90 days (the rest), and promoters' minimum
holding for 18 months, so more shares can reach the market when these end.</li>
</ul>

<section class="calc" id="ipo-calc">
<h2>Lot size and listing-day calculator</h2>
<form class="calc-form" oninput="ipoCalc()" onsubmit="return false">
<label>Issue price (₹)<input type="number" id="ipo-price" value="100" min="1" step="0.5"></label>
<label>Lot size (shares)<input type="number" id="ipo-lot" value="150" min="1" step="1"></label>
<label>Lots allotted<input type="number" id="ipo-lots" value="1" min="1" step="1"></label>
<label>Listing price (₹)<input type="number" id="ipo-list" value="112" min="0" step="0.5"></label>
</form>
<div id="ipo-out" class="calc-out" aria-live="polite"></div>
<p class="small muted">The numbers above are made up so you can see how it works. Replace them with an issue's
real price, lot size and listing price. Ignores brokerage, taxes and any later price change.</p>
</section>

<h2>Common misunderstandings</h2>
<ul>
<li><strong>"Grey market premium (GMP) tells you the listing price."</strong> It is an unofficial,
unregulated quote traded outside the exchanges, and it has often been wrong.</li>
<li><strong>"Heavily subscribed means a good company."</strong> It means many people bid. It says little about the
business or the price.</li>
<li><strong>"A listing-day jump is the result."</strong> Many issues that opened higher later traded below their issue
price, and the reverse. Listing day is one day.</li>
<li><strong>"More applications improve the odds."</strong> Applications from the same person (the same PAN) are
treated as duplicates and can be rejected.</li>
</ul>

<h2 id="where">Where to look for live IPOs</h2>
<ul>
<li><a href="https://www.sebi.gov.in/filings/public-issues.html">SEBI: public issues</a>, the draft and final prospectuses as filed.</li>
<li><a href="https://www.nseindia.com">NSE</a> and <a href="https://www.bseindia.com">BSE</a>: current and upcoming issues are listed on each exchange's site.</li>
<li>The issue's registrar website: allotment status after the issue closes.</li>
</ul>
<p>Terms used here (<a href="learn.html#ipo">IPO</a>, <a href="learn.html#price_band">price band</a>,
<a href="learn.html#ofs">OFS</a>, <a href="learn.html#anchor_investor">anchor investor</a>,
<a href="learn.html#gmp">GMP</a>) are explained on the Learn page.</p>
{_disclaimer()}</div>
<script src="ipo.js"></script>"""
