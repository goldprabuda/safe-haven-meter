// Entry point. Runs on a GitHub Actions schedule (or locally: `node src/run.mjs --no-alerts`).
// Fetches every factor, scores them, writes docs/data/*.json for the dashboard and sends alerts.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { GAUGES, FACTORS, DISPLAY, ALERTS, GATES, EA_POLICY, SHADOW } from '../config/factors.mjs';
import { loadFactors, loadDisplay, scoreAt, zoneOf, trend, tradeRead, botPolicy, silverTilt, backfill, REGIME_TEXT,
  contributions, meterMoves, dataDateOf, snapshot } from './engine.mjs';
import { buildApi, pitRow, API_VERSION } from './api.mjs';
import { evaluate, applyTransitions, deliver } from './alerts.mjs';
import { spot, yahoo, gprEvents, fred } from './sources.mjs';
import { upcomingEvents } from './calendar.mjs';
import { sessionMoves, goldHeadlines, explainMove } from './move.mjs';
import { cbGold } from './centralbanks.mjs';
import { positioning } from './positioning.mjs';
import { cotDetail, comexWeek } from './comex.mjs';
import { dataDays, dataDayAlert } from './dataday.mjs';
import { bankForecasts } from './forecasts.mjs';
import { clean, iso, round, transform, addDays } from './lib.mjs';

const args = new Set(process.argv.slice(2));
const NO_ALERTS = args.has('--no-alerts');
const today = iso(Date.now());
const readJson = async (p, dflt) => { try { return JSON.parse(await readFile(p, 'utf8')); } catch { return dflt; } };
const last = s => (Array.isArray(s) && s.length ? s[s.length - 1] : null);
const log = (...a) => console.log('[meter]', ...a);

await mkdir('docs/data', { recursive: true });
await mkdir('data', { recursive: true });
const state = await readJson('data/state.json', {});
const prices = await readJson('data/prices.json', {});

// ---- 1. Prices ----
// Trend and gold/silver ratio use one consistent series (COMEX futures daily closes),
// kept in data/prices.json so a missed fetch never loses history. The live spot price
// (gold-api.com, keyless) is display-only: spot and futures differ by ~$10-20 and
// must not be mixed in one series.
const spotNow = {};
for (const [sym, yh] of [['XAU', 'GC=F'], ['XAG', 'SI=F']]) {
  const key = `${sym}_F`;
  try {
    const hist = await yahoo(yh, (prices[key]?.length ?? 0) < 200 ? '2y' : '1mo');
    prices[key] = clean([...(prices[key] ?? []), ...hist]).slice(-800);
    // A session's bar is final once COMEX closes (17:00 New York = 22:00 UTC in winter; 22:00 is safe
    // all year). Every bar up to that date in this fetch is a settled close (see changeVsSettled).
    const fetchedAt = Date.now();
    const done = hist.filter(p => Date.parse(`${p.d}T22:00:00Z`) <= fetchedAt).at(-1)?.d;
    prices.settled = prices.settled ?? {};
    if (done && !(prices.settled[key] > done)) prices.settled[key] = done;
  } catch (e) { log(`futures history ${yh} not refreshed: ${e.message}`); }
  try { spotNow[sym] = await spot(sym); } catch (e) { log(`spot ${sym} failed: ${e.message}`); }
}
delete prices.XAU; delete prices.XAG;

// ---- 2. Factors and display series ----
const data = await loadFactors();
const display = await loadDisplay(DISPLAY);
let calendar = { upcoming: [], refreshSoon: false };
try { calendar = await upcomingEvents(45); } catch (e) { log(`calendar unavailable: ${e.message}`); }
const nextEvent = calendar.upcoming.find(e => e.hoursAway > 0) ?? null;
for (const f of FACTORS) if (data[f.id].error) log(`factor ${f.id} unavailable: ${data[f.id].error}`);

// History first: it walks the Fed regime forward day by day (with hysteresis), so its
// last row gives the live score a sensible starting regime even on the very first run.
const history = backfill(data, 400, prices.XAU_F ?? [], { keepReadings: true });
const histRegime = ({ t: 'tightening', e: 'easing', n: 'neutral' })[history.at(-1)?.regime] ?? 'neutral';
const live = scoreAt(data, today, { live: true, prevRegime: state.fedRegime ?? histRegime });
if (live.meter === null) { console.error('No factor data at all; aborting without overwriting outputs.'); process.exit(1); }

const goldTrend = trend(prices.XAU_F);
const silverTrend = trend(prices.XAG_F);
const read = tradeRead(live.meter, live.gauges, goldTrend, ALERTS.tugOfWar, live.gate, live.regime);
// Trial rules, published beside the live ones; bots don't use them (config SHADOW).
const shadowRead = tradeRead(live.meter, live.gauges, goldTrend, ALERTS.tugOfWar, live.gate, live.regime, { divergenceOn: SHADOW.divergenceOn });
const shadowPol = botPolicy(shadowRead.bias, live.regime, SHADOW);
const backtest = await readJson('backtest/results.json', null);
// Who is positioned how: COMEX speculators, GLD holders, central banks (IMF, cached ~daily).
let cb = null;
try { cb = await cbGold({ log }); } catch (e) { log(`central-bank gold unavailable: ${e.message}`); }
const pos = positioning(live.factors, backtest, cb);
// Bank and broker forecasts (config/forecasts.json, kept by hand) against today's price
const forecasts = bankForecasts(await readJson('config/forecasts.json', null), spotNow.XAU?.price ?? goldTrend?.price);
// COMEX this week: every trader group, open interest and the price + OI reading (CFTC, weekly)
try {
  const rows = await cotDetail({ since: addDays(iso(Date.now()), -730), log });
  pos.comex = comexWeek(rows, prices.XAU_F ?? [], backtest);
} catch (e) { log(`COMEX detail unavailable: ${e.message}`); }
// Why is gold moving? This session's gold move vs its usual drivers (+ headlines on bigger moves).
let move = null;
try {
  const prevMove = (await readJson('docs/data/latest.json', null))?.move ?? null;
  const m = await sessionMoves(prices, log, prevMove);
  let headlines = [];
  if (m && Math.abs(m.gold.chg) >= 1) { try { headlines = await goldHeadlines(); } catch (e) { log(`headlines unavailable: ${e.message}`); } }
  move = explainMove(m, { regime: live.regime, calendar, factors: live.factors, goldTrend, headlines });
} catch (e) { log(`move explainer failed: ${e.message}`); }
// Last big US release: actual vs expected, priced in, and did the market confirm it? (information only, not scored)
const ddPath = 'docs/data/data-days.json';
let dataLog = await readJson(ddPath, []), dataDay = null;
try {
  dataLog = await dataDays({ past: calendar.past, fomc: calendar.fomc, stored: dataLog, expectations: await readJson('config/expectations.json', {}), fred, log });
  const L = dataLog.at(-1); if (L && Date.now() - Date.parse(L.at) < 21 * 864e5) dataDay = L;
} catch (e) { log(`data-day card failed: ${e.message}`); }
const tilt = silverTilt(prices.XAU_F, prices.XAG_F, live.meter);
// Day by day and "what moved the meter", keyed by DATA date (the date of the 2y yield a reading uses).
// Past rows are rebuilt the way a live run sees data: each input's newest observation dated on or
// before that day. The newest row is this live reading. One rule for both, so the table's last change
// and the "what moved" list always agree, and both match the headline number.
const pitPath = 'docs/data/pit-log.jsonl';
const pitText = await readFile(pitPath, 'utf8').catch(() => '');
const pitRows = pitText.split('\n').filter(Boolean).map(l => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
const firstPublished = Object.fromEntries(pitRows.map(r => [r.dd, r]));
const liveSnap = snapshot(live);
const asSeenOn = (dd, prevRegime) => {
  const cut = Object.fromEntries(Object.entries(data).map(([k, v]) => [k, { ...v, tx: (v.tx ?? []).filter(p => p.d <= dd) }]));
  return scoreAt(cut, dd, { live: true, prevRegime });
};
const days = [];
let moves = null;
{
  const R = (history.readings ?? []).filter(r => r.meter != null && dataDateOf(r) && dataDateOf(r) < liveSnap.dd);
  const byDd = new Map(); R.forEach(r => byDd.set(dataDateOf(r), r));
  const dds = [...byDd.keys()].slice(-29);
  let regime = byDd.get(dds[0])?.regime ?? 'neutral';
  const readings = [];
  for (const dd of dds) { const r = asSeenOn(dd, regime); regime = r.regime; if (r.meter != null) readings.push(r); }
  readings.push(live);
  const X = prices.XAU_F ?? [], st = prices.settled?.XAU_F;
  readings.forEach((r, k) => {
    const dd = dataDateOf(r), gi = X.findIndex(p => p.d === dd);
    const g = gi > 0 ? X[gi] : null, gp = gi > 0 ? X[gi - 1] : null;
    days.push({ dd, meter: round(r.meter, 1), chg: k ? round(r.meter - readings[k - 1].meter, 1) : null, regime: r.regime[0],
      fear: round(r.gauges.fear.score, 1), headwind: round(r.gauges.headwind.score, 1), inflation: round(r.gauges.inflation.score, 1), flows: round(r.gauges.flows.score, 1),
      gold: g ? g.v : null, goldChg: g && gp ? round((g.v / gp.v - 1) * 100, 2) : null, goldSettled: g ? !!st && g.d <= st : null,
      prov: snapshot(r).prov ? 1 : 0, first: firstPublished[dd]?.meter ?? null, ...(r === live ? { live: 1 } : {}) });
  });
  if (readings.length >= 2) moves = meterMoves(liveSnap, snapshot(readings.at(-2)), data);
  if (moves) {
    const hidden = new Set(FACTORS.filter(f => f.publishRaw === false).map(f => f.id));
    for (const r of moves.all) if (hidden.has(r.id)) r.rawChg = null;      // licensed input: ranks only
    moves.provisional = liveSnap.prov;
  }
}

// ---- 3. Alerts ----
const { zone, hits, unknown } = evaluate({ live, data, display, read, shadowRead, prevState: state, calendar, history: backtest, move, positioning: pos });
// one message per release, once the 2-hour check is done (not for releases older than 12 hours)
if (dataDay?.r2h && Date.now() - Date.parse(dataDay.at) < 12 * 36e5 && (dataDay.items.some(x => x.v != null) || dataDay.kinds.includes('fomc')))
  hits.push({ key: `data:${dataDay.id}`, title: `${dataDay.name}: ${dataDay.r2h.verdict.text.toLowerCase()}`, body: dataDayAlert(dataDay), level: 'info' });
let sentLog = state.log ?? [];
let alertsFired = false;
let sent = state.sent ?? {};
let active = state.active;
if (!state.zone) {
  log('first run: recording state, no alerts sent');
} else {
  const cd = applyTransitions(hits, state, Date.now(), unknown);
  if (unknown.length) log(`could not check this run (kept as they were): ${unknown.join(', ')}`);
  sent = cd.sent;
  active = cd.active;
  if (cd.due.length) {
    alertsFired = true;
    const res = NO_ALERTS ? [] : await deliver(cd.due, { meter: live.meter, zone, dashboardUrl: process.env.DASHBOARD_URL });
    log(`alerts: ${cd.due.map(a => a.key).join(', ')}${NO_ALERTS ? ' (not sent: --no-alerts)' : ''}`, res);
    sentLog = [...cd.due.map(a => ({ at: new Date().toISOString(), ...a })), ...sentLog].slice(0, 50);
  }
}

// ---- 3b. On-demand summary (manual run with "summary", Telegram /run, or a test) ----
if (args.has('--summary') || args.has('--test')) {
  const lv = k => (Array.isArray(display[k]) && display[k].length ? display[k][display[k].length - 1].v : null);
  const fmt = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(v) ? '-' : v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
  const g = live.gauges, pol = EA_POLICY[read.bias] ?? EA_POLICY.neutral;
  const body = [
    `${zone.label} | ${REGIME_TEXT[live.regime].label} | read: ${read.bias}`,
    read.text,
    move ? move.short : null,
    dataDay && Date.now() - Date.parse(dataDay.at) < 3 * 864e5 ? dataDay.summary : null,
    pos.short,
    pos.comex?.summary ?? null,
    forecasts?.short ?? null,
    `Fear ${fmt(g.fear.score)} | Rate & dollar headwind ${fmt(g.headwind.score)} | Inflation ${fmt(g.inflation.score)} | Flows ${fmt(g.flows.score)}`,
    `Gold $${fmt(spotNow.XAU?.price, 2)} (trend ${goldTrend?.state ?? '-'}) | Silver $${fmt(spotNow.XAG?.price, 2)} | Gold/silver ${fmt(tilt?.ratio, 1)}`,
    `Brent $${fmt(lv('brent'), 2)} | DXY ${fmt(lv('dxy'), 1)} | 2y ${fmt(lv('y2'), 2)}% | 10y real ${fmt(lv('real10'), 2)}%`,
    nextEvent ? `Next: ${nextEvent.name}, ${new Date(nextEvent.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false })} IST` : null,
    `Bots: longs ${pol.allowLong ? 'ok' : 'blocked'}, shorts ${pol.allowShort ? 'ok' : 'blocked'}, adds ${pol.pyramid ? 'ok' : 'blocked'}, lots x${pol.lotFactor}`,
    `Trial rules (not traded): ${shadowRead.bias}, longs x${shadowPol.lotLong}, shorts x${shadowPol.lotShort}`,
  ].filter(Boolean).join('\n');
  const title = args.has('--test') ? 'TEST - gold meter is working' : 'Gold meter now';
  const res = NO_ALERTS ? [] : await deliver([{ key: 'summary', title, body, level: 'info' }],
    { meter: live.meter, zone, dashboardUrl: process.env.DASHBOARD_URL });
  if (!res.length && !NO_ALERTS) log('summary NOT sent: no TELEGRAM_TOKEN + TELEGRAM_CHAT_ID or NTFY_TOPIC secrets found');
  else log(`summary: ${title}`, res);
  if (NO_ALERTS) console.log(`${title}\n${body}`);
}

// ---- 4. Outputs ----
const lv = k => (Array.isArray(display[k]) ? last(display[k]) : null);
const usdinr = lv('usdinr');
const gold = spotNow.XAU, silver = spotNow.XAG;
const factorOut = FACTORS.map(f => {
  const r = live.factors[f.id];
  return {
    id: f.id, label: f.label, gauge: f.gauge, chain: f.chain ?? null, unit: f.unit,
    asOf: r.asOf ?? null, z: round(r.z, 2), score: round(r.score, 1),
    stale: !!r.stale, error: r.error ?? null, weight: f.weight,
    ...(f.publishRaw === false
      ? { value: null, spark: null, restricted: true }
      : { value: round(r.value, 3), spark: (data[f.id].tx ?? []).slice(-120).map(p => round(p.v, 3)) }),
  };
});

let events = [];
try { events = (await gprEvents(500)).slice(-12).reverse(); } catch { /* optional */ }

const latest = {
  generatedAt: new Date().toISOString(),
  meter: round(live.meter, 1),
  coverage: round(live.coverage, 2),
  zone: { key: zone.key, label: zone.label },
  gauges: Object.fromEntries(Object.entries(GAUGES).map(([k, G]) => [k, {
    label: G.label, blurb: G.blurb, weight: G.weight,
    effect: live.gauges[k].effect, baseEffect: G.effect,          // effect can flip under a gate
    score: round(live.gauges[k].score, 1), coverage: round(live.gauges[k].coverage, 2),
    ...(live.gauges[k].raw !== undefined ? { beforeGate: round(live.gauges[k].raw, 1), mult: live.gauges[k].mult } : {}),
  }])),
  regime: { key: live.regime, ...REGIME_TEXT[live.regime],
    fedPath: round(live.factors.fed_path?.value, 2), y2Trend60: round(live.factors.y2_60?.value, 2), rules: GATES.fed },
  gate: { label: 'Credit stress (junk-bond spread rank)', score: round(live.gate.score, 1), stressed: live.gate.stressed, threshold: GATES.liquidity.rank },
  factors: factorOut,
  read, silver: tilt,
  market: {
    gold: gold && { price: gold.price, at: gold.at, trend: goldTrend },
    silver: silver && { price: silver.price, at: silver.at, trend: silverTrend },
    goldInr10g: gold && usdinr ? round(gold.price * usdinr.v / 31.1035 * 10, 0) : null,
    corePceYoY: Array.isArray(display.corePce) ? (p => p && { value: round(p.v, 2), asOf: p.d })(transform(display.corePce, { kind: 'yoy' }).at(-1)) : null,
    ...Object.fromEntries(Object.keys(DISPLAY).filter(k => k !== 'cotSilver').map(k => [k, lv(k) && { value: lv(k).v, asOf: lv(k).d, label: DISPLAY[k].label }])),
    cotSilver: lv('cotSilver') && { value: round(lv('cotSilver').v, 1), asOf: lv('cotSilver').d },
  },
  goldSpark: (prices.XAU_F ?? []).slice(-120).map(p => p.v),
  events,
  calendar: { upcoming: calendar.upcoming.slice(0, 8), refreshSoon: calendar.refreshSoon },
  move,
  dataDay,
  moves: moves && { ...moves, all: undefined },
  days: days.slice(-30),
  positioning: pos,
  forecasts,
  shadow: { label: SHADOW.label, since: SHADOW.since, bias: shadowRead.bias, text: shadowRead.text, flags: shadowRead.flags, ...shadowPol },
  alerts: sentLog.slice(0, 15),
  pending: hits.map(h => h.key),
};

// Flat, tiny file for trading bots (MT5 EA, Python, Node). Easy to parse without a JSON library.
const policy = EA_POLICY[read.bias] ?? EA_POLICY.neutral;
const signal = {
  v: 1,
  generatedAt: latest.generatedAt,
  generatedUnix: Math.floor(Date.now() / 1000),
  meter: latest.meter, zone: zone.key, bias: read.bias, regime: live.regime,
  flags: read.flags.join(','),
  fear: latest.gauges.fear.score, headwind: latest.gauges.headwind.score,
  inflation: latest.gauges.inflation.score, flows: latest.gauges.flows.score,
  goldTrend: goldTrend?.state ?? 'unknown', silverRatio: round(tilt?.ratio, 2),
  ...policy,
  // trial rules (not used by the EA; distinct key names so its key search can't pick them up)
  shadowBias: shadowRead.bias, shadowLong: shadowPol.allowLong, shadowShort: shadowPol.allowShort,
  shadowLotLong: shadowPol.lotLong, shadowLotShort: shadowPol.lotShort, shadowPyramid: shadowPol.pyramid, shadowSince: SHADOW.since,
  nextEvent: nextEvent ? nextEvent.name : '',
  nextEventAt: nextEvent ? nextEvent.at : '',
  nextEventHours: nextEvent ? nextEvent.hoursAway : null,
  note: read.text,
};

// Only rewrite outputs when a reading actually moved, or as a heartbeat, so the repo
// doesn't grow by a commit every 30 minutes for nothing. Alerts sent always save state.
const fingerprint = JSON.stringify([
  Math.round(latest.meter * 2) / 2, zone.key, live.regime, read.bias, read.flags, shadowRead.bias, move?.tier ?? 0,
  Math.round((move?.gold?.chg ?? 0) * 2) / 2, (move?.headlines ?? []).map(h => h.title),   // keep the "why" panel fresh
  pos.cot?.key, pos.gld?.key, pos.centralBanks?.month, pos.centralBanks?.countries, pos.comex?.week, forecasts?.updated, dataDay?.summary,
  (move?.drivers ?? []).map(d => (d.chg == null ? 'x' : d.effect ?? '-')),                 // data back, or a driver flips
  ...Object.values(latest.gauges).map(g => Math.round(g.score ?? -1)),
  history.at(-1)?.d, latest.factors.map(f => f.asOf),
  (active ?? []).slice().sort(),         // a condition starting or clearing must always be saved
]);
const heartbeatMin = Number(process.env.METER_HEARTBEAT_MIN ?? 0);
const minsSince = state.updatedAt ? (Date.now() - new Date(state.updatedAt)) / 6e4 : Infinity;
if (heartbeatMin && state.fingerprint === fingerprint && minsSince < heartbeatMin && !alertsFired && !args.has('--force')) {
  log(`no change since ${Math.round(minsSince)} min ago; outputs left as they are (heartbeat every ${heartbeatMin} min)`);
  process.exit(0);
}

await writeFile('docs/data/latest.json', JSON.stringify(latest, null, 1));
await writeFile('docs/data/signal.json', JSON.stringify(signal, null, 1));
await writeFile(ddPath, JSON.stringify(dataLog, null, 1));
await writeFile('docs/data/history.json', JSON.stringify(history));
// Shadow log: one row per day (last reading of the day wins), so live and trial rules can be
// compared on new data. Append-only apart from today's row.
{
  const logRows = await readJson('docs/data/shadow-log.json', []);
  const d = latest.generatedAt.slice(0, 10);
  const row = { d, gold: round(spotNow.XAU?.price ?? goldTrend?.price, 2), goldTrend: goldTrend?.state ?? 'unknown', meter: latest.meter, regime: live.regime,
    live: { bias: read.bias, long: policy.allowLong, short: policy.allowShort, lot: policy.lotFactor },
    trial: { bias: shadowRead.bias, long: shadowPol.allowLong, short: shadowPol.allowShort, lotLong: shadowPol.lotLong, lotShort: shadowPol.lotShort } };
  const i = logRows.findIndex(r => r.d === d);
  if (i >= 0) logRows[i] = row; else logRows.push(row);
  await writeFile('docs/data/shadow-log.json', JSON.stringify(logRows));
}
// Versioned feed for other tools (docs/API.md) + append-only log of first-published readings.
const liveContrib = contributions(live);
const api = buildApi({ latest, live, read, policy, moves, days, contrib: liveContrib, tilt, goldTrend, nextEvent, shadowRead, shadowPol });
await writeFile('docs/data/meter-api.json', JSON.stringify(api, null, 1));
{
  const row = pitRow(api);
  if (row.dd && !firstPublished[row.dd]) await writeFile(pitPath, pitText + (pitText && !pitText.endsWith('\n') ? '\n' : '') + JSON.stringify(row) + '\n');
}
await writeFile('data/prices.json', JSON.stringify(prices));
await writeFile('data/state.json', JSON.stringify({ zone: zone.key, zoneLabel: zone.label, fedRegime: live.regime, fingerprint, sent, active: active ?? hits.filter(h => !h.key.includes(':')).map(h => h.key), log: sentLog, updatedAt: latest.generatedAt }, null, 1));

log(`meter ${latest.meter} (${zone.label}) | regime ${live.regime} | fear ${latest.gauges.fear.score} infl ${latest.gauges.inflation.score} headwind ${latest.gauges.headwind.score} flows ${latest.gauges.flows.score} | ${read.bias}`);
