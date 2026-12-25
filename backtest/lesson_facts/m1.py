from base import *
def hr(f):
    r=json.load(open(f'h_{f}.json'))['chart']['result'][0]; q=r['indicators']['quote'][0]
    return {dt.datetime.fromtimestamp(t,NY):(o,h,l,c) for t,o,h,l,c in zip(r['timestamp'],q['open'],q['high'],q['low'],q['close']) if o and c}
HG,HS=hr('GC=F'),hr('SI=F'); print('hourly',min(HG),max(HG))
def bar(B,d,h): return B.get(dt.datetime(d.year,d.month,d.day,h,tzinfo=NY))
rng=lambda x:(x[1]-x[2])/x[0]*100
start=min(HG).date(); v={k:[d for d in vint(s) if d>=start] for k,s in dict(PPI='PPIFIS',Retail='RSAFS',Jobs='PAYEMS',CPI='CPIAUCSL',PCE='PCEPI',GDP='GDPC1',Claims='ICSA').items()}
big=set(v['Jobs'])|set(v['CPI'])|set(v['PCE'])|set(v['GDP'])
D=sorted({t.date() for t in HG})
base=[d for d in D if d.weekday()<5 and d not in big|set(v['PPI'])|set(v['Retail'])|set(v['Claims'])]
b=[rng(x) for d in base if (x:=bar(HG,d,8))]; bs=[rng(x) for d in base if (x:=bar(HS,d,8))]
print('normal 8h',len(b),round(st.median(b),2),round(st.median(bs),2))
for k,L in v.items():
    for tag,LL in(('all',L),('alone',[d for d in L if d not in set().union(*[set(v[j]) for j in('Jobs','CPI','PCE','GDP','PPI','Retail') if j!=k])])):
        a=[rng(x) for d in LL if (x:=bar(HG,d,8))]; s=[rng(x) for d in LL if (x:=bar(HS,d,8))]
        if a: print(k,tag,len(a),'gold',round(st.median(a),2),'x',round(st.median(a)/st.median(b),2),'silver',round(st.median(s),2),'x',round(st.median(s)/st.median(bs),2))
print({k:[str(x) for x in L[-5:]] for k,L in v.items()})
for d,h0,h1 in((dt.date(2026,12,4),7,17),(dt.date(2026,12,9),12,17),(dt.date(2026,12,10),7,17),(dt.date(2026,12,15),7,16)):
    print(d,[(h,round(bar(HG,d,h)[0],1),round(bar(HG,d,h)[3],1),round(bar(HS,d,h)[3],2)) for h in range(h0,h1) if bar(HG,d,h) and bar(HS,d,h)])
