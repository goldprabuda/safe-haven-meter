// What the meter measures. Edit weights here; nothing else needs to change.
//
// Each factor is ranked against its own trailing history (percentile rank, which copes
// with fat tails better than a z-score; the ECB's CISS stress index does the same).
// 50 = typical, 90 = hotter than 90% of the window. Factor scores roll up into four
// gauges; the gauges roll up into the meter. Gold's own price is deliberately NOT an
// input, so the meter can't just echo the price back.
//
//   dir        +1 if a higher reading means MORE of what the gauge measures
//   window     trailing observations used for the ranking (a FRED source may set `years` of history to
//              download when the window needs more than the default 6, e.g. 120 monthly CPI prints)
//   lagDays    days after the observation date that the value is actually published
//              (used only when back-filling history, so the past isn't scored with
//              data nobody had yet)
//   maxAgeDays older than this = stale, counted at half weight
//   publishRaw false = the source's licence restricts redistribution, so the public
//              dashboard shows only the derived score (rank), never the raw value

export const GAUGES = {
  fear:      { label: 'Fear bid',              weight: 0.40, effect: +1, blurb: 'War, panic and oil-shock demand for safety' },
  inflation: { label: 'Inflation impulse',     weight: 0.15, effect: +1, blurb: 'Rising inflation erodes cash and bonds; gold hedges it' },
  headwind:  { label: 'Rate & dollar headwind', weight: 0.30, effect: -1, blurb: 'Hawkish Fed, rising real yields and a firm dollar weigh on gold' },
  flows:     { label: 'Flows & positioning',   weight: 0.15, effect: +1, blurb: 'ETF buying, futures positioning and central-bank buying' },
};

const DAILY = { window: 504, lagDays: 1, maxAgeDays: 7 };

export const FACTORS = [
  // ---- Fear bid -------------------------------------------------------------
  { id: 'gpr_threat', gauge: 'fear', label: 'War threats (GPR, 7-day avg)', chain: 'war',
    source: { type: 'gpr', column: 'GPRD_THREAT' }, transform: { kind: 'ma', n: 7 },
    window: 730, lagDays: 5, maxAgeDays: 14, weight: 0.20, dir: +1, unit: 'index' },
  { id: 'gpr_acts', gauge: 'fear', label: 'War acts (GPR, 7-day avg)', chain: 'war',
    source: { type: 'gpr', column: 'GPRD_ACT' }, transform: { kind: 'ma', n: 7 },
    window: 730, lagDays: 5, maxAgeDays: 14, weight: 0.15, dir: +1, unit: 'index' },
  { id: 'oil_shock', gauge: 'fear', label: 'Brent crude, 10-day change', chain: 'oil',
    source: { type: 'fred', id: 'DCOILBRENTEU' }, transform: { kind: 'pct', n: 10 },
    ...DAILY, lagDays: 3, maxAgeDays: 10, weight: 0.20, dir: +1, unit: '%' },
  { id: 'ovx', gauge: 'fear', label: 'Oil volatility (OVX)', chain: 'oil',
    source: { type: 'fred', id: 'OVXCLS' }, transform: { kind: 'level' },
    ...DAILY, weight: 0.15, dir: +1, unit: '' },
  { id: 'vix', gauge: 'fear', label: 'Equity fear (VIX)',
    source: { type: 'fred', id: 'VIXCLS' }, transform: { kind: 'level' },
    ...DAILY, weight: 0.15, dir: +1, unit: '' },
  { id: 'gvz', gauge: 'fear', label: 'Gold volatility (GVZ)',
    source: { type: 'fred', id: 'GVZCLS' }, transform: { kind: 'level' },
    ...DAILY, weight: 0.15, dir: +1, unit: '' },

  // ---- Liquidity gate (not a gauge) -------------------------------------------
  // When credit markets seize up, investors sell everything, gold included, to raise
  // cash (March 2020: gold's worst week since 1983 while fear was extreme). BIS research
  // finds geopolitical shocks barely lift gold when financial conditions are tight.
  // So a stressed credit spread halves the fear bid's pull instead of adding to it.
  { id: 'hy', gauge: 'gate', label: 'Junk-bond credit spread',
    source: { type: 'fred', id: 'BAMLH0A0HYM2' }, transform: { kind: 'level' },
    ...DAILY, weight: 1, dir: +1, unit: '%', publishRaw: false },

  // ---- Fed-cycle gate (not a gauge) -----------------------------------------
  // Used with fed_path below to decide whether the Fed is tightening. See GATES.fed.
  { id: 'y2_60', gauge: 'gate', label: '2y Treasury yield, 60-day change',
    source: { type: 'fred', id: 'DGS2' }, transform: { kind: 'chg', n: 60 },
    ...DAILY, weight: 1, dir: +1, unit: 'pp' },

  // ---- Inflation impulse ----------------------------------------------------
  { id: 'breakeven', gauge: 'inflation', label: '10y breakeven inflation, 20-day change (5-day smoothed)', chain: 'inflation',
    source: { type: 'fred', id: 'T10YIE' }, transform: { kind: 'chg', n: 20, smooth: 5 },
    ...DAILY, weight: 0.40, dir: +1, unit: 'pp' },
  { id: 'cpi', gauge: 'inflation', label: 'CPI inflation, year on year',
    source: { type: 'fred', id: 'CPIAUCSL', years: 12 }, transform: { kind: 'yoy', n: 12 },
    window: 120, lagDays: 45, maxAgeDays: 80, weight: 0.30, dir: +1, unit: '%' },
  { id: 'core_cpi', gauge: 'inflation', label: 'Core CPI, year on year',
    source: { type: 'fred', id: 'CPILFESL', years: 12 }, transform: { kind: 'yoy', n: 12 },
    window: 120, lagDays: 45, maxAgeDays: 80, weight: 0.30, dir: +1, unit: '%' },

  // ---- Rate & dollar headwind ----------------------------------------------
  { id: 'fed_path', gauge: 'headwind', label: '2y yield minus 3-month T-bill (hikes priced if well above 0)', chain: 'fed',
    // Dec 2026: was 2y minus the Fed ceiling (DFEDTARU), which jumped on hike days. The bill moves
    // smoothly with expectations. Passed the split test with the 0.35 enter level (DECISIONS.md, 15 Dec 2026).
    source: { type: 'spread', a: 'DGS2', b: 'DGS3MO' }, transform: { kind: 'level' },
    ...DAILY, weight: 0.25, dir: +1, unit: 'pp' },
  { id: 'y2_chg', gauge: 'headwind', label: '2y Treasury yield, 20-day change (5-day smoothed)',
    source: { type: 'fred', id: 'DGS2' }, transform: { kind: 'chg', n: 20, smooth: 5 },
    ...DAILY, weight: 0.20, dir: +1, unit: 'pp' },
  { id: 'real_yield', gauge: 'headwind', label: '10y real yield (TIPS), 20-day change (5-day smoothed)', chain: 'real',
    source: { type: 'fred', id: 'DFII10' }, transform: { kind: 'chg', n: 20, smooth: 5 },
    ...DAILY, weight: 0.30, dir: +1, unit: 'pp' },
  { id: 'dollar', gauge: 'headwind', label: 'US dollar index (DXY), 20-day change (5-day smoothed)', chain: 'usd',
    // Daily DXY rebuilt from ECB reference rates; falls back to the Fed's weekly broad dollar index.
    source: { type: 'ecbdxy', fallback: { type: 'fred', id: 'DTWEXBGS' } }, transform: { kind: 'pct', n: 20, smooth: 5 },
    ...DAILY, lagDays: 1, maxAgeDays: 7, weight: 0.25, dir: +1, unit: '%' },

  // ---- Positioning ----------------------------------------------------------
  { id: 'cot_gold', gauge: 'flows', label: 'Managed money net long, gold (% of OI)',
    source: { type: 'cot', code: '088691' }, transform: { kind: 'level' },
    window: 156, lagDays: 3, maxAgeDays: 12, weight: 0.5, dir: +1, unit: '%' },
  { id: 'gld_flow', gauge: 'flows', label: 'Gold ETF holdings (GLD), 20-day change (5-day smoothed)',
    source: { type: 'gld' }, transform: { kind: 'pct', n: 20, smooth: 5 },
    ...DAILY, weight: 0.5, dir: +1, unit: '%', publishRaw: false },
  // Added Dec 2026 after passing the split test (backtest/split.py, C5). IMF data, reported buying
  // only; month-end dates, published ~4-8 weeks later, hence 60 days of lag.
  { id: 'cb_buying', gauge: 'flows', label: 'Central-bank gold buying, 12-month total (t)',
    source: { type: 'cbgold' }, transform: { kind: 'level' },
    window: 120, lagDays: 60, maxAgeDays: 130, weight: 0.5, dir: +1, unit: 't' },
];

// Raw levels shown on the dashboard alongside the scores (not scored).
export const DISPLAY = {
  brent:   { label: 'Brent', source: { type: 'fred', id: 'DCOILBRENTEU' }, unit: '$' },
  wti:     { label: 'WTI', source: { type: 'fred', id: 'DCOILWTICO' }, unit: '$' },
  fedUpper:{ label: 'Fed funds ceiling', source: { type: 'fred', id: 'DFEDTARU' }, unit: '%' },
  y2:      { label: '2y yield', source: { type: 'fred', id: 'DGS2' }, unit: '%' },
  y10:     { label: '10y yield', source: { type: 'fred', id: 'DGS10' }, unit: '%' },
  real10:  { label: '10y real yield', source: { type: 'fred', id: 'DFII10' }, unit: '%' },
  be10:    { label: '10y breakeven', source: { type: 'fred', id: 'T10YIE' }, unit: '%' },
  usdinr:  { label: 'USD/INR', source: { type: 'fred', id: 'DEXINUS' }, unit: '₹' },
  cotSilver: { label: 'Managed money net long, silver', source: { type: 'cot', code: '084691' }, unit: '%' },
  dxy:     { label: 'DXY', source: { type: 'ecbdxy' }, unit: '' },
  sahm:    { label: 'Sahm rule (recession signal)', source: { type: 'fred', id: 'SAHMREALTIME' }, unit: 'pp' },
  unrate:  { label: 'US unemployment', source: { type: 'fred', id: 'UNRATE' }, unit: '%' },
  corePce: { label: 'Core PCE index', source: { type: 'fred', id: 'PCEPILFE' }, unit: '' },
};

// Gates change HOW the gauges count, not what they measure.
//
// liquidity  In a credit crunch gold is sold with everything else (March 2020), so the
//            fear bid's pull is cut.
// fed        BIS research (Oct 2026) finds geopolitical shocks barely move gold while the
//            Fed is tightening: an oil-driven war then means more hikes, higher real yields
//            and a firmer dollar. So while hikes are priced:
//              - the fear bid's pull is cut, and
//              - the inflation impulse flips sign: hot inflation now means more hikes,
//                which is bad for gold (gold fell on hot US inflation data on 23 Oct 2026).
//            Enter/exit thresholds differ (hysteresis) so the regime doesn't flicker.
//            fed_path = 2y yield minus the Fed's upper target; y2_60 = 2y yield, 60-day change.
//
// fearMult   pulls the fear gauge toward 50: 0.5 = counts half. Both gates on = 0.25.
export const GATES = {
  liquidity: { rank: 90, fearMult: 0.5 },
  fed: {
    tighten: { enterPath: 0.35, enterTrend: 0.25, exitPath: 0.15, exitTrend: 0.15 }, // either input above enter = tightening
    ease:    { enterPath: -0.25, exitPath: -0.15, exitTrend: 0.15 },                  // cuts priced and 2y not rising
    fearMult: 0.5,
    inflationEffect: -1,
  },
};

// What a trading bot should do with each trade read (published as data/signal.json).
// lotFactor scales the bot's normal lot size; pyramid = allowed to add to winners.
export const EA_POLICY = {
  bullish: { allowLong: 1, allowShort: 0, lotFactor: 1.0, pyramid: 1 },
  bearish: { allowLong: 0, allowShort: 1, lotFactor: 1.0, pyramid: 1 },
  caution: { allowLong: 1, allowShort: 1, lotFactor: 0.5, pyramid: 0 },
  neutral: { allowLong: 1, allowShort: 1, lotFactor: 1.0, pyramid: 1 },
};

// Trial ("shadow") rules, published next to the live policy so they can be judged on new data.
// The bots keep using EA_POLICY. In the split test (backtest/split.py) each change below helped
// in 2020-2026 but hurt in 2008-2019, so none passed; the daily shadow log will show which of
// the two worlds we are in now. Review in early March 2027 (about 3 months of new data).
export const SHADOW = {
  since: '2026-12-02',
  label: 'Trial rules',
  divergenceOn: 'fear',                       // fear 65+ while gold trends down -> caution
  table: { ...EA_POLICY, bearish: { allowLong: 0, allowShort: 1, lotFactor: 0.5, pyramid: 1 } },  // shorts at half size
  longSizeByRegime: { tightening: 0.5 },      // longs at half size while the Fed tightens
};

// Alert thresholds. Cooldown stops the same alert repeating every run.
export const ALERTS = {
  flapHours: 12,               // alerts fire when a condition starts and when it clears; the same
                               // message can't repeat within 12 h if a value hovers at a threshold
  zoneHysteresis: 3,           // points the meter must clear past a zone edge before the zone flips
  warZ: 2.0,                   // war threats or acts, z-score of the 7-day average
  oilJumpPct: 8,               // Brent move over 5 sessions
  vixLevel: 30,
  hawkish2yBp: 25,             // 2y yield rise over 10 sessions, basis points
  realYieldBp: 20,             // 10y real yield rise over 10 sessions
  dollarJumpPct: 2,            // DXY over 10 sessions
  sahmRecession: 0.5,          // Sahm rule at or above this = recession signal (Fed cuts usually follow)
  eventLeadHours: 24,          // alert this many hours before FOMC / CPI / jobs / PCE
  goldMovePct: 1.5,            // "why is gold moving" alert when gold moves this much in a session (again at 3%)
  // what counts as a real move in gold's usual drivers on the same day
  move: { dollarPct: 0.3, yieldBp: 4, vixPts: 1.5, oilPct: 3, stocksPct: 1.5, quietPct: 0.5 },
  tugOfWar: 65,                // fear AND headwind both above this
};

export const ZONES = [
  { max: 25,  key: 'risk_on',  label: 'Risk-on' },
  { max: 45,  key: 'calm',     label: 'Calm' },
  { max: 60,  key: 'watch',    label: 'Watchful' },
  { max: 75,  key: 'elevated', label: 'Elevated' },
  { max: 101, key: 'haven',    label: 'Safe-haven ON' },
];
