// Macro event calendar: FOMC (Fed page, live), PCE and GDP (BEA calendar, live), CPI and
// jobs report (fixed BLS dates in config/events.mjs). All times converted from US Eastern to UTC.
import { BLS_EVENTS, FOMC_FALLBACK, FIXED_LIST_ENDS } from '../config/events.mjs';
import { http } from './lib.mjs';
import { withCache } from './sources.mjs';

const UA = { 'User-Agent': 'safe-haven-meter/1.0 (+https://github.com/goldprabuda/safe-haven-meter)' };
const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];

// US Eastern -> UTC. DST runs from the 2nd Sunday of March to the 1st Sunday of November.
function nthSunday(year, month, n) {
  const first = new Date(Date.UTC(year, month, 1));
  return 1 + ((7 - first.getUTCDay()) % 7) + 7 * (n - 1);
}
export function etToUtc(dateStr, hhmm) {
  const [y, m, d] = dateStr.split('-').map(Number);
  const [hh, mm] = hhmm.split(':').map(Number);
  const dstStart = Date.UTC(y, 2, nthSunday(y, 2, 2), 7);   // 2:00 EST = 07:00 UTC
  const dstEnd   = Date.UTC(y, 10, nthSunday(y, 10, 1), 6); // 2:00 EDT = 06:00 UTC
  const asEst = Date.UTC(y, m - 1, d, hh + 5, mm);
  const offset = (asEst >= dstStart && asEst < dstEnd) ? 4 : 5;
  return new Date(Date.UTC(y, m - 1, d, hh + offset, mm)).toISOString();
}

// federalreserve.gov/monetarypolicy/fomccalendars.htm: decision = last day of each meeting.
export function parseFomc(html) {
  const out = [];
  const years = [...html.matchAll(/(\d{4}) FOMC Meetings<\/a><\/h4>/g)];
  years.forEach((y, i) => {
    const seg = html.slice(y.index, years[i + 1]?.index ?? y.index + 30000);
    const months = [...seg.matchAll(/fomc-meeting__month[^>]*>\s*<strong>([^<]+)<\/strong>/g)].map(x => x[1].trim());
    const days = [...seg.matchAll(/fomc-meeting__date[^>]*>([^<]+)</g)].map(x => x[1].trim());
    months.forEach((mLabel, k) => {
      const dayLabel = days[k] ?? '';
      if (/notation|unscheduled|cancel/i.test(dayLabel)) return;
      const nums = dayLabel.match(/\d+/g);
      if (!nums) return;
      const mName = mLabel.split('/').pop().toLowerCase();
      const mi = MONTHS.findIndex(x => x.startsWith(mName.slice(0, 3)));
      if (mi < 0) return;
      const day = Number(nums[nums.length - 1]);
      const date = `${y[1]}-${String(mi + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      out.push({ date, sep: dayLabel.includes('*') });
    });
  });
  return out;
}

// BEA release calendar (.ics): Personal Income and Outlays (PCE inflation) and GDP.
export function parseBea(ics) {
  const text = ics.replace(/\r\n[ \t]/g, '').replace(/\r/g, '');
  const out = [];
  for (const ev of text.split('BEGIN:VEVENT').slice(1)) {
    const summary = (ev.match(/\nSUMMARY:(.*)/)?.[1] ?? '').replace(/\\,/g, ',').trim();
    const start = ev.match(/\nDTSTART[^:]*:(\d{8})T?(\d{4})?\d*(Z)?/);
    if (!start) continue;
    const date = `${start[1].slice(0, 4)}-${start[1].slice(4, 6)}-${start[1].slice(6, 8)}`;
    const time = start[2] ? `${start[2].slice(0, 2)}:${start[2].slice(2, 4)}` : '08:30';
    // BEA stamps times in UTC ("...Z"); anything without Z is US Eastern.
    const at = start[3] ? `${date}T${time}:00.000Z` : etToUtc(date, time);
    if (/^Personal Income and Outlays/i.test(summary)) out.push({ kind: 'pce', name: 'US PCE inflation', date, time, at, detail: summary });
    else if (/^(Gross Domestic Product,|GDP \()/i.test(summary) && !/by State/i.test(summary))
      out.push({ kind: 'gdp', name: 'US GDP', date, time, at, detail: summary });
  }
  return out;
}

async function fetchEvents() {
  const events = [];
  const notes = [];
  // FOMC
  let fomc = [];
  try {
    fomc = parseFomc(await http('https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm', { headers: UA, timeoutMs: 30000 }));
    if (fomc.length < 4) throw new Error('too few meetings parsed');
  } catch (e) {
    notes.push(`FOMC page: ${e.message}; using the fixed list`);
    fomc = FOMC_FALLBACK.map(date => ({ date, sep: false }));
  }
  for (const m of fomc) events.push({ kind: 'fomc', name: m.sep ? 'FOMC decision + projections' : 'FOMC decision', date: m.date, time: '14:00' });
  // BEA
  try {
    events.push(...parseBea(await http('https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics', { headers: UA, timeoutMs: 30000 })));
  } catch (e) {
    notes.push(`BEA calendar: ${e.message}`);
  }
  // BLS (fixed)
  for (const [kind, b] of Object.entries(BLS_EVENTS)) for (const date of b.dates) events.push({ kind, name: b.name, date, time: b.time });
  if (notes.length) console.log('[meter] calendar:', notes.join('; '));
  return events.map(e => ({ ...e, id: `${e.kind}-${e.date}`, at: e.at ?? etToUtc(e.date, e.time) }))
    .sort((a, b) => (a.at < b.at ? -1 : 1));
}

// Upcoming events (next `days`), with a flag when the fixed BLS list needs refreshing.
export async function upcomingEvents(days = 45, now = Date.now()) {
  const all = await withCache('calendar', async () => {
    const e = await fetchEvents();
    if (!e.length) throw new Error('no events');
    return e.map(x => ({ d: x.date, v: 0, ...x }));      // withCache stores series-like rows
  });
  const end = now + days * 864e5;
  const upcoming = all.filter(e => new Date(e.at).getTime() > now - 3 * 36e5 && new Date(e.at).getTime() <= end)
    .map(({ d, v, ...e }) => ({ ...e, hoursAway: Math.round((new Date(e.at).getTime() - now) / 36e5 * 10) / 10 }));
  // releases out in the last 24 h (the "why is gold moving" note can point at them)
  const recent = all.filter(e => { const t = new Date(e.at).getTime(); return t <= now && t > now - 24 * 36e5; })
    .map(({ d, v, ...e }) => ({ ...e, hoursAgo: Math.round((now - new Date(e.at).getTime()) / 36e5 * 10) / 10 }));
  const refreshSoon = (new Date(`${FIXED_LIST_ENDS}T00:00:00Z`).getTime() - now) < 60 * 864e5;
  // for the data-day card: releases of the last 7 days and all Fed meeting days
  const past = all.filter(e => { const t = new Date(e.at).getTime(); return t <= now && t > now - 7 * 864e5; }).map(({ d, v, ...e }) => e);
  return { upcoming, recent, refreshSoon, past, fomc: all.filter(e => e.kind === 'fomc').map(e => e.date) };
}
