"""Download every Treasury auction record from the Fiscal Data API (public, no key).

Source: https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/
Endpoint: /services/api/fiscal_service/v1/accounting/od/auctions_query
Saves the rows, trimmed to the columns validate.py uses, to data/auctions_raw.json.
"""
import json
import pathlib
import urllib.request

BASE = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/"
        "accounting/od/auctions_query")
OUT = pathlib.Path(__file__).parent / "data" / "auctions_raw.json"
KEEP = ["record_date", "cusip", "security_type", "security_term", "auction_date", "issue_date",
        "maturity_date", "dated_date", "first_int_payment_date", "first_int_period", "reopening",
        "auction_format", "inflation_index_security", "floating_rate", "int_rate", "high_yield",
        "high_price", "price_per100", "accrued_int_per1000", "high_discnt_rate", "high_investment_rate"]


def fetch_all(page_size=10000):
    rows, page = [], 1
    while True:
        url = f"{BASE}?page%5Bsize%5D={page_size}&page%5Bnumber%5D={page}&sort=auction_date"
        req = urllib.request.Request(url, headers={"User-Agent": "treasury-price-check/0.1"})
        with urllib.request.urlopen(req, timeout=120) as r:
            j = json.load(r)
        rows.extend(j["data"])
        total_pages = j["meta"]["total-pages"]
        print(f"page {page}/{total_pages}: {len(rows)} rows")
        if page >= total_pages:
            break
        page += 1
    return rows


if __name__ == "__main__":
    rows = fetch_all()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps([{k: r[k] for k in KEEP} for r in rows], indent=0))
    print(f"saved {len(rows)} rows to {OUT}")
