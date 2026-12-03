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
