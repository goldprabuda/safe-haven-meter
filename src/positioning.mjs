// Who is positioned how: COMEX speculators (CFTC managed money, weekly), gold ETF holders
// (GLD 20-day flow) and central banks (IMF, monthly), each with what followed similar levels
// since 2008 (backtest/results.json -> positioning). Context, not a timing signal: the backtest
// found no 1-month edge and only a mild trend-confirming effect over 3 months.
import { round } from './lib.mjs';

export const COT_BANDS = [[90, 'crowded', 'Crowded long'], [70, 'long', 'Long'], [30, 'neutral', 'Neutral'], [10, 'short', 'Short'], [-Infinity, 'washed_out', 'Washed out (very short)']];
export const GLD_BANDS = [[90, 'big_in', 'Big inflows'], [70, 'in', 'Inflows'], [30, 'steady', 'Steady'], [10, 'out', 'Outflows'], [-Infinity, 'big_out', 'Big outflows']];
export const band = (bands, rank) => bands.find(([lo]) => rank >= lo);

const sg = (v, d = 1) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(d)}`;
const pastText = (h, base) => (h?.n ? `After this level since 2008: gold ${sg(h.fwd60)}% over the next 3 months, higher ${h.up60}% of the time (any time: ${sg(base.fwd60)}%, ${base.up60}%).` : '');
const mon = m => new Date(`${m}-01T00:00:00Z`).toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' });

export function positioning(factors = {}, history = null, cb = null) {
  const H = history?.positioning;
  const read = (f, bands, hist) => {
    if (f?.score == null || f.stale) return null;
    const [, key, label] = band(bands, f.score);
    const past = hist?.rows?.find(x => x.key === key) ?? null;
    return { rank: round(f.score, 0), asOf: f.asOf ?? null, key, label, past, pastText: pastText(past, hist?.base ?? {}) };
  };
  const cot = read(factors.cot_gold, COT_BANDS, H?.cot);
  if (cot) cot.netLongPct = round(factors.cot_gold.value, 1);
  const gld = read(factors.gld_flow, GLD_BANDS, H?.gld);

  let centralBanks = null;
  if (cb?.latest) {
    const L = cb.latest;
    centralBanks = { month: L.month, net: L.net, countries: L.countries, usualCountries: L.usualCountries,
      partial: L.countries < L.usualCountries, sum12: cb.sum12.at(-1)?.v ?? null, sum12Rank: factors.cb_buying?.score != null ? round(factors.cb_buying.score, 0) : null,
      buyers: L.buyers, sellers: L.sellers, last24: cb.monthly.slice(-24).map(x => ({ d: x.d.slice(0, 7), v: x.v })), fetchedAt: cb.fetchedAt };
  }

  const lines = [];
  if (cot) lines.push(`COMEX speculators: ${cot.label.toLowerCase()} (rank ${cot.rank}/100, net long ${cot.netLongPct}% of open interest, ${cot.asOf}). ${cot.pastText}`);
  if (gld) lines.push(`Gold ETF (GLD): ${gld.label.toLowerCase()} (rank ${gld.rank}/100 for the 20-day change). ${gld.pastText}`);
  if (centralBanks) lines.push(cbLine(centralBanks));
  const bits = [];
  if (cot) bits.push(`speculators ${cot.label.toLowerCase().replace(' (very short)', '')} (${cot.rank})`);
  if (gld) bits.push(`ETF ${gld.label.toLowerCase()}`);
  if (centralBanks) bits.push(`central banks ${sg(centralBanks.net, 0)} t in ${mon(centralBanks.month).split(' ')[0]} (12m ${sg(centralBanks.sum12, 0)} t)`);
  return { cot, gld, centralBanks, lines, short: bits.length ? `Positioning: ${bits.join(', ')}` : null };
}

export function cbLine(c) {
  const who = xs => xs.map(x => `${x.name} ${sg(x.tonnes)}`).join(', ');
  return `Central banks reported ${c.net >= 0 ? 'net buying' : 'net selling'} of ${Math.abs(c.net).toFixed(0)} t in ${mon(c.month)}`
    + `${c.partial ? ` (${c.countries} of about ${c.usualCountries} countries so far)` : ''}; last 12 months ${sg(c.sum12, 0)} t`
    + `${c.sum12Rank != null ? ` (rank ${c.sum12Rank}/100 against the last 10 years)` : ''}.`
    + `${c.buyers.length ? ` Buyers: ${who(c.buyers)}.` : ''}${c.sellers.length ? ` Sellers: ${who(c.sellers)}.` : ''}`;
}
