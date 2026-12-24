# Gold safe-haven meter: machine feed

For tools that build on the meter (prediction models, bots, other dashboards). Two files:

| File | What it is | URL |
|---|---|---|
| `meter-api.json` | The current reading, versioned | `https://goldprabuda.github.io/safe-haven-meter/data/meter-api.json` |
| `pit-log.jsonl` | One line per data day, written the first time that day is published and never edited | `https://goldprabuda.github.io/safe-haven-meter/data/pit-log.jsonl` |

`latest.json` and `signal.json` stay as they are for the dashboards and the DollarDesk EA. They are not versioned, so new tools should read `meter-api.json`.

Educational tool, not investment advice. The meter describes the macro backdrop for XAUUSD; it is not a price forecast.

## Versioning

- `schemaVersion` (now `"1.0"`): the shape of this file. New fields may be added under the same major version. A renamed or removed field bumps the major number (`"2.0"`), and the change is logged in `DECISIONS.md`.
- `modelVersion` (now `"2026-12-15"`): the date of the last scoring change that passed the split test. Readings with different model versions are not strictly comparable. Store it with anything you save.

## Update times

- Runs every 30 minutes on weekdays (at :07 and :37 past the hour, UTC) and every 6 hours at weekends, on GitHub Actions. Scheduled runs can start 5 to 20 minutes late.
- Files are only rewritten when a reading changes, or when an alert fires. `generatedAt` says when the file was written, not when it was checked.
- GitHub Pages serves a cached copy for up to about 10 minutes after a write.

## Data days, lags and "provisional"

The meter has no same-day data. `dataDate` is the date of the 2-year Treasury yield the reading uses (FRED `DGS2`), usually the previous US business day. A reading is `provisional` while the other core daily inputs (10y real yield, dollar) have not reached that date. It usually settles within a day.

| Input id | Force | Source | Transform | Usual lag |
|---|---|---|---|---|
| `gpr_threat` | fear | Caldara & Iacoviello geopolitical risk, threats | 7-day average | 2 to 7 days (index updated about weekly) |
| `gpr_acts` | fear | Same index, acts | 7-day average | 2 to 7 days |
| `oil_shock` | fear | Brent, dated (FRED `DCOILBRENTEU`) | 10-day % change | 3 to 7 days |
| `ovx`, `vix`, `gvz` | fear | Cboe volatility indices via FRED | level | 1 day |
| `hy` | gate | ICE BofA US high-yield spread (FRED) | level | 1 day; licensed, rank only |
| `y2_60` | gate | 2y Treasury (FRED `DGS2`) | 60-day change | 1 day |
| `breakeven` | inflation | 10y breakeven (FRED `T10YIE`) | 20-day change, 5-day smoothed | 0 to 1 day |
| `cpi`, `core_cpi` | inflation | US CPI (FRED) | year on year | about 2 weeks after month end |
| `fed_path` | headwind | 2y minus 3-month T-bill (FRED `DGS2` − `DGS3MO`) | level, pp | 1 day |
| `y2_chg` | headwind | 2y Treasury | 20-day change, 5-day smoothed | 1 day |
| `real_yield` | headwind | 10y TIPS yield (FRED `DFII10`) | 20-day change, 5-day smoothed | 1 day |
| `dollar` | headwind | DXY rebuilt from ECB reference rates (fallback: Fed broad dollar) | 20-day % change, 5-day smoothed | same day after 16:00 CET |
| `cot_gold` | flows | CFTC, managed money net long, % of open interest | level | Tuesday data, out Friday |
| `gld_flow` | flows | SPDR Gold Shares holdings | 20-day % change, 5-day smoothed | 1 day; licensed, rank only |
| `cb_buying` | flows | IMF reported central-bank gold, 12-month total | level | 1 to 2 months |

"5-day smoothed" = the 5-day average now minus the 5-day average 20 rows earlier. It stops one big day from jumping out of the window a month later (an "echo").

## meter-api.json fields

| Field | Type | Meaning |
|---|---|---|
| `schemaVersion` | string | See Versioning |
| `modelVersion` | string | See Versioning |
| `generatedAt` | ISO time | When the file was written |
| `generatedUnix` | integer | Same, in Unix seconds |
| `dataDate` | `YYYY-MM-DD` | The data day this reading describes (see above) |
| `provisional` | boolean | True while some core daily inputs are behind `dataDate` |
| `meter.value` | number 0–100 | The meter. 50 = normal backdrop; higher = more safe-haven support for gold |
| `meter.zone` | string | `risk_on` (<25), `calm` (25–45), `watch` (45–60), `elevated` (60–75), `haven` (75+) |
| `meter.zoneLabel` | string | Human label of the zone |
| `meter.coverage` | number 0–1 | Share of force weight with data. Below 0.8 adds the `low-coverage` flag |
| `forces.<k>` | object | One per force: `fear`, `headwind`, `inflation`, `flows` |
| `forces.<k>.score` | number 0–100 | Force score after gates (50 = normal) |
| `forces.<k>.beforeGate` | number | Score before the fear gates (same as `score` when no gate applies) |
| `forces.<k>.gateMult` | number | Multiplier applied to the fear force's distance from 50: 1, 0.5 or 0.25 |
| `forces.<k>.weight` | number | Share of the meter: fear 0.40, headwind 0.30, inflation 0.15, flows 0.15 |
| `forces.<k>.effect` | 1 or −1 | 1 = a high score lifts the meter, −1 = a high score lowers it (headwind always; inflation when the Fed is tightening) |
| `forces.<k>.baseEffect` | 1 or −1 | Effect before the Fed gate |
| `forces.<k>.coverage` | number 0–1 | Share of the force's inputs with data |
| `contributions.total` | number | `meter.value − 50` |
| `contributions.byForce` | object | Each force's share of `total`, in meter points |
| `contributions.byInput` | object | Each input's share of `total`, in meter points. Adds up to `total` (to rounding). Gates and flips are already applied |
| `regime.key` | string | Fed regime: `tightening`, `neutral` or `easing` |
| `regime.fedPath` | number | 2y minus 3-month bill, percentage points |
| `regime.y2Trend60` | number | 2y yield change over 60 sessions, pp |
| `regime.fedPathDefinition` | string | How `fedPath` is built |
| `regime.thresholds` | object | Entry and exit levels (`tighten.enterPath` 0.35, `enterTrend` 0.25, exits 0.15; `ease.enterPath` −0.25, `exitPath` −0.15, `exitTrend` 0.15), fear multiplier and inflation effect when tightening |
| `gates.credit` | object | `score` (high-yield spread rank 0–100), `stressed` (rank ≥ `threshold`), `threshold` (90), `fearMult` (0.5) |
| `gates.fed` | object | `active` (true when tightening), `fearMult` (0.5), `inflationEffect` (−1) |
| `bias.value` | string | Trade read: `bullish`, `bearish`, `caution`, `neutral` (meter combined with gold's trend) |
| `bias.text` | string | One-sentence reason |
| `bias.flags` | string[] | Read flags (see `flags`) |
| `bias.policy` | object | What the live bot rules allow: `allowLong`, `allowShort`, `pyramid` (1/0) and `lotFactor` |
| `bias.trial` | object | Trial rules running in shadow since 2 Dec 2026 (not traded): `value`, `allowLong`, `allowShort`, `lotLong`, `lotShort`, `pyramid` |
| `flags` | string[] | `fed_tightening`, `liquidity_stress`, `tug_of_war` (fear and headwind both ≥65), `divergence` (meter 60+ while gold's trend is down), `war_vs_fed`, plus `provisional`, `echo` (an input's score jumped on a quiet day), `low-coverage` |
| `moves` | object or null | What moved the meter since the previous data day |
| `moves.from`, `moves.to` | object | `dataDate` and `meter` of the two readings compared |
| `moves.change` | number | `to.meter − from.meter` |
| `moves.top[]` | array | Up to 3 inputs with the largest change in contribution: `id`, `label`, `force`, `pts` (meter points), `score.from`, `score.to`, `rawChg` (the input's own move on the data day; null for licensed inputs and non-change inputs), `rawUnit` (`pp` or `%`), `echo` |
| `moves.echoInputs` | string[] | Inputs whose score moved ≥15 points while the input itself moved under 3 bp (or 0.2% for % inputs) on the data day |
| `moves.echoPts` | number | Meter points that came from echo inputs |
| `moves.regimeChanged` | object or null | `{ from, to }` when the Fed regime changed between the two readings |
| `moves.gateChanged` | boolean | Credit-stress gate switched on or off |
| `moves.provisional` | boolean | The newer reading is provisional |
| `inputs[]` | array | Every input: `id`, `label`, `force`, `weight` (within its force), `score` (0–100 rank against its own history), `asOf` (date of the observation used), `stale` (older than allowed; counts half), `value` (transformed value; null for licensed inputs), `unit`, `transform` |
| `days[]` | array | Last 30 data days: `dd` (data date), `meter`, `chg`, `regime` (`t`/`n`/`e`), `fear`, `headwind`, `inflation`, `flows`, `gold` (COMEX settle on `dd`), `goldChg` (% vs the previous settle), `goldSettled`, `prov`, `first` (meter first published for that day, from the log), `live` (1 on the current reading) |
| `market.gold` | number | Latest gold spot price (gold-api.com), display only |
| `market.goldAt` | ISO time | Time of that price |
| `market.goldTrend` | string | `up`, `down`, `mixed` or `unknown` (price vs 50- and 200-day averages of COMEX closes) |
| `market.silverRatio` | number | Gold/silver ratio |
| `dataDay` | object or null | Since 1.1. Last big US release (information only, not scored): `items` (actual, expected, previous), `tilt` (hot, cool, inline, mixed, unknown), `growth`, `pricedInBp` (basis points priced for the next Fed meeting, before and after), `reaction2h` and `reaction24h` (gold %, dollar %, 10y and expected Fed rate in bp), `reaction2h.verdict` (confirmed, partly, ignored, opposite, split, up, down, calm, nodata), `notes`, `summary` |
| `nextEvent` | object or null | Next big US release: `name`, `at` (ISO), `hoursAway` |

How `days[]` is built: past rows use each input's newest observation dated on or before that day, the same rule as the live reading, so the last row's `chg` equals `moves.change`. Data revised later (FRED revisions, late reports) changes past rows; `first` and the log keep what was first published.

## pit-log.jsonl

One JSON object per line, appended the first time a data day is published, never edited:

| Field | Meaning |
|---|---|
| `dd` | Data date |
| `at` | When it was first published (ISO) |
| `v`, `model` | `schemaVersion` and `modelVersion` at that time |
| `prov` | 1 if the reading was provisional when first published |
| `meter`, `zone`, `regime`, `bias` | As in meter-api.json |
| `forces` | Force scores |
| `inputs` | `{ id: [score, asOf] }` |
| `contrib` | Contributions by input, meter points |

Use it to backtest a tool on what it would really have seen, without later revisions. The log starts on 15 Dec 2026. For earlier dates, `backtest/results.json` has a reconstruction using publication lags (not the same thing as first-published).

## Good practice for downstream tools

- Check `schemaVersion` starts with `1.` before reading.
- Treat `provisional: true` readings as preliminary; wait for the next run if a decision depends on them.
- Prefer `moves` and `contributions` over differencing the meter yourself: they separate real news from window echoes.
- Store `dataDate`, `modelVersion` and `generatedAt` with every reading you keep.
