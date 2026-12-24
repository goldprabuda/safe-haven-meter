// Versioned machine feed (docs/data/meter-api.json) and the point-in-time log row.
// Field meanings, update times and lags: docs/API.md. Bump API_VERSION's major number for any
// change that renames or removes a field; add fields freely under the same major version.
import { GAUGES, FACTORS, GATES } from '../config/factors.mjs';
import { dataDateOf, isProvisional } from './engine.mjs';
import { round } from './lib.mjs';

export const API_VERSION = '1.1';   // 1.1: dataDay added
export const MODEL_VERSION = '2026-12-15';   // last scoring change that passed the split test (DECISIONS.md)

export function buildApi({ latest, live, read, policy, moves, days, contrib, tilt, goldTrend, nextEvent, shadowRead, shadowPol }) {
  const dd = dataDateOf(live);
  const prov = isProvisional(live);
  const byForce = {};
  for (const f of FACTORS) if (contrib[f.id] != null) byForce[f.gauge] = (byForce[f.gauge] ?? 0) + contrib[f.id];
  const flags = [...read.flags];
  if (prov) flags.push('provisional');
  if (moves?.echoInputs?.length) flags.push('echo');
  if (latest.coverage != null && latest.coverage < 0.8) flags.push('low-coverage');
  return {
    schemaVersion: API_VERSION,
    modelVersion: MODEL_VERSION,
    generatedAt: latest.generatedAt,
    generatedUnix: Math.floor(Date.parse(latest.generatedAt) / 1000),
    dataDate: dd,
    provisional: prov,
    meter: { value: latest.meter, zone: latest.zone.key, zoneLabel: latest.zone.label, coverage: latest.coverage },
    forces: Object.fromEntries(Object.keys(GAUGES).map(k => {
      const g = latest.gauges[k];
      return [k, { score: g.score, weight: g.weight, effect: g.effect, baseEffect: g.baseEffect, coverage: g.coverage,
        beforeGate: g.beforeGate ?? g.score, gateMult: g.mult ?? 1 }];
    })),
    contributions: {
      total: latest.meter == null ? null : round(latest.meter - 50, 2),
      byForce: Object.fromEntries(Object.entries(byForce).map(([k, v]) => [k, round(v, 2)])),
      byInput: Object.fromEntries(Object.entries(contrib).map(([k, v]) => [k, round(v, 2)])),
    },
    regime: { key: live.regime, fedPath: latest.regime.fedPath, y2Trend60: latest.regime.y2Trend60,
      fedPathDefinition: '2y Treasury yield minus 3-month T-bill (FRED DGS2 - DGS3MO), percentage points', thresholds: GATES.fed },
    gates: {
      credit: { score: latest.gate.score, stressed: latest.gate.stressed, threshold: latest.gate.threshold, fearMult: GATES.liquidity.fearMult },
      fed: { active: live.regime === 'tightening', fearMult: GATES.fed.fearMult, inflationEffect: GATES.fed.inflationEffect },
    },
    bias: {
      value: read.bias, text: read.text, flags: read.flags,
      policy: { allowLong: policy.allowLong, allowShort: policy.allowShort, pyramid: policy.pyramid, lotFactor: policy.lotFactor },
      trial: { value: shadowRead.bias, allowLong: shadowPol.allowLong, allowShort: shadowPol.allowShort, lotLong: shadowPol.lotLong, lotShort: shadowPol.lotShort, pyramid: shadowPol.pyramid },
    },
    flags,
    moves: moves && { from: moves.from, to: moves.to, change: moves.change, provisional: !!moves.provisional,
      top: moves.top.map(({ id, label, gauge, pts, score, rawChg, rawUnit, echo }) => ({ id, label, force: gauge, pts, score, rawChg, rawUnit, echo })),
      echoInputs: moves.echoInputs, echoPts: moves.echoPts, regimeChanged: moves.regimeChanged, gateChanged: moves.gateChanged },
    inputs: FACTORS.map(f => {
      const r = live.factors[f.id] ?? {};
      return { id: f.id, label: f.label, force: f.gauge, weight: f.weight, score: round(r.score, 1), asOf: r.asOf ?? null,
        stale: !!r.stale, value: f.publishRaw === false ? null : round(r.value, 4), unit: f.unit, transform: f.transform };
    }),
    days: days.slice(-30),
    market: { gold: latest.market?.gold?.price ?? null, goldAt: latest.market?.gold?.at ?? null, goldTrend: goldTrend?.state ?? null,
      silverRatio: round(tilt?.ratio, 2) },
    // last big US release (information only, not part of the score)
    dataDay: latest.dataDay ? (({ id, at, name, tilt, items, growth, priced, r2h, r24h, notes, summary }) => ({ id, at, name, tilt, items: items.map(({ key, v, exp, prev, unit }) => ({ key, actual: v, expected: exp, previous: prev, unit })),
      growth, pricedInBp: priced, reaction2h: r2h && { ...r2h, verdict: r2h.verdict.key }, reaction24h: r24h, notes, summary }))(latest.dataDay) : null,
    nextEvent: nextEvent ? { name: nextEvent.name, at: nextEvent.at, hoursAway: nextEvent.hoursAway } : null,
  };
}

// One compact line per data date, written the first time that date is published and never edited:
// what a tool reading the feed at that moment would have seen (for honest backtests of tools built on it).
export function pitRow(api) {
  return {
    dd: api.dataDate, at: api.generatedAt, v: api.schemaVersion, model: api.modelVersion, prov: api.provisional ? 1 : 0,
    meter: api.meter.value, zone: api.meter.zone, regime: api.regime.key, bias: api.bias.value,
    forces: Object.fromEntries(Object.entries(api.forces).map(([k, g]) => [k, g.score])),
    inputs: Object.fromEntries(api.inputs.map(i => [i.id, [i.score, i.asOf]])),
    contrib: api.contributions.byInput,
  };
}
