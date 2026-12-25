// Data-day card (24 Dec 2026): for every big US release, (1) actual vs expected vs previous, with growth beside
// inflation, (2) how much of the next Fed hike or cut was already priced in, (3) whether the dollar, yields and rate
// futures confirmed the news within 2 hours, and what gold did by the next day. Information only: nothing here
// feeds the meter's score. Why it exists: on 23 Dec core PCE beat forecasts and gold rose; see DECISIONS.md.
import { http, round } from './lib.mjs';

const pct = (a, b) => (a / b - 1) * 100;
// tilt: +1 = a higher figure usually weighs on gold (more Fed hikes), -1 = helps. min = smallest surprise that counts.
export const READINGS = {
  pce: [
    { key: 'core_yoy', label: 'Core PCE, 1 year', series: 'PCEPILFE', calc: 'yoy', unit: '%', tilt: 1, min: 0.1 },
    { key: 'core_mom', label: 'Core PCE, month', series: 'PCEPILFE', calc: 'mom', unit: '%', tilt: 1, min: 0.1 },
    { key: 'head_yoy', label: 'PCE inflation, 1 year', series: 'PCEPI', calc: 'yoy', unit: '%', tilt: 1, min: 0.1 },
    { key: 'head_mom', label: 'PCE inflation, month', series: 'PCEPI', calc: 'mom', unit: '%', tilt: 1, min: 0.1 }],
  cpi: [   // BLS quotes 1-year rates from unadjusted indexes and monthly rates from adjusted ones
    { key: 'core_yoy', label: 'Core CPI, 1 year', series: 'CPILFENS', calc: 'yoy', unit: '%', tilt: 1, min: 0.1 },
    { key: 'core_mom', label: 'Core CPI, month', series: 'CPILFESL', calc: 'mom', unit: '%', tilt: 1, min: 0.1 },
    { key: 'head_yoy', label: 'CPI inflation, 1 year', series: 'CPIAUCNS', calc: 'yoy', unit: '%', tilt: 1, min: 0.1 },
    { key: 'head_mom', label: 'CPI inflation, month', series: 'CPIAUCSL', calc: 'mom', unit: '%', tilt: 1, min: 0.1 }],
  jobs: [
    { key: 'payrolls', label: 'New jobs', series: 'PAYEMS', calc: 'diff', unit: 'k', digits: 0, tilt: 1, min: 50 },
    { key: 'unrate', label: 'Unemployment', series: 'UNRATE', calc: 'level', unit: '%', tilt: -1, min: 0.1 },
    { key: 'wages_mom', label: 'Wages, month', series: 'CES0500000003', calc: 'mom', unit: '%', tilt: 1, min: 0.1 }],
  gdp: [{ key: 'gdp', label: 'GDP growth, yearly rate', series: 'A191RL1Q225SBEA', calc: 'level', unit: '%', tilt: 1, min: 0.3 }],
  fomc: [],
};
// Growth beside inflation: weak growth limits how far the Fed can hike.
export const GROWTH = [
  { key: 'durables', label: 'Factory orders', series: 'DGORDER', calc: 'mom', weak: -1 },
  { key: 'homes', label: 'New home sales', series: 'HSN1F', calc: 'mom', weak: -5 },
  { key: 'gdpnow', label: 'GDP now (Atlanta Fed)', series: 'GDPNOW', calc: 'level', weak: 1 },
];
const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];

// The month (or quarter) a release describes, so an old figure is never shown as the new one.
export function periodOf(ev) {
  const m = ev.detail?.match(/(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})/i);
  if (m) return `${m[2]}-${String(MONTHS.indexOf(m[1].toLowerCase()) + 1).padStart(2, '0')}-01`;
  const q = ev.detail?.match(/(\d)(?:st|nd|rd|th) Quarter[^\d]*(\d{4})/i);
  if (q) return `${q[2]}-${String((q[1] - 1) * 3 + 1).padStart(2, '0')}-01`;
  if (ev.kind === 'gdp') return null;
  const [y, mo] = ev.date.split('-').map(Number);
  return new Date(Date.UTC(y, mo - 2, 1)).toISOString().slice(0, 10);
}
export function figure(series, calc, period, digits = 1) {
  const i = series.findIndex(p => p.d === period);
  if (i < 0) return null;                                              // not published in the source yet
  const at = k => {
    const s = series[k]; if (!s) return null;
    if (calc === 'level') return s.v;
    if (calc === 'yoy') { const w = `${Number(s.d.slice(0, 4)) - 1}${s.d.slice(4)}`, p = series.find(x => x.d === w); return p ? pct(s.v, p.v) : null; }
    const p = series[k - 1]; if (!p) return null;
    return calc === 'mom' ? pct(s.v, p.v) : s.v - p.v;
  };
  return { v: round(at(i), digits), prev: round(at(i - 1), digits) };
}
export function tiltOf(items) {
  const s = items.filter(x => x.exp != null && x.v != null).map(x => (Math.abs(x.v - x.exp) + 1e-9 < x.min ? 0 : Math.sign(x.v - x.exp) * x.tilt));
  if (!s.length) return 'unknown';
  const up = s.some(x => x > 0), dn = s.some(x => x < 0);
  return up && dn ? 'mixed' : up ? 'hot' : dn ? 'cool' : 'inline';
}

// ---- Priced in: 30-day Fed funds futures. 100 - price = average rate expected for that month. ----
const CODE = 'FGHJKMNQUVXZ';
export function rateContract(meeting, meetings) {
  const [y, m] = meeting.split('-').map(Number), n = new Date(Date.UTC(y, m, 1)), ny = n.getUTCFullYear(), nm = n.getUTCMonth();
  const nextHas = meetings.some(x => x.startsWith(`${ny}-${String(nm + 1).padStart(2, '0')}`));
  const [cy, cm] = nextHas ? [y, m - 1] : [ny, nm];
  return { symbol: `ZQ${CODE[cm]}${String(cy).slice(2)}.CBT`, inMonth: nextHas };
}
export function pricedBp(price, r0, meeting, inMonth) {               // basis points of change priced for the meeting
  if (price == null || r0 == null) return null;
  const avg = 100 - price; let post = avg;
  if (inMonth) { const [y, m, d] = meeting.split('-').map(Number), N = new Date(Date.UTC(y, m, 0)).getUTCDate(); if (N - d < 3) return null; post = (avg * N - r0 * d) / (N - d); }
  return round((post - r0) * 100, 1);
}

// ---- Reaction ----
const median = xs => { const s = [...xs].sort((a, b) => a - b), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
// before = median of the 30 minutes up to the release (one odd tick must not decide it); at = last bar, not too old.
export const before = (bars, t) => { const w = bars.filter(b => b.t >= t - 35 * 6e4 && b.t <= t - 5 * 6e4).map(b => b.v); return w.length ? median(w) : null; };
export const at = (bars, t, maxAgeMin = 90) => { const w = bars.filter(b => b.t <= t); const b = w[w.length - 1]; return b && t - b.t <= maxAgeMin * 6e4 ? b.v : null; };
// near = the price at a given time when the feed has holes (24 Dec 2026: nothing from 04:45 to 14:30 UTC): a fresh bar before it, else the
// first bar within 3 hours after it, else (weekend) the last one before it. wait = a later bar may still come, so do not record yet.
export const near = (bars, t, maxAgeMin) => at(bars, t) ?? bars.find(b => b.t > t && b.t - t <= 180 * 6e4)?.v ?? at(bars, t, maxAgeMin);
export const wait = (bars, t, now) => at(bars, t) == null && !bars.some(b => b.t > t) && now < t + 185 * 6e4;
export const T = { dollar: 0.2, y10: 3, rate: 3, gold: 0.4 };         // smallest 2-hour moves that count (%, bp, bp, %)
export function judge(tilt, r) {
  const d = [[r.dollar, T.dollar], [r.y10, T.y10], [r.rate, T.rate]].filter(([v]) => v != null).map(([v, m]) => (v >= m ? 1 : v <= -m ? -1 : 0));
  if (d.length < 2) return { key: 'nodata', text: 'Not enough market data to judge the reaction' };
  const up = d.filter(x => x > 0).length, dn = d.filter(x => x < 0).length;
  if (tilt === 'hot' || tilt === 'cool') {
    const [w, a] = tilt === 'hot' ? [up, dn] : [dn, up];
    if (w && a) return { key: 'split', text: 'The dollar and yields disagreed: no clear verdict' };
    if (w >= 2) return { key: 'confirmed', text: 'The market confirmed the news' };
    if (w === 1) return { key: 'partly', text: 'The market only partly confirmed the news' };
    if (a) return { key: 'opposite', text: 'The market went the other way' };
    return { key: 'ignored', text: 'The market ignored the news: the dollar and yields hardly moved' };
  }
  return up && !dn ? { key: 'up', text: 'The dollar or yields rose: a headwind for gold' } : dn && !up ? { key: 'down', text: 'The dollar or yields fell: a help for gold' }
    : up ? { key: 'split', text: 'The dollar and yields disagreed: no clear verdict' } : { key: 'calm', text: 'The dollar and yields hardly moved' };
}
export async function yahoo5m(symbol) {
  const j = await http(`https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(symbol)}?range=5d&interval=5m`, { as: 'json', retries: 1 });
  const r = j.chart.result[0], c = r.indicators.quote[0].close;
  return (r.timestamp ?? []).map((t, i) => ({ t: t * 1000, v: c[i] })).filter(b => Number.isFinite(b.v));
}

const TILT_TEXT = { hot: 'stronger than expected (usually weighs on gold)', cool: 'softer than expected (usually helps gold)', mixed: 'mixed against forecasts', inline: 'as expected', unknown: 'no forecast on file' };
const sg = (v, d = 1) => Math.abs(v) < .5 / 10 ** d ? (0).toFixed(d) : `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(d)}`;
const nice = d => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

export function notesOf(r) {
  const n = [], by = Object.fromEntries(r.items.map(x => [x.key, x]));
  const slow = ['core_mom', 'head_mom'].map(k => by[k]).filter(x => x?.v != null && x.prev != null && x.v < x.prev);
  if (r.tilt === 'hot' && slow.length) n.push(`Look closer: the monthly pace slowed (${slow.map(x => `${x.label.replace(', month', '')} ${x.prev}% to ${x.v}%`).join(', ')})`);
  const weak = (r.growth ?? []).filter(g => g.weak);
  if (weak.length) n.push(`Weak growth: ${weak.map(g => `${g.label} ${sg(g.v)}%`).join(', ')}. That can limit Fed hikes`);
  const p = r.priced;
  if (p?.before != null && Math.abs(p.before) >= 5) {
    const share = Math.round(Math.abs(p.before) / 25 * 100), what = p.before > 0 ? 'hike' : 'cut';
    n.push(`${share >= 100 ? 'More than a full' : `About ${share}% of a`} quarter-point ${what} on ${nice(p.meeting)} was already priced in${share >= 70 ? ', so little was left to surprise' : ''}`);
  }
  return n;
}
export function headline(r) {
  const parts = [`${r.name}, ${nice(r.date)}: ${r.items.some(x => x.v != null) ? TILT_TEXT[r.tilt] : r.kinds.includes('fomc') ? 'decision out' : 'figures not in the data source yet'}.`];
  if (r.r2h) parts.push(`${r.r2h.verdict.text}.`);
  if (r.r2h?.gold != null) parts.push(`Gold ${sg(r.r2h.gold)}% after 2 hours${r.r24h?.gold != null ? `, ${sg(r.r24h.gold)}% a day later` : ''}.`);
  return parts.join(' ');
}

// One record per release time (PCE and GDP on the same morning are one record). Finished records are left alone.
export async function dataDays({ past = [], fomc = [], stored = [], expectations = {}, fred, bars = yahoo5m, now = Date.now(), log = () => {} }) {
  const out = new Map(stored.map(r => [r.id, r])), groups = new Map();
  for (const e of past) if (READINGS[e.kind]) groups.set(e.at, [...(groups.get(e.at) ?? []), e]);
  const cache = new Map(), get = s => { if (!cache.has(s)) cache.set(s, Promise.resolve().then(() => bars(s)).catch(e => { log(`data day ${s}: ${e.message}`); return []; })); return cache.get(s); };
  const series = async id => { try { return await fred(id); } catch (e) { log(`data day ${id}: ${e.message}`); return []; } };
  for (const [when, evs] of groups) {
    const t = Date.parse(when), order = ['fomc', 'cpi', 'jobs', 'pce', 'gdp'];
    evs.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
    const id = evs[0].id, old = out.get(id);
    if (old?.done) continue;
    const r = { id, at: when, date: evs[0].date, kinds: evs.map(e => e.kind), name: evs.map(e => e.name.replace(' decision + projections', ' decision')).join(' + ').replace(' + US ', ' + '), items: [], growth: old?.growth ?? null, priced: old?.priced ?? null, r2h: old?.r2h ?? null, r24h: old?.r24h ?? null };
    for (const e of evs) {
      const exp = expectations[e.id], period = periodOf(e);
      for (const d of READINGS[e.kind]) {
        const f = period ? figure(await series(d.series), d.calc, period, d.digits ?? 1) : null, was = old?.items?.find(x => x.key === d.key);
        // the first published figure stays: later revisions must not rewrite what the market saw
        r.items.push({ key: d.key, label: d.label, unit: d.unit, tilt: d.tilt, min: d.min, v: was?.v ?? f?.v ?? null, prev: was?.prev ?? f?.prev ?? null, exp: was?.exp ?? exp?.items?.[d.key] ?? null });
      }
      if (exp?.source) r.expSource = exp.source;
    }
    r.tilt = tiltOf(r.items);
    r.growth = [];
    for (const g of GROWTH) { const s = await series(g.series), L = s[s.length - 1]; if (!L) continue; const f = figure(s, g.calc, L.d); if (f?.v != null) r.growth.push({ key: g.key, label: g.label, period: L.d.slice(0, 7), v: f.v, prev: f.prev, weak: f.v <= g.weak }); }
    const meeting = fomc.filter(d => d > r.date).sort()[0], rc = meeting ? rateContract(meeting, fomc) : null;
    const due2 = now >= t + 125 * 6e4 && !r.r2h, due24 = now >= t + 1445 * 6e4 && !r.r24h;
    if (due2 || due24) {
      const [G, D, Y, Z] = await Promise.all([get('GC=F'), get('DX-Y.NYB'), get('^TNX'), rc ? get(rc.symbol) : []]);
      const g0 = before(G, t), d0 = before(D, t), y0 = before(Y, t) ?? at(Y, t, 60 * 24), z0 = before(Z, t) ?? at(Z, t, 60 * 12);
      const dff = await series('DFF'), known = dff.filter(p => p.d < r.date), r0 = known[known.length - 1]?.v ?? null;
      const move = (T1, age, yAge, pick = at) => { const g = pick(G, T1, age), d = pick(D, T1, age), y = pick(Y, T1, yAge), z = pick(Z, T1, Math.max(age, 240));
        return { gold: g && g0 ? round(pct(g, g0), 1) : null, dollar: d && d0 ? round(pct(d, d0), 2) : null, y10: y && y0 ? round((y - y0) * 100, 1) : null, rate: z && z0 ? round((z0 - z) * 100, 1) : null, z }; };
      if (due2) { const { z, ...m } = move(t + 120 * 6e4, 90, 90);
        if (m.gold != null) { r.r2h = { ...m, verdict: judge(r.tilt, m) }; if (rc) r.priced = { meeting, before: pricedBp(z0, r0, meeting, rc.inMonth), after: pricedBp(z, r0, meeting, rc.inMonth) }; } }
      if (due24 && !wait(G, t + 1440 * 6e4, now)) { const { z, ...m } = move(t + 1440 * 6e4, 24 * 60 * 4, 24 * 60 * 4, near); if (m.gold != null) r.r24h = m; }   // over a weekend: the last price before it
    }
    if (r.r2h && r.r2h.verdict.key !== 'nodata') r.r2h.verdict = judge(r.tilt, r.r2h);      // figures can arrive after the 2-hour check
    r.notes = notesOf(r); r.summary = headline(r);
    r.done = now > t + 72 * 36e5;
    out.set(id, r);
  }
  return [...out.values()].sort((a, b) => (a.at < b.at ? -1 : 1)).slice(-60);
}

const fig = (v, u) => (v == null ? '–' : u === 'k' ? `${sg(v, 0)}k` : `${v.toFixed(1)}%`);
export function dataDayAlert(r) {
  return [r.summary, ...r.items.filter(x => x.v != null).map(x => `${x.label}: ${fig(x.v, x.unit)}${x.exp != null ? ` (expected ${fig(x.exp, x.unit)})` : ''}, before ${fig(x.prev, x.unit)}`),
    r.r2h ? `First 2 hours: gold ${sg(r.r2h.gold ?? 0)}% | dollar ${r.r2h.dollar == null ? '–' : `${sg(r.r2h.dollar, 2)}%`} | 10y yield ${r.r2h.y10 == null ? '–' : `${sg(r.r2h.y10, 0)}bp`}` : null,
    ...(r.notes ?? []).map(n => `• ${n}`), 'Information only: this does not change the meter.'].filter(Boolean).join('\n');
}
