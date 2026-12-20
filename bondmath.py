"""Treasury price/yield math per 31 CFR Part 356, Appendix B, plus two common shortcuts.

official_*  : the Treasury formulas (simple interest over the fractional first period,
              odd first coupons handled per cases A to G of Appendix B, Section II).
street_*    : same cash flows, but the fractional period is discounted with compound
              interest, (1 + i/2) ** (r/s), the usual secondary-market convention.
excel_*     : what a spreadsheet PRICE()/YIELD() with basis 1 does. It assumes a regular
              coupon schedule, so it ignores short and long first coupons, and it
              compounds the fractional period.
Bills       : Appendix B, Section VI (discount rate -> price, price -> investment rate),
              plus the shortcut BEY (100-P)/P * 365/r that many screens use.
"""
from __future__ import annotations

import calendar
import datetime as dt
import math
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

Date = dt.date


def round_half_up(x, places=6) -> float:
    """Appendix B's "normal rounding procedures": halves round up, not to even."""
    q = Decimal(1).scaleb(-places)
    if isinstance(x, Fraction):
        dec = Decimal(x.numerator) / Decimal(x.denominator)
    else:
        dec = Decimal(repr(x))
    return float(dec.quantize(q, rounding=ROUND_HALF_UP))


def _accr(num_days, den_days, coupon):
    """(num/den) * C/2, computed exactly and rounded half up to 6 places."""
    return round_half_up(Fraction(num_days, den_days) * Fraction(repr(coupon)) / 2)


# ---------------------------------------------------------------- dates
def _eom(d: Date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def add_months(d: Date, months: int, eom: bool) -> Date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    last = calendar.monthrange(y, m)[1]
    day = last if eom else min(d.day, last)
    return Date(y, m, day)


def schedule_point(maturity: Date, k: int) -> Date:
    """k-th semiannual coupon frequency date counting back from maturity (k=0 is maturity)."""
    return add_months(maturity, -6 * k, _eom(maturity))


def next_coupon(settle: Date, maturity: Date) -> tuple[Date, Date, int]:
    """(next coupon after settle, the coupon date before it, periods from next coupon to maturity)."""
    k = 0
    while schedule_point(maturity, k + 1) > settle:
        k += 1
    return schedule_point(maturity, k), schedule_point(maturity, k + 1), k


def _annuity(i: float, n: int) -> tuple[float, float]:
    v = 1.0 / (1.0 + i / 2.0)
    vn = v ** n
    an = float(n) if i == 0 else (1.0 - vn) / (i / 2.0)
    return v, vn, an


# ---------------------------------------------------------------- notes and bonds
def _terms(coupon, settle, dated, maturity, first_pay):
    """Return the pieces every convention shares.

    rhs_first(v) is the value, at the next coupon date N, of what is paid at N
    plus (for a long first coupon whose fraction is still running) the extra
    piece paid one period later. Accrued interest A follows Appendix B.
    """
    C = coupon
    N, Pn, n = next_coupon(settle, maturity)
    if first_pay is None:
        first_pay = N
    r = (N - settle).days
    s = (N - Pn).days
    if first_pay > N:
        # Cases C and G: settle falls in the fractional (initial short) part of a long first period.
        rp = (N - dated).days
        A = _accr(rp - r, s, C)
        case = "long_fraction"

        def rhs_first(v):
            return (rp / s) * (C / 2) * v
    elif first_pay == N and dated < Pn:
        # Case E: settle falls in the regular part of a long first period.
        H = add_months(Pn, -6, _eom(maturity))
        rp, spp = (Pn - dated).days, (Pn - H).days
        A = round_half_up(Fraction(rp, spp) * Fraction(repr(C)) / 2
                           + Fraction(s - r, s) * Fraction(repr(C)) / 2)
        case = "long_regular"

        def rhs_first(v):
            return (rp / spp) * (C / 2) + C / 2
    else:
        # Cases A, B, D, F: regular or short first period, or a later regular period.
        start = dated if first_pay == N else Pn
        rp = (N - start).days
        A = _accr(rp - r, s, C)
        case = "regular_or_short" if first_pay == N else "later_period"

        def rhs_first(v):
            return (rp / s) * (C / 2)
    return dict(C=C, n=n, r=r, s=s, A=A, rhs_first=rhs_first, case=case, N=N, Pn=Pn)


def official_price(coupon, yld, settle, dated, maturity, first_pay=None) -> float:
    """Clean price per 100 from yield (percent), Appendix B Section II."""
    t = _terms(coupon, settle, dated, maturity, first_pay)
    i = yld / 100.0
    v, vn, an = _annuity(i, t["n"])
    rhs = t["rhs_first"](v) + (t["C"] / 2) * an + 100 * vn
    dirty = round_half_up(rhs / (1 + (t["r"] / t["s"]) * (i / 2)))
    return round_half_up(Fraction(repr(dirty)) - Fraction(repr(t["A"])))


def street_price(coupon, yld, settle, dated, maturity, first_pay=None) -> float:
    """Same cash flows as official, but compound discounting over the fractional period."""
    t = _terms(coupon, settle, dated, maturity, first_pay)
    i = yld / 100.0
    v, vn, an = _annuity(i, t["n"])
    rhs = t["rhs_first"](v) + (t["C"] / 2) * an + 100 * vn
    dirty = rhs / (1 + i / 2) ** (t["r"] / t["s"])
    return round(dirty - t["A"], 6)


def excel_price(coupon, yld, settle, maturity) -> float:
    """Spreadsheet PRICE(settle, maturity, rate, yld, 100, 2, 1): regular schedule assumed."""
    C, i = coupon, yld / 100.0
    N, Pn, n = next_coupon(settle, maturity)
    dsc, E = (N - settle).days, (N - Pn).days
    A = (settle - Pn).days / E * C / 2
    if n == 0:
        return (100 + C / 2) / (1 + (dsc / E) * i / 2) - A
    f = dsc / E
    pv = sum((C / 2) / (1 + i / 2) ** (k + f) for k in range(n + 1))
    pv += 100 / (1 + i / 2) ** (n + f)
    return pv - A


def solve_yield(price_fn, price, lo=-5.0, hi=60.0, tol=1e-10) -> float:
    """Invert any price function of yield (percent) by bisection. Price falls as yield rises."""
    flo, fhi = price_fn(lo) - price, price_fn(hi) - price
    if flo * fhi > 0:
        return math.nan
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = price_fn(mid) - price
        if abs(hi - lo) < tol:
            break
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def _no_round_official(coupon, yld, settle, dated, maturity, first_pay):
    t = _terms(coupon, settle, dated, maturity, first_pay)
    i = yld / 100.0
    v, vn, an = _annuity(i, t["n"])
    rhs = t["rhs_first"](v) + (t["C"] / 2) * an + 100 * vn
    return rhs / (1 + (t["r"] / t["s"]) * (i / 2)) - t["A"]


def _no_round_street(coupon, yld, settle, dated, maturity, first_pay):
    t = _terms(coupon, settle, dated, maturity, first_pay)
    i = yld / 100.0
    v, vn, an = _annuity(i, t["n"])
    rhs = t["rhs_first"](v) + (t["C"] / 2) * an + 100 * vn
    return rhs / (1 + i / 2) ** (t["r"] / t["s"]) - t["A"]


def official_yield(coupon, price, settle, dated, maturity, first_pay=None):
    return solve_yield(lambda y: _no_round_official(coupon, y, settle, dated, maturity, first_pay), price)


def street_yield(coupon, price, settle, dated, maturity, first_pay=None):
    return solve_yield(lambda y: _no_round_street(coupon, y, settle, dated, maturity, first_pay), price)


def excel_yield(coupon, price, settle, maturity):
    return solve_yield(lambda y: excel_price(coupon, y, settle, maturity), price)


def accrued(coupon, settle, dated, maturity, first_pay=None) -> float:
    return _terms(coupon, settle, dated, maturity, first_pay)["A"]


# ---------------------------------------------------------------- bills
def bill_price(discount_rate_pct: float, days: int) -> float:
    return round_half_up(100 * (1 - Fraction(repr(discount_rate_pct)) / 100 * days / 360))


def year_basis(issue: Date) -> int:
    """366 if the year after issue contains Feb 29, else 365 (Appendix B VI.D)."""
    try:
        ahead = issue.replace(year=issue.year + 1)
    except ValueError:  # issue on Feb 29
        ahead = Date(issue.year + 1, 3, 1)
    d = issue + dt.timedelta(days=1)
    while d <= ahead:
        if d.month == 2 and d.day == 29:
            return 366
        d += dt.timedelta(days=1)
    return 365


HALF_YEAR_MAX_DAYS = 183


def bill_investment_rate(price: float, days: int, issue: Date) -> float:
    """Coupon-equivalent yield in percent, Appendix B VI.D (unrounded)."""
    y = year_basis(issue)
    # "Not more than one half-year": Treasury treats 183-day 26-week bills as a half-year.
    # Reading it as days <= y/2 (182.5) misses published rates on 183-day bills.
    if days <= HALF_YEAR_MAX_DAYS:
        return 100 * (100 - price) / price * y / days
    a = days / (2 * y) - 0.25
    b = days / y
    c = (price - 100) / price
    return 100 * (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)


def bill_shortcut_rate(price: float, days: int) -> float:
    """The common shortcut: simple yield on a 365-day year for every maturity."""
    return 100 * (100 - price) / price * 365 / days
