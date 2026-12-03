// Central-bank gold buying, from the IMF's International Reserves (IRFCL) data: each reporting
// country's official gold holdings in fine troy ounces, monthly (free, keyless).
// Net buying for a month = the sum of month-on-month changes of the countries that reported
// both months. Only REPORTED buying: some central banks buy without reporting, so the World
// Gold Council's estimates run higher. Data arrives about 4-8 weeks after the month ends and
// late reporters fill in later, so the newest month is partial (see `countries`).
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { http, round } from './lib.mjs';

const URL = 'https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/IRFCL/+/*.IRFCLDT1_IRFCL56V_FTO.*.M?dimensionAtObservation=TIME_PERIOD&attributes=dsd&measures=all';
const OZ_PER_TONNE = 32150.7466;
const AGGREGATES = /^G\d+$/;   // e.g. G163 (euro area total); countries are 3-letter codes
const SECTOR_PREF = ['S1XS1311', 'S1X', 'S1311'];
export const NAMES = { CHN: 'China', IND: 'India', POL: 'Poland', TUR: 'Turkey', RUS: 'Russia', CZE: 'Czechia', KAZ: 'Kazakhstan',
  UZB: 'Uzbekistan', QAT: 'Qatar', IRQ: 'Iraq', SGP: 'Singapore', JPN: 'Japan', HUN: 'Hungary', SRB: 'Serbia', EGY: 'Egypt',
  PHL: 'Philippines', THA: 'Thailand', BRA: 'Brazil', GHA: 'Ghana', KGZ: 'Kyrgyzstan', MNG: 'Mongolia', EZB: 'ECB', DEU: 'Germany',
  FRA: 'France', ITA: 'Italy', USA: 'United States', CHE: 'Switzerland', NLD: 'Netherlands', GBR: 'United Kingdom', SAU: 'Saudi Arabia',
  ARE: 'UAE', JOR: 'Jordan', KOR: 'South Korea', IDN: 'Indonesia', MYS: 'Malaysia', MEX: 'Mexico', ZAF: 'South Africa', AUS: 'Australia',
  CAN: 'Canada', BGR: 'Bulgaria', ROU: 'Romania', GRC: 'Greece', PRT: 'Portugal', ESP: 'Spain', AUT: 'Austria', BEL: 'Belgium',
  SWE: 'Sweden', NOR: 'Norway', DNK: 'Denmark', FIN: 'Finland', IRL: 'Ireland', SVK: 'Slovakia', SVN: 'Slovenia', LTU: 'Lithuania',
  LVA: 'Latvia', EST: 'Estonia', HRV: 'Croatia', CYP: 'Cyprus', MLT: 'Malta', LUX: 'Luxembourg', ARG: 'Argentina', CHL: 'Chile',
  COL: 'Colombia', PER: 'Peru', ECU: 'Ecuador', BOL: 'Bolivia', VEN: 'Venezuela', NGA: 'Nigeria', KEN: 'Kenya', MAR: 'Morocco',
  TUN: 'Tunisia', DZA: 'Algeria', LBN: 'Lebanon', PAK: 'Pakistan', BGD: 'Bangladesh', LKA: 'Sri Lanka', NPL: 'Nepal', VNM: 'Vietnam',
  HKG: 'Hong Kong', TWN: 'Taiwan', NZL: 'New Zealand', BLR: 'Belarus', UKR: 'Ukraine', GEO: 'Georgia', ARM: 'Armenia', AZE: 'Azerbaijan',
  TJK: 'Tajikistan', MKD: 'North Macedonia', ALB: 'Albania', BIH: 'Bosnia', MDA: 'Moldova', ISR: 'Israel', OMN: 'Oman', KWT: 'Kuwait', BHR: 'Bahrain' };
Object.assign(NAMES, { KOS: 'Kosovo', AGO: 'Angola', CUW: 'Curaçao', MUS: 'Mauritius', BRN: 'Brunei', KHM: 'Cambodia', MOZ: 'Mozambique' });
const name = c => NAMES[c] ?? c;
// Unit errors exist in the raw data (e.g. holdings reported 1,000x too big). No country holds
// more than ~8,200 t (the US), and real month-on-month changes are never 3x up or down.
const MAX_OZ = 9000 * 32150.7466;
// A one-month zero from a sizeable holder (seen for Kazakhstan, Mar 2026) is a gap, not a sale.
const plausible = (a, b) => a != null && b != null && a <= MAX_OZ && b <= MAX_OZ && !(a > 32150 && b > 32150 && (b / a > 3 || a / b > 3))
  && !((a === 0 && b > 321507) || (b === 0 && a > 321507));
const monthEnd = p => { const [y, m] = p.split('-M').map(Number); return new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10); };

// SDMX-JSON (3.0) -> { country: { 'YYYY-MM-DD' (month end): ounces } }
export function parseIrfcl(j) {
  const data = j.data ?? j, ds = data.dataSets[0], st = data.structures[0];
  const sd = st.dimensions.series, times = st.dimensions.observation[0].values.map(v => v.id ?? v.value);
  const ci = sd.findIndex(x => x.id === 'COUNTRY'), si = sd.findIndex(x => x.id === 'SECTOR');
  const best = {};
  for (const [key, s] of Object.entries(ds.series)) {
    const idx = key.split(':').map(Number);
    const c = sd[ci].values[idx[ci]].id, sec = sd[si].values[idx[si]].id;
    if (AGGREGATES.test(c) || !SECTOR_PREF.includes(sec)) continue;
    if (best[c] && SECTOR_PREF.indexOf(best[c].sec) <= SECTOR_PREF.indexOf(sec)) continue;
    const obs = {};
    for (const [t, o] of Object.entries(s.observations ?? {})) { const v = Number(o?.[0]); if (Number.isFinite(v)) obs[monthEnd(times[+t])] = v; }
    best[c] = { sec, obs };
  }
  return Object.fromEntries(Object.entries(best).map(([c, b]) => [c, b.obs]));
}

// Monthly net buying (tonnes) with coverage, the 12-month total, and the newest month's movers.
export function summarize(byCountry) {
  const months = [...new Set(Object.values(byCountry).flatMap(o => Object.keys(o)))].sort();
  const monthly = [];
  for (let i = 1; i < months.length; i++) {
    const [a, b] = [months[i - 1], months[i]];
    let t = 0, n = 0;
    for (const o of Object.values(byCountry)) if (plausible(o[a], o[b])) { t += (o[b] - o[a]) / OZ_PER_TONNE; n++; }
    if (n) monthly.push({ d: b, v: round(t, 1), n });
  }
  const sum12 = [];
  for (let i = 11; i < monthly.length; i++) sum12.push({ d: monthly[i].d, v: round(monthly.slice(i - 11, i + 1).reduce((s, x) => s + x.v, 0), 1) });
  const last = monthly.at(-1), prevMonth = months.at(-2);
  const movers = Object.entries(byCountry).filter(([, o]) => plausible(o[prevMonth], o[last.d]))
    .map(([c, o]) => ({ code: c, name: name(c), tonnes: round((o[last.d] - o[prevMonth]) / OZ_PER_TONNE, 1) }))
    .filter(x => Math.abs(x.tonnes) >= 0.5).sort((x, y) => y.tonnes - x.tonnes);
  const typical = monthly.at(-2)?.n ?? last.n;   // how many usually report; the newest month fills in later
  const holders = Object.entries(byCountry).map(([c, o]) => { const k = Object.keys(o).filter(m => o[m] <= MAX_OZ).sort().at(-1); return k && { code: c, name: name(c), tonnes: round(o[k] / OZ_PER_TONNE, 0), asOf: k }; }).filter(Boolean)
    .sort((x, y) => y.tonnes - x.tonnes).slice(0, 10);
  return { monthly, sum12, latest: { month: last.d.slice(0, 7), net: last.v, countries: last.n, usualCountries: typical,
    buyers: movers.filter(x => x.tonnes > 0).slice(0, 5), sellers: movers.filter(x => x.tonnes < 0).reverse().slice(0, 3) }, holders };
}

// Fetched at most once every `ttlHours` (the data is monthly); falls back to the saved copy.
export async function cbGold({ cacheFile = `${process.env.METER_CACHE_DIR ?? 'data/cache'}/cb-gold.json`, ttlHours = 20, log = () => {} } = {}) {
  const old = await readFile(cacheFile, 'utf8').then(JSON.parse, () => null);
  if (old && Date.now() - new Date(old.fetchedAt).getTime() < ttlHours * 36e5) return old;
  try {
    const j = await http(URL, { as: 'json', timeoutMs: 120000, retries: 2, backoffMs: 5000, headers: { Accept: 'application/json' } });
    const out = { fetchedAt: new Date().toISOString(), source: 'IMF IRFCL (official reserve assets, gold volume)', ...summarize(parseIrfcl(j)) };
    await mkdir(cacheFile.replace(/\/[^/]+$/, ''), { recursive: true }); await writeFile(cacheFile, JSON.stringify(out));
    return out;
  } catch (e) {
    if (old) { log(`central-bank gold: ${e.message}; using the copy from ${old.fetchedAt.slice(0, 10)}`); return old; }
    throw e;
  }
}
