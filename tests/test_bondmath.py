"""Every worked example in 31 CFR 356 Appendix B, Sections II and VI, must reproduce exactly."""
import datetime as dt
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bondmath as bm  # noqa: E402

D = dt.date


@pytest.mark.parametrize("name,coupon,yld,settle,dated,maturity,first_pay,expected", [
    # A. regular first period, 30-year bond
    ("A", 8.75, 8.84, D(1990, 5, 15), D(1990, 5, 15), D(2020, 5, 15), D(1990, 11, 15), 99.057893),
    # B. short first period, 2-year note
    ("B", 8.50, 8.59, D(1990, 4, 2), D(1990, 4, 2), D(1992, 3, 31), D(1990, 9, 30), 99.838183),
    # C. long first period, 5-year 2-month note
    ("C", 8.50, 8.53, D(1990, 3, 1), D(1990, 3, 1), D(1995, 5, 15), D(1990, 11, 15), 99.805118),
    # D. accrues from prior coupon date
    ("D", 9.50, 9.54, D(1985, 11, 29), D(1985, 11, 15), D(1995, 11, 15), D(1986, 5, 15), 99.730918),
    # E. reopened in the regular portion of a long first period
    ("E", 10.75, 10.47, D(1985, 11, 4), D(1985, 7, 2), D(2005, 8, 15), D(1986, 2, 15), 102.214586),
    # F. reopened during a short first period
    ("F", 10.50, 10.53, D(1983, 8, 15), D(1983, 5, 16), D(1991, 5, 15), D(1983, 11, 15), 99.777074),
    # G. reopened during the fractional part of a long first period
    ("G", 9.75, 9.79, D(1988, 11, 15), D(1988, 10, 15), D(1994, 12, 15), D(1989, 6, 15), 99.738045),
])
def test_appendix_b_section_ii(name, coupon, yld, settle, dated, maturity, first_pay, expected):
    assert bm.official_price(coupon, yld, settle, dated, maturity, first_pay) == pytest.approx(expected, abs=1.5e-6)


def test_appendix_b_accrued():
    assert bm.accrued(9.50, D(1985, 11, 29), D(1985, 11, 15), D(1995, 11, 15), D(1986, 5, 15)) == 0.367403
    assert bm.accrued(10.75, D(1985, 11, 4), D(1985, 7, 2), D(2005, 8, 15), D(1986, 2, 15)) == pytest.approx(3.672798, abs=1e-6)


def test_bill_price():
    assert bm.bill_price(7.610, 90) == 98.0975


def test_bill_investment_rate_short():
    assert round(bm.bill_investment_rate(99.559444, 20, D(1990, 6, 1)), 3) == 8.076


def test_bill_investment_rate_52_week():
    assert round(bm.bill_investment_rate(92.265, 364, D(1990, 6, 7)), 3) == 8.237


def test_year_basis_examples():
    assert bm.year_basis(D(2019, 2, 28)) == 365
    assert bm.year_basis(D(2019, 3, 1)) == 366


def test_yield_round_trip():
    args = (4.25, D(2026, 12, 15), D(2026, 11, 15), D(2036, 11, 15), D(2027, 5, 15))
    p = bm.official_price(args[0], 4.31, *args[1:])
    assert bm.official_yield(args[0], p, *args[1:]) == pytest.approx(4.31, abs=1e-5)


def test_street_and_official_agree_on_coupon_date():
    # When settlement is a full period from the next coupon, r/s = 1 and both conventions match.
    a = bm.official_price(4.0, 4.5, D(2026, 11, 15), D(2026, 11, 15), D(2036, 11, 15))
    b = bm.street_price(4.0, 4.5, D(2026, 11, 15), D(2026, 11, 15), D(2036, 11, 15))
    assert a == pytest.approx(b, abs=1e-6)
