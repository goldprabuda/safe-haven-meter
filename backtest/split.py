"""Split test of the corrections suggested by the 2008-2026 backtest.

The corrections were spotted on the full sample, so here each is judged on 2008-2019 only
(design years), and what passes is then checked once on 2020-2026 (test years), which the
decision never looks at. The rules below were fixed before the script was first run.

  python3 backtest/split.py     (after build.mjs; writes backtest/split.json)

Candidates (changes to the bot rules; trading = daily trend system, as in analyze.py)
  C1a  bearish read: no new longs and no shorts
  C1b  bearish read: no new longs, shorts at half size
  C2   Fed tightening: longs at half size
  C3   divergence flagged from the fear gauge (65+) while gold trends down -> caution

Rules
  Design: a candidate is ADOPTED if, on 2008-2019 vs the current rules, Sharpe rises by at
          least 0.02 and the worst dip is no more than 1 point deeper. If C1a and C1b both
          pass, the one with the higher Sharpe is kept.
  Test:   all adopted candidates together are CONFIRMED if, on 2020-2026 vs the current
          rules, Sharpe does not fall and the worst dip is no more than 2 points deeper.
          If the combination fails, nothing changes. Single-candidate test results are
          shown for information only; they don't change the decision.
"""
import json, math, os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
COST = 0.0003
DESIGN = ('2008-01-01', '2019-12-31')
TEST = ('2020-01-01', '2099-12-31')
RULE = dict(designSharpe=0.02, designDd=-1.0, testSharpe=0.0, testDd=-2.0)

LIVE = {
    'bullish': dict(long=1, short=0, lot=1.0),
    'bearish': dict(long=0, short=1, lot=1.0),
    'caution': dict(long=1, short=1, lot=0.5),
    'neutral': dict(long=1, short=1, lot=1.0),
}
CANDIDATES = {
    'C1a': dict(label='Bearish: no shorts', table={'bearish': dict(long=0, short=0, lot=1.0)}),
    'C1b': dict(label='Bearish: shorts at half size', table={'bearish': dict(long=0, short=1, lot=0.5)}),
    'C2': dict(label='Fed tightening: longs at half size', longSize={'tightening': 0.5}),
    'C3': dict(label='Divergence from the fear gauge', fearDivergence=True),
}

df = pd.DataFrame(json.load(open(os.path.join(HERE, '.cache', 'daily-full.json'))))
df['d'] = pd.to_datetime(df['d']); df = df.set_index('d').sort_index()
df = df[df.index >= DESIGN[0]]
df['ret1'] = df['gold'].shift(-1) / df['gold'] - 1
df['fwd20'] = df['gold'].shift(-20) / df['gold'] - 1


def positions(d, spec):
    table = {**LIVE, **spec.get('table', {})}
    bias = d['biasFD'] if spec.get('fearDivergence') else d['bias']
    t = d['trend'].map({'up': 1, 'down': -1}).fillna(0)
    lot = bias.map(lambda b: table[b]['lot'])
    lsize = d['regime'].map(lambda r: spec.get('longSize', {}).get(r, 1.0))
    L = bias.map(lambda b: table[b]['long']); S = bias.map(lambda b: table[b]['short'])
    return pd.Series(np.where(t > 0, L * lot * lsize, np.where(t < 0, -S * lot, 0.0)), index=d.index, dtype=float)


def stats(d, pos):
    turn = pos.diff().abs().fillna(pos.abs())
    daily = (pos * d['ret1'] - COST * turn).dropna()
    eq = (1 + daily).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    yrs = len(daily) / 252
    return dict(sharpe=round(daily.mean() / daily.std() * math.sqrt(252), 3), maxdd=round(100 * dd, 1),
                cagr=round(100 * (eq.iloc[-1] ** (1 / yrs) - 1), 2), total=round(100 * (eq.iloc[-1] - 1), 1))


def period(a, b):
    return df[(df.index >= a) & (df.index <= b)]


def merge(specs):
    out = {}
    for s in specs:
        for k, v in s.items():
            if k == 'label':
                continue
            out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) else v
    return out


des, tst = period(*DESIGN), period(*TEST)
res = dict(rule=RULE, design=dict(start=str(des.index[0].date()), end=str(des.index[-1].date())),
           test=dict(start=str(tst.index[0].date()), end=str(tst.index[-1].date())), candidates={})
base_d, base_t = stats(des, positions(des, {})), stats(tst, positions(tst, {}))
res['current'] = dict(design=base_d, test=base_t)

for key, spec in CANDIDATES.items():
    sd, st = stats(des, positions(des, spec)), stats(tst, positions(tst, spec))
    dS, dD = round(sd['sharpe'] - base_d['sharpe'], 3), round(sd['maxdd'] - base_d['maxdd'], 1)
    passed = dS >= RULE['designSharpe'] and dD >= RULE['designDd']
    res['candidates'][key] = dict(label=spec['label'], design=sd, test=st, designDeltaSharpe=dS, designDeltaDd=dD,
                                  testDeltaSharpe=round(st['sharpe'] - base_t['sharpe'], 3), testDeltaDd=round(st['maxdd'] - base_t['maxdd'], 1),
                                  passedDesign=bool(passed))

adopted = [k for k, c in res['candidates'].items() if c['passedDesign']]
if 'C1a' in adopted and 'C1b' in adopted:
    adopted.remove('C1a' if res['candidates']['C1a']['design']['sharpe'] < res['candidates']['C1b']['design']['sharpe'] else 'C1b')
res['adopted'] = adopted

combo = merge([CANDIDATES[k] for k in adopted])
cd, ct = stats(des, positions(des, combo)), stats(tst, positions(tst, combo))
confirmed = bool(adopted) and (ct['sharpe'] - base_t['sharpe'] >= RULE['testSharpe']) and (ct['maxdd'] - base_t['maxdd'] >= RULE['testDd'])
res['combined'] = dict(design=cd, test=ct, confirmed=confirmed, spec=combo,
                       testDeltaSharpe=round(ct['sharpe'] - base_t['sharpe'], 3), testDeltaDd=round(ct['maxdd'] - base_t['maxdd'], 1))

# Correction 3 as an alert: how often it starts and what gold did next, per period.
def div_alert(d, col):
    on = d[col].astype(int)
    starts = d.index[(on == 1) & (on.shift(1).rolling(10, min_periods=1).max().fillna(0) == 0)]
    f = d.loc[starts, 'fwd20'].dropna()
    return dict(starts=int(len(starts)), fwd20=round(100 * f.mean(), 2) if len(f) else None,
                up20=round(100 * (f > 0).mean()) if len(f) else None, base20=round(100 * d['fwd20'].mean(), 2))
res['divergenceAlert'] = dict(design=div_alert(des, 'divFD'), test=div_alert(tst, 'divFD'))

json.dump(res, open(os.path.join(HERE, 'split.json'), 'w'), indent=1, default=float)
print(f"current      design {base_d}\n             test   {base_t}")
for k, c in res['candidates'].items():
    print(f"{k:<4} {c['label']:<36} design dSharpe {c['designDeltaSharpe']:+.3f} dDd {c['designDeltaDd']:+.1f} -> {'ADOPT' if c['passedDesign'] else 'reject'}"
          f" | test dSharpe {c['testDeltaSharpe']:+.3f} dDd {c['testDeltaDd']:+.1f}")
print('adopted', adopted, '| combined test', ct, 'dSharpe', res['combined']['testDeltaSharpe'], 'dDd', res['combined']['testDeltaDd'], '->', 'CONFIRMED' if confirmed else 'NOT confirmed')
print('divergence alert', res['divergenceAlert'])

# Trial rules for the shadow signal: the recent-years version (C1b + C2 + C3). Chosen AFTER the
# test above, so these numbers are not evidence; the shadow log collects the real evidence.
TRIAL = merge([CANDIDATES['C1b'], CANDIDATES['C2'], CANDIDATES['C3']])
res['trial'] = dict(spec=TRIAL, design=stats(des, positions(des, TRIAL)), test=stats(tst, positions(tst, TRIAL)),
                    all=stats(df, positions(df, TRIAL)), currentAll=stats(df, positions(df, {})))
res['divergenceAlert']['all'] = div_alert(df, 'divFD')
json.dump(res, open(os.path.join(HERE, 'split.json'), 'w'), indent=1, default=float)
print('trial', {k: res['trial'][k] for k in ('design', 'test', 'all', 'currentAll')})
print('divergence alert all', res['divergenceAlert']['all'])

# C5: central-bank buying (12-month total, IMF) in the Flows force. This changes the meter
# itself, so it compares the rebuild WITHOUT it (nocb) against the one WITH it (cb, or full once
# live), both with the live bot rules, by the same rule as C1-C4.
def load_daily(name):
    p = os.path.join(HERE, '.cache', f'daily-{name}.json')
    if not os.path.exists(p):
        return None
    x = pd.DataFrame(json.load(open(p))); x['d'] = pd.to_datetime(x['d']); x = x.set_index('d').sort_index()
    x = x[x.index >= DESIGN[0]]
    x['ret1'] = x['gold'].shift(-1) / x['gold'] - 1; x['fwd20'] = x['gold'].shift(-20) / x['gold'] - 1
    return x
without, with_ = load_daily('nocb'), load_daily('cb') if os.path.exists(os.path.join(HERE, '.cache', 'daily-cb.json')) and not os.path.exists(os.path.join(HERE, '.cache', 'daily-nocb.json')) else load_daily('full')
if without is None:
    without, with_ = df, load_daily('cb')
if with_ is not None:
    cut = lambda x, a, b: x[(x.index >= a) & (x.index <= b)]
    wd, wt, cd_, ct_ = cut(without, *DESIGN), cut(without, *TEST), cut(with_, *DESIGN), cut(with_, *TEST)
    bd, bt = stats(wd, positions(wd, {})), stats(wt, positions(wt, {}))
    sd, st = stats(cd_, positions(cd_, {})), stats(ct_, positions(ct_, {}))
    dS, dD = round(sd['sharpe'] - bd['sharpe'], 3), round(sd['maxdd'] - bd['maxdd'], 1)
    tS, tD = round(st['sharpe'] - bt['sharpe'], 3), round(st['maxdd'] - bt['maxdd'], 1)
    passed = bool(dS >= RULE['designSharpe'] and dD >= RULE['designDd'])
    ic = lambda d: round(float(d['meter'].rank().corr(d['fwd20'].rank())), 3)
    res['cb'] = dict(label='Central-bank buying in the Flows force', without=dict(design=bd, test=bt), design=sd, test=st,
                     designDeltaSharpe=dS, designDeltaDd=dD, testDeltaSharpe=tS, testDeltaDd=tD, passedDesign=passed,
                     confirmed=bool(passed and tS >= RULE['testSharpe'] and tD >= RULE['testDd']),
                     icDesign=dict(without=ic(wd), with_=ic(cd_)), icTest=dict(without=ic(wt), with_=ic(ct_)),
                     meterChangeNow=round(float(with_['meter'].iloc[-1] - without['meter'].iloc[-1]), 1))
    json.dump(res, open(os.path.join(HERE, 'split.json'), 'w'), indent=1, default=float)
    c = res['cb']
    print(f"C5 central banks: design dSharpe {dS:+.3f} dDd {dD:+.1f} -> {'ADOPT' if passed else 'reject'} | test dSharpe {tS:+.3f} dDd {tD:+.1f}"
          f" -> {'CONFIRMED' if c['confirmed'] else 'not confirmed'} | link design {c['icDesign']} test {c['icTest']} | meter now {c['meterChangeNow']:+.1f}")

# ---- Dec 2026 artefact fixes (rule fixed in DECISIONS.md, 15 Dec 2026, before running) ----
# smooth      = 20-day changes on 5-row averages (2y, real yield, dollar, breakeven, GLD)
# bill        = fed_path vs the 3-month T-bill instead of the Fed ceiling (no step on hike days)
# smoothbill  = both;  smoothbill35 = both, 'tightening' entry at 0.35 instead of 0.25
# Pass: Sharpe falls by <= 0.01 and worst dip <= 1 point deeper on BOTH halves, and echo days
# (meter moves >= 3 points while 2y, real yield < 3 bp and dollar < 0.2% on the data date) at least halve.
def _ser(name):
    x = pd.Series({r['d']: r['v'] for r in json.load(open(os.path.join(HERE, '.cache', f'{name}.json')))}); x.index = pd.to_datetime(x.index)
    return x.sort_index()
_y2, _ry, _dx = _ser('fred-DGS2'), _ser('fred-DFII10'), _ser('dxy')
def _move_on_data_date(s, idx, pct=False):
    ch = (s.pct_change() * 100) if pct else s.diff()
    return pd.Series(ch.asof(idx - pd.Timedelta(days=1)).values, index=idx)
def echo_days(d):
    idx = d.index
    quiet = (_move_on_data_date(_y2, idx).abs() < 0.03) & (_move_on_data_date(_ry, idx).abs() < 0.03) & (_move_on_data_date(_dx, idx, True).abs() < 0.2)
    jump = d['meter'].diff().abs() >= 3
    return dict(echo=int((jump & quiet).sum()), bigMoves=int(jump.sum()))
fixes = {}
# Since 15 Dec the live list ('full') IS smoothbill35, so each candidate is rebuilt from explicit tags.
ART = {'smooth': 'smooth_oldpath_old25', 'bill': 'nosmooth_bill_old25', 'smoothbill': 'smoothbill_old25',
       'smoothbill35': 'full', 'smoothbillq': 'smoothbillq'}
base = load_daily('nosmooth_oldpath_old25')
for v, vfile in ART.items():
    x = load_daily(vfile)
    if x is None:
        continue
    r = {}
    for per, (a, b) in (('design', DESIGN), ('test', TEST)):
        bb, xx = cut(base, a, b), cut(x, a, b)
        sb, sx = stats(bb, positions(bb, {})), stats(xx, positions(xx, {}))
        r[per] = dict(sharpe=sx['sharpe'], maxdd=sx['maxdd'], dSharpe=round(sx['sharpe'] - sb['sharpe'], 3), dDd=round(sx['maxdd'] - sb['maxdd'], 1),
                      ic=ic(xx), icBase=ic(bb), tightShare=round(100 * (xx['regime'] == 'tightening').mean(), 1), tightShareBase=round(100 * (bb['regime'] == 'tightening').mean(), 1))
    eb, ex = echo_days(base), echo_days(x)
    r['echo'] = dict(base=eb, fix=ex, cutPct=round(100 * (1 - ex['echo'] / eb['echo']), 0) if eb['echo'] else None)
    r['passes'] = bool(all(r[p]['dSharpe'] >= -0.01 and r[p]['dDd'] >= -1.0 for p in ('design', 'test')) and (r['echo']['cutPct'] or 0) >= 50)
    fixes[v] = r
    print(f"{v:<13} design dS {r['design']['dSharpe']:+.3f} dDd {r['design']['dDd']:+.1f} ic {r['design']['icBase']}->{r['design']['ic']} tight {r['design']['tightShareBase']}->{r['design']['tightShare']}% | "
          f"test dS {r['test']['dSharpe']:+.3f} dDd {r['test']['dDd']:+.1f} ic {r['test']['icBase']}->{r['test']['ic']} | echo {eb['echo']}->{ex['echo']} (big moves {eb['bigMoves']}->{ex['bigMoves']}) -> {'PASS' if r['passes'] else 'fail'}")
res['artefactFixes'] = fixes
# hike-day check: fed_path old (2y - Fed ceiling) vs new (2y - 3m bill) around each hike since 2022
tgt = _ser('fred-DFEDTARU'); bill = _ser('fred-DGS3MO')
steps = tgt.diff(); hikes = steps[(steps > 0) & (steps.index >= '2022-01-01')].index
chk = []
for h in hikes:
    before, on = h - pd.Timedelta(days=1), h
    old_b, old_o = _y2.asof(before) - tgt.asof(before), _y2.asof(on) - tgt.asof(on)
    new_b, new_o = _y2.asof(before) - bill.asof(before), _y2.asof(on) - bill.asof(on)
    chk.append(dict(date=str(h.date()), oldStep=round(old_o - old_b, 2), newStep=round(new_o - new_b, 2)))
res['hikeDayCheck'] = chk
print('hike-day step in fed_path (old vs new):', [(c['date'], c['oldStep'], c['newStep']) for c in chk])
json.dump(res, open(os.path.join(HERE, 'split.json'), 'w'), indent=1, default=float)
