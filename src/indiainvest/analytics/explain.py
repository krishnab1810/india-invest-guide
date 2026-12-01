"""Plain-English explanations of every metric, for investors with zero background.

These strings are reused by the reports now and by the app later.
"""

GLOSSARY = {
    "cagr": ("CAGR (compound annual growth rate)",
             "The steady yearly growth rate that would turn the starting value into the "
             "ending value. A 3-year CAGR of 12% means ₹100 grew to about ₹140 in 3 years."),
    "volatility": ("Volatility",
                   "How much the price swings up and down in a typical year. Higher means a "
                   "bumpier ride: 15% is calm for stocks, 30%+ is very jumpy."),
    "sharpe": ("Sharpe ratio",
               "Extra return earned above a risk-free government bill, per unit of volatility. "
               "Above 1 is good; below 0 means a safe bill would have done better."),
    "sortino": ("Sortino ratio",
                "Like Sharpe, but only counts the bad swings (falls), not the good ones. "
                "Useful because investors mind losses more than surprise gains."),
    "max_drawdown": ("Maximum drawdown",
                     "The biggest fall from a peak to a low. -35% means at the worst point an "
                     "investor who bought at the top was down 35%. Ask yourself: could I sit through that?"),
    "beta": ("Beta",
             "How strongly it moves with the market. 1 = moves with Nifty; 1.3 = tends to move 30% "
             "more than Nifty in both directions; 0.7 = calmer than the market."),
    "alpha": ("Alpha",
              "Return beyond what its beta alone would predict. Positive alpha suggests skill or an "
              "edge; it can also be luck over short periods."),
    "rolling": ("Rolling returns",
                "Returns for every possible 3-year holding period, not just one start date. Shows "
                "how consistent an investment was, whenever you happened to buy."),
    "pe": ("P/E (price to earnings)",
           "How many rupees investors pay for ₹1 of the company's yearly profit. A P/E of 25 means "
           "₹25 for every ₹1 of profit. High P/E = market expects strong growth (or it's expensive)."),
    "pb": ("P/B (price to book)",
           "Share price compared with the company's net worth per share on its balance sheet. "
           "Most useful for banks and financial companies."),
    "roe": ("ROE (return on equity)",
            "Profit earned for every ₹100 of shareholders' money. 15%+ is generally strong for Indian companies."),
    "debt_to_equity": ("Debt to equity",
                       "How much the company has borrowed compared with its own money. Above 1 means "
                       "more borrowing than own capital. Banks are judged differently because lending is their business."),
    "earnings_yield": ("Earnings yield",
                       "1 ÷ P/E. The profit you 'get' per ₹100 invested, comparable with an FD or bond rate."),
    "nav": ("NAV (net asset value)",
            "The price of one unit of a mutual fund, calculated once each day from everything the fund owns."),
    "direct_plan": ("Direct plan",
                    "The version of a fund bought without a distributor. Lower costs than the Regular "
                    "plan, so higher returns on the same portfolio."),
    "expense_ratio": ("Expense ratio",
                      "The yearly fee a fund charges, taken out of the NAV automatically. 1% means ₹1 a "
                      "year for every ₹100 invested."),
    "ipo": ("IPO (initial public offering)",
            "The first time a company sells its shares to the public. After it, the shares trade on the stock "
            "exchange like any other."),
    "price_band": ("Price band",
                   "The range, such as ₹95 to ₹100, within which you may bid in an IPO. The final price is set "
                   "inside the band after bidding closes."),
    "ofs": ("Offer for sale (OFS)",
            "Existing owners selling part of their shares in an IPO. The company itself receives none of that "
            "money; only a fresh issue brings money into the company."),
    "anchor_investor": ("Anchor investor",
                        "A large institution that buys a block of shares at a fixed price the day before an IPO "
                        "opens, and agrees not to sell them for 30 to 90 days."),
    "gmp": ("Grey market premium (GMP)",
            "An unofficial price people quote for an IPO's shares before they list. It is not regulated or "
            "reported by the exchanges, and it has often been wrong about the listing price."),
    "bond_yield": ("Bond yield",
                   "The yearly return you would earn on a bond at its current price if you held it to maturity. "
                   "When a bond's price falls its yield rises, and the other way round."),
    "term_spread": ("Term spread (yield gap)",
                    "The 10-year government bond yield minus the 3-month rate. A negative gap has often come "
                    "before slowdowns, but it is a pattern, not a rule."),
    "real_yield": ("Yield after inflation",
                   "A bond yield minus inflation. It shows roughly how much your money grows in buying power, "
                   "not just in rupees."),
    "correlation": ("Correlation",
                    "How closely two things move together, from −1 (always opposite) to +1 (always together). "
                    "Near 0 means they have moved mostly independently. It describes the past and can change."),
}


def explain(key: str) -> str:
    title, text = GLOSSARY[key]
    return f"**{title}:** {text}"


DISCLAIMER = (
    "This is educational analysis built from public data. It is not investment advice "
    "and not a recommendation to buy, sell or hold any security. Past returns do not "
    "predict future returns. Data can be delayed or wrong; check official sources before acting."
)
