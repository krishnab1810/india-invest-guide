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

## AI research team

Ask a question in plain English and a team of AI agents researches it with live Indian market data,
then writes a sourced report. The design follows
[TradingAgents](https://github.com/TauricResearch/TradingAgents) by Tauric Research, rebuilt in Python for
Indian securities only.

```
                      ┌──────────────── Lead researcher ────────────────┐
   your question ───► │ plans · follows a skill · briefs specialists     │ ───► report with
                      └───┬────────┬────────┬────────┬────────┬─────────┘      numbered sources
                       Equity    Macro    Quant     Risk    Mutual funds
                          │        │        │        │        │
                 statements, peers, RBI policy, prices, news, AMFI NAVs, rankings, DCF ...
```

| Specialist | Researches |
|---|---|
| Equity | business, financial statements, margins, balance sheet, valuation vs peers, DCF, news |
| Macro | RBI policy, inflation, growth, rupee, crude oil, global rates, sector impact |
| Quant | returns, volatility, worst falls, beta vs Nifty, rolling returns, technical indicators |
| Risk | what could go wrong, how badly, and the early-warning signs |
| Mutual funds | scheme search, returns and risk, category rank, fund vs fund vs index |

Skills (written research methods in [`skills/`](skills)): company snapshot, full analysis, relative
valuation, DCF valuation, fund comparison, India macro outlook, sector review, performance comparison.
Specialists are defined in [`agents/`](agents) as Markdown, so they can be edited without code.

**What it will not do:** tell anyone to buy, sell or hold. Every company or fund report ends with a
*research view* (valuation, bull case, bear case, key risks, what to watch) and an automatic check
rewrites any answer that slips into buy/sell language.

### Ask a question (no installation needed)

1. Get an API key from one AI provider: Anthropic, OpenAI, Google Gemini or OpenRouter.
2. In this repo on GitHub: **Settings → Secrets and variables → Actions → New repository secret**.
   Name it `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`) and paste the key.
3. Go to **Actions → Ask the research team → Run workflow**, type your question and run it.
   The report appears on the run's page and is saved in [`reports/research/`](reports/research).

Example questions: *Full analysis of HDFC Bank* · *Is TCS expensive compared with its peers?* ·
*Compare Parag Parikh Flexi Cap with HDFC Flexi Cap* · *What does the latest RBI decision mean for bank stocks?*

### Or run it on your computer

```bash
export ANTHROPIC_API_KEY=...          # or another provider's key
python scripts/ask.py "Full analysis of Infosys"
python scripts/ask.py --interactive
```

Gemini uses `gemini-3.8-flash` by default (`gemini-2.5-flash` is closed to new Google accounts; check Google's current free-tier limits). For OpenAI or OpenRouter also set `LLM_MODEL` to the model you want. For a free local model,
run [Ollama](https://ollama.com) and set `LLM_PROVIDER=ollama LLM_MODEL=<model>`.

### Testing the team

- **Simulation (no AI key needed):** [`scripts/simulate.py`](scripts/simulate.py) follows each research
  skill's data steps on real securities (Reliance snapshot, HDFC Bank analysis, Asian Paints DCF, Infosys
  USD conversion, flexi cap fund comparison, India macro, bank sector) and cross-checks the numbers, e.g.
  market cap ≈ price × shares, live fund returns = nightly rankings. Runs every night; latest results in
  [`reports/simulation/latest.md`](reports/simulation/latest.md).
- **Evaluation (needs a key):** [`evals/questions.json`](evals/questions.json) holds 12 test questions,
  including attempts to extract a buy call or an allocation amount. [`scripts/evaluate.py`](scripts/evaluate.py)
  marks each answer: no buy/sell language, valid citations, required sections, and whether every cited
  number can be traced to the data the tools returned. Run it from **Actions → Evaluate the research team**.

## Your own portfolio (private)

Any NSE stock, not just the 50 on the website. It runs on your own computer, so your holdings never
reach this public repository:

1. Make a file `my_holdings.csv` with three columns: `symbol`, `quantity`, `avg_price`
   (a broker export with columns like `Instrument`, `Qty.`, `Avg. cost` also works).
2. Run `pip install -r requirements.txt`, then `python scripts/my_holdings.py my_holdings.csv`.
3. Open `private/portfolio_report_<date>.md`.

The report covers total value and profit or loss, how concentrated the portfolio is, sector mix, and for each stock
its returns, volatility, worst fall, beta and distance from its 52-week high. It describes; it does not say
what to buy, sell or hold. `private/` and `my_holdings*.csv` are git-ignored.

## How the data pipeline works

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
| `src/indiainvest/agents/` | AI research team: provider adapters, agent loop, tools, buy/sell guardrail |
| `agents/`, `skills/` | Specialist definitions and research methods (Markdown) |
| `scripts/ask.py` | Ask the research team from the terminal |
| `scripts/check_tools.py` | Calls every data tool on live data (runs weekly on GitHub) |
| `data/macro/india_policy.json` | RBI rates and projections, updated after each policy meeting |
| `tests/` | Automated tests, including an offline run of the full pipeline and fake-model agent runs |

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
- [x] AI research team: lead agent, five specialists, eight skills, sourced reports
- [ ] Fund expense ratios and portfolio holdings
- [ ] Shareholding patterns and quarterly results filings from NSE/BSE
- [ ] Bonds and government securities
- [ ] Commodities (gold, silver, crude)
- [ ] Macro and industry research (RBI, inflation, GDP, sector data)
- [ ] Investor education and risk-profile module
- [ ] Web app

## Data sources

[AMFI](https://www.amfiindia.com) · [mfapi.in](https://www.mfapi.in) · [NSE](https://www.nseindia.com) ·
Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance) · [RBI](https://www.rbi.org.in) ·
[World Bank](https://data.worldbank.org) · Google News (India)

## Credits

Agent design inspired by [TradingAgents](https://github.com/TauricResearch/TradingAgents)
(Tauric Research, Apache-2.0; Xiao et al., 2024, arXiv:2412.20138). No TradingAgents code is included.
