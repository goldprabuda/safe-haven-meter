// Bank and broker gold forecasts (config/forecasts.json, kept by hand) set against today's
// price: the middle forecast per quarter, how far each is from gold now, how old each one is,
// and how last year's forecasts for end-2026 compare with where gold actually is.
// Forecasts are opinions, not signals; the meter does not use them.
const COL_LABEL = { '2026-Q4': 'End 2026', '2027-Q1': 'Q1 2027', '2027-Q2': 'Q2 2027', '2027-Q3': 'Q3 2027', '2027-Q4': 'Q4 2027', '2027-avg': '2027 avg' };
export const colLabel = c => COL_LABEL[c] ?? c;
const median = xs => { const s = [...xs].sort((a, b) => a - b), m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };
const days = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
const pct = (v, now) => Math.round((v / now - 1) * 1000) / 10;

export function bankForecasts(cfg, goldNow, today = new Date().toISOString().slice(0, 10), staleDays = 60) {
  if (!cfg?.banks?.length || !(goldNow > 0)) return null;
  const banks = cfg.banks.map(b => ({
    bank: b.bank, published: b.published, ageDays: days(b.published, today), stale: days(b.published, today) > staleDays,
    points: b.points.map(p => ({ ...p, vsNow: pct(p.value, goldNow) })), note: b.note, source: b.source,
  })).sort((a, b) => (a.published < b.published ? 1 : -1));
  const columns = cfg.columns.map(col => {
    const vals = banks.flatMap(b => b.points.filter(p => p.col === col).map(p => p.value));
    const mid = median(vals);
    return { col, label: colLabel(col), n: vals.length, median: mid, low: vals.length ? Math.min(...vals) : null, high: vals.length ? Math.max(...vals) : null, vsNow: mid ? pct(mid, goldNow) : null };
  });
  const tr = cfg.trackRecord;
  const track = tr?.items?.length ? { target: tr.target, items: tr.items.map(i => ({ ...i, errorPct: pct(i.value, goldNow) })) } : null;
  const end27 = columns.find(c => c.col === '2027-Q4');
  return { updated: cfg.updated, goldNow: Math.round(goldNow), columns, banks, track,
    short: end27?.n ? `Banks' middle forecast for end-2027: $${Math.round(end27.median).toLocaleString('en-US')} (${end27.vsNow > 0 ? '+' : ''}${end27.vsNow}% from here; range $${end27.low.toLocaleString('en-US')}-$${end27.high.toLocaleString('en-US')}, ${end27.n} banks)` : null };
}
