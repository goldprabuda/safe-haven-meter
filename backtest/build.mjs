// Rebuilds the meter for every trading day using only what was published by that day,
// through the live engine (same factors, windows, publication lags, gates and trade read).
//
//   node backtest/fetch.mjs   then   node backtest/build.mjs
//
// Timing: the reading dated D uses inputs published by D (daily data up to D-1, GPR up to D-5,
// monthly CPI ~45 days late) and gold's trend from closes up to D-1. A strategy acting on it
// trades at the 4pm NY close of D and earns the move from D's close to the next close.
//
// Variants (ablations) re-run the same days with parts of the model switched off:
//   full      as live
//   noFed     no Fed-cycle gate (fear and inflation always count normally)
//   noLiq     no liquidity gate
//   none      neither gate
//   hy        as live but with the real ICE junk-bond spread (FRED keeps it from late 2023 only)
// Output (git-ignored, holds licensed prices): backtest/.cache/daily-<variant>.json
import { readFile, writeFile } from 'node:fs/promises';
import { FACTORS, GATES, ALERTS } from '../config/factors.mjs';
import { scoreAt, trend, tradeRead } from '../src/engine.mjs';
import { transform, combine, asOfIndex, addDays, clean, daysBetween, round } from '../src/lib.mjs';

const DIR = new URL('./.cache/', import.meta.url).pathname;
const L = async n => JSON.parse(await readFile(`${DIR}${n}.json`, 'utf8'));
const START = process.env.BT_START ?? '2007-01-02';

// Fed target: single target until 15 Dec 2008, then the range's upper bound.
const fedTarget = clean([...(await L('fred-DFEDTAR')).filter(p => p.d < '2008-12-16'), ...await L('fred-DFEDTARU')]);
const S = {};
for (const id of ['DGS3MO', 'DCOILBRENTEU', 'OVXCLS', 'VIXCLS', 'GVZCLS', 'BAMLH0A0HYM2', 'BAA10Y', 'DGS2', 'T10YIE', 'CPIAUCSL', 'CPILFESL', 'DFII10', 'DTWEXBGS', 'SAHMREALTIME'])
  S[id] = await L(`fred-${id}`);
const gprT = await L('gpr-GPRD_THREAT'), gprA = await L('gpr-GPRD_ACT');
const dxy = await L('dxy'), cotGold = await L('cot-gold'), gldT = await L('gld-tonnes'), gold = await L('gold');
const cbSum12 = (await L('cb-gold')).sum12;   // central banks' reported net buying, 12-month total (t)

// Candidate input tested by the 'cb' variant (and by backtest/split.py). Month-end dates; the IMF
// publishes about 4-8 weeks later, so 60 days of lag keeps it point-in-time.
export const CB_FACTOR = { id: 'cb_buying', gauge: 'flows', label: 'Central-bank gold buying, 12-month total (t)', source: { type: 'cbgold' },
  transform: { kind: 'level' }, window: 120, lagDays: 60, maxAgeDays: 130, weight: 0.5, dir: +1, unit: 't' };

function rawFor(f, credit) {
  const s = f.source;
  if (f.id === 'hy') return S[credit];
  if (s.type === 'fred') return S[s.id];
  if (s.type === 'gpr') return s.column === 'GPRD_THREAT' ? gprT : gprA;
  if (s.type === 'spread') return combine(S[s.a], s.b === 'DFEDTARU' ? fedTarget : S[s.b], (x, y) => x - y);
  if (s.type === 'ecbdxy') return dxy;
  if (s.type === 'cot') return cotGold;
  if (s.type === 'gld') return gldT;
  if (s.type === 'cbgold') return cbSum12;
  throw new Error(`no history for ${f.id}`);
}
function buildData(credit) {
  const data = {};
  for (const f of FACTORS) { const raw = rawFor(f, credit); data[f.id] = { raw, tx: transform(raw, f.transform) }; }
  return data;
}

// Series behind the price-move alerts (same thresholds as src/alerts.mjs).
const AS = {
  oil: { s: transform(S.DCOILBRENTEU, { kind: 'pct', n: 5 }), lag: 3, hit: v => v >= ALERTS.oilJumpPct },
  hawkish: { s: transform(S.DGS2, { kind: 'chg', n: 10 }), lag: 1, hit: v => v * 100 >= ALERTS.hawkish2yBp },
  realyield: { s: transform(S.DFII10, { kind: 'chg', n: 10 }), lag: 1, hit: v => v * 100 >= ALERTS.realYieldBp },
  usd: { s: transform(dxy, { kind: 'pct', n: 10 }), lag: 1, hit: v => v >= ALERTS.dollarJumpPct },
  recession: { s: S.SAHMREALTIME, lag: 35, hit: v => v >= ALERTS.sahmRecession, maxAge: 70 },
};
function priceAlerts(d) {
  const out = [];
  for (const [k, a] of Object.entries(AS)) {
    const i = asOfIndex(a.s, addDays(d, -a.lag));
    if (i >= 0 && daysBetween(a.s[i].d, d) <= (a.maxAge ?? 10) && a.hit(a.s[i].v)) out.push(k);
  }
  return out;
}

const GATES0 = JSON.parse(JSON.stringify(GATES));
// Dec 2026 candidates (see DECISIONS.md, 15 Dec): smooth = 5-row averages inside the 20-day changes;
// bill = fed_path measured against the 3-month T-bill instead of the Fed ceiling; bill35 = bill with a
// higher entry level for 'tightening'. Applied on top of the live factor list and restored afterwards.
const SMOOTH_IDS = ['y2_chg', 'real_yield', 'dollar', 'breakeven', 'gld_flow'];
const FACTORS0 = JSON.parse(JSON.stringify(FACTORS.map(f => ({ id: f.id, transform: f.transform, source: f.source }))));
function setFactors(variant) {
  for (const f of FACTORS) { const o = FACTORS0.find(x => x.id === f.id); if (o) { f.transform = JSON.parse(JSON.stringify(o.transform)); f.source = JSON.parse(JSON.stringify(o.source)); } }
  if (/smooth/.test(variant)) for (const f of FACTORS) if (SMOOTH_IDS.includes(f.id)) f.transform = { ...f.transform, smooth: 5 };
  if (/bill/.test(variant)) { const f = FACTORS.find(x => x.id === 'fed_path'); f.source = { ...f.source, b: 'DGS3MO' }; }
  if (/nosmooth/.test(variant)) for (const f of FACTORS) if (SMOOTH_IDS.includes(f.id)) { const { smooth, ...t } = f.transform; f.transform = t; }
  if (/oldpath/.test(variant)) { const f = FACTORS.find(x => x.id === 'fed_path'); f.source = { ...f.source, b: 'DFEDTARU' }; }
}

function setGates(variant) {
  Object.assign(GATES.liquidity, GATES0.liquidity);
  Object.assign(GATES.fed, JSON.parse(JSON.stringify(GATES0.fed)));
  if (variant === 'noLiq' || variant === 'none') GATES.liquidity.rank = Infinity;
  if (variant === 'noFed' || variant === 'none') { GATES.fed.fearMult = 1; GATES.fed.inflationEffect = 1; }
}

function run(variant) {
  setGates(variant);
  setFactors(variant);
  if (/bill35/.test(variant)) GATES.fed.tighten.enterPath = 0.35;
  // old25 = the pre-15-Dec entry level (0.25). Since 15 Dec the live list already has smoothing, the bill
  // and 0.35, so the old model is rebuilt as 'nosmooth_oldpath_old25' for the split-test record.
  if (/old25/.test(variant)) GATES.fed.tighten.enterPath = 0.25;
  // billq: thresholds matched by percentile to the old ones on 2008-2019 (so 'tightening' is as common as before)
  if (/billq/.test(variant)) Object.assign(GATES.fed.tighten, { enterPath: 0.45, exitPath: 0.36 }), Object.assign(GATES.fed.ease, { enterPath: -0.01, exitPath: 0.05 });
  // 'cb' forces central-bank buying in, 'nocb' takes it out; every other variant uses the live list
  const cbAt = FACTORS.findIndex(f => f.id === 'cb_buying');
  const wantCb = variant === 'cb' ? true : variant === 'nocb' ? false : LIVE_HAS_CB;
  if (wantCb && cbAt < 0) FACTORS.push(CB_FACTOR);
  if (!wantCb && cbAt >= 0) FACTORS.splice(cbAt, 1);
  const data = buildData(variant === 'hy' ? 'BAMLH0A0HYM2' : 'BAA10Y');
  const fedOff = variant === 'noFed' || variant === 'none';
  const rows = [];
  let regime = 'neutral';
  for (let gi = 0; gi < gold.length; gi++) {
    const d = gold[gi].d;
    if (d < START) continue;
    const r = scoreAt(data, d, { prevRegime: regime });
    regime = r.regime;
    if (r.meter === null) continue;
    const tr = trend(gold.slice(0, gi));                      // closes up to D-1
    const regimeForRead = fedOff ? 'neutral' : r.regime;
    const read = tradeRead(r.meter, r.gauges, tr, ALERTS.tugOfWar, r.gate, regimeForRead);
    const readFD = tradeRead(r.meter, r.gauges, tr, ALERTS.tugOfWar, r.gate, regimeForRead, { divergenceOn: 'fear' });  // correction 3
    const alerts = priceAlerts(d);
    if ((r.factors.gpr_threat?.z ?? -9) >= ALERTS.warZ) alerts.push('war_threats');
    if ((r.factors.gpr_acts?.z ?? -9) >= ALERTS.warZ) alerts.push('war_acts');
    if ((r.factors.vix?.value ?? 0) >= ALERTS.vixLevel && !r.factors.vix.stale) alerts.push('vix');
    if (read.flags.includes('liquidity_stress')) alerts.push('liquidity');
    if (read.flags.includes('tug_of_war')) alerts.push('tug');
    if (readFD.flags.includes('divergence')) alerts.push('divergence');   // the live alert uses the fear-based definition
    rows.push({
      d, gold: gold[gi].v, meter: round(r.meter, 2), cov: round(r.coverage, 2),
      fear: round(r.gauges.fear.score, 1), fearRaw: round(r.gauges.fear.raw ?? r.gauges.fear.score, 1),
      inflation: round(r.gauges.inflation.score, 1), headwind: round(r.gauges.headwind.score, 1), flows: round(r.gauges.flows.score, 1),
      regime: r.regime, credit: round(r.gate.score, 1), stressed: r.gate.stressed ? 1 : 0,
      trend: tr?.state ?? 'unknown', bias: read.bias, flags: read.flags.join(' '), alerts: alerts.join(' '),
      biasFD: readFD.bias, divFD: readFD.flags.includes('divergence') ? 1 : 0,
    });
  }
  return rows;
}

const LIVE_HAS_CB = FACTORS.some(f => f.id === 'cb_buying');
const variants = (process.argv[2] ?? 'full,noFed,noLiq,none,hy,nocb').split(',');
for (const v of variants) {
  const t = Date.now();
  const rows = run(v);
  await writeFile(`${DIR}daily-${v}.json`, JSON.stringify(rows));
  console.log(`${v}: ${rows.length} days ${rows[0]?.d}..${rows.at(-1)?.d} in ${((Date.now() - t) / 1000).toFixed(1)}s`);
}
setGates('full');
