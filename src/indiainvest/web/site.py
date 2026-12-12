"""Site identity in one place (config/site.json): name, web address, contact email, visitor counter.

To rename the website or move it to its own domain, edit config/site.json and rebuild. Nothing else needs to change.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[3] / "config" / "site.json"
DEFAULTS = {"name": "India Invest Guide", "url": "", "contact_email": "", "goatcounter_code": "", "owner_line": "", "designer": "",
            "google_site_verification": ""}


def load(path: Path = CONFIG) -> dict:
    cfg = dict(DEFAULTS)
    if path.exists():
        cfg.update({k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k in DEFAULTS})
    cfg["url"] = cfg["url"].rstrip("/") + "/" if cfg["url"] else ""
    return cfg


SITE = load()


def brand_html(name: str | None = None) -> str:
    """Header logo text: the last word is picked out in the accent colour."""
    first, _, last = (name or SITE["name"]).rpartition(" ")
    return f"{escape(first)} <span>{escape(last)}</span>" if first else f"<span>{escape(last)}</span>"


def contact_html() -> str:
    mail = SITE["contact_email"]
    return f'<a href="mailto:{escape(mail)}">{escape(mail)}</a>' if mail else ""


def verify_meta() -> str:
    """Google Search Console ownership tag. Off until a code is set in config/site.json."""
    code = SITE["google_site_verification"]
    return f'\n<meta name="google-site-verification" content="{escape(code)}">' if code else ""


def analytics_snippet() -> str:
    """GoatCounter: counts page views without cookies or personal data. Off until a code is set."""
    code = SITE["goatcounter_code"]
    if not code:
        return ""
    return (f'<script data-goatcounter="https://{escape(code)}.goatcounter.com/count" async '
            'src="https://gc.zgo.at/count.js"></script>')


def credit_html() -> str:
    """Quiet designer credit for the footer."""
    who = SITE["designer"]
    return f'<p class="credit">Designed &amp; built by <span>{escape(who)}</span></p>' if who else ""
