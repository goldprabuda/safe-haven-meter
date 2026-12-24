// COMEX gold futures: who holds what, from the CFTC's weekly Disaggregated Commitments of
// Traders report (Tuesday positions, published Friday; free public API). Gives every trader
// group's net position and weekly change, open interest, the 4 largest traders' share, and a
// plain reading of price + open interest. Shows who is positioned how, not price targets:
// hedgers and dealers are not betting, and the report is 3 days old when it comes out.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { http, round, asOfIndex } from './lib.mjs';

const FIELDS = ['report_date_as_yyyy_mm_dd', 'open_interest_all', 'm_money_positions_long_all', 'm_money_positions_short_all',
  'swap_positions_long_all', 'swap__positions_short_all', 'prod_merc_positions_long', 'prod_merc_positions_short',
  'other_rept_positions_long', 'other_rept_positions_short', 'nonrept_positions_long_all', 'nonrept_positions_short_all',
  'conc_net_le_4_tdr_long_all', 'conc_net_le_4_tdr_short_all', 'traders_tot_all'];
export const GROUPS = [
  { key: 'mm', label: 'Hedge funds (managed money)', l: 'm_money_positions_long_all', s: 'm_money_positions_short_all', note: 'bets, mostly trend-following' },
  { key: 'other', label: 'Other large traders', l: 'other_rept_positions_long', s: 'other_rept_positions_short', note: 'investors, family offices, other funds' },
  { key: 'small', label: 'Small traders', l: 'nonrept_positions_long_all', s: 'nonrept_positions_short_all', note: 'retail' },
  { key: 'swap', label: 'Banks / swap dealers', l: 'swap_positions_long_all', s: 'swap__positions_short_all', note: 'other side of client and ETF trades' },
  { key: 'prod', label: 'Miners and refiners', l: 'prod_merc_positions_long', s: 'prod_merc_positions_short', note: 'hedging production' },
];

export function parseCot(rows) {
  return rows.map(r => {
    const n = k => Number(r[k] ?? 0);
    return { d: r.report_date_as_yyyy_mm_dd.slice(0, 10), oi: n('open_interest_all'), traders: n('traders_tot_all'),
      top4: { long: n('conc_net_le_4_tdr_long_all'), short: n('conc_net_le_4_tdr_short_all') },
      g: Object.fromEntries(GROUPS.map(G => [G.key, { long: n(G.l), short: n(G.s) }])) };
  }).filter(x => x.oi > 0).sort((a, b) => (a.d < b.d ? -1 : 1));
}

export async function cotDetail({ code = '088691', since = '2005-01-01', cacheFile = `${process.env.METER_CACHE_DIR ?? 'data/cache'}/cot-detail.json`, ttlHours = 8, log = () => {} } = {}) {
  const old = await readFile(cacheFile, 'utf8').then(JSON.parse, () => null);
  if (old && Date.now() - new Date(old.fetchedAt).getTime() < ttlHours * 36e5) return old.rows;
  try {
    const url = `https://publicreporting.cftc.gov/resource/72hh-3qpy.json?cftc_contract_market_code=${code}&$select=${FIELDS.join(',')}`
      + `&$where=report_date_as_yyyy_mm_dd>'${since}'&$order=report_date_as_yyyy_mm_dd&$limit=5000`;
    const rows = parseCot(await http(url, { as: 'json', timeoutMs: 60000, retries: 2 }));
    await mkdir(cacheFile.replace(/\/[^/]+$/, ''), { recursive: true });
    await writeFile(cacheFile, JSON.stringify({ fetchedAt: new Date().toISOString(), rows }));
    return rows;
  } catch (e) {
    if (old) { log(`COMEX detail: ${e.message}; using the copy from ${old.fetchedAt.slice(0, 10)}`); return old.rows; }
    throw e;
  }
}

// Price + open interest, the classic reading. Thresholds: OI +-1.5% and gold +-0.5% over the week.
export const READINGS = {
  new_buying: ['New buying', 'gold rose with open interest rising: fresh money behind the move'],
  short_covering: ['Short covering', 'gold rose while open interest fell: shorts closing more than new buyers arriving'],
  new_selling: ['New selling', 'gold fell with open interest rising: fresh short bets'],
  liquidation: ['Longs selling out', 'gold fell while open interest fell: holders closing positions'],
  quiet: ['Little change', 'neither gold nor open interest moved much'],
};
export function readWeek(goldChgPct, oiChgPct) {
  const up = goldChgPct >= 0.5, down = goldChgPct <= -0.5, oiUp = oiChgPct >= 1.5, oiDown = oiChgPct <= -1.5;
  if (up && oiUp) return 'new_buying';
  if (up && oiDown) return 'short_covering';
  if (down && oiUp) return 'new_selling';
  if (down && oiDown) return 'liquidation';
  return 'quiet';
}
const closeOn = (series, d) => { const i = asOfIndex(series, d); return i >= 0 ? series[i].v : null; };

// The latest week vs the one before. gold: daily closes [{d, v}]. history: backtest results.json.
export function comexWeek(rows, gold, history = null) {
  if (rows?.length < 2) return null;
  const [a, b] = rows.slice(-2);
  const g0 = closeOn(gold, a.d), g1 = closeOn(gold, b.d);
  const goldChg = g0 && g1 ? round((g1 / g0 - 1) * 100, 1) : null;
  const oiChg = round((b.oi / a.oi - 1) * 100, 1);
  const key = goldChg == null ? 'quiet' : readWeek(goldChg, oiChg);
  const past = history?.positioning?.oi?.rows?.find(x => x.key === key) ?? null, base = history?.positioning?.oi?.base;
  const groups = GROUPS.map(G => {
    const net = b.g[G.key].long - b.g[G.key].short, prev = a.g[G.key].long - a.g[G.key].short;
    return { key: G.key, label: G.label, note: G.note, net, change: net - prev, long: b.g[G.key].long, short: b.g[G.key].short };
  });
  // Could a rally be short covering? Only if funds hold many shorts, and shorts are falling while gold rises.
  const sh = rows.map(r => r.g.mm.short), S = b.g.mm.short, back = rows.slice(-6, -1), hi = back.length ? Math.max(...back.map(r => r.g.mm.short)) : S;
  const rank = round(sh.filter(x => x <= S).length / sh.length * 100, 0), kk = v => `${Math.round(v / 1000)}k`;
  const fuel = rank >= 70 ? 'high' : rank >= 40 ? 'medium' : 'low';
  const shorts = { long: b.g.mm.long, short: S, rank, change: S - a.g.mm.short, peak5: hi, fuel,
    text: `Hedge funds hold ${kk(b.g.mm.long)} long and ${kk(S)} short contracts. Shorts rank ${rank}/100 for the last 2 years${hi > S * 1.1 ? `, already down from ${kk(hi)} in recent weeks` : ''}: ${fuel} fuel for short covering.` };
  const oi13 = rows.slice(-13).map(r => ({ d: r.d, oi: r.oi }));
  const [label, text] = READINGS[key];
  const pastText = past?.n ? `After weeks like this since 2008: gold ${past.fwd20 > 0 ? '+' : '−'}${Math.abs(past.fwd20).toFixed(1)}% over the next month, higher ${past.up20}% of the time (any week: ${base.fwd20 > 0 ? '+' : '−'}${Math.abs(base.fwd20).toFixed(1)}%, ${base.up20}%).` : '';
  return { week: b.d, prevWeek: a.d, oi: b.oi, oiChg, goldChg, reading: { key, label, text, past, pastText }, groups, shorts, top4: b.top4, traders: b.traders, oi13,
    summary: `COMEX week to ${b.d}: ${label.toLowerCase()} (open interest ${oiChg > 0 ? '+' : ''}${oiChg}%, gold ${goldChg > 0 ? '+' : ''}${goldChg ?? '–'}%)` };
}

export const fmtK = v => `${v < 0 ? '−' : v > 0 ? '+' : ''}${(Math.abs(v) / 1000).toFixed(1)}k`;
export function comexDigest(c) {
  const lines = [`${c.reading.label}: ${c.reading.text}. Open interest ${c.oiChg > 0 ? '+' : ''}${c.oiChg}% to ${(c.oi / 1000).toFixed(0)}k contracts; gold ${c.goldChg > 0 ? '+' : ''}${c.goldChg}% (${c.prevWeek} to ${c.week}).`];
  if (c.reading.pastText) lines.push(c.reading.pastText);
  lines.push(...c.groups.map(g => `${g.label}: net ${fmtK(g.net)} (week ${fmtK(g.change)})`));
  lines.push(`Largest 4 traders hold ${c.top4.long}% of longs and ${c.top4.short}% of shorts.`);
  if (c.shorts) lines.push(c.shorts.text);
  lines.push('Positions, not forecasts: dealers and miners hedge, and the data is 3 days old when published.');
  return lines.join('\n');
}
