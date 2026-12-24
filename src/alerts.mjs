// Alert rules + delivery (Telegram and/or ntfy.sh). State lives in data/state.json so
// the same alert doesn't fire every run (cooldown) and zone flips need to clear a buffer.
import { ALERTS } from '../config/factors.mjs';
import { zoneOf, REGIME_TEXT } from './engine.mjs';
import { transform } from './lib.mjs';
import { moveAlert, fmtChg } from './move.mjs';
import { cbLine } from './positioning.mjs';
import { comexDigest } from './comex.mjs';

const last = s => (s?.length ? s[s.length - 1].v : null);

// history: backtest/results.json (optional). Adds what gold did after the same alert since 2008.
// shadowRead: the trial read; the divergence alert uses its fear-based definition, because the
// meter-based one never fired in 19 years.
export function evaluate({ live, data, display, read, shadowRead, prevState, calendar = { upcoming: [] }, history = null, move = null, positioning = null }) {
  const A = ALERTS;
  const hits = [];
  const add = (key, title, body, level = 'info') => hits.push({ key, title, body: body + pastLine(history, key), level });

  // 1) Meter zone change (with hysteresis)
  const zone = zoneOf(live.meter, prevState.zone, A.zoneHysteresis);
  if (prevState.zone && zone.key !== prevState.zone) {
    add(`zone:${zone.key}`, `Meter now ${zone.label} (${live.meter.toFixed(0)})`,
      `Safe-haven meter moved from ${prevState.zoneLabel ?? prevState.zone} to ${zone.label}. ${read.text}`,
      zone.key === 'haven' ? 'high' : 'info');
  }

  // 1b) Fed regime change (tightening / easing / on hold)
  if (prevState.fedRegime && live.regime !== prevState.fedRegime) {
    const R = REGIME_TEXT[live.regime];
    add(`regime:${live.regime}`, `Fed regime now: ${R.label}`, R.text + regimeLine(history, live.regime), live.regime === 'tightening' ? 'high' : 'info');
  }

  // 2) War escalation
  for (const [id, what] of [['gpr_threat', 'threats'], ['gpr_acts', 'acts']]) {
    const w = live.factors[id];
    if (w?.z >= A.warZ) add(`war_${what}`, `War ${what} spiking`,
      `Geopolitical risk index (war ${what}) is ${w.z.toFixed(1)} standard deviations above normal (7-day avg ${w.value.toFixed(0)}).`, 'high');
  }
  if (read.flags.includes('liquidity_stress')) add('liquidity', 'Credit stress: dash-for-cash risk', read.text, 'high');

  // 3) Oil shock
  const brent = display.brent;
  if (Array.isArray(brent)) {
    const p5 = last(transform(brent, { kind: 'pct', n: 5 }));
    if (p5 !== null && p5 >= A.oilJumpPct) add('oil', `Brent +${p5.toFixed(1)}% in 5 sessions`,
      `Brent at $${last(brent).toFixed(2)}. Oil shocks feed inflation fears first, then Fed hawkishness.`, 'high');
  }

  // 4) Panic
  const vix = live.factors.vix;
  if (vix?.value >= A.vixLevel) add('vix', `VIX at ${vix.value.toFixed(1)}`, 'Equity panic. Note: in a liquidity crunch gold can fall first as traders raise cash.', 'high');

  // 5) Hawkish repricing, real yields, dollar
  const y2 = display.y2;
  if (Array.isArray(y2)) {
    const c = last(transform(y2, { kind: 'chg', n: 10 }));
    if (c !== null && c * 100 >= A.hawkish2yBp) add('hawkish', `2y yield +${(c * 100).toFixed(0)}bp in 10 sessions`,
      'Markets are pricing a more hawkish Fed. Headwind for gold even if war risk is high.');
  }
  const ry = display.real10;
  if (Array.isArray(ry)) {
    const c = last(transform(ry, { kind: 'chg', n: 10 }));
    if (c !== null && c * 100 >= A.realYieldBp) add('realyield', `Real yield +${(c * 100).toFixed(0)}bp in 10 sessions`,
      `10y TIPS yield ${last(ry).toFixed(2)}%. Rising real yields raise the cost of holding gold.`);
  }
  const usd = data.dollar?.raw;
  if (usd?.length) {
    const c = last(transform(usd, { kind: 'pct', n: 10 }));
    if (c !== null && c >= A.dollarJumpPct) add('usd', `Dollar +${c.toFixed(1)}% in 10 sessions`, 'A strong dollar makes gold dearer for non-US buyers.');
  }

  // 5b) Recession signal (Sahm rule): rising unemployment usually brings Fed cuts, historically good for gold
  const sahm = display.sahm;
  if (Array.isArray(sahm) && sahm.length) {
    const v = sahm[sahm.length - 1].v;
    if (v >= A.sahmRecession) add('recession', `Recession signal: Sahm rule ${v.toFixed(2)}`,
      'US unemployment is rising fast enough to signal a recession. The Fed usually starts cutting soon after, which has historically lifted gold.', 'high');
  }

  // 5c) Big US releases in the next 24 h (FOMC, CPI, jobs, PCE, GDP)
  for (const e of calendar.upcoming ?? []) {
    if (!(e.hoursAway > 0 && e.hoursAway <= A.eventLeadHours)) continue;
    const t = new Date(e.at);
    const ist = t.toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
    const lead = e.hoursAway < 12 ? `In ${Math.round(e.hoursAway)} h` : 'Tomorrow';
    let hint = 'Gold often moves sharply around this release.';
    if (live.regime === 'tightening' && e.kind !== 'gdp') hint += ' The Fed is tightening, so a hot number or a hawkish tone is the bigger risk for gold.';
    else if (live.regime === 'easing') hint += ' Cuts are priced, so a weak number would add to the bid.';
    add(`event:${e.id}`, `${lead}: ${e.name}`, `${ist} IST (${t.toISOString().slice(11, 16)} UTC). ${hint}`);
  }

  // Conditions that couldn't be checked this run (an input failed to load). They must not
  // count as "cleared": keep whatever state they had.
  const unknown = [];
  const miss = (cond, ...keys) => { if (cond) unknown.push(...keys); };
  miss(live.factors?.gpr_threat?.z == null, 'war_threats');
  miss(live.factors?.gpr_acts?.z == null, 'war_acts');
  miss(live.factors?.vix?.value == null, 'vix');
  miss(live.gate?.score == null, 'liquidity');
  miss(live.gauges?.fear?.score == null || live.gauges?.headwind?.score == null, 'tug');
  miss(!Array.isArray(display.sahm) || !display.sahm.length, 'recession');
  miss(!Array.isArray(display.brent), 'oil');
  miss(!Array.isArray(display.y2), 'hawkish');
  miss(!Array.isArray(display.real10), 'realyield');
  miss(!data.dollar?.raw?.length, 'usd');
  miss(!positioning?.cot, 'cot_crowded', 'cot_washout');

  // 5d) Big gold move in this session, with the likely reasons (fires once per session and
  // direction at 1.5%, again if it reaches 3%)
  if (move?.tier) add(`move:${move.session}:${move.dir}:${move.tier}`,
    `Gold ${fmtChg(move.gold.chg, 'pct')} ${move.ref?.sessions > 1 ? `since the ${move.ref.d} close` : 'vs the last settled close'} ($${Math.round(move.gold.now).toLocaleString('en-US')})${move.tier === 2 ? ', big move' : ''}`,
    moveAlert(move, { readText: read.text }), move.tier === 2 ? 'high' : 'info');

  // 5e) Positioning extremes (COMEX speculators) and each newly reported month of central-bank buying
  const cot = positioning?.cot;
  if (cot?.key === 'crowded') add('cot_crowded', `COMEX speculators crowded long (rank ${cot.rank})`,
    `Managed money is net long ${cot.netLongPct}% of open interest, near the top of the last 3 years. ${cot.pastText} Crowding has not meant a top for gold; it does mean more sellers if the trend breaks.`);
  if (cot?.key === 'washed_out') add('cot_washout', `COMEX speculators washed out (rank ${cot.rank})`,
    `Managed money is net long only ${cot.netLongPct}% of open interest, near the bottom of the last 3 years. ${cot.pastText} Little selling is left, so good news can trigger short covering.`);
  const cx = positioning?.comex;
  if (cx) add(`cot:${cx.week}`, `COMEX week to ${cx.week}: ${cx.reading.label.toLowerCase()}`, comexDigest(cx));
  const cbk = positioning?.centralBanks;
  if (cbk) add(`cb:${cbk.month}`, `Central banks: ${cbk.net >= 0 ? '+' : '−'}${Math.abs(cbk.net).toFixed(0)} t of gold in ${new Date(cbk.month + '-01T00:00:00Z').toLocaleDateString('en-GB', { month: 'long', timeZone: 'UTC' })}`,
    `${cbLine(cbk)}\nReported to the IMF only; the World Gold Council's estimates, which include unreported buying, are larger.`, cbk.net < 0 ? 'high' : 'info');

  // 6) Structural flags from the trade read
  if (read.flags.includes('tug_of_war')) add('tug', 'Tug-of-war: fear vs Fed', read.text, 'high');
  if ((shadowRead ?? read).flags.includes('divergence')) add('divergence', 'Divergence: fear high, gold falling',
    'War and market fear are high but gold is trending down, usually because rates or the dollar dominate. This has often been a dip-buying window; wait for price to stop falling.');

  return { zone, hits, unknown };
}

// "Since 2008: gold was higher 20 trading days later in 67% of 25 cases (average +1.9%)."
export function pastLine(history, key) {
  const r = history?.alerts?.all?.rows?.find(x => x.key === key);
  if (!r || !r.starts || r.up20 == null) return '';
  const avg = `${r.fwd20 > 0 ? '+' : ''}${r.fwd20.toFixed(1)}%`;
  return `\nSince 2008: gold was higher 20 trading days later in ${r.up20}% of ${r.starts} cases (average ${avg}; any day: ${history.bias.all.baselineUp}%).`;
}
function regimeLine(history, regime) {
  const r = history?.regime?.all?.rows?.find(x => x.group === regime);
  if (!r?.days) return '';
  return `\nSince 2008 in this regime: gold averaged ${r.mean > 0 ? '+' : ''}${r.mean.toFixed(1)}% over the next 20 trading days, higher ${r.up}% of the time.`;
}

// Conditions (war spike, credit stress, tug-of-war ...) alert once when they START and once
// when they CLEAR, not again while they last. Zone and Fed-regime changes are already one-off
// events. ALERTS.flapHours stops the same message repeating if a value hovers at a threshold.
const isEvent = key => key.startsWith('zone:') || key.startsWith('regime:') || key.startsWith('move:') || key.startsWith('cb:') || key.startsWith('cot:') || key.startsWith('data:');
// one-off keys that fire once ever, and how many days to remember them
const ONCE = { 'move:': 7, 'cb:': 150, 'cot:': 30, 'data:': 30 };
const onceKind = key => Object.keys(ONCE).find(p => key.startsWith(p));
export const CLEAR_TEXT = {
  war_threats: ['War threats back to normal', 'The geopolitical risk index (war threats) is back below 2 standard deviations above normal.'],
  war_acts:    ['War acts back to normal', 'The geopolitical risk index (war acts) is back below 2 standard deviations above normal.'],
  liquidity:   ['Credit stress has eased', 'Junk-bond spreads are back below the stress level, so the fear bid counts normally again.'],
  tug:         ['Tug-of-war is over', 'War fear and the rate and dollar headwind are no longer both high.'],
  divergence:  ['Divergence is over', 'Fear and the gold price are no longer pulling in opposite directions.'],
  vix:         ['VIX back below 30', 'Equity panic has eased.'],
  recession:   ['Recession signal has cleared', 'The Sahm rule is back below 0.5.'],
  cot_crowded: ['COMEX speculators no longer crowded', 'Managed-money net longs are back below the top 10% of the last 3 years.'],
  cot_washout: ['COMEX speculators no longer washed out', 'Managed-money net longs are back above the bottom 10% of the last 3 years.'],
};

export function applyTransitions(hits, prevState, now = Date.now(), unknown = []) {
  const sent = { ...(prevState.sent ?? {}) };
  const nowIso = new Date(now).toISOString();
  // move:<session>:<dir>:<tier> and cb:<month> alerts fire once ever; forget them later
  for (const k of Object.keys(sent)) { const o = onceKind(k); if (o && now - new Date(sent[k]).getTime() > ONCE[o] * 864e5) delete sent[k]; }
  const recent = key => sent[key] && now - new Date(sent[key]).getTime() < ALERTS.flapHours * 36e5;
  const conditions = hits.filter(h => !isEvent(h.key));
  // First run with this logic: treat what is true now as already announced (it was, under the old rules).
  const prevActive = new Set(prevState.active ?? conditions.map(h => h.key));
  const active = [...new Set([...conditions.map(h => h.key), ...[...prevActive].filter(k => unknown.includes(k))])];
  const due = [];
  for (const h of hits) {
    const isNew = isEvent(h.key) || !prevActive.has(h.key);
    if (onceKind(h.key) && sent[h.key]) continue;
    if (isNew && !recent(h.key)) { due.push(h); sent[h.key] = nowIso; }
  }
  for (const key of prevActive) {
    if (active.includes(key) || unknown.includes(key) || !CLEAR_TEXT[key]) continue;
    const ck = `clear:${key}`;
    if (recent(ck)) continue;
    const [title, body] = CLEAR_TEXT[key];
    due.push({ key: ck, title, body, level: 'info' });
    sent[ck] = nowIso;
  }
  return { due, sent, active };
}

// ntfy rejects non-ASCII in HTTP headers (Title/Tags), so titles are stripped to ASCII.
const ascii = s => s.replace(/[^\x20-\x7E]/g, '').trim();

export async function deliver(alerts, { meter, zone, dashboardUrl }) {
  const results = [];
  const footer = `\nMeter ${meter.toFixed(0)}/100 (${zone.label})${dashboardUrl ? `\n${dashboardUrl}` : ''}`;
  // Same secret names as the gold-trading-intelligence pipeline (TELEGRAM_TOKEN), old name still accepted.
  const { TELEGRAM_CHAT_ID, NTFY_TOPIC, NTFY_SERVER = 'https://ntfy.sh' } = process.env;
  const TELEGRAM_BOT_TOKEN = process.env.TELEGRAM_TOKEN || process.env.TELEGRAM_BOT_TOKEN;
  for (const a of alerts) {
    if (TELEGRAM_BOT_TOKEN && TELEGRAM_CHAT_ID) {
      const res = await fetch(`https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage`, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ chat_id: TELEGRAM_CHAT_ID, text: `${a.title}\n${a.body}${footer}`, disable_web_page_preview: true }),
      }).catch(e => ({ ok: false, statusText: e.message }));
      results.push({ via: 'telegram', key: a.key, ok: res.ok });
    }
    if (NTFY_TOPIC) {
      const res = await fetch(`${NTFY_SERVER}/${NTFY_TOPIC}`, {
        method: 'POST', body: `${a.body}${footer}`,
        headers: { Title: ascii(`Gold meter: ${a.title}`), Priority: a.level === 'high' ? '4' : '3', Tags: a.level === 'high' ? 'warning' : 'chart_with_upwards_trend' },
      }).catch(e => ({ ok: false, statusText: e.message }));
      results.push({ via: 'ntfy', key: a.key, ok: res.ok });
    }
  }
  return results;
}
