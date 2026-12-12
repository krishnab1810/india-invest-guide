"""Tax on investment gains: a plain explainer and a calculator (tax.html).

Rates are data, kept in RULES with the year they were checked, so they are easy to update after a budget.
"""

from __future__ import annotations

import json

from .fmt import esc

RULES = {
    "year": "2026-27",
    "checked": "December 2026",
    "source": "Finance Act 2024 rates, unchanged by Budget 2026 and carried into the Income-tax Act, 2025",
    "cess": 0.04,
    "equity": {"long_after_months": 12, "stcg": 0.20, "ltcg": 0.125, "exempt": 125000},
    "gold_etf": {"long_after_months": 12, "ltcg": 0.125},        # listed: short-term at slab
    "gold_fund": {"long_after_months": 24, "ltcg": 0.125},       # unlisted fund of funds
}

ROWS = [
    ("Shares listed in India, equity mutual funds and equity ETFs",
     "More than 12 months", "20%", "12.5% on gains above ₹1.25 lakh a year"),
    ("Debt mutual funds bought on or after 1 April 2023", "Any period", "Your income-tax slab rate",
     "Your income-tax slab rate (no long-term benefit)"),
    ("Gold and silver ETFs (listed)", "More than 12 months", "Your slab rate", "12.5%"),
    ("Gold and silver mutual funds (fund of funds)", "More than 24 months", "Your slab rate", "12.5%"),
    ("Dividends from shares or funds", "Not applicable", "Added to your income, taxed at your slab rate", "Same"),
]


def tax_page(ctx) -> str:
    rows = "".join(f"<tr><td class='text'>{esc(a)}</td><td class='text'>{esc(b)}</td><td class='text'>{esc(c)}</td>"
                   f"<td class='text'>{esc(d)}</td></tr>" for a, b, c, d in ROWS)
    r = RULES
    return f"""<h1>Tax on investment gains</h1>
<p class="lede">How profits from shares and mutual funds are taxed in India for the financial year {r['year']},
in plain words, with a calculator. Rules last checked {r['checked']}.</p>

<h2>The rules in one table</h2>
<div class="scroll"><table class="compact tax-table"><thead><tr><th class="text">What you sold</th>
<th class="text">Counts as long-term if held</th><th class="text">Short-term gain taxed at</th>
<th class="text">Long-term gain taxed at</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small muted">A 4% health and education cess is added to the tax in every case. People with very high
incomes also pay a surcharge, capped at 15% of the tax on these gains. Source: {esc(r['source'])}.</p>

<h2>Five things that trip people up</h2>
<ol class="tight">
<li><strong>The ₹1.25 lakh is per person, per year, across everything.</strong> It is not ₹1.25 lakh per stock or
per fund. It covers long-term gains on all your shares and equity funds put together.</li>
<li><strong>Every SIP instalment has its own clock.</strong> When you sell, the oldest units go first, and each
instalment is long-term only once that instalment is more than 12 months old.</li>
<li><strong>Switching funds is selling.</strong> Moving money from one fund to another, even within the same fund
house, or from a regular plan to a direct plan, counts as a sale and can create a gain.</li>
<li><strong>Losses can reduce gains.</strong> A short-term loss can be set against short- or long-term gains; a
long-term loss only against long-term gains. Unused losses can be carried forward for eight years if you file
your return on time.</li>
<li><strong>Debt funds lost their long-term benefit.</strong> Units bought from April 2023 onwards are taxed at
your slab rate however long you hold them.</li>
</ol>

<section class="calc" id="tax-calc">
<h2>Tax calculator</h2>
<p>Estimate the tax on one sale. It follows the table above and does not know your other income or losses.</p>
<form class="calc-form" id="tax-form" onsubmit="return false">
<label class="wide">What you sold<select id="tx-kind">
<option value="equity">Shares, equity fund or equity ETF</option>
<option value="debt">Debt fund (bought from April 2023)</option>
<option value="gold_etf">Gold or silver ETF</option>
<option value="gold_fund">Gold or silver fund of funds</option>
</select></label>
<label>Bought on<input type="date" id="tx-buy"></label>
<label>Sold on<input type="date" id="tx-sell"></label>
<label>Amount paid (₹)<input type="number" id="tx-cost" value="100000" min="0" step="1000"></label>
<label>Amount received (₹)<input type="number" id="tx-value" value="250000" min="0" step="1000"></label>
<label>Long-term equity gains already this year (₹)<input type="number" id="tx-used" value="0" min="0" step="1000"></label>
<label>Your income-tax slab<select id="tx-slab">
<option value="0">0%</option><option value="0.05">5%</option><option value="0.1">10%</option>
<option value="0.15">15%</option><option value="0.2">20%</option><option value="0.25">25%</option>
<option value="0.3" selected>30%</option></select></label>
</form>
<div id="tax-out" class="calc-out" aria-live="polite"></div>
<p class="small muted">An estimate for learning, not tax advice. The slab is the rate on the top part of your income
under the regime you chose. Check with a tax adviser or the Income Tax Department before filing.</p>
</section>
<script id="tax-rules" type="application/json">{json.dumps(RULES)}</script>
<script src="tax.js" defer></script>"""
