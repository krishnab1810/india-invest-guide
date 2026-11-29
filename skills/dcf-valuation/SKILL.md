---
name: dcf-valuation
description: Intrinsic value per share from a two-stage discounted cash flow with a sensitivity range, for Indian non-financial companies with positive free cash flow. Use for "what is X worth?" or "fair value of X".
---

1. Not suitable for banks/NBFCs/insurers (debt is their raw material) or companies with negative or
   very erratic free cash flow. Say so and use relative-valuation instead.
2. Inputs (cite each):
   - FCF: latest annual free cash flow from `financial_statements` (cashflow). If it swings a lot, use a
     3-year average and say so.
   - Growth for 5 years: anchor on the last 3-4 years' revenue/profit growth (compute with `calculate`),
     tempered toward India's nominal GDP growth (~10-11%) for large mature companies.
   - Terminal growth: 4-6% nominal for India; never above the discount rate minus 4 points.
   - Discount rate: cost of equity ≈ risk-free (10-year G-sec ~6.5-7%) + beta × equity risk premium
     (~6-7% for India). Show the arithmetic.
   - Net debt = total debt - cash; shares outstanding (crore) from `fundamentals`.
   - Currency check: some Indian companies (e.g. Infosys, Wipro) report in USD. If `reporting_currency`
     is not INR, convert FCF and net debt to ₹ crore with USD/INR from `market_indicators` first
     (1 USD million = USD/INR ÷ 10 ₹ crore). Every input must be in ₹ crore.
3. Run `dcf` with current_price. Report base value per share, the sensitivity range, and the share of
   value from the terminal value.
4. Explain in plain words: "If the company grows cash flow at X% for 5 years and Y% after, and investors
   need Z% a year, each share would be worth about ₹A-₹B. The current price is ₹P." Stress that small
   changes in assumptions move the answer a lot.
