"""Disclaimer, Privacy and Terms pages. Plain language; the owner should have a lawyer review them."""

from __future__ import annotations

from html import escape

from .site import SITE, contact_html

UPDATED = "1 December 2026"


def _contact() -> str:
    c = contact_html()
    return f"Write to us at {c}." if c else "A contact address will be published here before launch."


def disclaimer_page(ctx: dict) -> str:
    name = escape(SITE["name"])
    return f"""<div class="prose"><h1>Disclaimer</h1>
<p class="lede">{name} is a learning and research tool. Please read this before relying on anything you see here.</p>
<h2>Not advice, not a recommendation</h2>
<p>Everything on this website is general information and education. It is <strong>not investment advice</strong>,
not a research report or recommendation, and not an offer or invitation to buy, sell or hold any share, mutual
fund, bond, commodity, IPO or other security. We do not give target prices, stop-losses or amounts to invest, and we
do not say whether any security is cheap enough, good enough or safe enough for you.</p>
<h2>We are not a SEBI-registered adviser</h2>
<p>This website is not a SEBI-registered investment adviser or research analyst. If you want advice that takes your own
goals, income and risk into account, speak to an investment adviser registered with the Securities and Exchange Board of
India (SEBI). You can check registration on <a href="https://www.sebi.gov.in">SEBI's website</a>.</p>
<h2>Risk</h2>
<p>Investments in securities are subject to market risks, and you can lose some or all of your money. Mutual fund
investments are subject to market risks; read all scheme-related documents carefully. Past performance, returns and
rankings shown here do not predict future results. Where a page describes a "bull case" and a "bear case", both are
possibilities to understand, not forecasts.</p>
<h2>AI-written reports</h2>
<p>The Research section is written by an AI system using the public data tools described on the About page. An automatic check
looks for buy or sell language, and every number is meant to carry a source, but the reports are not reviewed line by line by a
person and can contain mistakes. Check important facts with the original source.</p>
<h2>Data</h2>
<p>Figures come from public sources such as AMFI, RBI, Yahoo Finance, FRED, the World Bank and news feeds, and may be delayed,
incomplete or wrong. We do not guarantee accuracy or completeness. Each page shows when the data was last updated.</p>
<h2>No conflicts we know of</h2>
<p>We do not earn commission, fees or advertising money from any fund house, broker, company or product mentioned here.</p>
<h2>Questions</h2>
<p>{_contact()}</p></div>"""


def terms_page(ctx: dict) -> str:
    name = escape(SITE["name"])
    return f"""<div class="prose"><h1>Terms of use</h1>
<p class="small muted">Last updated {UPDATED}.</p>
<p>By using {name} you agree to these terms. If you do not agree, please do not use the website.</p>
<h2>Using the website</h2>
<p>The website is free and is meant for your personal learning. Please do not copy it wholesale, present its content as your
own advice, or use it to mislead anyone about what a security will do.</p>
<h2>No advice, no guarantee</h2>
<p>The content is general information, as explained in the <a href="disclaimer.html">Disclaimer</a>. It is provided "as is",
without any promise that it is accurate, complete, current or suitable for your needs.</p>
<h2>Your decisions are yours</h2>
<p>Any decision you make about money is your own responsibility. To the fullest extent the law allows, we are not
liable for any loss or damage that results from using, or being unable to use, this website.</p>
<h2>Third-party data and links</h2>
<p>Data and names belong to their respective owners, and we use them for information only. Links to other sites are for
convenience; we do not control them and are not responsible for what they say or do.</p>
<h2>Changes</h2>
<p>We may change the website or these terms at any time. The date above shows the latest update.</p>
<h2>Law</h2>
<p>These terms are governed by the laws of India.</p>
<h2>Contact</h2>
<p>{_contact()}</p></div>"""


def privacy_page(ctx: dict) -> str:
    name = escape(SITE["name"])
    counter = bool(SITE["goatcounter_code"])
    stats = ("""<h2>Visitor counts</h2>
<p>To learn which pages are useful, we use GoatCounter, a privacy-focused page-view counter. It sets no cookies, does not build a
profile of you and does not keep your IP address. It records only things like which page was opened and the country, browser
and screen size, in totals.</p>""" if counter else """<h2>Visitor counts</h2>
<p>We do not currently run any analytics or tracking tools on this website.</p>""")
    return f"""<div class="prose"><h1>Privacy</h1>
<p class="small muted">Last updated {UPDATED}.</p>
<p>The short version: {name} has no accounts, no ads and no sign-up, and it does not ask for your personal details.</p>
<h2>What stays in your browser</h2>
<p>The search box and the calculators run entirely in your browser. What you type into them is not sent to us.</p>
<h2>Cookies and fonts</h2>
<p>This website does not set cookies. Its fonts are served from the website itself, not from another company.</p>
{stats}
<h2>Server records</h2>
<p>Like every website, the company that hosts it may keep ordinary technical records of requests, such as IP address and time,
for security and reliability. We do not use them to identify visitors.</p>
<h2>Other websites</h2>
<p>Links to other websites (for example SEBI, NSE, BSE or AMFI) are governed by those websites' own policies.</p>
<h2>Contact</h2>
<p>{_contact()}</p></div>"""
