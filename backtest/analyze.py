"""Backtest statistics for the safe-haven meter.

Reads backtest/.cache/daily-<variant>.json (from build.mjs) and writes backtest/results.json:
aggregates only (no raw licensed prices), small enough to embed in docs/backtest.html.

  python3 backtest/analyze.py

Conventions
  - A reading dated D trades at D's 4pm NY close and earns the move to the next close.
  - Forward returns run from D's close: fwd5 = 5 trading days later, etc.
  - Costs: 3 basis points per unit of position change (spread plus commission, CFD or ETF).
  - Placebos keep the time structure: circular shifts for correlations, 20-day block
    shuffles for the trade-read labels. A real edge should beat ~95% of placebos.
"""
import json, math, os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
EVAL_START = '2008-01-01'
YEAR_START, YEAR_END = '2025-12-01', '2026-11-30'      # "the complete year"
COST = 0.0003
RNG = np.random.default_rng(7)
N_PLACEBO = 500

POLICY = {  # config/factors.mjs EA_POLICY
    'bullish': dict(long=1, short=0, lot=1.0),
    'bearish': dict(long=0, short=1, lot=1.0),
    'caution': dict(long=1, short=1, lot=0.5),
    'neutral': dict(long=1, short=1, lot=1.0),
}
ZONES = [(-1, 25, 'Risk-on'), (25, 45, 'Calm'), (45, 60, 'Watchful'), (60, 75, 'Elevated'), (75, 101, 'Safe-haven ON')]


def load(variant):
    df = pd.DataFrame(json.load(open(os.path.join(CACHE, f'daily-{variant}.json'))))
    df['d'] = pd.to_datetime(df['d'])
    df = df.set_index('d').sort_index()
    g = df['gold']
    df['ret1'] = g.shift(-1) / g - 1
    for h in (5, 10, 20):
        df[f'fwd{h}'] = g.shift(-h) / g - 1
    df['zone'] = pd.cut(df['meter'], [z[0] for z in ZONES] + [101], labels=[z[2] for z in ZONES], right=False)
    return df


def r(x, k=2):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), k)


# ---------- strategies ----------
def trend_dir(df):
    return df['trend'].map({'up': 1, 'down': -1}).fillna(0)


def positions(df, bias=None):
    bias = df['bias'] if bias is None else bias
    t = trend_dir(df)
    lot = bias.map(lambda b: POLICY[b]['lot'])
    allow_l = bias.map(lambda b: POLICY[b]['long'])
    allow_s = bias.map(lambda b: POLICY[b]['short'])
    pos = {
        'Buy and hold': pd.Series(1.0, index=df.index),
        'Trend only': t.astype(float),
        'Trend + meter': np.where(t > 0, allow_l * lot, np.where(t < 0, -allow_s * lot, 0.0)),
        'Trend long-only': (t > 0).astype(float),
        'Long-only + meter': np.where(t > 0, allow_l * lot, 0.0),
        'Meter only (long)': np.where(df['meter'] >= 60, 1.0, np.where(df['meter'] < 45, 0.0, 0.5)),
    }
    return {k: pd.Series(np.asarray(v, dtype=float), index=df.index) for k, v in pos.items()}


def pnl(df, pos):
    turn = pos.diff().abs().fillna(pos.abs())
    return (pos * df['ret1'] - COST * turn).dropna()


def stats(daily):
    if len(daily) < 20:
        return None
    eq = (1 + daily).cumprod()
    yrs = len(daily) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    vol = daily.std() * math.sqrt(252)
    dd = (eq / eq.cummax() - 1).min()
    return dict(total=r(100 * (eq.iloc[-1] - 1), 1), cagr=r(100 * cagr, 1), vol=r(100 * vol, 1),
                sharpe=r(daily.mean() / daily.std() * math.sqrt(252) if daily.std() > 0 else 0, 2),
                maxdd=r(100 * dd, 1), calmar=r(cagr / -dd if dd < 0 else None, 2))


def block_shuffle(s, block=20):
    vals = s.to_numpy()
    blocks = [vals[i:i + block] for i in range(0, len(vals), block)]
    order = RNG.permutation(len(blocks))
    return pd.Series(np.concatenate([blocks[i] for i in order])[:len(vals)], index=s.index)


def strategy_table(df):
    out = {}
    for name, pos in positions(df).items():
        st = stats(pnl(df, pos))
        if st:
            st['exposure'] = r(100 * pos.abs().mean(), 0)
            st['tradesPerYear'] = r(pos.diff().abs().sum() / (len(pos) / 252), 1)
        out[name] = st
    return out


def placebo(df):
    """Trend + meter with the trade-read labels block-shuffled: same mix of bullish/bearish/
    caution days, random timing. Answers: does WHEN the meter says it matter?"""
    actual = stats(pnl(df, positions(df)['Trend + meter']))
    sh, dd = [], []
    for _ in range(N_PLACEBO):
        st = stats(pnl(df, positions(df, block_shuffle(df['bias']))['Trend + meter']))
        sh.append(st['sharpe']); dd.append(st['maxdd'])
    sh, dd = np.array(sh), np.array(dd)
    return dict(actualSharpe=actual['sharpe'], placeboSharpeMedian=r(np.median(sh)), placeboSharpeP95=r(np.percentile(sh, 95)),
                beatShare=r(100 * (sh < actual['sharpe']).mean(), 0),
                actualMaxdd=actual['maxdd'], placeboMaxddMedian=r(np.median(dd), 1),
                ddBeatShare=r(100 * (dd < actual['maxdd']).mean(), 0))


# ---------- predictive value ----------
def spearman(a, b):
    m = a.notna() & b.notna()
    if m.sum() < 30:
        return None
    return a[m].rank().corr(b[m].rank())


def ic_with_placebo(x, y, n=N_PLACEBO):
    ic = spearman(x, y)
    if ic is None:
        return dict(ic=None)
    m = x.notna() & y.notna()
    xv, yv = x[m].rank().to_numpy(), y[m].rank().to_numpy()
    L = len(xv)
    null = []
    for _ in range(n):
        k = RNG.integers(min(250, L // 4), L - min(250, L // 4))
        null.append(np.corrcoef(np.roll(xv, k), yv)[0, 1])
    null = np.abs(np.array(null))
    return dict(ic=r(ic, 3), p=r((null >= abs(ic)).mean(), 3), n=int(L))


def by_group(df, col, order=None, h=20):
    base = df[f'fwd{h}'].mean()
    rows = []
    groups = order or [g for g in df[col].dropna().unique()]
    for gname in groups:
        s = df.loc[df[col] == gname, f'fwd{h}'].dropna()
        if len(s) == 0:
            rows.append(dict(group=str(gname), days=0)); continue
        rows.append(dict(group=str(gname), days=int(len(s)), share=r(100 * len(s) / df[f'fwd{h}'].notna().sum(), 0),
                         mean=r(100 * s.mean(), 2), edge=r(100 * (s.mean() - base), 2), up=r(100 * (s > 0).mean(), 0),
                         fwd5=r(100 * df.loc[df[col] == gname, 'fwd5'].mean(), 2)))
    return dict(baseline=r(100 * base, 2), baselineUp=r(100 * (df[f'fwd{h}'].dropna() > 0).mean(), 0), rows=rows)


def gauge_ics(df):
    out = {}
    for g, label in [('meter', 'Meter'), ('fearRaw', 'Fear (before gates)'), ('fear', 'Fear (after gates)'), ('inflation', 'Inflation'),
                     ('headwind', 'Rate and dollar headwind'), ('flows', 'Flows')]:
        out[label] = ic_with_placebo(df[g], df['fwd20'])
    return out


def fear_by_regime(df):
    out = {}
    for reg in ('tightening', 'neutral', 'easing'):
        sub = df[df['regime'] == reg]
        out[reg] = dict(days=int(len(sub)), share=r(100 * len(sub) / len(df), 0),
                        fearIC=r(spearman(sub['fearRaw'], sub['fwd20']), 3),
                        inflIC=r(spearman(sub['inflation'], sub['fwd20']), 3),
                        goldFwd20=r(100 * sub['fwd20'].mean(), 2))
    return out


# ---------- alerts ----------
ALERT_LABEL = {
    'war_threats': 'War threats spike', 'war_acts': 'War acts spike', 'oil': 'Oil +8% in 5 days', 'vix': 'VIX above 30',
    'hawkish': '2y yield +25bp in 10 days', 'realyield': 'Real yield +20bp in 10 days', 'usd': 'Dollar +2% in 10 days',
    'recession': 'Sahm recession signal', 'liquidity': 'Credit stress', 'tug': 'Tug-of-war', 'divergence': 'Divergence',
}


def alert_outcomes(df, gap=10):
    base5, base20 = df['fwd5'].mean(), df['fwd20'].mean()
    al = df['alerts'].fillna('').str.split()
    out = []
    for key, label in ALERT_LABEL.items():
        on = al.map(lambda xs: key in xs).astype(int)
        # a start = on today and off for the previous `gap` trading days
        prior = on.shift(1).rolling(gap, min_periods=1).max().fillna(0)
        starts = df.index[(on == 1) & (prior == 0)]
        f5 = df.loc[starts, 'fwd5'].dropna(); f20 = df.loc[starts, 'fwd20'].dropna()
        out.append(dict(key=key, label=label, starts=int(len(starts)), daysOn=int(on.sum()),
                        fwd5=r(100 * f5.mean(), 2) if len(f5) else None, fwd20=r(100 * f20.mean(), 2) if len(f20) else None,
                        up20=r(100 * (f20 > 0).mean(), 0) if len(f20) else None,
                        edge20=r(100 * (f20.mean() - base20), 2) if len(f20) else None,
                        last=str(starts[-1].date()) if len(starts) else None))
    return dict(base5=r(100 * base5, 2), base20=r(100 * base20, 2), rows=out)


# ---------- main ----------
full = load('full')
ev = full[full.index >= EVAL_START]
yr = full[(full.index >= YEAR_START) & (full.index <= YEAR_END)]

res = dict(generated=pd.Timestamp.now(tz='UTC').strftime('%Y-%m-%d'), evalStart=str(ev.index[0].date()), evalEnd=str(ev.index[-1].date()),
           yearStart=str(yr.index[0].date()), yearEnd=str(yr.index[-1].date()), cost=COST, placebos=N_PLACEBO,
           tradingDays=int(len(ev)), yearDays=int(len(yr)))

zone_order = [z[2] for z in ZONES]
bias_order = ['bullish', 'neutral', 'caution', 'bearish']
res['zones'] = dict(all=by_group(ev, 'zone', zone_order), year=by_group(yr, 'zone', zone_order))
res['bias'] = dict(all=by_group(ev, 'bias', bias_order), year=by_group(yr, 'bias', bias_order))
res['regime'] = dict(all=by_group(ev, 'regime', ['tightening', 'neutral', 'easing']), year=by_group(yr, 'regime', ['tightening', 'neutral', 'easing']))
res['ic'] = dict(all=gauge_ics(ev), year=gauge_ics(yr))
res['icByYear'] = {str(y): r(spearman(g['meter'], g['fwd20']), 3) for y, g in ev.groupby(ev.index.year)}
res['fearByRegime'] = dict(all=fear_by_regime(ev), year=fear_by_regime(yr))

res['strategies'] = dict(all=strategy_table(ev), year=strategy_table(yr))
res['placebo'] = dict(all=placebo(ev), year=placebo(yr))
per_year = {}
for y, g in ev.groupby(ev.index.year):
    t = strategy_table(g)
    per_year[str(y)] = {k: dict(ret=v['total'], dd=v['maxdd'], sharpe=v['sharpe']) for k, v in t.items() if v}
res['byYear'] = per_year

# gate ablations (same days)
abl = {}
for v in ('full', 'noFed', 'noLiq', 'none'):
    d = load(v); d = d[d.index >= EVAL_START]
    dy = d[(d.index >= YEAR_START) & (d.index <= YEAR_END)]
    abl[v] = dict(all=dict(ic=r(spearman(d['meter'], d['fwd20']), 3), **{k: stats(pnl(d, positions(d)['Trend + meter']))[k] for k in ('sharpe', 'maxdd', 'cagr')}),
                  year=dict(ic=r(spearman(dy['meter'], dy['fwd20']), 3), **{k: stats(pnl(dy, positions(dy)['Trend + meter']))[k] for k in ('sharpe', 'maxdd', 'cagr')}))
res['ablation'] = abl
nog = load('none'); nog = nog[nog.index >= EVAL_START]
res['fearByRegimeNoGates'] = fear_by_regime(nog)

# real ICE spread vs the Baa stand-in, where both exist
hy = load('hy')
both = full.join(hy[['meter', 'bias', 'stressed']], rsuffix='_hy', how='inner')
both = both[both['credit'].notna() & (both.index >= '2024-01-01')]
res['creditCheck'] = dict(start=str(both.index[0].date()), days=int(len(both)), meterCorr=r(both['meter'].corr(both['meter_hy']), 3),
                          sameBias=r(100 * (both['bias'] == both['bias_hy']).mean(), 0),
                          stressDaysBaa=int(both['stressed'].sum()), stressDaysHy=int(both['stressed_hy'].sum()))

res['alerts'] = dict(all=alert_outcomes(ev), year=alert_outcomes(yr))

# time shares in the year
res['yearMix'] = dict(bias={b: r(100 * (yr['bias'] == b).mean(), 0) for b in bias_order},
                      regime={k: r(100 * (yr['regime'] == k).mean(), 0) for k in ('tightening', 'neutral', 'easing')})


# ---------- positioning: what followed each level of COMEX and ETF positioning ----------
def _series(name):
    x = pd.Series({r['d']: r['v'] for r in json.load(open(os.path.join(CACHE, f'{name}.json')))}); x.index = pd.to_datetime(x.index)
    return x.sort_index()


def positioning_stats():
    g = _series('gold')
    def fwd(dates, h, shift_days=0):
        out = []
        for d in dates:
            i = g.index.searchsorted(d + pd.Timedelta(days=shift_days))
            if i + h < len(g): out.append(g.iloc[i + h] / g.iloc[i] - 1)
        return np.array(out)
    def rows(rank, bands, shift_days):
        out = []
        for lo, hi, key, label in bands:
            sel = rank[(rank >= lo) & (rank < hi)].index
            a, b = fwd(sel, 20, shift_days), fwd(sel, 60, shift_days)
            out.append(dict(key=key, label=label, n=int(len(a)), fwd20=r(100 * a.mean(), 2), up20=r(100 * (a > 0).mean(), 0),
                            fwd60=r(100 * b.mean(), 2), up60=r(100 * (b > 0).mean(), 0)))
        a, b = fwd(rank.index, 20, shift_days), fwd(rank.index, 60, shift_days)
        return dict(rows=out, base=dict(n=int(len(a)), fwd20=r(100 * a.mean(), 2), up20=r(100 * (a > 0).mean(), 0), fwd60=r(100 * b.mean(), 2), up60=r(100 * (b > 0).mean(), 0)))
    rk = lambda x, w, m: x.rolling(w, min_periods=m).apply(lambda v: (v[:-1] < v[-1]).mean() * 100, raw=True).dropna()
    cot = rk(_series('cot-gold'), 156, 104); cot = cot[cot.index >= EVAL_START]
    t = _series('gld-tonnes'); gld = rk((t / t.shift(20) - 1).dropna(), 504, 250); gld = gld[gld.index >= EVAL_START]
    COT = [(0, 10, 'washed_out', 'Washed out (very short)'), (10, 30, 'short', 'Short'), (30, 70, 'neutral', 'Neutral'), (70, 90, 'long', 'Long'), (90, 101, 'crowded', 'Crowded long')]
    GLD = [(0, 10, 'big_out', 'Big outflows'), (10, 30, 'out', 'Outflows'), (30, 70, 'steady', 'Steady'), (70, 90, 'in', 'Inflows'), (90, 101, 'big_in', 'Big inflows')]
    # price + open interest reading of each weekly COMEX report (thresholds as src/comex.mjs)
    oi_rows = json.load(open(os.path.join(CACHE, 'cot-detail.json')))['rows']
    oi = pd.Series({r['d']: r['oi'] for r in oi_rows}); oi.index = pd.to_datetime(oi.index); oi = oi.sort_index()
    gw = g.reindex(oi.index, method='ffill')
    gch, och = (gw / gw.shift(1) - 1) * 100, (oi / oi.shift(1) - 1) * 100
    def reading(gc, oc):
        if gc >= 0.5 and oc >= 1.5: return 'new_buying'
        if gc >= 0.5 and oc <= -1.5: return 'short_covering'
        if gc <= -0.5 and oc >= 1.5: return 'new_selling'
        if gc <= -0.5 and oc <= -1.5: return 'liquidation'
        return 'quiet'
    rd = pd.Series({d: reading(gch[d], och[d]) for d in oi.index[1:] if pd.notna(gch[d]) and pd.notna(och[d])})
    rd = rd[rd.index >= EVAL_START]
    code = rd.map({'new_buying': 0, 'short_covering': 1, 'new_selling': 2, 'liquidation': 3, 'quiet': 4}).astype(float)
    OI = [(0, 0.5, 'new_buying', 'New buying'), (1, 1.5, 'short_covering', 'Short covering'), (2, 2.5, 'new_selling', 'New selling'),
          (3, 3.5, 'liquidation', 'Longs selling out'), (4, 4.5, 'quiet', 'Little change')]
    return dict(cot=rows(cot, COT, 3), gld=rows(gld, GLD, 0), oi=rows(code, OI, 3), note='COT ranked against the last 3 years of weekly reports (counted from publication, 3 days after the Tuesday data); GLD 20-day change ranked against 2 years.')


res['positioning'] = positioning_stats()


# ---------- chart series ----------
def equity(df, names):
    pos = positions(df)
    out = {}
    for n in names:
        out[n] = (1 + pnl(df, pos[n])).cumprod()
    return pd.DataFrame(out)


eq_all = equity(ev, ['Buy and hold', 'Trend only', 'Trend + meter', 'Long-only + meter'])
wk = eq_all.resample('W-FRI').last().dropna()
res['chartAll'] = dict(d=[x.strftime('%Y-%m-%d') for x in wk.index], **{k: [r(v, 3) for v in wk[k]] for k in wk.columns})

eq_y = equity(yr, ['Buy and hold', 'Trend only', 'Trend + meter', 'Long-only + meter'])
yd = yr.loc[eq_y.index]
res['chartYear'] = dict(d=[x.strftime('%Y-%m-%d') for x in eq_y.index],
                        gold=[r(v / yr['gold'].iloc[0] * 100, 1) for v in yd['gold']],
                        meter=[r(v, 1) for v in yd['meter']], bias=list(yd['bias']), regime=[x[0] for x in yd['regime']],
                        **{k: [r(100 * v, 1) for v in eq_y[k]] for k in eq_y.columns})

# biggest moves of the year and what the meter said the day before they started
yr_m = yr.copy()
res['monthly'] = []
for m, g in yr_m.groupby(yr_m.index.to_period('M')):
    res['monthly'].append(dict(m=str(m), gold=r(100 * (g['gold'].iloc[-1] / g['gold'].iloc[0] - 1), 1),
                               meter=r(g['meter'].mean(), 0), bias=g['bias'].mode().iloc[0],
                               regime=g['regime'].mode().iloc[0], alerts=sorted({a for xs in g['alerts'].fillna('').str.split() for a in xs})))

json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)
print(json.dumps({k: res[k] for k in ('evalStart', 'evalEnd', 'yearStart', 'yearEnd', 'tradingDays', 'yearDays')}, indent=0))

# split test of the corrections (backtest/split.py), shown on the report
sp = os.path.join(HERE, 'split.json')
if os.path.exists(sp):
    res['split'] = json.load(open(sp))
    json.dump(res, open(os.path.join(HERE, 'results.json'), 'w'), indent=1)

# ---------- report page ----------
tpl = open(os.path.join(HERE, 'report.html'), encoding='utf-8').read()
page = tpl.replace('__RESULTS__', json.dumps(res, separators=(',', ':')))
open(os.path.join(HERE, '..', 'docs', 'backtest.html'), 'w', encoding='utf-8').write(page)
print('wrote docs/backtest.html', len(page) // 1024, 'KB')
