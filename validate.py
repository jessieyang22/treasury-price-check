"""Check the price engine against every Treasury auction result, then measure the shortcuts.

Reads data/auctions_raw.json (from fetch.py). Writes:
  results/coupon_auctions.csv   one row per fixed-rate note/bond auction
  results/bill_auctions.csv     one row per bill auction
  results/summary.json          headline numbers (README numbers are checked against this)
"""
import csv
import datetime as dt
import json
import math
import pathlib
import statistics

import bondmath as bm

ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "data" / "auctions_raw.json"
RES = ROOT / "results"


def d(s):
    return None if s in (None, "null", "") else dt.date.fromisoformat(s)


def f(s):
    return None if s in (None, "null", "") else float(s)


def coupon_rows(rows):
    out = []
    for x in rows:
        if x["security_type"] not in ("Note", "Bond"):
            continue
        if x["inflation_index_security"] != "No" or x["floating_rate"] != "No":
            continue
        C, y, p = f(x["int_rate"]), f(x["high_yield"]), f(x["high_price"])
        if C is None or y is None or p is None:
            continue
        settle, mat = d(x["issue_date"]), d(x["maturity_date"])
        dated = d(x["dated_date"]) or settle
        first = d(x["first_int_payment_date"])
        off = bm.official_price(C, y, settle, dated, mat, first)
        # Shortcut errors are measured against the official price, so the published
        # price's rounding does not leak into them.
        st = bm.street_price(C, y, settle, dated, mat, first)
        xl = bm.excel_price(C, y, settle, mat)
        st_y = bm.street_yield(C, off, settle, dated, mat, first)
        xl_y = bm.excel_yield(C, off, settle, mat)
        a1000 = f(x["accrued_int_per1000"])
        acc_pub = None if a1000 in (None, 0.0) else a1000 / 10
        acc_eng = bm.accrued(C, settle, dated, mat, first)
        out.append(dict(
            cusip=x["cusip"], auction_date=x["auction_date"], security_type=x["security_type"],
            term=x["security_term"], reopening=x["reopening"], first_period=x["first_int_period"],
            auction_format=x["auction_format"], coupon=C, high_yield=y, published_price=p,
            official_price=off, official_diff=round(off - p, 6),
            price_match=price_ok(off, p, x["auction_date"]),
            street_price=round(st, 6), street_diff_per_1000=round((st - off) * 10, 4),
            excel_price=round(xl, 6), excel_diff_per_1000=round((xl - off) * 10, 4),
            street_yield_err_bp=round((st_y - y) * 100, 4), excel_yield_err_bp=round((xl_y - y) * 100, 4),
            accrued_published=acc_pub, accrued_engine=acc_eng,
            accrued_match=None if acc_pub is None else abs(acc_pub - acc_eng) < 5e-7,
            case=bm._terms(C, settle, dated, mat, first)["case"],
        ))
    return out


def bill_rows(rows):
    out = []
    for x in rows:
        if x["security_type"] != "Bill":
            continue
        dr, p, inv = f(x["high_discnt_rate"]), f(x["high_price"]), f(x["high_investment_rate"])
        if dr is None or p is None or inv is None:
            continue
        issue, mat = d(x["issue_date"]), d(x["maturity_date"])
        days = (mat - issue).days
        price = bm.bill_price(dr, days)
        ir = bm.round_half_up(bm.bill_investment_rate(p, days, issue), 3)
        sc = bm.bill_shortcut_rate(p, days)
        out.append(dict(
            cusip=x["cusip"], auction_date=x["auction_date"], term=x["security_term"], days=days,
            high_discount_rate=dr, published_price=p, engine_price=price, price_diff=round(price - p, 6),
            price_match=price_ok(price, p, x["auction_date"]),
            inv_rate_match=rate_ok(bm.bill_investment_rate(p, days, issue), inv, x["auction_date"]),
            published_investment_rate=inv, engine_investment_rate=ir,
            inv_rate_diff_bp=round((ir - inv) * 100, 3),
            shortcut_rate=round(sc, 4),
            shortcut_err_bp=round((sc - bm.bill_investment_rate(p, days, issue)) * 100, 2),
            year_basis=bm.year_basis(issue), long_bill=days > bm.HALF_YEAR_MAX_DAYS,
        ))
    return out


def write_csv(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


SIX_DEC_FROM = "2004-09-20"  # first auction whose published price carries more than 3 decimals


def price_ok(engine, published, auction_date):
    """Match at the precision Treasury published: 6 decimals from Sept 2004, 3 before."""
    places = 6 if auction_date >= SIX_DEC_FROM else 3
    return abs(bm.round_half_up(engine, places) - published) < 0.5 * 10 ** -6


def rate_ok(engine, published, auction_date):
    r3 = abs(bm.round_half_up(engine, 3) - published) < 5e-7
    if auction_date >= SIX_DEC_FROM:
        return r3
    return r3 or abs(bm.round_half_up(engine, 2) - published) < 5e-7


def pct(a, b):
    return round(100 * a / b, 1)


def _quad_rate(r):
    """Investment rate if 183-day bills were sent to the quadratic (reading half-year as y/2)."""
    P, days, y = r["published_price"], r["days"], r["year_basis"]
    a, b, c = days / (2 * y) - 0.25, days / y, (P - 100) / P
    return 100 * (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)


def main():
    raw = json.loads(RAW.read_text())
    RES.mkdir(exist_ok=True)
    cr, br = coupon_rows(raw), bill_rows(raw)
    write_csv(RES / "coupon_auctions.csv", cr)
    write_csv(RES / "bill_auctions.csv", br)

    modern = [r for r in cr if r["auction_date"] >= SIX_DEC_FROM]
    yield_bid = [r for r in cr if r["auction_format"] != "Price-Based"]
    misses = [r for r in yield_bid if not r["price_match"]]
    acc = [r for r in cr if r["accrued_match"] is not None]
    odd = [r for r in cr if r["first_period"] in ("Short", "Long")]
    accr = [r for r in cr if r["accrued_engine"] > 0]
    street_bp = [abs(r["street_yield_err_bp"]) for r in cr]
    excel_bp = [abs(r["excel_yield_err_bp"]) for r in cr]
    excel_odd_bp = [abs(r["excel_yield_err_bp"]) for r in odd]
    odd_m = [r for r in odd if r["auction_date"] >= SIX_DEC_FROM]
    street_odd_bp = [abs(r["street_yield_err_bp"]) for r in odd]
    worst_excel = max(cr, key=lambda r: abs(r["excel_yield_err_bp"]))
    worst_street = max(cr, key=lambda r: abs(r["street_yield_err_bp"]))
    excel_per_1000 = [abs(r["excel_diff_per_1000"]) for r in cr]

    b_modern = [r for r in br if r["auction_date"] >= SIX_DEC_FROM]
    long_bills = [r for r in br if r["long_bill"]]
    long_sc = [abs(r["shortcut_err_bp"]) for r in long_bills]
    lb_m = [r for r in long_bills if r["auction_date"] >= SIX_DEC_FROM]
    short_sc = [abs(r["shortcut_err_bp"]) for r in br if not r["long_bill"] and r["year_basis"] == 365]
    leap = [r for r in br if r["year_basis"] == 366 and not r["long_bill"]]
    leap_m = [r for r in leap if r["auction_date"] >= SIX_DEC_FROM]

    summary = dict(
        source="Fiscal Data API auctions_query, pulled by fetch.py",
        six_decimal_era_starts=SIX_DEC_FROM,
        auction_rows_total=len(raw),
        coupon_auctions=len(cr),
        coupon_first_auction=min(r["auction_date"] for r in cr),
        coupon_last_auction=max(r["auction_date"] for r in cr),
        coupon_yield_bid_auctions=len(yield_bid),
        coupon_price_match=len(yield_bid) - len(misses),
        coupon_price_misses=len(misses),
        coupon_modern_auctions=len(modern),
        coupon_modern_price_match=sum(r["price_match"] for r in modern),
        accrued_checked=len(acc),
        accrued_match=sum(bool(r["accrued_match"]) for r in acc),
        odd_first_coupon_auctions=len(odd),
        auctions_with_accrued=len(accr),
        street_median_abs_yield_bp=round(statistics.median(street_bp), 3),
        street_odd_median_abs_yield_bp=round(statistics.median(street_odd_bp), 3),
        street_max_abs_yield_bp=round(max(street_bp), 3),
        street_worst_cusip=worst_street["cusip"],
        street_worst_auction=worst_street["auction_date"],
        excel_median_abs_yield_bp=round(statistics.median(excel_bp), 3),
        excel_odd_median_abs_yield_bp=round(statistics.median(excel_odd_bp), 3),
        excel_odd_over_1bp=sum(1 for v in excel_odd_bp if v > 1),
        excel_any_over_1bp=sum(1 for v in excel_bp if v > 1),
        excel_max_abs_yield_bp=round(max(excel_bp), 2),
        modern_odd_auctions=len(odd_m),
        last_odd_first_coupon_auction=max(r["auction_date"] for r in odd),
        modern_excel_max_abs_yield_bp=round(max(abs(r["excel_yield_err_bp"]) for r in modern), 4),
        modern_street_max_abs_yield_bp=round(max(abs(r["street_yield_err_bp"]) for r in modern), 4),
        modern_excel_max_abs_per_1000=round(max(abs(r["excel_diff_per_1000"]) for r in modern), 4),
        excel_max_abs_per_1000=round(max(excel_per_1000), 2),
        excel_worst_cusip=worst_excel["cusip"],
        excel_worst_auction=worst_excel["auction_date"],
        excel_worst_term=worst_excel["term"],
        excel_worst_first_period=worst_excel["first_period"],
        bill_auctions=len(br),
        bill_price_match=sum(r["price_match"] for r in br),
        bill_modern_auctions=len(b_modern),
        bill_modern_price_match=sum(r["price_match"] for r in b_modern),
        bill_inv_rate_match=sum(r["inv_rate_match"] for r in br),
        bill_modern_inv_rate_match=sum(r["inv_rate_match"] for r in b_modern),
        long_bill_auctions=len(long_bills),
        long_bill_shortcut_median_err_bp=round(statistics.median(long_sc), 2),
        long_bill_shortcut_max_err_bp=round(max(long_sc), 2),
        modern_long_bill_auctions=len(lb_m),
        modern_long_bill_shortcut_median_err_bp=round(statistics.median(
            [abs(r["shortcut_err_bp"]) for r in lb_m]), 2),
        modern_long_bill_shortcut_max_err_bp=round(max(abs(r["shortcut_err_bp"]) for r in lb_m), 2),
        modern_long_bill_shortcut_always_high=all(r["shortcut_err_bp"] > 0 for r in lb_m),
        short_bill_365_shortcut_median_err_bp=round(statistics.median(short_sc), 3),
        modern_leap_year_short_bills=len(leap_m),
        modern_leap_year_shortcut_median_err_bp=round(statistics.median(
            [abs(r["shortcut_err_bp"]) for r in leap_m]), 2),
        modern_leap_year_shortcut_max_err_bp=round(max(abs(r["shortcut_err_bp"]) for r in leap_m), 2),
        modern_leap_year_shortcut_always_low=all(r["shortcut_err_bp"] <= 0 for r in leap_m),
        modern_bills_y_over_2_rule_misses=sum(
            1 for r in b_modern if r["days"] == 183 and r["year_basis"] == 365
            and abs(bm.round_half_up(_quad_rate(r), 3) - r["published_investment_rate"]) >= 5e-7),
        leap_year_short_bills=len(leap),
        leap_year_short_bill_shortcut_median_err_bp=round(statistics.median(
            [abs(r["shortcut_err_bp"]) for r in leap]), 2),
    )
    (RES / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    for label, rows in (("coupon price misses", misses),
                        ("bill price misses", [r for r in br if not r["price_match"]]),
                        ("bill inv-rate misses", [r for r in br if not r["inv_rate_match"]]),
                        ("accrued misses", [r for r in acc if not r["accrued_match"]])):
        print(f"\n{label}: {len(rows)}")
        for r in rows[:12]:
            print({k: r[k] for k in list(r)[:16]})


if __name__ == "__main__":
    main()
