// Downloads long history (2003 onward) for every meter input into backtest/.cache/.
// The folder is git-ignored: some inputs (SPDR's GLD file, ICE's credit spread) may not be
// redistributed, so only aggregated results are ever committed.
//
//   node backtest/fetch.mjs            (about 2 minutes; FRED is asked one series at a time)
import { createRequire } from 'node:module';
import { mkdir, writeFile, readFile } from 'node:fs/promises';
import { http, clean } from '../src/lib.mjs';
import { gpr, ecbDxy, parseEcbDxy } from '../src/sources.mjs';
import { cbGold } from '../src/centralbanks.mjs';

const require = createRequire(import.meta.url);
const DIR = new URL('./.cache/', import.meta.url).pathname;
const START = '2003-01-01';
const save = (name, s) => writeFile(`${DIR}${name}.json`, JSON.stringify(s));
const sleep = ms => new Promise(r => setTimeout(r, ms));

// FRED series used by the meter, plus two stand-ins for history the meter's own inputs lack:
//   BAA10Y   Moody's Baa corporate minus 10y Treasury: stands in for the ICE junk-bond spread,
//            which FRED now keeps for 3 years only (the liquidity gate needs 2008 and 2020).
//   DFEDTAR  the single Fed target used before ranges began on 16 Dec 2008.
const FRED = ['DCOILBRENTEU', 'OVXCLS', 'VIXCLS', 'GVZCLS', 'BAMLH0A0HYM2', 'BAA10Y', 'DGS2', 'T10YIE',
  'CPIAUCSL', 'CPILFESL', 'DFEDTARU', 'DFEDTAR', 'DFII10', 'DTWEXBGS', 'SAHMREALTIME', 'DGS3MO'];

async function fredCsv(id) {
  const key = process.env.FRED_API_KEY;
  if (key) {
    const j = await http(`https://api.stlouisfed.org/fred/series/observations?series_id=${id}&api_key=${key}&file_type=json&observation_start=${START}`,
      { as: 'json', retries: 3, backoffMs: 4000 });
    return clean(j.observations.map(o => ({ d: o.date, v: o.value === '.' || o.value === '' ? NaN : Number(o.value) })));
  }
  const csv = await http(`https://fred.stlouisfed.org/graph/fredgraph.csv?id=${id}&cosd=${START}`,
    { retries: 4, backoffMs: 5000, timeoutMs: 60000, headers: { 'User-Agent': 'safe-haven-meter-backtest' } });
  return clean(csv.trim().split('\n').slice(1).map(l => {
    const [d, v] = l.split(','); const t = (v ?? '').trim();
    return { d, v: t === '' || t === '.' ? NaN : Number(t) };
  }));
}

// CFTC disaggregated futures-only report: managed-money net long as % of open interest.
async function cot(code) {
  const url = `https://publicreporting.cftc.gov/resource/72hh-3qpy.json?cftc_contract_market_code=${code}` +
    `&$select=report_date_as_yyyy_mm_dd,m_money_positions_long_all,m_money_positions_short_all,open_interest_all` +
    `&$where=report_date_as_yyyy_mm_dd>'${START}'&$order=report_date_as_yyyy_mm_dd&$limit=5000`;
  const rows = await http(url, { as: 'json', timeoutMs: 60000 });
  return clean(rows.map(r => ({ d: r.report_date_as_yyyy_mm_dd.slice(0, 10),
    v: ((+r.m_money_positions_long_all - +r.m_money_positions_short_all) / +r.open_interest_all) * 100 })));
}

// SPDR Gold Shares archive (from Nov 2004): holdings in tonnes, and the gold price implied by
// the NYSE close (closing price / ounces of gold per share), i.e. spot gold at the 4pm NY close.
const MONTHS = { Jan: '01', Feb: '02', Mar: '03', Apr: '04', May: '05', Jun: '06', Jul: '07', Aug: '08', Sep: '09', Oct: '10', Nov: '11', Dec: '12' };
async function gldArchive() {
  const XLSX = require('xlsx');
  const buf = await http('https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en', { as: 'buffer', timeoutMs: 90000 });
  const wb = XLSX.read(buf);
  const rows = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames.find(n => /archive/i.test(n))], { header: 1, raw: true });
  const h = rows[0].map(String);
  const iClose = h.findIndex(x => /^closing price/i.test(x)), iOz = h.findIndex(x => /ounces of gold per share/i.test(x)), iT = h.findIndex(x => /tonnes/i.test(x));
  const tonnes = [], gold = [];
  for (const r of rows.slice(1)) {
    const m = /^(\d{1,2})-([A-Za-z]{3})-(\d{4})$/.exec(String(r[0] ?? '').trim());
    if (!m) continue;
    const d = `${m[3]}-${MONTHS[m[2]]}-${m[1].padStart(2, '0')}`;
    tonnes.push({ d, v: Number(r[iT]) });
    const close = Number(r[iClose]), oz = Number(r[iOz]);
    if (close > 0 && oz > 0) gold.push({ d, v: close / oz });
  }
  return { tonnes: clean(tonnes), gold: clean(gold) };
}

await mkdir(DIR, { recursive: true });
const got = {};
const have = async n => (process.argv.includes('--refresh') ? null : readFile(`${DIR}${n}.json`, 'utf8').then(JSON.parse, () => null));
const span = s => `${s.length} ${s[0]?.d}..${s.at(-1)?.d}`;
for (const id of FRED) {
  const old = await have(`fred-${id}`);
  if (old) { got[id] = `${span(old)} (kept)`; continue; }
  try { const s = await fredCsv(id); await save(`fred-${id}`, s); got[id] = span(s); }
  catch (e) { got[id] = `FAILED ${e.message}`; }
  await sleep(process.env.FRED_API_KEY ? 400 : 2500);
}
for (const col of ['GPRD_THREAT', 'GPRD_ACT']) { const s = (await have(`gpr-${col}`)) ?? await gpr(col); await save(`gpr-${col}`, s); got[col] = span(s); }
{
  // Some networks answer Node with HTTP 503 here; then download the CSV another way to
  // backtest/.cache/ecb.csv (see README) and it is used instead.
  let s = await ecbDxy(24).catch(async e => {
    const csv = await readFile(`${DIR}ecb.csv`, 'utf8').catch(() => { throw e; });
    return parseEcbDxy(csv);
  });
  await save('dxy', s); got.dxy = span(s);
}
{ const s = await cot('088691'); await save('cot-gold', s); got.cot = `${s.length} ${s[0].d}..${s.at(-1).d}`; }
{ const { tonnes, gold } = await gldArchive(); await save('gld-tonnes', tonnes); await save('gold', gold);
  got.gld = `${tonnes.length} ${tonnes[0].d}..${tonnes.at(-1).d}`; got.gold = `${gold.length} ${gold[0].d}..${gold.at(-1).d} last $${gold.at(-1).v.toFixed(0)}`; }
{ const cb = await cbGold({ cacheFile: `${DIR}cb-gold.json`, ttlHours: process.argv.includes('--refresh') ? 0 : 20 }); got.cbGold = `${cb.monthly.length} months ${cb.monthly[0].d}..${cb.monthly.at(-1).d}, 12m ${cb.sum12.at(-1).v} t`; }
console.table(got);
