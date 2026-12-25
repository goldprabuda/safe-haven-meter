# Numbers behind the lesson series "தங்கம் பாடம்" (25 Dec 2026)

The scripts read files that must first be downloaded into this folder (not committed):
`y_<symbol>.json` (Yahoo daily since 2000), `h_<symbol>.json` (Yahoo hourly, 730 days) for GC=F SI=F INR=X DX-Y.NYB %5ETNX CL=F (GLD SLV daily),
`v_<series>.html` (ALFRED download pages: real release dates), `f_<series>.csv` (FRED), `cot.json` (CFTC 72hh-3qpy, gold 088691).

| File | Used in |
|---|---|
| m1.py | swing in the hour of each release (lessons 2-12), cases of 4, 9, 10, 15 Dec 2026 |
| m2.py | rupee gold, yields, dollar, ratio, oil, crises, shutdowns (5, 14, 15, 17, 18, 21) |
| m3.py | festivals, PPI and CPI, claims, GDP quarters, short covering (4, 8, 10, 20, 24) |
| m4.py | every 2026 release day, Fed two-hour moves, 30 Jan 2026 (2, 3, 6, 9, 11, 20) |
| m5.py | the stored price lines `video/long/price_lines.json`, week of 4-11 Dec (12) |

All of it describes the past. "First hour" = the clock-hour bar in which the number came out.
Other sources: BLS, BEA, Census, ISM, Federal Reserve, US Treasury, CBIC notification of 12 May 2026, BIS notification of 14 Sep 2026, GST Council FAQ,
World Gold Council (Q3 and Nov 2026), Silver Institute (World Silver Survey 2026, Dec 2026 news). Each lesson names its own in SOURCE.
