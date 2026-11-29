"""Check which candidate data sources respond from this machine (used before building on them).

    python scripts/probe_sources.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiainvest.data import mutual_funds as mf  # noqa: E402

BROWSER = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124 Safari/537.36"),
    "Accept": "application/json,text/html,*/*",
    "Accept-Language": "en-IN,en;q=0.9",
}


def show(name: str, resp: requests.Response | None, err: Exception | None = None, n: int = 400) -> None:
    if err is not None:
        print(f"\n### {name}: ERROR {type(err).__name__}: {str(err)[:200]}")
        return
    body = resp.text[:n].replace("\n", " ")
    print(f"\n### {name}: HTTP {resp.status_code}, {len(resp.content)} bytes, {resp.headers.get('content-type')}")
    print(body)


def get(name: str, url: str, session: requests.Session | None = None, n: int = 400, **kw):
    s = session or requests
    try:
        r = s.get(url, headers={**BROWSER, **kw.pop("headers", {})}, timeout=30, **kw)
        show(name, r, n=n)
        return r
    except Exception as err:
        show(name, None, err)
        return None


def main() -> None:
    master = mf.fetch_amfi_nav_master()
    ppfas = master[master["scheme_code"] == 122639].iloc[0]
    isin = ppfas["isin_growth"]
    print(f"Parag Parikh Flexi Cap Direct Growth ISIN: {isin}")

    # Fund details
    get("captnemo kuvera mirror", f"https://mf.captnemo.in/kuvera/{isin}", n=1500)
    get("kuvera v5 scheme", f"https://api.kuvera.in/mf/api/v5/fund_schemes/{isin}.json", n=1500)
    get("mfapi latest", "https://api.mfapi.in/mf/122639/latest", n=300)
    get("AMFI TER page", "https://www.amfiindia.com/ter-of-mf-schemes", n=300)

    # NSE (needs a session cookie from the home page)
    s = requests.Session()
    get("NSE home (cookie)", "https://www.nseindia.com", session=s, n=100)
    get("NSE shareholding master", "https://www.nseindia.com/api/corporate-share-holdings-master?index=equities&symbol=RELIANCE",
        session=s, headers={"Referer": "https://www.nseindia.com/"}, n=800)
    get("NSE financial results", "https://www.nseindia.com/api/corporates-financial-results?index=equities&symbol=RELIANCE&period=Quarterly",
        session=s, headers={"Referer": "https://www.nseindia.com/"}, n=800)
    get("NSE quote", "https://www.nseindia.com/api/quote-equity?symbol=RELIANCE",
        session=s, headers={"Referer": "https://www.nseindia.com/"}, n=600)

    # BSE
    get("BSE shareholding", "https://api.bseindia.com/BseIndiaAPI/api/ShareHoldingPatterns/w?scripcode=500325&qtrid=",
        headers={"Referer": "https://www.bseindia.com/", "Origin": "https://www.bseindia.com"}, n=600)

    # Bonds
    for sid in ("INDIRLTLT01STM", "INDIR3TIB01STM", "IRLTLT01INM156N", "INTDSRINM193N"):
        get(f"FRED {sid}", f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", n=200)
        r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=30)
        if r.ok:
            print("  last rows:", r.text.strip().splitlines()[-3:])

    # Commodities and bond ETFs on Yahoo
    try:
        import yfinance as yf
        data = yf.download(["GC=F", "SI=F", "BZ=F", "INR=X", "GOLDBEES.NS", "SILVERBEES.NS", "LIQUIDBEES.NS",
                            "EBBETF0430.NS", "SETFGOLD.NS"], period="1mo", progress=False, auto_adjust=True)
        print("\n### Yahoo commodities/ETFs last close:")
        print(json.dumps({k: (None if v != v else round(float(v), 2))
                          for k, v in data["Close"].ffill().iloc[-1].items()}, indent=1))
    except Exception as err:
        show("Yahoo commodities", None, err)


if __name__ == "__main__":
    main()
