# Decision log: gold safe-haven meter

What was discussed, what changed, **why**, and what is still open, so the project can be picked up
again later. Newest decisions first. Scope: **XAUUSD (international gold)**. Indian-market (MCX) ideas
belong in a separate project (see [Parked](#parked-ideas-and-scope)).

Numbers below are from the backtest as re-run on 4 Dec 2026 (`backtest/results.json` has the current
figures; re-running the backtest updates them). "Sharpe" = return per unit of risk. "Link" = rank
correlation between a reading and gold's move over the next 20 trading days (-1 to +1).

---

## At a glance (as of 15 Dec 2026)

| Part | What it does | Status |
|---|---|---|
| Meter (0-100) | 4 forces from ~18 inputs: fear 40%, rate and dollar headwind 30% (inverted), inflation 15%, flows 15% | Live, every ~2-5 h on GitHub Actions |
| Gates | Fed-cycle gate (tightening halves fear, flips inflation) and credit-stress gate | Live; both earned their place in the backtest |
| Trade read and bot rules | bullish / neutral / caution / bearish -> `signal.json` for DollarDesk | Live, **unchanged** |
| Trial ("shadow") rules | Alternative bot rules, published and logged, not traded | Trial since 2 Dec 2026, **review early March 2027** |
| Alerts | Telegram + ntfy: zones, Fed regime, war, oil, VIX, yields, dollar, recession, releases, gold moves, positioning, central banks, weekly COMEX digest | Live |
| Dashboards | `index.html` (full), `card.html` (phone, dark), `backtest.html` (report) | Live on GitHub Pages |
| Bank forecasts | Quarterly targets from major banks vs today's price, with a track record | Kept by hand in `config/forecasts.json` |
| Machine feed | `meter-api.json` (schema 1.0) + append-only `pit-log.jsonl`, documented in `docs/API.md` | Live since 15 Dec 2026 |

---

## 16 Dec 2026: Tamil voice notes

- `Voice note to Telegram` workflow (run by hand). Empty file box = write today's note from the latest data and send it;
  a file name = send that .ogg from the `voice-notes` branch as is. Two runs on 16 Dec failed because the old default
  (`latest.ogg`) did not exist and the job could not make a note itself.
- Voice: AI4Bharat Indic-TTS Tamil (MIT), female speaker, slightly higher and younger, light breathy texture (chosen after
  tests on 15-16 Dec; Meta MMS sounded robotic, the male-blended husky version was muddy, Kokoro-Tamil came out garbled).
  AI4Bharat's Indic Parler-TTS would be better but needs a Hugging Face login.
- Wording (user, 16 Dec): "out of 100, today N, because ...", never "meter" or "reading"; Tamil words over English ones.
- The script is built from data only (no news). Notes with news need a hand-written script sent as a file.
- 16 Dec (later): user wants a real-sounding woman's voice. Chose Google Cloud Chirp 3 HD (Tamil; 1M characters/month free,
  a daily note is about 1,300). Used automatically when the GOOGLE_TTS_API_KEY secret exists; AI4Bharat stays as the fallback.
- 17 Dec: tone locked (user): casual spoken style, stretched "Heyyy... gold, gold, gold" opening, level in words only (no number
  out of 100), "want to know why?" reasons, year-end holiday line, next event, what to do, closing line "I'm an expert in gold
  prediction, but not a SEBI-registered advisor" (user's wording). Voice Leda. Language choice at run time: Tamil or English
  (Indian English). Each run also posts an English text summary to the notification app (ntfy) when NTFY_TOPIC is set.
- 18 Dec: public version for Instagram/YouTube (no trade calls, what-to-watch close, post text with AI-voice and
  not-advice notes); "educational purposes only" added to every disclaimer (user). Southern styles added; user chose
  **Madurai** as the default Tamil style, opening "ஹேஏஏஏய் கோல்ட் விரும்பும் மக்களே!" (user's words). Tirunelveli and
  Standard stay as options. Gemini voice (speaking-style instruction) is wired in but needs the Agent Platform API
  enabled on the Google project.
- 18 Dec (later): Gemini voice working through keyless GitHub-to-Google sign-in (service account `gold-voice`, Workload
  Identity Federation limited to this repo's main branch; no stored key). Iyer (Tamil Brahmin) style added, kept light.
  **Locked by the user: Iyer style + Gemini voice (Leda) as the defaults.** Madurai, Standard, Tirunelveli and Chirp
  stay as options. Gemini has no free allowance; about ₹1.5–2 per note.
- 19 Dec: channel name chosen by the user: **Gold Pon Status** (@GoldPonStatus; YouTube handle looked free, Instagram
  not checked). Every note now opens "இது கோல்ட் பொன் ஸ்டேட்டஸ்!" / "This is Gold Pon Status!", the public close says
  "Follow Gold Pon Status", and post text carries #GoldPonStatus. Logo, YouTube banner (all text inside the 1546×423
  safe area) and the four-slide video template are in `brand/` and `video/template/`; all drawn by us, no stock art.
  Still open: posting times and the music-to-mood mapping.
- 19 Dec (later): **user: post at every market-session open (Asia, Europe, US); music as proposed.** New workflow
  `video.yml` + `video/make_video.py`: Asia open (Tokyo 09:00 = 5:30 AM IST) gets the full ~60 s video (4 slides);
  Europe (London 08:00) and US (COMEX 08:20 New York) get a ~30 s update (move since the previous open, what to watch,
  follow) so the three daily videos are not repeats. Two cron lines per Europe/US session for summer/winter time.
  Tamil (Iyer) and English each time, Gemini voice per paragraph, captions burned in, slow zoom + cross-fades, sent to
  Telegram with title and description. Music by mood: acoustic guitar when interest is low, Simple Mornings otherwise;
  Car Rap Beat dropped (YouTube claim risk). Tracks live in a private Google Cloud Storage bucket in the gold-voice
  project (Pixabay licence: no raw redistribution), read with the keyless sign-in. Layout keeps text clear of the
  areas Shorts/Reels cover. Posting stays manual for now (YouTube API uploads stay private until Google audits the app).
- 19 Dec (midday): **user: one video a day is enough** (the channel is about the safe-haven meter, which moves daily),
  and the **v2 look in the kolam style, voice at 1.2x**. Schedule cut to the Asia open only (5:30 AM IST, Mon-Fri).
  v2 (video/v2/, video/make_video.py --look=v2): cards with line drawings appear on the sentence that names them,
  2-3 word captions with one gold word, section title top-left, Ponnu (our coin mascot) presents with a mouth that
  follows the voice. Timing per paragraph from the voice clips, phrase ends snapped to real pauses. On weekends the
  video says "weekend update" instead of "Asia opening". Green and blue backgrounds kept as options (THEME).
- 19 Dec (afternoon): **user: add India gold rate (22K, 24K) from an approved source, and silver, with change from
  yesterday.** Source: IBJA (RBI uses its 999 closing rate for Sovereign Gold Bonds), public rates page read once a
  day, quoted with attribution; latest closing (PM) rate vs the closing before, per பவுன் (8 g) and per gram; silver
  per kg / per gram plus the world silver price. Said as "yesterday evening's IBJA rate" (5:30 AM video), with the
  GST + making-charges note. No IBJA = no rupee card that day; never a fallback to unofficial sites.
- 19 Dec (later): **user: rates first; 1 g big, 10 g small; add the Tamil Nadu board rate; short video on quiet days.**
  Board rate = MJDTA (The Jewellers and Diamond Traders Association, Madras), published ~9:30 AM and ~3:30 PM; 22K and
  silver per gram, change vs its previous rate, read once a day from its public page with attribution. MJDTA says use
  for valuation/pricing/transactions needs a licence from Logimax; quoting it in an educational video is none of those,
  but written permission was recommended to the user. Quiet day = IBJA 22K gram move < 0.5% and meter move < 3 points:
  hook, IBJA, board rate, meter in one line + main reason, follow + disclaimer (~45-50 s). Otherwise also the world
  price move, three reasons and the next event. The "Asia market opening" line is gone (rates are the focus now).
- 19 Dec (evening): **user: Tamil version Chennai (board) rate only, no national (IBJA) rate; more reasons, "money moves to
  the dollar", and important dates, faster, as flash cards.** Tamil: board rate (IBJA only if the board rate is missing);
  English keeps IBJA + board rate. After the meter line, a numbered flash run (1/n): where money is moving, the world
  price move on busy days, three reasons, the counterpoint on busy days; then key dates (US data/Fed within 3 weeks and
  world gold-market holidays, 25 Dec / 1 Jan), 3-4 cards. Flash cards swipe faster (220 ms).
- 21 Dec: **user: daily SMS text, and the video at 9:45 AM IST from a Cloudflare timer.** GitHub's schedule started the
  21 Dec video 2.5 h late (8:09 AM), before the 9:30 AM board rate, so it used Saturday's rate. Now the Telegram bot
  Worker has a Cron Trigger `15 4 * * mon-fri` (UTC = 9:45 AM IST): it refreshes the meter, then starts `video.yml` with
  `auto`. The job waits up to 30 min for today's MJDTA rate (else uses the last one, labelled with its day), skips
  25 Dec / 1 Jan and skips if a "Daily video" run already succeeded today. A GitHub cron at 11:14 AM IST is the backup.
  If GitHub refuses the start (e.g. token expired), the Worker messages the chat. Each language also gets a short SMS
  (`sms.txt`) sent to Telegram after its video. The English video's bottom disclaimer is now in English.
- 22 Dec: **user: a daily thumbnail with today's gold rate and the world gold rate in $.** `video/v2/thumb.html` +
  `thumb.cjs` make a 1080x1920 cover per language (kolam look): Chennai 22K per gram big (IBJA if the board rate is
  missing), change vs the last rate, 8 g (1 pavun), world gold $/oz with its move vs the last settled close, the
  world-interest level, the educational / not-SEBI / AI-voice line. Everything sits inside the middle 3:4, which is all
  Instagram's grid shows. Sent to Telegram after each video as a normal photo (PNG; the user got "File is not an image" with the JPEG file). Same day: the spoken world-price
  line said "yesterday gold fell x%" when the move was still running today; it now says "since yesterday's close".

---

## 15 Dec 2026 (later): divergence fixes shipped

**Model change (passed the artefact rule fixed earlier the same day, before running):** 20-day changes for the 2y,
real yield, dollar, breakeven and GLD are now 5-day smoothed; fed_path = 2y minus the 3-month T-bill (DGS3MO), with
the "tightening" entry level raised from 0.25 to 0.35. `modelVersion` 2026-12-15.

| Candidate | 2008-19 Sharpe / worst dip | 2020-26 Sharpe / worst dip | Echo days (107 before) | Verdict |
|---|---|---|---|---|
| Smoothing only | -0.025 / -0.6 | +0.035 / +0.2 | 53 | Fail (Sharpe) |
| Bill only (0.25) | +0.014 / +0.2 | -0.034 / 0.0 | 91 | Fail |
| Both (0.25) | +0.006 / +1.3 | -0.001 / +0.2 | 40 | Pass |
| **Both, entry 0.35 (live)** | -0.008 / +1.3 | -0.001 / +0.2 | 47 | **Pass** |
| Both, levels matched by percentile | -0.043 / -0.5 | -0.001 / +0.2 | 57 | Fail |

Why 0.35 over 0.25, although both pass: against the bill the 2y sits above zero for most of history (the curve's
normal slope), so with 0.25 "tightening" covered 83% of 2008-19 and 84% of the zero-rate years 2010-14. With 0.35
it is 75% and 65%. The link to gold's next 20 days is a little better (0.056 vs 0.051 on 2008-19, 0.161 vs 0.156
on 2020-26). The Sharpe gap (0.014 on 2008-19) is within noise. **Caveat:** "tightening" still reads more often in
calm years than before (57% of 2008-19 days before). It costs little in the backtest because the gate only
halves fear, but tools reading `regime.key` should know it means "2y well above bills or rising fast", not "the
Fed is hiking now". Hike days no longer move fed_path (steps of -0.16 to -0.86 pp before, -0.14 to +0.11 after).

Other numbers from the re-run: meter's average daily move 1.94 -> 1.35 points; days with a 3-point move 993 -> 432;
echo days in 2026 1 -> 0. Central-bank buying (C5) is still confirmed on the new model (2020-26 Sharpe +0.000,
link 0.159 -> 0.161). The old model is kept as backtest variant `nosmooth_oldpath_old25` and the full run is saved
in `backtest/split-2026-12-15.json`.

**Display and output (shipped directly):**
- "What moved the meter": the change since the previous data day split by input (shares add up to the change),
  with an echo tag and regime/gate changes. Echo = score moves 15+ points while the input moved < 3 bp (< 0.2%).
- Day by day keyed by data date, gold's move on that same day from settled COMEX closes, "provisional" and
  "first published" marks. Past rows use the live rule (each input's newest observation dated on or before the
  day), so the table's last change always equals "what moved". The history chart keeps the publication-lag rule.
- Gold-move alerts measured against the last settled close (a bar counts as settled once fetched after 22:00 UTC
  on its date); no alert when the reference is not known to be settled.
- Phone card and full dashboard reordered: meter and bot read, what moved, why gold is moving, day by day, key
  numbers, who is buying, bots, coming up, every input; bank forecasts last. Headline numbers plus one line; tap
  for details. Phone card: no collapsed text under 15px.
- `docs/data/meter-api.json` (schema 1.0), `docs/data/pit-log.jsonl` (append-only, first-published per data day),
  `docs/API.md`.

---

## 15 Dec 2026: meter vs gold divergence (findings; fixes scheduled)

**Question:** the meter fell while gold rose (1-9 Dec) and rose while gold fell (10-14 Dec). What are we missing?
Full report: `research/2026-12-meter-vs-gold-divergence.md`.

**Findings:**
- Early Dec = coverage gap: the rate/dollar inputs really were hostile (2y 4.86%, real yield 2.95%, dollar at a
  20-month high); with both gates on, the meter was ~"100 minus headwind". Gold rallied on short covering, a crypto
  crash and weak jobs data, which the meter does not measure.
- 11 Dec +6.0 jump = measurement fault: ~4.4 points were a 20-day window echo (the big 10 Nov yield move dropping out
  of row-counted 20-day changes on a day yields barely moved); ~0.6 from fed_path stepping down 25 bp when the
  expected hike took effect (2y minus Fed ceiling). Regime and gates did not change; bots stayed "caution".
- Display issues: rows pair lagged inputs with same-day gold; rows are silently rebuilt (38.8 -> 44.3); one move
  alert compared against a stale mid-session price.
- Risk: two more expected hikes (Jan, Mar 2027) could push fed_path near 0 and flip the regime to "neutral"
  mid-cycle on a hike's effective date.

**Planned fixes (scheduled):**
1. Display (ship directly): "what moved the meter today" with an echo tag; table aligned by data date with a
   provisional flag and first-published value; move alerts vs the last settled close.
2. Model (split test): smoothed 20-day changes (5-day average vs 5-day average 20 days earlier) for 2y, real yield,
   dollar, breakeven, GLD; fed_path = 2y minus 3-month T-bill (DGS3MO) instead of 2y minus the Fed ceiling.
3. Downstream-ready output for future tools (e.g. prediction models): versioned API file + docs, and an append-only
   point-in-time log of first-published readings (prediction models must not train on rebuilt history).

**Test rule for artefact fixes, fixed before running:** a fix that removes a measurement artefact passes if (a) on
2008-2019 Sharpe falls by no more than 0.01 and the worst dip is no more than 1 point deeper, (b) the same holds on
2020-2026, and (c) it cuts "echo days" (meter moves >= 3 points while the 2y, real yield and dollar moved < 3 bp /
< 0.2% on the data date) by at least half. Feature changes (new inputs, reweighting) still need the original
+0.02 Sharpe rule.

---

## 8 Dec 2026: bank and broker forecasts

**Question:** show what major banks and brokers forecast for gold, by month or quarter.

**Changes:**
- `config/forecasts.json` (kept by hand) + `src/forecasts.mjs`; "What banks forecast" section on both dashboards:
  a chart of each bank's targets by quarter (end-2026, Q1-Q4 2027) against today's price, the middle (median)
  forecast per quarter, each bank's figures, date and source link, and a track-record box.
  Telegram summary and `/meter` get a one-line version.
- Quarters, not months: banks almost never publish monthly targets.
- **Only figures confirmed in a dated report** (mostly Kitco write-ups of the bank notes, FXStreet, investingLive)
  are used. Compilation sites disagreed (e.g. Commerzbank shown as both $4,100 and $5,200; "$5,400 by UBS and
  J.P. Morgan" with no source; a Morgan Stanley quarterly path ending at $5,250 that no direct report confirms),
  so those were left out. Forecasts older than 60 days are marked.
- Banks in the first version (published 1 Oct-3 Dec 2026): Citi, Bank of America, UBS, J.P. Morgan, Commerzbank,
  Morgan Stanley, Goldman Sachs, HSBC. Middle forecast for end-2027 about $4,625 (range $4,100-$5,000, 6 banks),
  roughly +23% from a gold price of ~$3,770.
- **Track record:** start-of-2026 calls for end-2026 were J.P. Morgan $6,300, Bank of America $5,000, Morgan Stanley
  $4,800, HSBC $4,450; all 18-67% above where gold is in December 2026. Two banks still had end-2026 targets of
  $4,150-4,250 in late November, ~13% above the price with three weeks left.

**Why shown, and why not in the meter:** useful as the banks' view of the story and what would change it, but
forecasts follow the price and are cut after big moves, so they are not a timing signal. The meter does not use them.

**Maintenance (open):** update `config/forecasts.json` when banks publish (mostly Nov-Jan and after big moves) and
bump `updated`. A monthly scheduled refresh was offered.

---

## 4 Dec 2026: positioning, central banks, COMEX detail; options data decision

### Question: can COMEX futures and gold ETF positions tell institutions' predictions (what price, when)?
**Answer given:** they show *who* is positioned how, not *when* or *at what price*.
- Most positions are not forecasts: banks/swap dealers and miners hedge; hedge funds mostly follow price.
- The CFTC report is weekly and 3 days late (Tuesday data, Friday release).
- Tested since 2008: the Flows force had **no 1-month edge** (link 0.01). Positioning only had a mild
  trend-confirming effect over 3 months. Crowded longs were followed by *further gains* (+3.8% over 3 months,
  higher 65% of the time), so "everyone is long, so it will fall" did not hold.
- Later-month futures prices are not forecasts either (today's price + carry).
- The closest thing to "what and when" is the **options market** (market-implied odds by strike and expiry).

### Changes
1. **Central-bank gold buying added to the meter** (Flows force, weight 0.5 alongside COMEX and GLD).
   - Source: IMF IRFCL official gold volumes, ~80 reporting countries, monthly, free (`src/centralbanks.mjs`).
   - Data cleaning: holdings above 9,000 t dropped (Brazil and Angola report 1,000x unit errors);
     one-month zeros from large holders treated as gaps (Kazakhstan, Mar 2026). History then matches known
     facts: net sellers 2000-2008, net buyers from 2009; top holders correct (US 8,134 t ... India 881 t).
   - **Why it went in:** it passed the split test (rule below): Sharpe +0.028 on 2008-2019, +0.006 on
     2020-2026, link 0.034 -> 0.053 and 0.156 -> 0.161. Small but consistent.
   - Caveat: *reported* buying only; the World Gold Council's estimates (incl. unreported buying) are larger.
     The newest month is partial until late reporters arrive (shown as "58 of about 71 countries").
   - Settings: 12-month total, ranked against 10 years, 60 days of publication lag.
2. **Positioning line** (`src/positioning.mjs`): COMEX speculators (3-year rank), GLD 20-day flow (2-year rank),
   central banks; each quotes what followed similar levels since 2008. Shown as context, not a signal.
   - Alerts: speculators **crowded long** (top 10%) / **washed out** (bottom 10%), start and clear; one alert per
     newly reported month of central-bank buying (net selling = high priority).
   - "Why gold is moving" notes when speculators were short (short covering adds fuel) or long going in.
3. **Full COMEX breakdown** (`src/comex.mjs`, CFTC Disaggregated COT, free public API): net position and weekly
   change for hedge funds, other large traders, small traders, banks/swap dealers, miners/refiners; open
   interest; largest-4 concentration; and the **price + open interest reading**, with what followed since 2008:

   | Reading | Gold next 3 months |
   |---|---|
   | Longs selling out (price down, OI down) | +3.2%, higher 65% |
   | Short covering (price up, OI down) | +3.6%, higher 62% |
   | New buying (price up, OI up) | +1.9%, higher 56% |
   | New selling (price down, OI up) | +0.6%, higher 50% (weakest) |
   | Any week | +2.2%, higher 59% |

   Weekly digest alert when a new report lands. First reading (week to 24 Nov): longs selling out
   (OI -8.4%, gold -7.8%).
4. "Who is buying gold" section on both dashboards; Telegram summary and `/meter` lines.
5. Fixes: full dashboard printed "null" when the credit input was missing and in the move panel on a day
   with no notes.

### Decision: options data (market-implied odds) - **not built**
- Free option-chain sources block automated access: CME (403), Cboe (403), Yahoo (needs a session cookie and
  "crumb"). A test that tried to get around these with browser headers was stopped before it ran, correctly:
  **we do not bypass sites' access controls.**
- Dhan's Data API has option chains (OI, IV, greeks) but is paid and is for the Indian market (MCX).
- **User decision (4 Dec): keep this project XAUUSD only; MCX work goes to a separate project later.**
- If revisited: needs a provider that permits programmatic access to GLD or COMEX gold options with an API key
  (typically paid; free tiers often need a US brokerage account). Treat implied odds as prices, not forecasts.

---

## 3 Dec 2026: "Why gold is moving"

**Trigger:** gold +2.4% on 3 Dec (COMEX ~$3,764). Reported reasons: soft ADP jobs data (less fear of more Fed
hikes), short covering after the 25 Nov low near $3,500, haven buying (crypto selloff, Middle East),
positioning before the 4 Dec jobs report. Our data showed the dollar *up* and yields flat, so the usual drivers
did not explain it; fear (VIX +1.7) and silver (+4.5%) moved with gold.

**Changes** (`src/move.mjs`):
- Compares gold's move in the session with the dollar index, US 10y yield, VIX, Brent and S&P 500 (Yahoo daily
  bars) and silver; adds releases in the last 24 h, the next big release, trend and Fed context, and two news
  headlines (Google News RSS; GDELT was tried first and failed on GitHub).
- Says plainly when dollar/yields/fear do not explain a move ("likely news, positioning or short covering").
- Thresholds (`ALERTS.move`): dollar 0.3%, yield 4 bp, VIX 1.5 pts, oil 3%, stocks 1.5%; quiet below 0.5%.
- Alert at 1.5% and again at 3%, once per session and direction.
- Robustness: Yahoo throttled a burst of runs; each driver now retries Yahoo's second host, keeps the session's
  earlier value (marked `*`) if a run can't fetch it, and the summary says when data is missing.
- The "nothing changed, don't save" check now includes the move, its drivers and headlines.

**Parked:** add ADP, weekly jobless claims and ISM to the calendar (they moved gold on 3 Dec but the calendar only
knows FOMC, CPI, jobs report, PCE, GDP).

---

## 2 Dec 2026: corrections tested fairly; trial rules; alert history

**Question:** is the meter configured correctly, or should the backtest's learnings change it?

**Split test** (`backtest/split.py`). Rule fixed *before* running: a change is adopted only if on **2008-2019**
it raises Sharpe by >= 0.02 without deepening the worst dip by > 1 point, and is then confirmed on **2020-2026**
(Sharpe not lower, dip not > 2 points deeper).

| Candidate | 2008-2019 | 2020-2026 | Result |
|---|---|---|---|
| C1a bearish read: no shorts | worse | better | failed |
| C1b bearish read: shorts at half size | worse | better | failed |
| C2 Fed tightening: longs at half size | worse | better | failed |
| C3 divergence from fear gauge (as a bot rule) | ~0 | ~0 | failed |
| C5 central-bank buying in the meter (4 Dec) | +0.028 | +0.006 | **passed, added** |

**Why the bot rules stayed unchanged:** every rule change helped only in recent years (e.g. shorting on a
bearish read paid in the 2013-2015 gold bear market). Rewriting rules from recent years alone risks fitting the
past.

**Changes:**
- **Trial ("shadow") rules** (`config/factors.mjs` -> `SHADOW`): half-size longs while the Fed tightens, half-size
  shorts on a bearish read, fear-based divergence. Published next to the live policy (`shadow*` keys in
  `signal.json`, which the EA ignores; checked against its key search), shown on both dashboards and in Telegram,
  logged daily in `docs/data/shadow-log.json`.
- **Divergence alert redefined:** fear 65+ while gold trends down (the old meter-60+ version never fired in 19
  years). It held in both halves: gold higher 20 days later 64% (2008-19) and 71% (2020-26); 22 cases, +2.1% avg.
  Alert only; it doesn't change bot rules.
- **Alerts quote their history** from `backtest/results.json`, e.g. "Since 2008: gold was higher 20 trading days
  later in 67% of 25 cases" (VIX above 30).
- Full dashboard got a "What bots should do" panel (live rules + trial box), read from `signal.json`.

**Review (open):** early **March 2027**. Switch to the trial rules only if they beat the live rules in the shadow
log *and* the period included a bearish or tightening stretch; otherwise keep live rules and extend to 6 months.
If the trial wins, DollarDesk needs separate long/short lot sizes (it reads one `lotFactor` today).

---

## 1 Dec 2026: backtest

**Question:** backtest a complete year to understand the tool.

**Method** (`backtest/`): rebuilt the meter for every trading day since 2007 with the live engine, using only data
published by each day (lags per input); gold = SPDR GLD close / gold per share (4pm NY); a reading trades at that
day's close; 3 bp cost per position change; placebos (shuffled reads, circular shifts) to separate skill from luck.
History back to 2003 (`fetch.mjs`); licensed inputs stay in git-ignored `backtest/.cache/`.

**Findings:**
- **The year (Dec 2025-Nov 2026):** gold -14.9% (worst dip -34.7%); trend system +19.8% (-19.7%);
  **trend + meter bot rules +25.4% (-13.9%)**.
- **19 years:** trend + meter Sharpe 0.32 vs 0.19 for trend alone; worst dip -35.9% vs -44.3%; beat 96% of placebos.
  Holding gold still made most (+8.0%/yr, Sharpe 0.51) with a -44.6% fall.
- **The meter number alone does not call direction** (link 0.09, could be luck). Its value is sizing and avoiding
  bad trades.
- **Fed regime is the most useful piece:** easing -> gold +2.0% avg next 20 days (higher 64%) vs ~+0.6% tightening;
  in the year +2.7% vs -2.2%.
- Bullish read is the best state (+1.8%, higher 64%) but rare; bearish = "no new longs", not "go short".
- Alerts: 2y yield jump -> gold weak (higher 36%); oil +8% in 5 days -> not bullish (42%); VIX > 30 -> gold up after
  (67%); war spikes alone -> no edge; credit stress on 2 Mar 2026 -> gold -15.4% in 20 days.
- Both gates helped (Sharpe 0.21 -> 0.31, worst dip -43.6% -> -36.1%), partly hindsight.

**Fixes from the backtest:**
- CPI and core CPI now download 12 years, so their 120-month ranking is real (live had only ~6 years).
- Keyless FRED requests send a named User-Agent (Node's default got HTTP 503).

**Limits:** the daily trend system stands in for DollarDesk (which trades 4-hour breakouts with adds); inflation
data is today's revised figures; shorting/financing costs not included; one year is a small sample.

---

## Earlier milestones (30 Oct - 30 Nov 2026)

- Built the meter, dashboards and alerts on free tools (GitHub Actions + Pages, Telegram/ntfy).
- Fed-cycle gate and hawkish inflation flip; credit-stress (liquidity) gate.
- Integrated with the gold-trading-intelligence pipeline (PR) and DollarDesk EA (`signal.json`, 26 h max age).
- Daily DXY rebuilt from ECB rates; event calendar (FOMC, CPI, jobs, PCE, GDP; BLS dates fixed to Dec 2027);
  Sahm recession rule; alerts fire once on start and once on clear (12 h flap guard; unknown inputs keep state).
- Phone dashboard (dark, large type) with day-by-day meter.

---

## Standing constraints

- Licensed inputs (ICE credit spread, GLD holdings) are published as ranks only; raw caches are git-ignored.
- DollarDesk EA source stays out of this public repo.
- Secrets live only in GitHub/Cloudflare secrets.
- No personal data (e.g. email) sent to third-party services.
- **Never bypass a site's access controls** (bot blocks, session cookies) to get data.
- Rule changes must pass the split test before going live; anything else runs as a shadow first.

---

## Open items

| Item | When / owner |
|---|---|
| Review trial rules vs live (shadow log) | Early March 2027 (offer: a scheduled task to do it automatically) |
| Refresh BLS CPI/jobs dates in `config/events.mjs` | Before Dec 2027 (list ends 2027-12-10) |
| Update bank forecasts in `config/forecasts.json` | When banks publish; at least monthly |
| Update the Telegram Worker with the new `worker.js` (adds move, positioning, COMEX lines) | You, if the bot is set up |
| Merge pipeline PR; compile and test DollarDesk in MT5 | You |
| Export 19-year daily readings so MT5's tester can run DollarDesk with the filter | Offered |
| Watch how often "tightening" shows under the new fed_path (65-75% of calm years in the backtest) | Next review, March 2027 |
| Dashboard charts' axis labels are below 15px on phones (text elsewhere is 15px+) | Minor, if it bothers you |

## Parked ideas and scope

- **Options-implied odds for XAUUSD** (GLD or COMEX options): needs a permitted, keyed data source; see 4 Dec.
- **Calendar:** ADP, weekly jobless claims, ISM.
- **Separate future project (Indian market):** MCX gold options (e.g. via Dhan Data API), MCX vs international
  price premium/discount, Indian gold ETF flows (AMFI). Ideas from this project (meter design, split test, alerts
  with history, "why it's moving") can be reused there.
- Earlier offers not taken up: GDELT war-news nowcast, private repo for the EA,
  Telegram `/meter` sending the card image.

## How to re-run the backtest

```
npm ci
node backtest/fetch.mjs        # history into backtest/.cache/ (git-ignored)
node backtest/build.mjs        # daily meter, all variants
python3 backtest/split.py      # split test of rule changes
python3 backtest/analyze.py    # results.json + docs/backtest.html
```
- 24 Dec: **user: a new small kolam in the background every day.** `video/v2/daykolam.js` draws a sikku kolam (dots with
  lines looping round them) from the date: small and bright beside Ponnu, large and faint behind, and in the thumbnail's
  corner. No design repeats within 365 days (checked for 10 years). Daily colour is now navy (used 23-24 Dec, "good").
- 25 Dec: **user: "proceed with all suggestions" after gold rose on hot inflation (23 Dec).** Core PCE was 3.4% vs 3.3% expected, yet
  gold gained 1.2% in a day. What the meter could not see: the monthly pace slowed, growth data was weak the same evening, 84% of a
  January hike was already priced in, and the dollar and yields did not react. Added `src/dataday.mjs` and a dashboard panel, all four as
  **information, not score**: (1) actual / expected / previous with growth beside inflation, (2) priced-in share from Fed funds futures
  (matched CME FedWatch: 84-86% vs 85%), (3) a 2-hour and 1-day reaction check with one Telegram message per release, (4) hedge-fund longs
  and shorts separately, with a "fuel for short covering" reading. Every release is kept in `docs/data/data-days.json`, so after enough
  of them a rule can be split-tested before it may touch the score. Forecasts are typed into `config/expectations.json` before the
  release (no free licensed feed); without one the card shows actual vs previous. The base for reactions is the median of the 30 minutes
  before, because one stray dollar tick at 13:25 UTC on 23 Dec would have turned "ignored" into "partly confirmed".
- 25 Dec: **"Bad inflation news the market ignores" tested on 314 CPI and PCE days since Aug 2013: not proven, score unchanged.**
  `backtest/dataday_study.py`, rules fixed first; expected = Cleveland Fed nowcast (free, real-time). Hot + ignored (47 days): gold +0.84%
  over 5 days vs +0.17% on any day, but all of it came after May 2020 (+1.48%, 27 days); before that −0.02% (20 days). It fails the
  both-halves rule. Side finding, not the main test: hot + confirmed (35 days) was followed by a weak month in both halves
  (−0.76% and −0.56% vs about +0.7% normally, p = 0.07). On hot days gold itself rose 52% of the time. By the nowcast,
  23 Dec was no surprise at all (core PCE monthly −0.005 points from the estimate). Re-run in about a year.
- 25 Dec: **user: a different template altogether, realistic, easy to see the core message.** `video/real/`: photo-like scenes modelled
  and rendered by us (`props.py`, Blender's bpy; images kept in `props/`), one idea per screen, no kolam or Ponnu. A news special picks it
  with `"page": "real"`; each paragraph names a `scene` (hero, bill, notes, stacks, toss, phone, news, lesson). First use: "Inflation went
  up. Did gold fall?" (43 up, 39 down of 82, from `backtest/dataday_study.py`). Everyday examples are marked "example".
- 25 Dec: **user: the reason was too short in the Short; plan a full widescreen video.** "Same news, two results": 10 Nov vs 23 Dec, about 6.5 minutes,
  13 chapters. Plan and both scripts are in a Claude Doc (user edits the Tamil there; the Doc wins over `video/long/inflation-twice/script.py`).
  New look `video/long/` (1920x1080, `long.html`, `props_wide.py`; capture2.cjs takes `PAGE=long VW=1920 VH=1080`). Both days are measured at the
  same clock time, 8 PM IST the next evening, because the feed has no gold price from 10:15 AM to 8 PM IST on 24 Dec. Fixed while checking:
  the draft said the rupee fell on 24 Dec; it hardly moved.
  **Approved 25 Dec 11:09 IST:** Tamil first, "a file for YouTube and another for Instagram", then "prepare the trailer as well".
  `video/long/make_long.py` + workflow `video-long.yml` make three files from one voice: youtube.mp4 (6:33), instagram.mp4 (2:49, because
  Instagram does not recommend Reels over 3 minutes to new people; own ending that points to YouTube) and trailer.mp4 (0:34, asks and does
  not answer; posted first). Voice clips are made once (`voice_only`), then reused with `voice_run`; checked files are sent with `send_run`.
  Subtitles and cards are timed by matching the ends of phrases to the real pauses (`align`), because long clips drift otherwise.
- 25 Dec: **wiring check of everything (user: "check the codes and see all are perfectly wired").** 38 tests pass, all scripts and workflows parse,
  the three dashboard pages load without errors. Found and fixed: (1) the "a day later" reaction took an 8-hour-old price when the feed had a hole
  (24 Dec), now the first price within 3 hours after it (`near`, `wait` in `src/dataday.mjs`; PCE 23 Dec corrected from +1.2% to +0.9%);
  (2) GitHub starts the 30-minute meter schedule only about 4-6 times a day (median 5.3 h between weekday runs), and the video backup came at
  6:20 PM instead of 11:15 AM on 22-24 Dec: the Cloudflare worker now has a second timer for the meter. **Both timers need the user's Cloudflare setup.**
- 25 Dec: **Lesson series "தங்கம் பாடம்" (What Moves Gold), planned at the user's request: 12 lessons on US data, then 12 on other factors.** Plan, map, calendar
  and the Tamil script of lesson 1 are in the Claude Doc "Gold and silver education series: video plan". First post 2 Jan 2027; jobs lesson before 8 Jan.
  Own measurement for it: `backtest/release_moves.py` (typical gold swing in the hour of the release against a normal hour: Fed over 4x, jobs about 2.2x,
  CPI about 1.9x, everything else 1.1-1.2x). Middle values, because Yahoo's highs and lows differ a little between downloads.
- 25 Dec: **voice cost checked.** We use `gemini-2.5-flash-tts` at $10 per 1M audio tokens = 11 hours of speech; about 165 minutes a month (daily videos,
  two lessons a week in two languages) is about $2.60. The $18 is the 2027 price per 1M tokens of the newer 3.8 Flash model, not a monthly fee.
  Google retires the 2.5 model on **15 June 2027**: switch `TTS_MODEL` (and re-check the voice) before then. **AI voice for the lessons for now** ("Proceed", 25 Dec 13:04); an own recording can replace it later.
- 25 Dec: **YouTube does not pay channels whose AI persona presents itself as a human expert on finance** (support.google.com/youtube/answer/1311392).
  **User agreed 25 Dec 13:04:** the public daily script now says "We share gold rates for learning only. We're not SEBI-registered advisors."
  (Tamil: "தங்கம் ரேட்டை, கத்துக்கறதுக்காக மட்டும் தான் சொல்றோம்."). The private voice note is unchanged.
- 25 Dec: **Lesson 1 "தங்கம் பாடம் 1" (the big map) made.** YouTube 2:54 and a vertical short 0:39 for Shorts and Reels, from one voice (voice run 51749277928,
  video run 51749996718), sent to Telegram and in the chat. Post on Sat 2 Jan 2027. A new lesson is now a folder in `video/long/` (script, screens, plan, texts);
  `make_long.py --topic=<folder>` builds a short instead of an Instagram cut when the plan has no `IG`. The map has 5 steps, so step 4 of the script covers steps 4 and 5.
- 25 Dec 13:31 IST: **User: "prepare all lessons we have".** Read as: everything ready, voice and video after the scripts are read ("prepare" came before "proceed" for the first two videos too).
  Lessons 2 to 24 are done as one-file lessons (`video/long/lesson-NN-*/lesson.py`, format in `video/long/kit.py`): Tamil script, short, screens, cover, title, description, comment, captions.
  One own 3D object per lesson (`props_lessons.py`, rendered by `props.yml`). Review page with a "fine / change" button per lesson: https://claude.ai/artifact/JSTbquQMggTenF6ZEb1KaN
  (answers in its database, collection `reviews`, documents L02 to L24; read them before making a video). Page source and helpers: `video/long/review/`.
  Part 2 order changed: bill, duty, silver, central banks, war, US debt (13 Mar, before the 19 Mar deadline), ETF, funds, oil, China and India, mines, festivals last (17 Apr; Akshaya Tritiya is 9 May 2027).
  Numbers: `backtest/lesson_facts/`. The dollar figure is 73 of 100 days (futures), not 77 (that was GLD). Making videos for a lesson: `video-long.yml`, topic `lesson-NN-name`, voice first, then the video.
  **Must be checked again shortly before posting** (they quote late-2026 numbers as such, but news may have moved on): 8 GDP (new number 28 Jan), 9 ISM (1 Feb), 14 duty (Budget on 1 Feb may change it), 17 war, 18 US debt and shutdown date.
