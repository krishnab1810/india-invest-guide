# Research simulation

_Run 10 Dec 2026, 02:46 IST. Real data, no AI model: each scenario follows a research skill's data steps and checks the results._

**6 of 8 scenarios passed.**

| Scenario | Skill | Result | Tool calls | Checks passed | Warnings |
|---|---|---|---|---|---|
| Company snapshot: Reliance | company-snapshot | pass | 4 | 5/5 | 0 |
| Full analysis data: HDFC Bank | full-analysis | pass | 9 | 10/10 | 0 |
| DCF valuation: Asian Paints | dcf-valuation | FAIL | 3 | 3/3 | 0 |
| USD reporter: Infosys | full-analysis | FAIL | 3 | 2/2 | 0 |
| Fund comparison: Parag Parikh vs HDFC Flexi Cap | fund-comparison | pass | 5 | 8/8 | 0 |
| India macro outlook | india-macro-outlook | pass | 5 | 6/6 | 1 |
| Gold, bonds and debt funds | india-macro-outlook | pass | 3 | 5/5 | 0 |
| Sector review: banks | sector-review | pass | 1 | 3/3 | 0 |

## Company snapshot: Reliance

Quote, profile, peers and news for one company.

- ✅ price is positive: ₹1327.0999755859375
- ✅ quote and profile prices agree (±5%): quote ₹1327.1 vs profile ₹1324.9
- ✅ market cap available: ₹1,792,917 cr (computed from price × shares)
- ✅ P/E is blank or positive: P/E 21.834213
- ✅ peer table includes the company: 9 rows
- ✅ news found: 12 headlines
- ✅ ownership data present: 0.51862997

<details><summary>Key numbers</summary>

```json
{
  "price": 1327.099976,
  "pe": 21.834213,
  "market_cap_crore": 1792917.3,
  "sector": "Energy",
  "peers": 9,
  "held_by_promoters_insiders": 0.51863,
  "held_by_institutions": 0.28489,
  "pe_vs_peers": "more expensive than peers"
}
```
</details>

## Full analysis data: HDFC Bank

Statements, performance, technicals and macro for a bank.

- ✅ at least 3 annual income statements: 4
- ✅ quarterly results available: 2
- ✅ balance sheet available: 4
- ✅ latest net income present: 70479.34
- ✅ statement currency stated: INR
- ✅ beta in a plausible range (0–3): 1.0720509989005957
- ✅ 5-year history available
- ✅ RSI between 0 and 100: 69.73038673518683
- ✅ USD/INR plausible (60–130): 92.427001953125
- ✅ RBI repo rate plausible (2–10%): 0.055

<details><summary>Key numbers</summary>

```json
{
  "net_income_latest": 70479.34,
  "units": "₹ crore (EPS in ₹, shares as count)",
  "cagr_3y": 0.03238,
  "beta_3y": 1.072051,
  "max_drawdown_5y": -0.317356,
  "rsi_14": 69.730387,
  "roe": 0.11005,
  "pb": 2.194565
}
```
</details>

## DCF valuation: Asian Paints

Free cash flow → growth → cost of equity → DCF with sensitivity.

**Stopped:** IndexError: list index out of range

- ✅ reports in INR: INR
- ✅ free cash flow history (≥3 years): [2747.82, 3607.52, 2593.89, 5600.86]
- ✅ average free cash flow positive: ₹3,934 cr

## USD reporter: Infosys

Statements reported in USD, converted to rupees.

**Stopped:** TypeError: unsupported operand type(s) for *: 'NoneType' and 'float'

- ✅ reporting currency detected: USD
- ✅ warning given when not INR: This company reports in USD, not rupees. Convert with USD/IN

## Fund comparison: Parag Parikh vs HDFC Flexi Cap

Search, profile and rank two funds.

- ✅ fund found: parag parikh flexi: 1 matches
- ✅ parag parikh flexi: beta plausible (0.3–1.5): 0.6469299053625884
- ✅ fund found: hdfc flexi cap: 1 matches
- ✅ hdfc flexi cap: beta plausible (0.3–1.5): 0.8600249953382786
- ✅ ranking returns funds
- ✅ both funds in the same category: Flexi Cap Fund / Flexi Cap Fund
- ✅ live profile matches nightly ranking: Parag Parikh Flexi Cap Fund (3Y CAGR within 1 pt): difference 0.00 pts
- ✅ live profile matches nightly ranking: HDFC Flexi Cap Fund (3Y CAGR within 1 pt): difference 0.00 pts

<details><summary>Key numbers</summary>

```json
{
  "funds": [
    {
      "name": "Parag Parikh Flexi Cap Fund",
      "cagr_3y": 0.120674,
      "cagr_5y": 0.122669,
      "sharpe_3y": 0.555743,
      "max_drawdown_5y": -0.175669,
      "category_rank": 9.0
    },
    {
      "name": "HDFC Flexi Cap Fund",
      "cagr_3y": 0.157567,
      "cagr_5y": 0.184607,
      "sharpe_3y": 0.753451,
      "max_drawdown_5y": -0.13321,
      "category_rank": 4.0
    }
  ]
}
```
</details>

## India macro outlook

RBI, inflation, growth, market gauges and news.

- ⚠️ RBI policy file is current (next meeting not yet passed): next meeting 2026-12-02 to 2026-12-04; update data/macro/india_policy.json after it
- ✅ at least 5 years of GDP data: 12
- ✅ at least 5 years of CPI data: 12
- ✅ market gauge present: Nifty 50
- ✅ market gauge present: India VIX (expected volatility)
- ✅ market gauge present: USD/INR
- ✅ market gauge present: Brent crude (USD/bbl)
- ✅ RBI news found: 12

<details><summary>Key numbers</summary>

```json
{
  "repo_rate": 0.055,
  "stance": "calibrated tightening",
  "next_meeting": "2026-12-02 to 2026-12-04",
  "cpi_latest": 0.048,
  "gdp_latest_year": [
    "2025",
    7.566662
  ],
  "india_vix": 14.43,
  "brent": 87.970001,
  "top_headline": "Press Releases"
}
```
</details>

## Gold, bonds and debt funds

Gold in rupees vs gold ETFs, government bond yields, liquid funds.

- ✅ gold price in rupees per 10 g is plausible (₹30,000–₹3,00,000): ₹114801.62719904352
- ✅ gold ETF has 3 years of history
- ✅ gold ETF and international gold in ₹ agree over 3 years (within 4 pts a year): 2.7 pts
- ✅ 10-year G-sec yield plausible (4–10%): 0.0738
- ✅ bond data is recent (within 6 months): 2026-10
- ✅ liquid funds are steady (median volatility under 2%): 0.001687

<details><summary>Key numbers</summary>

```json
{
  "gold_per_10g": 114801.627199,
  "gold_cagr_3y": 0.285937,
  "etf_cagr_3y": 0.258968,
  "gsec_10y": 0.0738,
  "gsec_month": "2026-10",
  "term_spread": 0.0177,
  "liquid_median_cagr_1y": 0.06549
}
```
</details>

## Sector review: banks

Valuation and quality across Nifty and mid-cap banks.

- ✅ at least 6 banks compared: 26
- ✅ P/B available for most banks: 26/26
- ✅ sector identified: Financial Services

<details><summary>Key numbers</summary>

```json
{
  "sector": "Financial Services",
  "banks": [
    {
      "symbol": "HDFCBANK",
      "pb": 2.194565,
      "roe": 0.11005,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "BANKBARODA",
      "pb": 0.871227,
      "roe": 0.11885,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "PNB",
      "pb": 1.096485,
      "roe": 0.15059,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "FEDERALBNK",
      "pb": 2.041959,
      "roe": 0.13272,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "IDFCFIRSTB",
      "pb": 1.447604,
      "roe": 0.06255,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "AUBANK",
      "pb": 3.327604,
      "roe": 0.15716,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "AXISBANK",
      "pb": 1.909119,
      "roe": 0.13885,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "BANDHANBNK",
      "pb": 0.975142,
      "roe": 0.07258,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "BANKINDIA",
      "pb": 0.878742,
      "roe": 0.1407,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "MAHABANK",
      "pb": 2.174897,
      "roe": 0.23286,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "CANBK",
      "pb": 0.964088,
      "roe": 0.1512,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "CENTRALBK",
      "pb": 0.739217,
      "roe": 0.1201,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "CUB",
      "pb": 1.915505,
      "roe": 0.14113,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "ICICIBANK",
      "pb": 3.06015,
      "roe": 0.1649,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "IDBI",
      "pb": 1.124164,
      "roe": 0.11817,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "INDIANB",
      "pb": 1.440173,
      "roe": 0.1614,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "IOB",
      "pb": 1.463217,
      "roe": 0.17863,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "INDUSINDBK",
      "pb": 1.121742,
      "roe": 0.04513,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "J&KBANK",
      "pb": 0.894805,
      "roe": 0.14542,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "KARURVYSYA",
      "pb": 2.138561,
      "roe": 0.20989,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "KOTAKBANK",
      "pb": 2.645889,
      "roe": 0.11835,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "RBLBANK",
      "pb": 1.481672,
      "roe": 0.04045,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "SBIN",
      "pb": 1.556577,
      "roe": 0.14672,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "UCOBANK",
      "pb": 0.860863,
      "roe": 0.08898,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "UNIONBANK",
      "pb": 1.128837,
      "roe": 0.16291,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "YESBANK",
      "pb": 1.061397,
      "roe": 0.08173,
      "pb_label": "cheaper than peers"
    }
  ]
}
```
</details>
