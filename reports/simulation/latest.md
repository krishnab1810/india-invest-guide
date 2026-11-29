# Research simulation

_Run 29 Nov 2026, 17:11 IST. Real data, no AI model: each scenario follows a research skill's data steps and checks the results._

**8 of 8 scenarios passed.**

| Scenario | Skill | Result | Tool calls | Checks passed | Warnings |
|---|---|---|---|---|---|
| Company snapshot: Reliance | company-snapshot | pass | 4 | 6/6 | 0 |
| Full analysis data: HDFC Bank | full-analysis | pass | 9 | 10/10 | 0 |
| DCF valuation: Asian Paints | dcf-valuation | pass | 5 | 5/5 | 0 |
| USD reporter: Infosys | full-analysis | pass | 3 | 4/4 | 0 |
| Fund comparison: Parag Parikh vs HDFC Flexi Cap | fund-comparison | pass | 5 | 8/8 | 0 |
| India macro outlook | india-macro-outlook | pass | 5 | 6/6 | 0 |
| Gold, bonds and debt funds | india-macro-outlook | pass | 3 | 5/5 | 0 |
| Sector review: banks | sector-review | pass | 1 | 3/3 | 0 |

## Company snapshot: Reliance

Quote, profile, peers and news for one company.

- ✅ price is positive: ₹1382.5999755859375
- ✅ quote and profile prices agree (±5%): quote ₹1382.6 vs profile ₹1382.6
- ✅ market cap available: ₹1,871,000 cr
- ✅ market cap ≈ price × shares (±10%): ₹1,871,000 cr vs ₹1,871,000 cr
- ✅ P/E is blank or positive: P/E 22.7851
- ✅ peer table includes the company: 4 rows
- ✅ news found: 12 headlines
- ✅ ownership data present: 0.51862997

<details><summary>Key numbers</summary>

```json
{
  "price": 1382.599976,
  "pe": 22.7851,
  "market_cap_crore": 1870999.53,
  "sector": "Energy",
  "peers": 4,
  "held_by_promoters_insiders": 0.51863,
  "held_by_institutions": 0.28528,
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
- ✅ beta in a plausible range (0–3): 1.0793383386658586
- ✅ 5-year history available
- ✅ RSI between 0 and 100: 70.9858782867585
- ✅ USD/INR plausible (60–130): 92.98999786376953
- ✅ RBI repo rate plausible (2–10%): 0.055

<details><summary>Key numbers</summary>

```json
{
  "net_income_latest": 70479.34,
  "units": "₹ crore (EPS in ₹, shares as count)",
  "cagr_3y": 0.053332,
  "beta_3y": 1.079338,
  "max_drawdown_5y": -0.317356,
  "rsi_14": 70.985878,
  "roe": 0.11005,
  "pb": 2.171138
}
```
</details>

## DCF valuation: Asian Paints

Free cash flow → growth → cost of equity → DCF with sensitivity.

- ✅ reports in INR: INR
- ✅ free cash flow history (≥3 years): [2747.82, 3607.52, 2593.89, 5600.86]
- ✅ average free cash flow positive: ₹3,934 cr
- ✅ DCF value per share positive: ₹1,041
- ✅ sensitivity range brackets the base case: ₹725–₹1,980
- ✅ terminal value under 90% of total: 83%

<details><summary>Key numbers</summary>

```json
{
  "avg_fcf_3y_crore": 3934.09,
  "revenue_cagr": 0.011046,
  "growth_used": 0.04,
  "beta": 0.311,
  "cost_of_equity": 0.090215,
  "net_debt_crore": -1528.879923,
  "value_per_share": 1041.098662,
  "range": [
    724.870768,
    1979.758979
  ],
  "price": 2532.6,
  "price_vs_value": 1.432622
}
```
</details>

## USD reporter: Infosys

Statements reported in USD, converted to rupees.

- ✅ reporting currency detected: USD
- ✅ warning given when not INR: This company reports in USD, not rupees. Convert with USD/IN
- ✅ converted revenue is large-cap scale (> ₹10,000 cr): ₹187,449 cr
- ✅ price-to-sales plausible (0.2–30): 2.4877126248855217

<details><summary>Key numbers</summary>

```json
{
  "reporting_currency": "USD",
  "revenue_reported": 20158.0,
  "usd_inr": 92.989998,
  "revenue_inr_crore": 187449.237694,
  "market_cap_crore": 466319.835136,
  "price_to_sales": 2.487713
}
```
</details>

## Fund comparison: Parag Parikh vs HDFC Flexi Cap

Search, profile and rank two funds.

- ✅ fund found: parag parikh flexi: 1 matches
- ✅ parag parikh flexi: beta plausible (0.3–1.5): 0.6423251760573768
- ✅ fund found: hdfc flexi cap: 1 matches
- ✅ hdfc flexi cap: beta plausible (0.3–1.5): 0.8619173178272829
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
      "cagr_3y": 0.130461,
      "cagr_5y": 0.124355,
      "sharpe_3y": 0.657315,
      "max_drawdown_5y": -0.175669,
      "category_rank": 9.0
    },
    {
      "name": "HDFC Flexi Cap Fund",
      "cagr_3y": 0.176293,
      "cagr_5y": 0.186225,
      "sharpe_3y": 0.904331,
      "max_drawdown_5y": -0.13321,
      "category_rank": 2.0
    }
  ]
}
```
</details>

## India macro outlook

RBI, inflation, growth, market gauges and news.

- ✅ RBI policy file is current (next meeting not yet passed): 2026-12-02 to 2026-12-04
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
  "india_vix": 16.549999,
  "brent": 90.839996,
  "top_headline": "RBI MPC meeting begins; inflation, growth outlook in focus"
}
```
</details>

## Gold, bonds and debt funds

Gold in rupees vs gold ETFs, government bond yields, liquid funds.

- ✅ gold price in rupees per 10 g is plausible (₹30,000–₹3,00,000): ₹109676.98399319644
- ✅ gold ETF has 3 years of history
- ✅ gold ETF and international gold in ₹ agree over 3 years (within 4 pts a year): 0.2 pts
- ✅ 10-year G-sec yield plausible (4–10%): 0.0738
- ✅ bond data is recent (within 6 months): 2026-10
- ✅ liquid funds are steady (median volatility under 2%): 0.001689

<details><summary>Key numbers</summary>

```json
{
  "gold_per_10g": 109676.983993,
  "gold_cagr_3y": 0.259433,
  "etf_cagr_3y": 0.257824,
  "gsec_10y": 0.0738,
  "gsec_month": "2026-10",
  "term_spread": 0.0177,
  "liquid_median_cagr_1y": 0.065308
}
```
</details>

## Sector review: banks

Valuation and quality across Nifty and mid-cap banks.

- ✅ at least 6 banks compared: 16
- ✅ P/B available for most banks: 16/16
- ✅ sector identified: Financial Services

<details><summary>Key numbers</summary>

```json
{
  "sector": "Financial Services",
  "banks": [
    {
      "symbol": "HDFCBANK",
      "pb": 2.171138,
      "roe": 0.11005,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "BANKBARODA",
      "pb": 0.813244,
      "roe": 0.11885,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "PNB",
      "pb": 1.046346,
      "roe": 0.15059,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "FEDERALBNK",
      "pb": 2.078918,
      "roe": 0.13272,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "IDFCFIRSTB",
      "pb": 1.505716,
      "roe": 0.06255,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "AXISBANK",
      "pb": 1.8577,
      "roe": 0.13885,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "BSE",
      "pb": 17.598173,
      "roe": 0.38667,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "BAJFINANCE",
      "pb": 5.455813,
      "roe": 0.19026,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "BAJAJFINSV",
      "pb": 3.526123,
      "roe": 0.15216,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "HDFCLIFE",
      "pb": 6.737849,
      "roe": 0.11256,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "ICICIBANK",
      "pb": 2.928027,
      "roe": 0.1649,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "JIOFIN",
      "pb": 1.146583,
      "roe": 0.01295,
      "pb_label": "cheaper than peers"
    },
    {
      "symbol": "KOTAKBANK",
      "pb": 2.5505,
      "roe": 0.11835,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "SBILIFE",
      "pb": 9.073265,
      "roe": 0.13676,
      "pb_label": "more expensive than peers"
    },
    {
      "symbol": "SHRIRAMFIN",
      "pb": 1.949501,
      "roe": 0.1475,
      "pb_label": "in line with peers"
    },
    {
      "symbol": "SBIN",
      "pb": 1.544757,
      "roe": 0.14672,
      "pb_label": "cheaper than peers"
    }
  ]
}
```
</details>
