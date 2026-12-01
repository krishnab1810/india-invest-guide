---
name: relative-valuation
description: Value an Indian stock against its sector peers on multiples (P/E, P/B, earnings yield) adjusted for quality (ROE, growth, debt). Use for "is X expensive?" or "X vs its peers".
---

1. `peers` for the company; add relevant non-Nifty peers via extra_symbols when the sector has few
   tracked Nifty 500 members (e.g. other large and mid-cap competitors). Check `peer_basis` in the result: if it is "sector" and
   the note warns that peers are in different businesses (Reliance next to ONGC and Coal India), name the
   real competitors yourself and call `peers` again with extra_symbols, or say the comparison is weak.
2. Choose the right multiple and say why:
   - Banks, NBFCs, insurers: P/B with ROE (book value drives their earnings).
   - Most other companies: P/E, cross-checked with earnings yield (1/P/E) against the RBI repo rate
     from `india_policy` to show what a rupee of share price "earns" vs a safe rate.
   - Loss-making companies: P/E is meaningless; say so and use P/B or revenue growth instead.
3. Adjust for quality: a higher multiple can be justified by higher ROE, faster growth or lower debt.
   State whether this company's premium or discount looks explained by its quality numbers.
4. Present a peer table (symbol, P/E, P/B, ROE, growth, debt/equity) and a 3-4 sentence conclusion
   using descriptive words: "trades at a premium/discount to peers", never "cheap so buy".
