"""How much do gold and silver move when each US number comes out? (25 Dec 2026, for the "Thangam paadam" lesson series)

Part 1, daily: average absolute day move of GLD and SLV on release days since 2013 (ETFs close at 4 PM New York, so the 2 PM Fed decision counts).
Part 2, first hour: high-low range of gold and silver futures in the hour of the release, against the same hour on days without a big release
(Yahoo hourly data, about the last 2.5 years; the middle value, because single odd ticks change an average from one download to the next). Dates: CPI and PCE from the Cleveland Fed file, Fed from federalreserve.gov, jobs from the BLS rule
(shutdown months corrected or left out), ISM = 1st and 3rd trading day. Describes the past; not a forecast, not part of the meter's score.
Run: python3 backtest/release_moves.py   (standard library only; saves release_moves.json)
"""
import json,re,urllib.request,urllib.parse,datetime as dt
from zoneinfo import ZoneInfo
import statistics as st
NY=ZoneInfo('America/New_York'); H={'User-Agent':'Mozilla/5.0'}
get=lambda u:urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
def daily(s):
    r=json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?interval=1d&period1=1356998400&period2=1900000000'))['chart']['result'][0]
    return {dt.datetime.fromtimestamp(t,NY).date():c for t,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']) if c}
P={s:daily(s) for s in('GLD','SLV','DX-Y.NYB','^TNX')}
D=sorted(set(P['GLD'])&set(P['SLV'])); R={s:{D[i]:(P[s][D[i]]/P[s][D[i-1]]-1)*100 for i in range(1,len(D))} for s in('GLD','SLV')}
E={}
d=json.loads(get('https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en')); 
for k in('CPI','PCE'): E[k]=set()
for m in d:
    y,mo=map(int,m['chart']['subcaption'].split('-'))
    for s in m['dataset']:
        for k in('CPI','PCE'):
            if s['seriesname']==f'Actual Core {k} Inflation':
                p=[q for q in s['data'] if q.get('value')]
                if p:
                    g=re.search(r'\{br\}(\d\d)/(\d\d)',p[0]['tooltext']); E[k].add(dt.date(y+(int(g[1])<mo),int(g[1]),int(g[2])))
# jobs report: BLS rule = third Friday after the week (Sun-Sat) that holds the 12th of the month before; holiday Friday -> day before
E['Jobs']=set()
for y in range(2013,2027):
    for mo in range(1,13):
        t=dt.date(y,mo,12); sat=t+dt.timedelta((5-t.weekday())%7); f=sat+dt.timedelta(6+14)
        if (f.month, f.day) == (1, 1): f += dt.timedelta(7)          # BLS moves it a week
        if f not in R['GLD'] and f-dt.timedelta(1) in R['GLD']: f-=dt.timedelta(1)
        if (y,mo) in((2013,9),(2013,10),(2025,9),(2025,10),(2025,11),(2025,12)): continue   # shutdown months: dates moved
        E['Jobs'].add(f)
E['Fed']=set(); M={m:i for i,m in enumerate('January February March April May June July August September October November December'.split(),1)}
for y in range(2013,2021):
    h=get(f'https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm').decode()
    for a in re.findall(r'(\w+)(?:/(\w+))? (\d+)-?(\d+)? Meeting - '+str(y),h):
        mo=M.get(a[1] or a[0]) or M.get(next((k for k in M if k.startswith((a[1] or a[0])[:3])),''))
        if mo: E['Fed'].add(dt.date(y,mo,int(a[3] or a[2])))
h=get('https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm').decode()
for g in re.findall(r'monetary(\d{8})a\.htm',h): E['Fed'].add(dt.datetime.strptime(g,'%Y%m%d').date())
bd=sorted(R['GLD']); months={}
for x in bd: months.setdefault((x.year,x.month),[]).append(x)
E['ISM factory']={v[0] for v in months.values()}; E['ISM services']={v[2] for v in months.values() if len(v)>3}
big=set().union(*[E[k] for k in('CPI','PCE','Jobs','Fed')])
E['Jobless claims only']={x for x in bd if x.weekday()==3 and x not in big|E['ISM factory']|E['ISM services']}
E['Normal days']={x for x in bd if x not in big|E['ISM factory']|E['ISM services'] and x.weekday()!=3}
out={}
for k,v in E.items():
    v=[x for x in v if x in R['GLD']]; g=[abs(R['GLD'][x]) for x in v]; s=[abs(R['SLV'][x]) for x in v]
    g2=[abs(R['GLD'][x]) for x in v if x.year>=2020]; b=lambda q:round(sum(1 for z in q if z>=1)/len(q)*100)
    out[k]=dict(n=len(v),gold=round(st.mean(g),2),silver=round(st.mean(s),2),gold_since2020=round(st.mean(g2),2),days_over_1pct=b(g),same_dir=round(sum(1 for x in v if R['GLD'][x]*R['SLV'][x]>0)/len(v)*100))
    print(k,out[k],min(v),max(v))
print(sorted(E['Fed'])[-9:],len(E['Fed'])); print(sorted(E['Jobs'])[-8:])
import math
def corr(a,b):
    k=[x for x in a if x in b]; A=[a[x] for x in k];B=[b[x] for x in k]; return round(st.correlation(A,B),2),len(k)
dd=lambda s,mode:{D[i]:((P[s][D[i]]/P[s][D[i-1]]-1)*100 if mode else P[s][D[i]]-P[s][D[i-1]]) for i in range(1,len(D)) if D[i] in P[s] and D[i-1] in P[s]}
print('gold vs dollar',corr(R['GLD'],dd('DX-Y.NYB',1)),'gold vs 10y',corr(R['GLD'],dd('^TNX',0)),'gold vs silver',corr(R['GLD'],R['SLV']),'silver vs dollar',corr(R['SLV'],dd('DX-Y.NYB',1)))
print('avg abs all: gold',round(st.mean(abs(v) for v in R['GLD'].values()),2),'silver',round(st.mean(abs(v) for v in R['SLV'].values()),2))
def hourly(s):
    r=json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?interval=1h&range=730d'))['chart']['result'][0]; q=r['indicators']['quote'][0]
    return {dt.datetime.fromtimestamp(t,NY):(o,h,l,c) for t,o,h,l,c in zip(r['timestamp'],q['open'],q['high'],q['low'],q['close']) if o and c}
G,S=hourly('GC=F'),hourly('SI=F'); print('hours',len(G),min(G).date(),max(G).date())
def bar(B,d,h):
    x=B.get(dt.datetime(d.year,d.month,d.day,h,tzinfo=NY)); return (abs(x[3]/x[0]-1)*100,(x[1]-x[2])/x[0]*100) if x else None
E['Jobs']|={dt.date(2025,11,20),dt.date(2025,12,16),dt.date(2026,1,9)}; E['Jobs'].discard(dt.date(2026,2,6))
known=set().union(*[E[k] for k in('CPI','PCE','Jobs','Fed')])
H1={}
def show(name,days,h):
    g=[b for d in days if (b:=bar(G,d,h))]; s=[b for d in days if (b:=bar(S,d,h))]
    if g: print(f'{name:22} n={len(g):3} hour {h}:00 NY  gold move {st.mean(x[0] for x in g):.2f}% range {st.median(x[1] for x in g):.2f}%  silver move {st.mean(x[0] for x in s):.2f}% range {st.median(x[1] for x in s):.2f}%'); H1[name]=dict(n=len(g),hour=h,gold=round(st.median(x[1] for x in g),2),silver=round(st.median(x[1] for x in s),2))
hol=[d for d in bd if d>=min(G).date()]
for k in('CPI','PCE','Jobs'): show(k,[d for d in hol if d in E[k]],8)
show('Jobless claims only',[d for d in hol if d in E['Jobless claims only']],8); show('No release (Mon)',[d for d in hol if d.weekday()==0 and d not in known],8)
show('Fed decision',[d for d in hol if d in E['Fed']],14); show('Normal days 14h',[d for d in hol if d not in known],14)
show('ISM factory',[d for d in hol if d in E['ISM factory']],10); show('ISM services',[d for d in hol if d in E['ISM services']],10); show('Normal days 10h',[d for d in hol if d not in E['ISM factory']|E['ISM services']|known],10)

N={8:'No release (Mon)',10:'Normal days 10h',14:'Normal days 14h'}
for k,v in H1.items(): v['timesNormal']=round(v['gold']/H1[N[v['hour']]]['gold'],1); v['timesNormalSilver']=round(v['silver']/H1[N[v['hour']]]['silver'],1)
print({k:(v['gold'],v['timesNormal'],v['timesNormalSilver']) for k,v in H1.items()})
import os
json.dump(dict(daily=out,firstHourRange=H1),open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'release_moves.json'),'w'),indent=1)
