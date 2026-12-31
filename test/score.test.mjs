// Run with: npm test
import test from 'node:test';
import assert from 'node:assert/strict';
import { transform, rankAt, combine } from '../src/lib.mjs';
import { zoneOf, tradeRead, scoreAt, fedRegime, botPolicy } from '../src/engine.mjs';
import { FACTORS, EA_POLICY, SHADOW } from '../config/factors.mjs';
import { applyTransitions, evaluate, pastLine } from '../src/alerts.mjs';
import { explainMove, parseNewsRss } from '../src/move.mjs';
import { summarize } from '../src/centralbanks.mjs';
import { positioning } from '../src/positioning.mjs';
import { readWeek, comexWeek, parseCot } from '../src/comex.mjs';
import { figure, periodOf, tiltOf, rateContract, pricedBp, before, judge, dataDays, near, wait } from '../src/dataday.mjs';
import { bankForecasts } from '../src/forecasts.mjs';
import { etToUtc, parseFomc } from '../src/calendar.mjs';

const S = pairs => pairs.map(([d, v]) => ({ d, v }));

test('year-on-year matches by date across a missing month', () => {
  // Oct-2025 CPI was never published (shutdown). Row-offset YoY would be wrong here.
  const s = S([['2024-09-01', 100], ['2024-10-01', 101], ['2024-11-01', 102], ['2025-09-01', 103], ['2025-11-01', 105], ['2026-09-01', 110]]);
  const y = transform(s, { kind: 'yoy' });
  assert.deepEqual(y.map(p => p.d), ['2025-09-01', '2025-11-01', '2026-09-01']);
  assert.ok(Math.abs(y[1].v - (105 / 102 - 1) * 100) < 1e-9, 'Nov-25 compares with Nov-24');
});

test('year-on-year estimates a missing base month from its neighbours', () => {
  // Oct-2026 needs Oct-2025, which is missing: estimate it between Sep-2025 and Nov-2025.
  const s = S([['2025-09-01', 100], ['2025-11-01', 102], ['2026-09-01', 103], ['2026-10-01', 104]]);
  const y = transform(s, { kind: 'yoy' });
  const oct = y.find(p => p.d === '2026-10-01');
  assert.ok(oct, 'Oct-2026 year-on-year is computed');
  const base = 100 + 2 * (30 / 61);                  // 30 of the 61 days from 1 Sep to 1 Nov
  assert.ok(Math.abs(oct.v - (104 / base - 1) * 100) < 1e-9);
  const gap = transform(S([['2025-06-01', 100], ['2025-12-01', 101], ['2026-09-01', 103]]), { kind: 'yoy' });
  assert.equal(gap.length, 0, 'no estimate across a gap of more than two months');
});

test('percentile rank: latest max = ~100%, latest min = ~0%', () => {
  const up = S(Array.from({ length: 50 }, (_, i) => [`2026-01-${String(i + 1).padStart(2, '0')}`, i]));
  assert.ok(rankAt(up, 49, 50) > 0.98);
  const down = up.map((p, i) => ({ d: p.d, v: 50 - i }));
  assert.ok(rankAt(down, 49, 50) < 0.02);
  assert.equal(rankAt(up, 10, 50), null, 'too little history returns null');
});

test('spread carries the slower series forward', () => {
  const a = S([['2026-01-01', 4.5], ['2026-01-02', 4.6], ['2026-01-03', 4.7]]);
  const b = S([['2026-01-01', 4.0]]);
  assert.deepEqual(combine(a, b, (x, y) => +(x - y).toFixed(2)).map(p => p.v), [0.5, 0.6, 0.7]);
});

test('zone hysteresis holds the zone near an edge', () => {
  assert.equal(zoneOf(76).key, 'haven');
  assert.equal(zoneOf(74, 'haven', 3).key, 'haven', 'within 3 pts of the 75 edge: stay');
  assert.equal(zoneOf(71, 'haven', 3).key, 'elevated', 'cleared the buffer: flip');
});

test('trade read flags tug-of-war, divergence and credit stress', () => {
  const g = (fear, headwind) => ({ fear: { score: fear }, headwind: { score: headwind } });
  assert.ok(tradeRead(55, g(80, 80), { state: 'up' }).flags.includes('tug_of_war'));
  assert.equal(tradeRead(70, g(70, 30), { state: 'up' }).bias, 'bullish');
  assert.ok(tradeRead(70, g(70, 30), { state: 'down' }).flags.includes('divergence'));
  assert.equal(tradeRead(30, g(30, 70), { state: 'down' }).bias, 'bearish');
  assert.equal(tradeRead(60, g(80, 30), { state: 'up' }, 65, { stressed: true }).bias, 'caution');
});

// Synthetic data: every factor's latest value is its all-time high (rank ~100),
// so fear, inflation, headwind and flows all read ~100 before gates.
function hotData(overrides = {}) {
  const days = Array.from({ length: 300 }, (_, i) => new Date(Date.UTC(2025, 0, 1) + i * 864e5).toISOString().slice(0, 10));
  const rising = days.map((d, i) => ({ d, v: i / 100 }));
  const data = {};
  for (const f of FACTORS) data[f.id] = { tx: overrides[f.id] ? overrides[f.id](days) : rising };
  return { data, date: days.at(-1) };
}
const flat = v => days => days.map(d => ({ d, v }));
const calmCredit = days => days.map((d, i) => ({ d, v: 300 - i }));   // spread falling -> rank ~0

test('liquidity gate halves the fear bid when credit spreads are extreme', () => {
  const { data, date } = hotData({ fed_path: flat(0), y2_60: flat(0) });
  const r = scoreAt(data, date, { live: true });
  assert.equal(r.gate.stressed, true);
  assert.equal(r.regime, 'neutral');
  assert.ok(Math.abs(r.gauges.fear.score - (50 + (r.gauges.fear.raw - 50) * 0.5)) < 1e-9);
});

test('Fed regime: enter, hold with hysteresis, exit, easing', () => {
  // Since 15 Dec 2026 fed_path is 2y minus the 3-month bill and the entry level is 0.35.
  assert.equal(fedRegime(0.40, 0.0, 'neutral'), 'tightening', 'hikes priced');
  assert.equal(fedRegime(0.30, 0.0, 'neutral'), 'neutral', '0.30 over the bill is below the 0.35 entry');
  assert.equal(fedRegime(0.0, 0.30, 'neutral'), 'tightening', '2y up 30bp in 60 days');
  assert.equal(fedRegime(0.20, 0.0, 'tightening'), 'tightening', 'between exit and enter: hold');
  assert.equal(fedRegime(0.20, 0.0, 'neutral'), 'neutral', 'between exit and enter: no entry');
  assert.equal(fedRegime(0.10, 0.10, 'tightening'), 'neutral', 'both below exit: leave');
  assert.equal(fedRegime(-0.30, -0.05, 'neutral'), 'easing', 'cuts priced, 2y not rising');
  assert.equal(fedRegime(-0.30, 0.10, 'neutral'), 'neutral', 'cuts priced but 2y rising: not easing');
  assert.equal(fedRegime(null, null, 'tightening'), 'tightening', 'missing data keeps regime');
});

test('Fed tightening halves fear and flips inflation to count against gold', () => {
  const { data, date } = hotData({ hy: calmCredit, fed_path: flat(0.6), y2_60: flat(0.4) });
  const tight = scoreAt(data, date, { live: true });
  assert.equal(tight.regime, 'tightening');
  assert.equal(tight.gate.stressed, false);
  assert.equal(tight.gauges.fear.mult, 0.5);
  assert.equal(tight.gauges.inflation.effect, -1);

  const { data: d2 } = hotData({ hy: calmCredit, fed_path: flat(0), y2_60: flat(0) });
  const normal = scoreAt(d2, date, { live: true });
  assert.equal(normal.regime, 'neutral');
  assert.equal(normal.gauges.inflation.effect, 1);
  assert.ok(tight.meter < normal.meter, `hot inflation lowers the meter when tightening (${tight.meter.toFixed(1)} < ${normal.meter.toFixed(1)})`);
});

test('both gates together cut fear to a quarter', () => {
  const { data, date } = hotData({ fed_path: flat(0.6), y2_60: flat(0.4) });
  const r = scoreAt(data, date, { live: true });
  assert.equal(r.gate.stressed, true);
  assert.equal(r.gauges.fear.mult, 0.25);
});

test('war fear during tightening reads caution, not bullish', () => {
  const g = { fear: { score: 60, raw: 85 }, headwind: { score: 40 } };
  const r = tradeRead(70, g, { state: 'up' }, 65, {}, 'tightening');
  assert.equal(r.bias, 'caution');
  assert.ok(r.flags.includes('war_vs_fed') && r.flags.includes('fed_tightening'));
});

test('alerts fire when a condition starts and when it clears, not while it lasts', () => {
  const H = keys => keys.map(k => ({ key: k, title: k, body: k }));
  const t0 = Date.UTC(2026, 10, 30, 0, 0);
  // First run with the new logic: conditions already true are not re-announced.
  let r = applyTransitions(H(['tug', 'liquidity']), { sent: {} }, t0);
  assert.deepEqual(r.due.map(a => a.key), []);
  let state = { sent: r.sent, active: r.active };
  // Still true an hour later: silent.
  r = applyTransitions(H(['tug', 'liquidity']), state, t0 + 36e5);
  assert.deepEqual(r.due.map(a => a.key), []);
  state = { sent: r.sent, active: r.active };
  // Credit stress clears, a war spike starts, a zone changes.
  r = applyTransitions(H(['tug', 'war_acts', 'zone:haven']), state, t0 + 2 * 36e5);
  assert.deepEqual(r.due.map(a => a.key).sort(), ['clear:liquidity', 'war_acts', 'zone:haven']);
  state = { sent: r.sent, active: r.active };
  // Credit stress comes back 3 hours later: it is a new start, so it alerts.
  r = applyTransitions(H(['tug', 'war_acts', 'liquidity']), state, t0 + 5 * 36e5);
  assert.deepEqual(r.due.map(a => a.key), ['liquidity']);
  state = { sent: r.sent, active: r.active };
  // ...and flips off again within 12 h of its last clear: no second "eased" message.
  r = applyTransitions(H(['tug', 'war_acts']), state, t0 + 6 * 36e5);
  assert.deepEqual(r.due.map(a => a.key), []);
  // A condition without a clear message just drops out of the active list.
  r = applyTransitions(H([]), { sent: {}, active: ['oil'] }, t0);
  assert.deepEqual(r.due, []);
  assert.deepEqual(r.active, []);
});

test('US Eastern release times convert to UTC across daylight saving', () => {
  assert.equal(etToUtc('2026-12-10', '08:30'), '2026-12-10T13:30:00.000Z');   // EST
  assert.equal(etToUtc('2027-06-09', '14:00'), '2027-06-09T18:00:00.000Z');   // EDT
  assert.equal(etToUtc('2027-03-14', '08:30'), '2027-03-14T12:30:00.000Z');   // DST starts 14 Mar 2027
  assert.equal(etToUtc('2027-11-07', '08:30'), '2027-11-07T13:30:00.000Z');   // DST ends 7 Nov 2027
});

test('FOMC parser takes the last day of each meeting and skips notation votes', () => {
  const html = '<h4><a id="1">2026 FOMC Meetings</a></h4>' +
    '<div class="fomc-meeting__month col-xs-5"><strong>Jan/Feb</strong></div><div class="fomc-meeting__date col-xs-4">31-1</div>' +
    '<div class="fomc-meeting__month col-xs-5"><strong>August</strong></div><div class="fomc-meeting__date col-xs-4">22 (notation vote)</div>' +
    '<div class="fomc-meeting__month col-xs-5"><strong>December</strong></div><div class="fomc-meeting__date col-xs-4">8-9*</div>';
  assert.deepEqual(parseFomc(html), [{ date: '2026-02-01', sep: false }, { date: '2026-12-09', sep: true }]);
});

test('recession and upcoming-release alerts', () => {
  const at = new Date(Date.now() + 10 * 36e5).toISOString();
  const { hits } = evaluate({
    live: { meter: 50, regime: 'tightening', factors: {} }, data: {}, read: { text: '', flags: [] }, prevState: {},
    display: { sahm: [{ d: '2026-10-01', v: 0.57 }] },
    calendar: { upcoming: [
      { id: 'cpi-x', kind: 'cpi', name: 'US CPI', at, hoursAway: 10 },
      { id: 'fomc-y', kind: 'fomc', name: 'FOMC decision', at, hoursAway: 40 } ] },
  });
  const keys = hits.map(h => h.key);
  assert.ok(keys.includes('recession'));
  assert.ok(keys.includes('event:cpi-x'), 'CPI in 10 h alerts');
  assert.ok(!keys.includes('event:fomc-y'), 'FOMC in 40 h does not alert yet');
  const cpi = hits.find(h => h.key === 'event:cpi-x');
  assert.match(cpi.title, /^In 10 h: US CPI/);
  assert.match(cpi.body, /IST .*hawkish/);
});

test('a condition whose input failed to load is kept, not reported as cleared', () => {
  const r = applyTransitions([], { sent: {}, active: ['liquidity', 'tug'] }, Date.now(), ['liquidity']);
  assert.deepEqual(r.due.map(a => a.key), ['clear:tug']);
  assert.deepEqual(r.active, ['liquidity']);
});

test('trial rules: fear-based divergence, half-size bearish shorts, half-size longs while tightening', () => {
  const g = (fear, head = 40) => ({ fear: { score: fear, raw: fear }, headwind: { score: head } });
  const down = { state: 'down' };
  // live definition needs meter 60+ while gold falls; the trial one only needs fear 65+
  assert.equal(tradeRead(45, g(70), down, 65, {}, 'neutral').flags.includes('divergence'), false);
  const fd = tradeRead(45, g(70), down, 65, {}, 'neutral', { divergenceOn: 'fear' });
  assert.ok(fd.flags.includes('divergence')); assert.equal(fd.bias, 'caution');
  assert.deepEqual(botPolicy('bearish', 'neutral', SHADOW), { allowLong: 0, allowShort: 1, pyramid: 1, lotLong: 0, lotShort: 0.5 });
  assert.equal(botPolicy('neutral', 'tightening', SHADOW).lotLong, 0.5);
  assert.equal(botPolicy('neutral', 'easing', SHADOW).lotLong, 1);
  // the live table itself is untouched
  assert.deepEqual(EA_POLICY.bearish, { allowLong: 1 - 1, allowShort: 1, lotFactor: 1.0, pyramid: 1 });
});

test('alerts carry what gold did after the same alert since 2008', () => {
  const history = { bias: { all: { baselineUp: 55 } }, alerts: { all: { rows: [{ key: 'vix', starts: 25, up20: 67, fwd20: 1.88 }] } } };
  assert.match(pastLine(history, 'vix'), /higher 20 trading days later in 67% of 25 cases \(average \+1\.9%; any day: 55%\)/);
  assert.equal(pastLine(history, 'oil'), '');
  assert.equal(pastLine(null, 'vix'), '');
});

test('why gold is moving: drivers with and against the move, unexplained moves, alert once per session', () => {
  const dr = (dxy, y10, vix, oil = 0, spx = 0) => [['dxy', dxy, 'pct'], ['y10', y10, 'bp'], ['vix', vix, 'pts'], ['oil', oil, 'pct'], ['spx', spx, 'pct']]
    .map(([key, chg, kind]) => ({ key, label: key, kind, chg }));
  const gold = chg => ({ d: '2026-12-03', prev: 3680, now: 3680 * (1 + chg / 100), chg });
  const up = explainMove({ gold: gold(2.4), silver: { d: '2026-12-03', chg: 4.3 }, drivers: dr(0.2, -2, 1.6, -4.9) }, { goldTrend: { state: 'down' } });
  assert.equal(up.tier, 1); assert.equal(up.dir, 'up');
  assert.deepEqual(up.withIt.map(t => t.split(' ')[0]), ['Fear', 'Silver']);
  assert.deepEqual(up.against, ['Oil drop (−4.9%)']);
  assert.ok(up.notes.some(n => n.startsWith('Bounce inside a downtrend')));
  assert.equal(up.drivers.find(d => d.key === 'dxy').effect, null);        // +0.2% is below the 0.3% bar
  const down = explainMove({ gold: gold(-3.2), silver: null, drivers: dr(0.6, 7, 0) });
  assert.equal(down.tier, 2); assert.match(down.summary, /^Gold down 3\.2%, moving with: stronger dollar/);
  const odd = explainMove({ gold: gold(1.7), silver: null, drivers: dr(0.5, 0, 0) });
  assert.match(odd.summary, /don't explain it .*likely news, positioning or short covering/);
  assert.equal(explainMove({ gold: gold(0.2), silver: null, drivers: dr(0, 0, 0) }).summary, 'Quiet session: gold +0.2%.');
  // the alert fires once per session, direction and size step, never again
  const h = [{ key: 'move:2026-12-03:up:1', title: 't', body: 'b' }];
  const first = applyTransitions(h, { active: [], sent: {} }, Date.parse('2026-12-03T10:00:00Z'));
  assert.equal(first.due.length, 1);
  const later = applyTransitions(h, { active: [], sent: first.sent }, Date.parse('2026-12-03T23:30:00Z'));
  assert.equal(later.due.length, 0);
});

test('news headlines: recent gold-move news first, opinion last, source suffix removed', () => {
  const item = (t, src, at) => `<item><title>${t} - ${src}</title><link>https://news.example/${encodeURIComponent(t)}</link><pubDate>${new Date(at).toUTCString()}</pubDate><source url="x">${src}</source></item>`;
  const now = Date.parse('2026-12-03T14:40:00Z');
  const xml = `<rss><channel>${[
    item('Gold Price Forecast: Is the rally over?', 'Blog', now - 1e6),
    item('Gold surges above $3,750 as jobless claims fall', 'Kitco', now - 3e6),
    item('Copper hits record', 'Mining', now - 1e5),
    item('Gold jumps 2% &amp; silver rallies', 'Reuters', now - 20 * 36e5),
  ].join('')}</channel></rss>`;
  const h = parseNewsRss(xml, now, 2);
  assert.deepEqual(h.map(x => x.source), ['Kitco', 'Blog']);        // Reuters item is too old, copper isn't gold
  assert.equal(h[0].title, 'Gold surges above $3,750 as jobless claims fall');
});

test('why gold is moving: says so when the market data could not be fetched', () => {
  const d = ['dxy', 'y10', 'vix', 'oil', 'spx'].map(key => ({ key, label: key, kind: 'pct', chg: null, note: 'n/a' }));
  const x = explainMove({ gold: { d: '2026-12-03', prev: 3680, now: 3768, chg: 2.4 }, silver: { d: '2026-12-03', chg: 4.5 }, drivers: d });
  assert.match(x.summary, /couldn't be fetched this run; moving with it: silver \+4\.5%/);
});

test('central-bank buying: sums reported changes and drops unit errors and one-month gaps', () => {
  const T = 32150.7466, m = ['2026-07-31', '2026-08-31', '2026-09-30', '2026-10-31'];
  const ser = vals => Object.fromEntries(m.map((d, i) => [d, vals[i] == null ? undefined : vals[i] * T]).filter(([, v]) => v != null));
  const s = summarize({
    CHN: ser([2400, 2410, 2420, 2435.8]),          // +10, +10, +15.8
    POL: ser([600, 600, 610, 627.1]),              // 0, +10, +17.1
    BRA: ser([172, 172, 172446, 172]),             // 1000x unit error: ignored
    KAZ: ser([348, 0, 354, 354]),                  // one-month zero: a gap, not a sale
    RUS: ser([2270, 2270, 2264.3, 2255]),          // seller
  });
  assert.deepEqual(s.monthly.map(x => x.v), [10, 14.3, 23.6]);   // Sep: +10 +10 −5.7 (Russia)
  assert.equal(s.latest.month, '2026-10'); assert.equal(s.latest.net, 23.6);
  assert.deepEqual(s.latest.buyers.map(b => b.code), ['POL', 'CHN']); assert.deepEqual(s.latest.sellers.map(b => b.code), ['RUS']);
  assert.ok(!s.holders.some(h => h.tonnes > 9000));
});

test('positioning: bands, history text, and alerts for extremes and each new central-bank month', () => {
  const history = { positioning: { cot: { base: { fwd60: 2.3, up60: 59 }, rows: [{ key: 'crowded', n: 130, fwd60: 3.8, up60: 65 }] }, gld: { base: {}, rows: [] } } };
  const cb = { fetchedAt: '2026-12-03', sum12: [{ d: '2026-10-31', v: 320.9 }], monthly: [{ d: '2026-10-31', v: 38.1 }],
    latest: { month: '2026-10', net: 38.1, countries: 58, usualCountries: 71, buyers: [{ name: 'China', tonnes: 25.8 }], sellers: [] } };
  const p = positioning({ cot_gold: { score: 93, value: 48.2, asOf: '2026-11-24' }, gld_flow: { score: 50 } }, history, cb);
  assert.equal(p.cot.key, 'crowded'); assert.match(p.cot.pastText, /\+3\.8% over the next 3 months, higher 65%/);
  assert.equal(p.gld.label, 'Steady'); assert.ok(p.centralBanks.partial);
  const live = { meter: 50, factors: {}, gauges: {}, regime: 'neutral', gate: {} };
  const { hits } = evaluate({ live, data: {}, display: {}, read: { flags: [], text: '' }, prevState: {}, positioning: p });
  assert.ok(hits.some(h => h.key === 'cot_crowded'));
  const cbHit = hits.find(h => h.key === 'cb:2026-10');
  assert.match(cbHit.body, /net buying of 38 t in Oct 2026 \(58 of about 71 countries so far\)/);
  const first = applyTransitions([cbHit], { active: [], sent: {} }, Date.parse('2026-12-04T00:00:00Z'));
  assert.equal(first.due.length, 1);
  assert.equal(applyTransitions([cbHit], { active: [], sent: first.sent }, Date.parse('2026-12-20T00:00:00Z')).due.length, 0);
});

test('COMEX week: price + open interest reading, group nets and weekly changes', () => {
  assert.equal(readWeek(2.0, 3.0), 'new_buying'); assert.equal(readWeek(2.0, -3.0), 'short_covering');
  assert.equal(readWeek(-2.0, 3.0), 'new_selling'); assert.equal(readWeek(-7.7, -8.4), 'liquidation'); assert.equal(readWeek(0.2, 5), 'quiet');
  const row = (d, oi, mmL, mmS, swL, swS) => ({ report_date_as_yyyy_mm_dd: d + 'T00:00:00.000', open_interest_all: oi, m_money_positions_long_all: mmL, m_money_positions_short_all: mmS,
    swap_positions_long_all: swL, swap__positions_short_all: swS, conc_net_le_4_tdr_long_all: '19.3', conc_net_le_4_tdr_short_all: '34.5' });
  const rows = parseCot([row('2026-11-24', 373563, 150000, 48589, 20000, 193679), row('2026-11-17', 407834, 160000, 57058, 25000, 214159)]);
  assert.equal(rows[0].d, '2026-11-17');                                   // sorted oldest first
  const gold = [{ d: '2026-11-17', v: 3847 }, { d: '2026-11-24', v: 3552 }];
  const history = { positioning: { oi: { base: { fwd20: 0.72, up20: 55 }, rows: [{ key: 'liquidation', n: 156, fwd20: 1.16, up20: 58 }] } } };
  const c = comexWeek(rows, gold, history);
  assert.equal(c.reading.key, 'liquidation'); assert.equal(c.oiChg, -8.4); assert.equal(c.goldChg, -7.7);
  const mm = c.groups.find(g => g.key === 'mm'); assert.equal(mm.net, 101411); assert.equal(mm.change, 101411 - 102942);
  assert.match(c.reading.pastText, /\+1\.2% over the next month, higher 58%/);
});

test('bank forecasts: middle forecast per quarter, distance from gold now, stale flag, track record', () => {
  const cfg = { updated: '2026-12-08', columns: ['2026-Q4', '2027-Q4', '2027-avg'], banks: [
    { bank: 'A', published: '2026-12-01', points: [{ col: '2027-Q4', value: 5000, kind: 'end' }, { col: '2026-Q4', value: 4250, kind: 'end' }], source: {} },
    { bank: 'B', published: '2026-11-16', points: [{ col: '2027-Q4', value: 4650, kind: 'end' }], source: {} },
    { bank: 'C', published: '2026-09-01', points: [{ col: '2027-Q4', value: 4100, kind: 'end' }, { col: '2027-avg', value: 4825, kind: 'avg' }], source: {} }],
    trackRecord: { target: '2026-Q4', items: [{ bank: 'A', made: '2026-02-25', value: 6300, source: {} }] } };
  const r = bankForecasts(cfg, 3700, '2026-12-08');
  const q4 = r.columns.find(c => c.col === '2027-Q4');
  assert.deepEqual([q4.n, q4.median, q4.low, q4.high, q4.vsNow], [3, 4650, 4100, 5000, 25.7]);
  assert.equal(r.banks[0].bank, 'A');                               // newest first
  assert.equal(r.banks.find(b => b.bank === 'C').stale, true);      // older than 60 days
  assert.equal(r.track.items[0].errorPct, 70.3);
  assert.match(r.short, /middle forecast for end-2027: \$4,650 \(\+25\.7% from here; range \$4,100-\$5,000, 3 banks\)/);
  assert.equal(bankForecasts(cfg, null), null);
});

// ---- 15 Dec 2026 changes ----
import { contributions, meterMoves, snapshot, isProvisional, dataDateOf } from '../src/engine.mjs';
import { changeVsSettled } from '../src/move.mjs';
import { buildApi, pitRow, API_VERSION } from '../src/api.mjs';

test('smoothed 20-day change = 5-day average now minus 5-day average 20 rows earlier', () => {
  const s = Array.from({ length: 40 }, (_, i) => ({ d: new Date(Date.UTC(2026, 0, 1) + i * 864e5).toISOString().slice(0, 10), v: i === 20 ? 10 : i * 0.01 }));
  const plain = transform(s, { kind: 'chg', n: 20 }), sm = transform(s, { kind: 'chg', n: 20, smooth: 5 });
  const avg = (a, b) => s.slice(a, b + 1).reduce((x, p) => x + p.v, 0) / (b - a + 1);
  const last = sm.at(-1);
  assert.ok(Math.abs(last.v - (avg(35, 39) - avg(15, 19))) < 1e-9);
  // one big day (row 20) leaves the plain window in one step; smoothed, it fades over 5 rows
  const step = t => Math.max(...t.slice(1).map((p, i) => Math.abs(p.v - t[i].v)));
  assert.ok(step(sm) < step(plain) / 3, `smoothed max step ${step(sm).toFixed(2)} vs plain ${step(plain).toFixed(2)}`);
});

test('input contributions add up to meter - 50, gates included', () => {
  for (const o of [{ fed_path: flat(0), y2_60: flat(0) }, { hy: calmCredit, fed_path: flat(0.6), y2_60: flat(0.4) }, { fed_path: flat(0.6), y2_60: flat(0.4) }]) {
    const { data, date } = hotData(o);
    const r = scoreAt(data, date, { live: true });
    const sum = Object.values(contributions(r)).reduce((a, b) => a + b, 0);
    assert.ok(Math.abs(sum - (r.meter - 50)) < 1e-9, `sum ${sum} vs ${r.meter - 50} (${r.regime})`);
  }
});

test('meterMoves: top movers explain the change, echo flagged when the score jumps on a quiet day', () => {
  const days = Array.from({ length: 300 }, (_, i) => new Date(Date.UTC(2025, 0, 1) + i * 864e5).toISOString().slice(0, 10));
  const mk = rs => { const { data } = hotData({ fed_path: flat(0), y2_60: flat(0), real_yield: () => rs }); return data; };
  const base = days.map((d, i) => ({ d, v: i / 300 }));   // prev day: the window's high (score ~100)
  const prevData = mk(base.slice(0, -1)), curData = mk(base.map((p, i) => i === 299 ? { ...p, v: -5 } : p));
  for (const D of [prevData, curData]) D.real_yield.raw = days.map((d, i) => ({ d, v: 1 + (i === 299 ? 0.001 : 0) }));   // raw barely moved
  const prev = snapshot(scoreAt(prevData, days[298], { live: true })), cur = snapshot(scoreAt(curData, days[299], { live: true }));
  const m = meterMoves(cur, prev, curData);
  assert.equal(m.top[0].id, 'real_yield');
  assert.ok(Math.abs(m.all.reduce((a, r) => a + r.pts, 0) - (cur.meter - prev.meter)) < 0.05, 'shares add up to the change');
  assert.equal(m.top[0].echo, true);
  assert.deepEqual(m.echoInputs, ['real_yield']);
});

test('data date and provisional: core daily inputs behind the 2y date mark a reading provisional', () => {
  const r = { factors: { y2_chg: { asOf: '2026-12-11' }, real_yield: { asOf: '2026-12-11' }, dollar: { asOf: '2026-12-14' } } };
  assert.equal(dataDateOf(r), '2026-12-11');
  assert.equal(isProvisional(r), false, 'dollar ahead is fine');
  r.factors.real_yield.asOf = '2026-12-10';
  assert.equal(isProvisional(r), true, 'real yield behind = provisional');
});

test('gold move is measured against the last settled close, never a mid-session bar', () => {
  const s = S([['2026-12-09', 3801.8], ['2026-12-10', 3805.6], ['2026-12-11', 3680]]);
  // 10 Dec bar was captured mid-session and never refreshed after the close: skip it
  const a = changeVsSettled(s, '2026-12-09');
  assert.equal(a.prevD, '2026-12-09'); assert.equal(a.sessions, 2); assert.equal(a.refSettled, true);
  const b = changeVsSettled(s, '2026-12-10');
  assert.equal(b.prevD, '2026-12-10'); assert.equal(b.sessions, 1);
  const c = changeVsSettled(s, null);
  assert.equal(c.refSettled, false, 'unknown settlement: no alert');
  const x = explainMove({ gold: { ...c, kind: 'pct' }, silver: null, drivers: [] }, { regime: 'neutral', calendar: { upcoming: [] }, factors: {}, goldTrend: null, headlines: [] });
  assert.equal(x.tier, 0, 'a move against an unsettled reference never alerts');
});

test('meter-api.json carries a schema version and the point-in-time row is compact', () => {
  const { data, date } = hotData({ fed_path: flat(0), y2_60: flat(0) });
  const live = scoreAt(data, date, { live: true });
  const latest = { generatedAt: '2026-12-15T00:00:00Z', meter: 61.2, coverage: 1, zone: { key: 'elevated', label: 'Elevated' },
    gauges: Object.fromEntries(['fear', 'headwind', 'inflation', 'flows'].map(k => [k, { score: 50, weight: 0.25, effect: 1, baseEffect: 1, coverage: 1 }])),
    regime: { fedPath: 0, y2Trend60: 0 }, gate: { score: 95, stressed: true, threshold: 90 }, market: {} };
  const api = buildApi({ latest, live, read: { bias: 'caution', text: 't', flags: ['liquidity_stress'] }, policy: { allowLong: 1, allowShort: 0, pyramid: 0, lotFactor: 0.5 },
    moves: null, days: [], contrib: contributions(live), tilt: null, goldTrend: null, nextEvent: null, shadowRead: { bias: 'caution' }, shadowPol: {} });
  assert.equal(api.schemaVersion, API_VERSION);
  for (const k of ['meter', 'forces', 'contributions', 'regime', 'gates', 'bias', 'flags', 'dataDate', 'provisional', 'inputs']) assert.ok(k in api, k);
  assert.ok(!JSON.stringify(api).match(/NaN/));
  const row = pitRow(api);
  assert.equal(row.dd, api.dataDate);
  assert.ok(JSON.stringify(row).length < 2500, 'one short line per day');
  assert.equal(api.inputs.find(i => i.id === 'gld_flow').value, null, 'licensed input: rank only');
});

test('data day: the right month is read, or nothing', () => {
  assert.equal(periodOf({ kind: 'pce', date: '2026-12-23', detail: 'Personal Income and Outlays, November 2026' }), '2026-11-01');
  assert.equal(periodOf({ kind: 'gdp', date: '2026-12-23', detail: 'GDP (Third Estimate), 3rd Quarter 2026' }), '2026-07-01');
  assert.equal(periodOf({ kind: 'jobs', date: '2027-01-08' }), '2026-12-01');
  const s = S([['2026-09-01', 130.977], ['2026-10-01', 131.387], ['2026-11-01', 131.71]]);
  assert.deepEqual(figure(s, 'mom', '2026-11-01'), { v: 0.2, prev: 0.3 });
  assert.equal(figure(s, 'mom', '2026-12-01'), null, 'an old figure is never shown as the new one');
});

test('data day: surprise direction, for inflation and for unemployment', () => {
  const it = (v, exp, tilt = 1, min = 0.1) => ({ v, exp, tilt, min });
  assert.equal(tiltOf([it(3.4, 3.3), it(0.2, 0.2)]), 'hot');
  assert.equal(tiltOf([it(4.8, 4.6, -1)]), 'cool');
  assert.equal(tiltOf([it(3.4, 3.3), it(0.1, 0.3)]), 'mixed');
  assert.equal(tiltOf([it(3.3, 3.3)]), 'inline');
  assert.equal(tiltOf([it(3.4, null)]), 'unknown');
});

test('data day: how much of a Fed move is priced in', () => {
  const M = ['2026-12-09', '2027-01-27', '2027-03-17', '2027-04-28'];
  assert.deepEqual(rateContract('2027-01-27', M), { symbol: 'ZQG27.CBT', inMonth: false });   // no February meeting: use February
  assert.deepEqual(rateContract('2027-03-17', M), { symbol: 'ZQH27.CBT', inMonth: true });
  assert.equal(pricedBp(95.65, 4.14, '2027-01-27', false), 21);
  assert.equal(pricedBp(100 - (17 * 4 + 14 * 4.25) / 31, 4, '2027-03-17', true), 25);
});

test('data day: one odd tick before the release does not decide the reaction', () => {
  const t = 1e12, b = [35, 30, 25, 20, 15, 10, 5].map((m, i) => ({ t: t - m * 6e4, v: i === 6 ? 105.9 : 106.35 }));
  assert.equal(before(b, t), 106.35);
  assert.equal(judge('hot', { dollar: 0.05, y10: 0, rate: 0.5 }).key, 'ignored');
  assert.equal(judge('hot', { dollar: 0.4, y10: 5, rate: 4 }).key, 'confirmed');
  assert.equal(judge('hot', { dollar: 0.4, y10: 0, rate: 0 }).key, 'partly');
  assert.equal(judge('cool', { dollar: 0.4, y10: 0, rate: 0 }).key, 'opposite');
  assert.equal(judge('hot', { dollar: 0.4, y10: null, rate: null }).key, 'nodata');
});

test('data day: a hole in the price feed does not pass an old price off as "a day later"', () => {
  const t = 1e12, h = 36e5, old = { t: t - 8 * h, v: 101.2 }, next = { t: t + 1 * h, v: 100.9 };
  assert.equal(near([old, next], t, 5760), 100.9, 'first price after the hole');
  assert.equal(near([old, { t: t - 6e5, v: 100.5 }, next], t, 5760), 100.5, 'a fresh price before it wins');
  assert.equal(wait([old], t, t + 5 * 6e4), true); assert.equal(near([old], t, 5760), 101.2, 'weekend: the last price');
  assert.equal(wait([old], t, t + 4 * h), false);
});

test('data day: a record keeps its first figures and waits 2 hours for the reaction', async () => {
  const at = '2026-12-23T13:30:00.000Z', t = Date.parse(at), ev = [{ id: 'gdp-2026-12-23', kind: 'gdp', name: 'US GDP', date: '2026-12-23', at, detail: '3rd Quarter 2026' }];
  const mk = v => async () => S([['2026-04-01', 2.2], ['2026-07-01', v]]);
  const bars = async () => Array.from({ length: 60 }, (_, i) => ({ t: t - 36e5 + i * 3e5, v: 100 }));
  const one = await dataDays({ past: ev, fomc: ['2027-01-27'], fred: mk(4.3), bars, now: t + 36e5 });
  assert.equal(one[0].items[0].v, 4.3); assert.equal(one[0].r2h, null);
  const two = await dataDays({ past: ev, fomc: ['2027-01-27'], fred: mk(9.9), bars, stored: one, now: t + 3 * 36e5 });
  assert.equal(two[0].items[0].v, 4.3, 'a later revision does not rewrite it');
  assert.equal(two[0].r2h.gold, 0); assert.equal(two.length, 1);
});

test('short-covering check: few shorts means low fuel', () => {
  const g = short => Object.fromEntries(['mm', 'other', 'small', 'swap', 'prod'].map(k => [k, { long: 120000, short }]));
  const rows = [40, 38, 36, 34, 32, 24].map((x, i) => ({ d: `2026-1${i < 3 ? 1 : 2}-0${(i % 3) + 1}`, oi: 350000, top4: {}, g: g(x * 1000) }));
  const c = comexWeek(rows, S([['2026-11-01', 100], ['2026-12-03', 101]]));
  assert.equal(c.shorts.short, 24000); assert.equal(c.shorts.fuel, 'low'); assert.equal(c.shorts.peak5, 40000);
});

test('yahoo live bar: fills an open futures session, never a finished one', async () => {
  const { liveBar } = await import('../src/sources.mjs');
  const m = { instrumentType: 'FUTURE', regularMarketPrice: 3587.8, regularMarketTime: Date.parse('2026-12-31T04:04:56Z') / 1000, gmtoffset: -18000 };
  assert.deepEqual(liveBar(m, Date.parse('2026-12-31T05:00:00Z')), [{ d: '2026-12-31', v: 3587.8 }]);
  assert.deepEqual(liveBar({ ...m, regularMarketTime: Date.parse('2026-12-30T23:30:00Z') / 1000 }, Date.parse('2026-12-30T23:31:00Z')), [{ d: '2026-12-31', v: 3587.8 }]);
  assert.deepEqual(liveBar(m, Date.parse('2026-12-31T21:30:00Z')), []);
  assert.deepEqual(liveBar({ ...m, instrumentType: 'INDEX' }, Date.parse('2026-12-31T05:00:00Z')), []);
});
