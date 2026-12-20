# treasury-price-check

A Treasury price and yield engine, checked against every auction result Treasury has published since 1979.

## Why this exists

[OpenYield](https://openyld.com) runs an all-to-all bond marketplace in New York (OpenYield Trading LLC, a FINRA member broker-dealer and SEC-registered ATS). Its launch release says it trades corporates, munis, and Treasurys with no minimums, firm prices, and data services such as price history, yields, and cash flows ([PR Newswire, Mar 2024](https://www.prnewswire.com/news-releases/openyield-launches-fully-automated-equity-like-marketplace-to-lead-bond-trading-into-the-next-era-302101155.html)). It raised a Series A of more than $6M led by LeveL Markets in June 2026 ([Bond Buyer](https://www.bondbuyer.com/news/ats-openyield-closes-6m-plus-in-series-a-funding)).

A retail bond screen lives or dies on the yield next to each price. Treasury publishes the exact formulas it uses (31 CFR Part 356, Appendix B) and the price and yield for every auction. That makes a free answer key, about 10,700 real cases, for testing a yield engine. This repo builds that engine and grades it.

Nothing here touches OpenYield's systems or data. It is an independent build on public Treasury data.

## What I built

- `bondmath.py`: Appendix B price from yield for fixed-rate notes and bonds (all seven cases A to G, including short and long first coupons and reopenings with accrued interest), bill price from discount rate, bill investment rate (coupon-equivalent yield), and yield solvers. Also two shortcuts for comparison: the secondary-market "street" convention and a spreadsheet `PRICE()`/`YIELD()` replica (basis 1), plus the simple 365-day bill yield many screens use.
- `fetch.py`: pulls all 11,154 auction records from Treasury's Fiscal Data API (no key).
- `validate.py`: recomputes every auction and writes `results/coupon_auctions.csv`, `results/bill_auctions.csv`, and `results/summary.json`.
- `tests/`: every worked example in Appendix B, plus a check that each number in this README matches `results/summary.json`.

## Results

Treasury published prices to 3 decimals before September 20, 2004 and to 6 decimals after, so each auction is graded at the precision Treasury published.

| Check | Result |
|---|---|
| Note and bond auction prices matched, since Sept 2004 | 1,520 of 1,521 |
| Note and bond auction prices matched, all yield-bid auctions since 1979 | 2,354 of 2,360 |
| Accrued interest matched (auctions that charge it) | 868 of 870 |
| Bill prices matched, since Sept 2004 | 5,131 of 5,131 |
| Bill investment rates matched, since Sept 2004 | 5,131 of 5,131 |
| Bill prices matched, since 1979 | 8,356 of 8,357 |

The one modern miss is a 30-year reopening on 2015-09-10 (912810RN0). Its accrued interest is exactly 0.2421875 per 100. Treasury rounded that half down to 0.242187, while 11 other modern reopenings with an exact half rounded up. My engine rounds halves up every time, so it lands $0.000001 per 100 away on that one. The five older misses are 1983 to 1986 multiple-price auctions whose published price does not tie to the published high yield under any of the three conventions here.

### Three things that break a naive engine

1. **Halves round up.** Appendix B says "normal rounding procedures." Python's `round()` and most float code round an exact half to even or lose it to binary error. That would have missed 11 of the modern reopenings by $0.000001 per 100. The engine does the accrued interest in exact fractions and rounds half up.
2. **A 183-day bill counts as a half-year.** Appendix B uses the simple formula for bills of "not more than one half-year" and a quadratic for longer bills. Reading that as days <= 365/2 sends 183-day 26-week bills to the quadratic, which misses 3 published investment rates since 2004. Treating 183 days as a half-year matches all 5,131.
3. **Leap years change the bill yield.** Treasury uses a 366-day year when the year after issue holds a February 29. The common 365-day shortcut understates the yield on all 1,034 such bills (26 weeks or shorter) since 2004, by a median of 0.66 bp and up to 1.73 bp.

### Where the shortcuts drift

- **52-week bills.** The simple 365-day yield ignores the half-year compounding Treasury builds into bills over 183 days. On the 52-week bill auctioned 2024-04-16 (912797KS5), Treasury's investment rate was 5.177% and the shortcut gives 5.2439%, 6.68 bp too high. Across 259 bills over 183 days since 2004 the median gap is 0.08 bp, because many sold near zero rates, but the gap grows with the rate.
- **Odd first coupons.** Spreadsheet `PRICE()` assumes a regular coupon schedule. On the 245 notes and bonds with a short or long first coupon (all auctioned by 1997-08-27), it was off by more than 1 bp of yield on 46, and by up to 8.19 bp on a 16% note from 1981 (912827MD1). Treasury has not issued an odd first coupon since, so for new issues today the spreadsheet and street conventions land within 0.0983 bp of Treasury's yield.

## How to run

```
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python fetch.py        # optional, data/auctions_raw.json is included
.venv/bin/python validate.py     # writes results/
.venv/bin/python -m pytest -q    # Appendix B examples + README-vs-results check
```

## Limits

- Fixed-rate notes, bonds, and bills only. TIPS and floating-rate notes are skipped.
- These are primary-market auction conventions. Secondary trades settle on other dates and usually quote with the street convention, which this repo also implements but cannot grade, since there is no free trade-level Treasury price feed to check against.
- Corporates and munis use 30/360 and call schedules, which this engine does not cover.

## Data

U.S. Treasury, Fiscal Data, "Treasury Securities Auctions Data" (`auctions_query`), public domain. `data/auctions_raw.json` keeps only the columns the code uses.
