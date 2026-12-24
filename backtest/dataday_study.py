"""Does "bad inflation news that the market ignores" lead to a gold rise? (user's question, 25 Dec 2026)

Rules fixed before looking at any result:
  events    CPI and PCE release days since Aug 2013
  expected  Cleveland Fed nowcast of the core monthly rate, last value before the release day (free, real-time)
  actual    first published core monthly rate (same file)
  hot       actual - expected >= +0.05 points;  cool: <= -0.05
  ignored   on the day the 10y yield rose < 3 bp AND the dollar index rose < 0.2%;  confirmed: otherwise
  measured  gold (GC=F daily close) from the release day's close to +1, +5 and +20 trading days
  main test hot + ignored, 5 days, against all days in the period; must hold in both halves to count
Run: python3 backtest/dataday_study.py   (needs numpy)
"""
import json, re, sys, urllib.parse, urllib.request
from datetime import datetime, date
from zoneinfo import ZoneInfo
import numpy as np

def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (safe-haven-meter)'}), timeout=60))
def daily(s):
    r = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?interval=1d&period1=1340000000&period2=1900000000')['chart']['result'][0]
    return {datetime.fromtimestamp(t, ZoneInfo('America/New_York')).date(): c for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}
gold, dxy, y10 = daily('GC=F'), daily('DX-Y.NYB'), daily('^TNX')
days = sorted(set(gold) & set(dxy) & set(y10)); ix = {d: i for i, d in enumerate(days)}
G, D, Y = (np.array([s[d] for d in days]) for s in (gold, dxy, y10))

ev = {}
for m in get('https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en'):
    y, mo = map(int, m['chart']['subcaption'].split('-'))
    S = {s['seriesname']: [(re.search(r'\{br\}(\d\d)/(\d\d)', p['tooltext']), float(p['value'])) for p in s['data'] if p.get('value')] for s in m['dataset']}
    dt = lambda g: date(y + (int(g[1]) < mo), int(g[1]), int(g[2]))
    for k in ('CPI', 'PCE'):
        a = [(dt(g), v) for g, v in S.get(f'Actual Core {k} Inflation', []) if g]; n = [(dt(g), v) for g, v in S.get(f'Core {k} Inflation', []) if g]
        if not a: continue
        rel, act = a[0]; prior = [v for d, v in n if d < rel]
        if prior: ev[(rel, k)] = act - prior[-1]
rows = []
for (rel, k), sur in sorted(ev.items()):
    i = ix.get(rel)
    if i is None or i < 1: continue
    f = {h: (G[i + h] / G[i] - 1) * 100 if i + h < len(G) else None for h in (1, 5, 20)}
    rows.append(dict(d=rel, k=k, sur=sur, dy=(Y[i] - Y[i - 1]) * 100, dd=(D[i] / D[i - 1] - 1) * 100, g0=(G[i] / G[i - 1] - 1) * 100, f=f))
start = ix[rows[0]['d']]; mid = rows[len(rows) // 2]['d']
hot = lambda r: r['sur'] >= .05
ign = lambda r: r['dy'] < 3 and r['dd'] < .2
rng = np.random.default_rng(7)
def base(h, a=None, b=None):
    I = [i for i in range(start, len(G) - h) if (a is None or days[i] >= a) and (b is None or days[i] < b)]
    return (G[[i + h for i in I]] / G[I] - 1) * 100
def line(name, sel, a=None, b=None):
    R = [r for r in rows if sel(r) and (a is None or r['d'] >= a) and (b is None or r['d'] < b)]; out = [f'{name:<34} n={len(R):>3}']; res = {'n': len(R)}
    for h in (1, 5, 20):
        x = np.array([r['f'][h] for r in R if r['f'][h] is not None]); B = base(h, a, b)
        if len(x) < 5: out.append(f'{h}d: too few'); continue
        ex = x.mean() - B.mean(); sims = rng.choice(B, (20000, len(x))).mean(1) - B.mean(); p = float((np.abs(sims) >= abs(ex)).mean())
        out.append(f'{h}d {x.mean():+.2f}% (any {B.mean():+.2f}) up {100 * (x > 0).mean():.0f}% (any {100 * (B > 0).mean():.0f}) p={p:.2f}')
        res[h] = dict(mean=round(x.mean(), 2), any=round(B.mean(), 2), up=round(100 * (x > 0).mean()), anyUp=round(100 * (B > 0).mean()), p=round(p, 2), n=len(x))
    print(' | '.join(out)); return res
out = {'from': str(rows[0]['d']), 'to': str(rows[-1]['d']), 'events': len(rows), 'split': str(mid)}
print(out)
print('MAIN'); out['hot_ignored'] = line('hot + ignored', lambda r: hot(r) and ign(r))
out['hot_ignored_h1'] = line('  first half', lambda r: hot(r) and ign(r), None, mid); out['hot_ignored_h2'] = line('  second half', lambda r: hot(r) and ign(r), mid, None)
print('FOR COMPARISON'); out['hot_confirmed'] = line('hot + confirmed', lambda r: hot(r) and not ign(r))
line('  first half', lambda r: hot(r) and not ign(r), None, mid); line('  second half', lambda r: hot(r) and not ign(r), mid, None)
out['hot_gold_up'] = line('hot, gold itself rose that day', lambda r: hot(r) and r['g0'] > 0); line('  first half', lambda r: hot(r) and r['g0'] > 0, None, mid); line('  second half', lambda r: hot(r) and r['g0'] > 0, mid, None)
out['hot_gold_down'] = line('hot, gold fell that day', lambda r: hot(r) and r['g0'] <= 0)
out['hot_all'] = line('all hot', hot); out['cool'] = line('all cool', lambda r: r['sur'] <= -.05); out['all'] = line('all releases', lambda r: True)
sig = lambda s: {k: round(float(np.mean([r[k] for r in rows if s(r)])), 2) for k in ('g0', 'dy', 'dd')}
out['same_day'] = {'hot': sig(hot), 'cool': sig(lambda r: r['sur'] <= -.05)}
H = [r for r in rows if hot(r)]; out['share_gold_up_on_hot'] = round(100 * np.mean([r['g0'] > 0 for r in H])); out['share_ignored'] = round(100 * np.mean([ign(r) for r in H]))
print('SAME DAY', out['same_day'], 'gold up on hot days %', out['share_gold_up_on_hot'], 'ignored %', out['share_ignored'])
print('last', [(str(r['d']), r['k'], round(r['sur'], 3), round(r['dy'], 1), round(r['dd'], 2), round(r['g0'], 2)) for r in rows[-4:]])
json.dump(out, open('backtest/dataday_study.json', 'w'), indent=1)
