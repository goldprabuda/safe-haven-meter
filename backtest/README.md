# Backtest

Rebuilds the meter for every trading day since 2007 with the live engine, then tests what its readings,
trade reads and alerts said about gold afterwards. Results: `docs/backtest.html` (Pages: `/backtest.html`).

```
npm ci
node backtest/fetch.mjs        # long history into backtest/.cache/ (git-ignored), about 2 minutes
node backtest/build.mjs        # daily meter, 5 variants (live, no Fed gate, no credit gate, no gates, real junk spread)
python3 backtest/split.py      # split test of rule changes: judged on 2008-2019, checked on 2020-2026
python3 backtest/analyze.py    # stats -> backtest/results.json and docs/backtest.html (needs pandas, numpy)
```

- No look-ahead: each day uses only data published by then (the factors' `lagDays`), gold's trend uses closes up
  to the day before, and a reading trades at that day's close.
- Gold price: SPDR Gold Shares close divided by gold per share (4pm New York). The SPDR file, the ICE spread
  and the daily rows built from them stay in `.cache/`; only aggregates are committed.
- The credit gate uses Moody's Baa spread (`BAA10Y`) as a stand-in before late 2023, because FRED keeps the
  ICE junk-bond spread for 3 years only. The `hy` variant checks the two against each other.
- If the ECB API refuses Node (HTTP 503 on some networks), download the CSV with curl to `backtest/.cache/ecb.csv`;
  `fetch.mjs` uses it. `--refresh` re-downloads everything.
- Edit `backtest/report.html` (the template), not `docs/backtest.html`.
- Trial ("shadow") rules live in `config/factors.mjs` (`SHADOW`). The live run publishes them next to the
  bot policy (`shadow*` keys in `signal.json`, which the EA ignores) and logs both daily in
  `docs/data/shadow-log.json`. Review in early March 2027.
- Alerts quote their own history from `backtest/results.json`, so re-running the backtest updates them.
- Central-bank buying (`src/centralbanks.mjs`, IMF IRFCL gold volumes) joined the Flows force in Dec 2026 after
  passing the split test (C5 in `split.py`, comparing the `nocb` and `full` rebuilds). Reported buying only.
- `analyze.py` also writes `positioning` (what followed each band of COMEX and GLD positioning since 2008); the
  live run quotes it on the dashboards and in alerts.
