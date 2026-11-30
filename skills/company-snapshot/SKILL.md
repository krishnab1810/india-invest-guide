---
name: company-snapshot
description: A quick one-page picture of one Indian listed company - business, price, key ratios, peers and recent news. Use for "tell me about X" or a fast first look.
---

1. Confirm the NSE symbol with `quote`; note price, 1-year change and 52-week range.
2. `fundamentals`: business summary, sector, market cap, P/E, P/B, ROE, margins, debt/equity.
3. `peers`: where its P/E and P/B sit against peers. If the result warns the peers are weak, add true
   competitors via extra_symbols or say the comparison is weak; never call it "fairly valued" on weak peers.
4. `news_search` for the company (last 30 days): 3-5 most relevant headlines.
5. No specialists needed unless the user asks for depth.

Output:
- **What the company does** (2-3 sentences, plain language)
- **Key numbers** table: price, market cap (₹ crore), P/E, P/B, ROE, debt/equity, 1Y return - each with a one-line meaning
- **Compared with peers** (2-3 sentences)
- **In the news** (bullets, as headlines)
- **Research view**: valuation vs peers, one bull point, one bear point, what to watch next
