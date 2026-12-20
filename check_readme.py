"""Fail if any headline number in README.md differs from results/summary.json."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent


def fmt(n):
    return f"{n:,}"


def expected_phrases(s):
    return {
        "coupon_modern": f"| {fmt(s['coupon_modern_price_match'])} of {fmt(s['coupon_modern_auctions'])} |",
        "coupon_all": f"| {fmt(s['coupon_price_match'])} of {fmt(s['coupon_yield_bid_auctions'])} |",
        "accrued": f"| {fmt(s['accrued_match'])} of {fmt(s['accrued_checked'])} |",
        "bill_price_modern": f"| {fmt(s['bill_modern_price_match'])} of {fmt(s['bill_modern_auctions'])} |",
        "bill_inv_modern": f"Bill investment rates matched, since Sept 2004 | {fmt(s['bill_modern_inv_rate_match'])} of {fmt(s['bill_modern_auctions'])} |",
        "bill_price_all": f"| {fmt(s['bill_price_match'])} of {fmt(s['bill_auctions'])} |",
        "rows": f"all {fmt(s['auction_rows_total'])} auction records",
        "y2_rule": f"misses {s['modern_bills_y_over_2_rule_misses']} published investment rates",
        "match_all_modern_bills": f"matches all {fmt(s['bill_modern_inv_rate_match'])}",
        "leap_n": f"all {fmt(s['modern_leap_year_short_bills'])} such bills",
        "leap_med": f"median of {s['modern_leap_year_shortcut_median_err_bp']} bp",
        "leap_max": f"up to {s['modern_leap_year_shortcut_max_err_bp']} bp",
        "long_n": f"Across {s['modern_long_bill_auctions']} bills over 183 days",
        "long_med": f"median gap is {s['modern_long_bill_shortcut_median_err_bp']} bp",
        "long_max": f"{s['modern_long_bill_shortcut_max_err_bp']} bp too high",
        "odd_n": f"On the {s['odd_first_coupon_auctions']} notes and bonds",
        "odd_last": f"auctioned by {s['last_odd_first_coupon_auction']}",
        "odd_over": f"more than 1 bp of yield on {s['excel_odd_over_1bp']}",
        "odd_max": f"up to {s['excel_max_abs_yield_bp']} bp",
        "odd_worst": f"({s['excel_worst_cusip']})",
        "modern_max": f"within {s['modern_excel_max_abs_yield_bp']} bp",
        "six_dec": "September 20, 2004" if s["six_decimal_era_starts"] == "2004-09-20" else "MISSING",
    }


def check():
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    readme = (ROOT / "README.md").read_text()
    bad = {k: v for k, v in expected_phrases(s).items() if v not in readme}
    # Sanity: the leap-year shortcut must always understate, as the README says.
    if not s["modern_leap_year_shortcut_always_low"]:
        bad["leap_direction"] = "README says the 365-day shortcut always understates leap-year bills"
    if s["modern_odd_auctions"] != 0:
        bad["odd_modern"] = "README says no odd first coupons since 1997"
    return bad


if __name__ == "__main__":
    bad = check()
    for k, v in bad.items():
        print(f"MISMATCH {k}: expected README to contain {v!r}")
    print("README numbers match results/summary.json" if not bad else f"{len(bad)} mismatches")
    sys.exit(1 if bad else 0)
