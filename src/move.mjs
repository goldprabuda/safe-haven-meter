// "Why is gold moving?" Compares gold's move in the latest session with what its usual
// drivers did in the same session, plus releases and headlines. Market data comes from
// Yahoo daily bars, whose last bar is the current session (updated as it trades).
// A driver is only used when its latest bar is from the same session as gold's.
import { yahoo } from './sources.mjs';
import { http, round } from './lib.mjs';
import { ALERTS } from '../config/factors.mjs';

export const DRIVERS = [
  { key: 'dxy', sym: 'DX-Y.NYB', label: 'Dollar index', kind: 'pct' },
  { key: 'y10', sym: '^TNX', label: 'US 10y yield', kind: 'bp' },
  { key: 'vix', sym: '^VIX', label: 'VIX (fear)', kind: 'pts' },
  { key: 'oil', sym: 'BZ=F', label: 'Brent oil', kind: 'pct' },
  { key: 'spx', sym: '^GSPC', label: 'S&P 500', kind: 'pct' },
];

const lastTwo = s => (s?.length >= 2 ? [s[s.length - 2], s[s.length - 1]] : null);
function change(series, kind) {
  const p = lastTwo(series);
  if (!p) return null;
  const [a, b] = p;
  const chg = kind === 'pct' ? (b.v / a.v - 1) * 100 : kind === 'bp' ? (b.v - a.v) * 100 : b.v - a.v;
  return { d: b.d, prev: a.v, now: b.v, chg: round(chg, kind === 'pct' ? 2 : 1) };
}

// Market moves for the latest session. gold/silver come from the stored COMEX closes.
export async function sessionMoves(prices, log = () => {}) {
  const gold = change(prices.XAU_F, 'pct');
  if (!gold) return null;
  const silver = change(prices.XAG_F, 'pct');
  const drivers = [];
  for (const dr of DRIVERS) {
    try {
      const c = change(await yahoo(dr.sym, '5d'), dr.kind);
      drivers.push({ key: dr.key, label: dr.label, kind: dr.kind, ...(c && c.d === gold.d ? c : { chg: null, note: 'not open yet' }) });
    } catch (e) { log(`move driver ${dr.sym} unavailable: ${e.message}`); drivers.push({ key: dr.key, label: dr.label, kind: dr.kind, chg: null, note: 'n/a' }); }
  }
  return { gold, silver: silver && silver.d === gold.d ? silver : null, drivers };
}

// Top English headlines about gold from the last 12 hours (GDELT, keyless). Best effort.
export async function goldHeadlines(n = 2) {
  const q = encodeURIComponent('gold (price OR prices OR bullion OR ounce) sourcelang:english');
  const j = await http(`https://api.gdeltproject.org/api/v2/doc/doc?query=${q}&mode=artlist&maxrecords=15&format=json&timespan=12h&sort=hybridrel`,
    { as: 'json', retries: 0, timeoutMs: 12000 });
  const seen = new Set();
  return (j.articles ?? [])
    .map(a => ({ title: String(a.title ?? '').replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim(), url: a.url, source: a.domain }))
    .filter(a => /\bgold\b/i.test(a.title) && a.url?.startsWith('http') && !seen.has(a.title.toLowerCase()) && seen.add(a.title.toLowerCase()))
    .slice(0, n);
}

const sg = (v, d = 1) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(d)}`;
export const fmtChg = (chg, kind) => (chg == null ? '–' : kind === 'pct' ? `${sg(chg)}%` : kind === 'bp' ? `${sg(chg, 0)}bp` : sg(chg));

// Turns the moves into plain reasons. effect: 'up' = helps gold, 'down' = weighs on gold.
export function explainMove(m, { regime, calendar = {}, factors = {}, goldTrend = null, headlines = [] } = {}) {
  if (!m?.gold) return null;
  const T = ALERTS.move, g = m.gold.chg, dir = g > 0 ? 'up' : 'down';
  const D = Object.fromEntries(m.drivers.map(x => [x.key, x]));
  const out = [];
  const add = (effect, text) => out.push({ effect, text });
  const v = k => D[k]?.chg;
  if (v('dxy') != null && Math.abs(v('dxy')) >= T.dollarPct) add(v('dxy') < 0 ? 'up' : 'down', `${v('dxy') < 0 ? 'Weaker' : 'Stronger'} dollar (${fmtChg(v('dxy'), 'pct')})`);
  if (v('y10') != null && Math.abs(v('y10')) >= T.yieldBp) add(v('y10') < 0 ? 'up' : 'down', `${v('y10') < 0 ? 'Lower' : 'Higher'} US yields (${fmtChg(v('y10'), 'bp')})`);
  if (v('vix') != null && Math.abs(v('vix')) >= T.vixPts) add(v('vix') > 0 ? 'up' : 'down', `Fear ${v('vix') > 0 ? 'rising' : 'easing'} (VIX ${fmtChg(v('vix'), 'pts')})`);
  if (v('oil') != null && Math.abs(v('oil')) >= T.oilPct) add(v('oil') > 0 ? 'up' : 'down', `Oil ${v('oil') > 0 ? 'jump' : 'drop'} (${fmtChg(v('oil'), 'pct')})`);
  if (v('spx') != null && v('spx') <= -T.stocksPct) add('up', `Stocks falling (${fmtChg(v('spx'), 'pct')}): haven demand`);
  const s = m.silver?.chg;
  if (s != null && Math.sign(s) === Math.sign(g) && Math.abs(s) >= 2 && Math.abs(s) >= 1.5 * Math.abs(g))
    add(dir, `Silver ${fmtChg(s, 'pct')}: broad metals ${dir === 'up' ? 'buying' : 'selling'} (flows, short covering)`);
  for (const id of ['gpr_threat', 'gpr_acts']) if ((factors[id]?.z ?? 0) >= ALERTS.warZ) { add('up', 'War risk high'); break; }
  const notes = [];
  for (const e of calendar.recent ?? []) notes.push(`After the ${e.name} (${Math.round(e.hoursAgo)} h ago)`);
  const nx = (calendar.upcoming ?? []).find(e => e.hoursAway > 0 && e.hoursAway <= 36);
  if (nx) notes.push(`Positioning before the ${nx.name} (in ${Math.round(nx.hoursAway)} h)`);
  if (goldTrend?.state === 'down' && dir === 'up') notes.push('Bounce inside a downtrend (still below its 50-day average)');
  if (goldTrend?.state === 'up' && dir === 'down') notes.push('Dip inside an uptrend');
  if (regime === 'tightening' && dir === 'up') notes.push('The Fed is still tightening, which caps rallies');

  const withIt = out.filter(r => r.effect === dir).map(r => r.text);
  const against = out.filter(r => r.effect !== dir).map(r => r.text);
  const word = dir === 'up' ? 'up' : 'down';
  const lc = xs => xs.map(t => t.charAt(0).toLowerCase() + t.slice(1)).join(', ');
  const amt = `${Math.abs(g).toFixed(1)}%`;
  let summary;
  if (Math.abs(g) < T.quietPct) summary = `Quiet session: gold ${fmtChg(g, 'pct')}.`;
  else if (withIt.length) summary = `Gold ${word} ${amt}, moving with: ${lc(withIt)}.${against.length ? ` Against it: ${lc(against)}.` : ''}`;
  else summary = `Gold ${word} ${amt}, but the dollar, yields and fear gauges don't explain it${against.length ? ` (${lc(against)})` : ''}: likely news, positioning or short covering.`;
  // short form for /meter and the summary message
  const short = `Gold ${fmtChg(g, 'pct')} this session` + (Math.abs(g) < T.quietPct ? '' : withIt.length ? `, with ${lc(withIt.slice(0, 2).map(t => t.replace(/:.*$/, '')))}` : ': news or positioning, not dollar or yields');
  // per driver: does today's change help gold ('up'), weigh on it ('down'), or not matter (null)
  const EFF = { dxy: c => (c <= -T.dollarPct ? 'up' : c >= T.dollarPct ? 'down' : null), y10: c => (c <= -T.yieldBp ? 'up' : c >= T.yieldBp ? 'down' : null),
    vix: c => (c >= T.vixPts ? 'up' : c <= -T.vixPts ? 'down' : null), oil: c => (c >= T.oilPct ? 'up' : c <= -T.oilPct ? 'down' : null), spx: c => (c <= -T.stocksPct ? 'up' : null) };
  const drivers = m.drivers.map(d => ({ ...d, effect: d.chg == null ? null : EFF[d.key]?.(d.chg) ?? null }));
  return {
    session: m.gold.d, gold: { ...m.gold, kind: 'pct' }, silver: m.silver, drivers,
    big: Math.abs(g) >= ALERTS.goldMovePct, tier: Math.abs(g) >= 3 ? 2 : Math.abs(g) >= ALERTS.goldMovePct ? 1 : 0,
    dir, withIt, against, notes, summary, short, headlines,
  };
}

// Alert body for Telegram / ntfy.
export function moveAlert(x, { readText } = {}) {
  const lines = [x.summary];
  if (x.notes.length) lines.push(...x.notes.map(n => `• ${n}`));
  const tbl = x.drivers.filter(d => d.chg != null).map(d => `${d.label} ${fmtChg(d.chg, d.kind)}`);
  if (x.silver) tbl.push(`Silver ${fmtChg(x.silver.chg, 'pct')}`);
  if (tbl.length) lines.push(`Same session: ${tbl.join(' | ')}`);
  for (const h of x.headlines ?? []) lines.push(`News: ${h.title} (${h.source})`);
  if (readText) lines.push(`Meter read: ${readText}`);
  return lines.join('\n');
}
