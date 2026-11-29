# India Invest Guide

An open research project that analyses Indian **equities** and **mutual funds** from public data
and explains every number in plain language for investors starting from zero.

**Latest results → [reports/market_snapshot.md](reports/market_snapshot.md)** (refreshed automatically every trading night)

> Educational analysis only. Not investment advice and not a buy/sell/hold recommendation.

## What it does today

**Mutual funds**: every Direct-plan, Growth-option fund in nine SEBI equity categories
(Large Cap, Large & Mid Cap, Flexi Cap, Multi Cap, Mid Cap, Small Cap, Focused, Value, ELSS):
- 1, 3 and 5-year CAGR, volatility, Sharpe and Sortino ratios, worst fall (max drawdown)
- Beta and alpha against a Nifty 50 index fund
- 3-year rolling returns: how consistent the fund was, whatever the start date
- Percentile ranking within its category, and the share of each category that beat the index

**Equities**: Nifty 50 stocks:
- The same return and risk metrics as funds, so stocks and funds compare directly
- Valuation and quality ratios (P/E, P/B, ROE, margins, debt/equity)
- Each stock's P/E and P/B relative to its sector peers

**Comparison**: the typical stock vs the typical fund in each category vs the Nifty indices.

## How it works

```
Public data sources ──► scripts/update_data.py ──► data/*.csv ──► reports/market_snapshot.md
 AMFI, mfapi.in,          (GitHub Actions,          computed        plain-English report
 NSE, Yahoo Finance        every night)             metrics
```

| Folder | Contents |
|---|---|
| `src/indiainvest/data/` | Downloaders for AMFI, mfapi.in, NSE and Yahoo Finance |
| `src/indiainvest/analytics/` | Return/risk metrics, relative valuation, rankings, plain-English glossary |
| `scripts/update_data.py` | Runs the full refresh |
| `config/settings.json` | What to track: categories, stocks, indices, risk-free rate |
| `data/` | Computed results (CSV). Raw downloads are not stored in git |
| `tests/` | Automated tests, including an offline run of the full pipeline |

## Methodology notes

- **Risk-free rate** for Sharpe/Sortino is set in `config/settings.json` (close to the 91-day T-bill yield).
- **Fund benchmark** is a Nifty 50 *index fund* rather than the Nifty 50 price index, because the price
  index leaves out dividends and would make active funds look better than they are.
- **Funds under 3 years old are not ranked**, so a fund that only lived through a rising market
  can't top the table.
- **"Cheaper than peers"** compares a stock's P/E with the median of the tracked stocks in its sector.
  It describes the price; it is not a signal to buy.

## Run it yourself

```bash
pip install -r requirements.txt
python scripts/update_data.py      # downloads data and rebuilds the report
pytest                             # runs the tests
```

## Roadmap

- [x] Equity and mutual fund data pipeline, metrics and comparison
- [ ] Fund expense ratios and portfolio holdings
- [ ] Company deep-dives: financial statements and DCF valuation
- [ ] Bonds and government securities
- [ ] Commodities (gold, silver, crude)
- [ ] Macro and industry research (RBI, inflation, GDP, sector data)
- [ ] Investor education and risk-profile module
- [ ] Web app

## Data sources

[AMFI](https://www.amfiindia.com) · [mfapi.in](https://www.mfapi.in) · [NSE](https://www.nseindia.com) ·
Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance)
