# Where the site stands against the usual Indian research sites

Compared in December 2026 with what investors commonly use: Screener.in, Tickertape,
Moneycontrol, Value Research and the stock and fund pages in Groww and ET Money. "Them" means the
feature is standard on at least two of those. The goal is not to copy them: this site's edge is
plain-English explanation and honest risk numbers, and every addition should keep that.

## Where this site is already ahead

- Every number explained in one sentence, next to the number.
- Risk shown as money: "₹1 lakh at the peak became ₹0.73 lakh".
- Funds and stocks measured the same way, against the same index.
- Rolling-return consistency for every fund ("96% of 3-year periods made money").
- No ads, no login, no buy/sell calls (checked by an automatic guardrail).
- An AI research team that cites its sources.

## Gaps, most important first

| # | Gap | Them | Us | Status |
|---|-----|------|----|--------|
| 1 | Interactive price chart: 1M / 6M / 1Y / 3Y / 5Y, price in ₹, hover for the date and value | Yes | Fixed 5-year chart rebased to 100 | **Done** |
| 2 | Year-by-year returns compared with the index | Yes | No | **Done** |
| 3 | Profit margins and EPS over time | Yes | Revenue and profit only | **Done** |
| 4 | Quarterly results chart | Yes | Table only | **Done** |
| 5 | Cash flow (operating cash, capex, free cash flow) and debt over time | Yes | No | **Done** (nightly download extended) |
| 6 | Automatic "what stands out" strengths and points to check | Yes (pros and cons) | No | **Done** (neutral wording, guardrail-checked) |
| 7 | Revenue missing for many companies (Yahoo renamed the line) | n/a | Broken | Fixed in PR #13 |
| 8 | 10+ years of financials | Yes | 4 years (Yahoo's limit) | Needs a new data source |
| 9 | Shareholding pattern by quarter (promoter, FII, DII, pledge) | Yes | One snapshot | Needs NSE/BSE filings data |
| 10 | Historical P/E band (is today's P/E high for this stock?) | Yes | No | **Done** (P/E at each year end vs today) |
| 11 | Dividend history | Yes | Yield only | **Done** (dividends per share by year) |
| 12 | Corporate announcements, annual reports, concall links | Yes | No | Link out to NSE/BSE pages; later |
| 13 | Stock screener (filter by P/E, ROE, debt, returns) | Yes | Sort and sector filter only | **Done** (screener.html) |
| 14 | Compare two stocks or two funds side by side | Yes | No | **Done** (compare.html) |
| 15 | Fund expense ratio, holdings, manager, AUM | Yes | Not shown (noted on each page) | **Expense ratio done** (AMFI TER, nightly); holdings, manager, AUM later |
| 16 | Watchlist, alerts, portfolio tracker | Yes (login) | No | **Watchlist done** (kept in the browser, no login); alerts and portfolio later |
| 17 | Technical indicators (RSI, moving averages) on the chart | Tickertape, Moneycontrol | AI tool only | Later; keep it explanatory |
| 18 | Hindi and other Indian languages | Some | English only | Later |

## Launch checklist (not features)

- Contact email in `config/site.json`, so visitors can report a wrong number.
- Visitor stats: GoatCounter code in `config/site.json` (free, no cookies).
- Optional custom domain.
- Refresh `data/macro/india_policy.json` after each RBI meeting (next: 3-5 Feb 2027).
- Have someone familiar with SEBI rules read the Disclaimer and Terms pages.

## Added in round 5

- SIP returns (₹5,000 a month, XIRR over 1/3/5 years) on every fund and stock page, against the Nifty 50.
- "This week" page and a home-page teaser: indices, sector moves, biggest gainers and fallers, 52-week highs and lows, fund categories.
- Watchlist ("My list"), stored only in the visitor's browser.
- Tax on investment gains: rules table for 2026-27 and a calculator (`src/indiainvest/web/tax.py` holds the rates; update after each budget).
- Dark mode (follows the device, with a button in the footer) and print-friendly pages.
- Launch settings: `config/site.json` takes `contact_email`, `goatcounter_code` and `google_site_verification`; each turns on when filled in.
