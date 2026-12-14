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

// Gold and silver move vs the last SETTLED close. settledThrough = the latest session date whose bar
// had closed when prices were last fetched (run.mjs). A bar captured mid-session and never refreshed
// is skipped as a reference; that is what made the 11 Dec 2026 "-3.3%" alert re-report 10 Dec's fall.
export function changeVsSettled(series, settledThrough, kind = 'pct') {
  if (!Array.isArray(series) || series.length < 2) return null;
  const b = series[series.length - 1];
  let i = series.length - 2;
  if (settledThrough) while (i >= 0 && series[i].d > settledThrough) i--;
  if (i < 0) return null;
  const a = series[i];
  const chg = kind === 'pct' ? (b.v / a.v - 1) * 100 : b.v - a.v;
  return { d: b.d, prev: a.v, prevD: a.d, now: b.v, chg: round(chg, 2), sessions: series.length - 1 - i, refSettled: !!settledThrough && a.d <= settledThrough };
}

// Market moves for the latest session. gold/silver come from the stored COMEX closes.
// prevMove: the last saved explanation; when Yahoo throttles a run, a driver keeps the value
// it had earlier in the same session (marked stale) instead of going blank.
export async function sessionMoves(prices, log = () => {}, prevMove = null) {
  const gold = changeVsSettled(prices.XAU_F, prices.settled?.XAU_F);
  if (!gold) return null;
  const silver = changeVsSettled(prices.XAG_F, prices.settled?.XAG_F);
  const drivers = [];
  for (const dr of DRIVERS) {
    let series = null;
    for (const host of ['query1', 'query2']) {
      try { series = await yahoo(dr.sym, '5d', host); break; } catch (e) { log(`move driver ${dr.sym} (${host}) unavailable: ${e.message}`); }
    }
    const c = series ? change(series, dr.kind) : null;
    if (c && c.d === gold.d) { drivers.push({ key: dr.key, label: dr.label, kind: dr.kind, ...c }); continue; }
    const old = prevMove?.session === gold.d ? prevMove.drivers?.find(x => x.key === dr.key && x.chg != null) : null;
    if (!series && old) drivers.push({ ...old, stale: true });
    else drivers.push({ key: dr.key, label: dr.label, kind: dr.kind, chg: null, note: series ? 'not open yet' : 'n/a' });
  }
  return { gold, silver: silver && silver.d === gold.d ? silver : null, drivers };
}

// Latest English headlines about gold's price (Google News RSS, keyless). Best effort:
// newest first from the last 12 hours, preferring titles that describe a move.
const ENT = { '&amp;': '&', '&quot;': '"', '&#39;': "'", '&apos;': "'", '&lt;': '<', '&gt;': '>', '&nbsp;': ' ' };
const unent = t => t.replace(/<!\[CDATA\[|\]\]>/g, '').replace(/&(amp|quot|#39|apos|lt|gt|nbsp);/g, m => ENT[m]).replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim();
export function parseNewsRss(xml, now = Date.now(), n = 2) {
  const MOVE = /\b(rise|rises|rose|jump|jumps|jumped|climb|climbs|gain|gains|rall(y|ies|ied)|surge|surges|soar|soars|fall|falls|fell|drop|drops|slip|slips|slide|slides|tumble|tumbles|sink|sinks|rebound|rebounds|bounce|bounces|record|high|low)\b/i;
  const items = [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].map(([, it]) => {
    const tag = t => { const m = it.match(new RegExp(`<${t}[^>]*>([\\s\\S]*?)</${t}>`)); return m ? unent(m[1]) : ''; };
    const source = tag('source');
    let title = tag('title');
    if (source && title.endsWith(` - ${source}`)) title = title.slice(0, -(source.length + 3));
    return { title, url: tag('link'), source, at: Date.parse(tag('pubDate')) };
  }).filter(a => /\bgold\b/i.test(a.title) && a.url.startsWith('http') && now - a.at < 12 * 36e5);
  // news about the move first; forecasts and opinion pieces last
  const OPINION = /forecast|outlook|prediction|should you|\bwhy i\b|\?|price today/i;
  const score = a => (MOVE.test(a.title) ? 2 : 0) - (OPINION.test(a.title) ? 3 : 0);
  const seen = new Set();
  return items.sort((a, b) => (score(b) - score(a)) || (b.at - a.at))
    .filter(a => !seen.has(a.title.toLowerCase()) && seen.add(a.title.toLowerCase()))
    .slice(0, n).map(({ title, url, source, at }) => ({ title, url, source, at: new Date(at).toISOString() }));
}
export async function goldHeadlines(n = 2) {
  const xml = await http('https://news.google.com/rss/search?q=gold+price+when:1d&hl=en-US&gl=US&ceid=US:en',
    { retries: 1, backoffMs: 3000, timeoutMs: 12000, headers: { 'User-Agent': 'Mozilla/5.0 (compatible; safe-haven-meter; +https://github.com/goldprabuda/safe-haven-meter)', Accept: 'application/rss+xml' } });
  return parseNewsRss(xml, Date.now(), n);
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
  // positioning (weekly COMEX report, so it describes the set-up going in, not today's trading)
  const cr = factors.cot_gold?.score;
  if (cr != null && dir === 'up' && cr <= 30) notes.push(`Speculators were short going in (rank ${Math.round(cr)}/100): short covering adds fuel`);
  if (cr != null && dir === 'down' && cr >= 70) notes.push(`Speculators were long going in (rank ${Math.round(cr)}/100): long liquidation can deepen the fall`);

  const withIt = out.filter(r => r.effect === dir).map(r => r.text);
  const against = out.filter(r => r.effect !== dir).map(r => r.text);
  const word = dir === 'up' ? 'up' : 'down';
  const lc = xs => xs.map(t => t.charAt(0).toLowerCase() + t.slice(1)).join(', ');
  const amt = `${Math.abs(g).toFixed(1)}%`;
  let summary;
  const noData = !m.drivers.some(d => d.chg != null);
  if (Math.abs(g) < T.quietPct) summary = `Quiet session: gold ${fmtChg(g, 'pct')}.`;
  else if (noData) summary = `Gold ${word} ${amt}. Dollar, yield and fear data couldn't be fetched this run${withIt.length ? `; moving with it: ${lc(withIt)}` : ''}. The next run will fill them in.`;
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
    // no alert unless the reference is a settled close (refSettled false = first run, or no fetch since the close)
    big: Math.abs(g) >= ALERTS.goldMovePct, tier: m.gold.refSettled === false ? 0 : Math.abs(g) >= 3 ? 2 : Math.abs(g) >= ALERTS.goldMovePct ? 1 : 0,
    ref: { d: m.gold.prevD ?? null, settled: m.gold.refSettled ?? null, sessions: m.gold.sessions ?? 1 },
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
