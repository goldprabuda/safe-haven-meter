from base import *
from m2 import X,RX,R,RS,near,fr,seg,TN
import random
print('\n=====M3')
# festivals: (Akshaya Tritiya, Dhanteras) dates
AT='2005-05-11 2006-04-30 2007-04-19 2008-05-07 2009-04-27 2010-05-16 2011-05-06 2012-04-24 2013-05-13 2014-05-02 2015-04-21 2016-05-09 2017-04-28 2018-04-18 2019-05-07 2020-04-26 2021-05-14 2022-05-03 2023-04-22 2024-05-10 2025-04-30 2026-04-19'.split()
DH='2005-10-30 2006-10-19 2007-11-07 2008-10-26 2009-10-15 2010-11-03 2011-10-24 2012-11-11 2013-11-01 2014-10-21 2015-11-09 2016-10-28 2017-10-17 2018-11-05 2019-10-25 2020-11-13 2021-11-02 2022-10-22 2023-11-10 2024-10-29 2025-10-18 2026-11-06'.split()
ds=sorted(X)
def ch(a,b):
    x,y=near(X,a),near(X,b)
    return (y[0]/x[0]-1)*100 if x and y else None
allw=[ch(d,d+dt.timedelta(30)) for d in ds if dt.date(2005,1,1)<=d<=dt.date(2026,11,20)]; allw=[v for v in allw if v is not None]
print('any 30 days: rose',round(100*sum(v>0 for v in allw)/len(allw)),'median',round(st.median(allw),2),'mean',round(st.mean(allw),2))
for n,L in(('Akshaya',AT),('Dhanteras',DH)):
    L=[dt.date.fromisoformat(x) for x in L]
    b=[ch(d-dt.timedelta(30),d) for d in L]; a=[ch(d,d+dt.timedelta(30)) for d in L if d+dt.timedelta(30)<=max(ds)]
    print(n,'30d before: rose',sum(v>0 for v in b),'of',len(b),'median',round(st.median(b),2),'mean',round(st.mean(b),2),'| 30d after rose',sum(v>0 for v in a),'of',len(a),'median',round(st.median(a),2)); 
    y=[ch(L[i],L[i+1]) for i in range(len(L)-1)]; print('  year to year: rose',sum(v>0 for v in y),'of',len(y),[round(v) for v in y])
# month of year
mm={m:[] for m in range(1,13)}; 
e={}
for d in ds: e[(d.year,d.month)]=X[d]
k=sorted(e)
for i in range(1,len(k)): mm[k[i][1]].append((e[k[i]]/e[k[i-1]]-1)*100)
print({m:(round(st.mean(v),1),f'{sum(x>0 for x in v)}/{len(v)}') for m,v in mm.items()})
# duty day May 2026
print('duty', [(str(d),round(G[d]),round(X[d]/31.1035*1),round(RX.get(d,0),2)) for d in ds if dt.date(2026,5,8)<=d<=dt.date(2026,5,18)])
# PPI -> CPI
p,c=fr('PPIFIS'),fr('CPIAUCSL'); yo=lambda S:{d:(S[d]/S[d.replace(year=d.year-1)]-1)*100 for d in S if d.replace(year=d.year-1) in S}
py,cy=yo(p),yo(c); ks=sorted(set(py)&set(cy)); pr=lambda d:(d.replace(year=d.year-1,month=12) if d.month==1 else d.replace(month=d.month-1))
z=[(py[d]-py[pr(d)],cy[d]-cy[pr(d)]) for d in ks if pr(d) in py and pr(d) in cy and abs(py[d]-py[pr(d)])>=.1 and abs(cy[d]-cy[pr(d)])>=.05]; print('PPI/CPI same direction',len(z),round(100*sum(a*b>0 for a,b in z)/len(z)),'corr levels',round(st.correlation([py[d] for d in ks],[cy[d] for d in ks]),2)); print('PPI yoy',[(str(d)[:7],round(py[d],1)) for d in sorted(py)[-5:]],'CPI yoy',[(str(d)[:7],round(cy[d],1)) for d in sorted(cy)[-5:]])
print('peak PPI',max((round(v,1),str(d)) for d,v in py.items()),'peak CPI since 2010',max((round(v,1),str(d)) for d,v in cy.items() if d.year>=2010))
# claims
ic=fr('ICSA'); print('claims',[(str(d),int(ic[d])) for d in sorted(ic) if dt.date(2020,2,29)<=d<=dt.date(2020,4,11)],'latest',[(str(d),int(ic[d])) for d in sorted(ic)[-5:]]); print('claims 2007-2009 yearly avg',{y:int(st.mean(v for d,v in ic.items() if d.year==y)/1000) for y in(2006,2007,2008,2009,2010,2019,2024,2025,2026)})
j=fr('PAYEMS'); u=fr('UNRATE'); ks=sorted(j); print('payroll chg',[(str(ks[i])[:7],int(j[ks[i]]-j[ks[i-1]]),u.get(ks[i])) for i in range(len(ks)-6,len(ks))])
rs=fr('RSAFS'); ks=sorted(rs); print('retail mom',[(str(ks[i])[:7],round((rs[ks[i]]/rs[ks[i-1]]-1)*100,1)) for i in range(len(ks)-6,len(ks))]); g=fr('A191RL1Q225SBEA'); print('gdp',[(str(d)[:7],g[d]) for d in sorted(g)[-8:]]); dbt=fr('GFDEBTN'); print('debt',[(str(d)[:7],round(dbt[d]/1e6,2)) for d in sorted(dbt)[-3:]],{y:round(dbt[dt.date(y,1,1)]/1e6,1) for y in(2000,2010,2020,2024)})
# GDP weak quarters vs gold and silver
q=[]
for d in sorted(g):
    if d<dt.date(2003,1,1): continue
    e2=dt.date(d.year+(d.month>9),(d.month+2)%12+1,1)
    if e2>max(G): continue
    q.append((g[d],(near(G,e2)[0]/near(G,d)[0]-1)*100,(near(SI,e2)[0]/near(SI,d)[0]-1)*100,str(d)[:7]))
for n,f in(('shrinking',lambda v:v<0),('0-2',lambda v:0<=v<2),('2-3.5',lambda v:2<=v<3.5),('>3.5',lambda v:v>=3.5)): a=[t for t in q if f(t[0])]; print('GDP',n,len(a),'gold median',round(st.median(t[1] for t in a),1),'up',sum(t[1]>0 for t in a),'silver',round(st.median(t[2] for t in a),1),'up',sum(t[2]>0 for t in a),[t[3] for t in a] if n=='shrinking' else '')
# retail
vr=[d for d in vint('RSAFS') if d!=dt.date(2026,11,1)]
# COT
co=json.load(open('cot.json')); co=[(dt.date.fromisoformat(x['report_date_as_yyyy_mm_dd'][:10]),int(x['m_money_positions_long_all']),int(x['m_money_positions_short_all']),int(x['open_interest_all'])) for x in co]; print('cot',len(co),co[0][0],co[-1])
w=[]
for a,b in zip(co,co[1:]): w.append((b[2]-a[2],b[1]-a[1],(near(G,b[0])[0]/near(G,a[0])[0]-1)*100,b[0],a[2],b[2]))
print('biggest short covering weeks',[(str(t[3]),t[0],t[1],round(t[2],1),t[4],t[5]) for t in sorted(w)[:8]]); lw=sorted(w)[:30]; print('30 biggest cover weeks: gold rose',sum(t[2]>0 for t in lw),'avg',round(st.mean(t[2] for t in lw),1)); hw=sorted(w)[-30:]; print('30 biggest new-short weeks: gold fell',sum(t[2]<0 for t in hw),'avg',round(st.mean(t[2] for t in hw),1))
print('2026 net',[(str(a[0]),a[1]-a[2],a[2]) for a in co if a[0]>=dt.date(2026,10,20)], 'max short',max((c[2],str(c[0])) for c in co),'max long',max((c[1],str(c[0])) for c in co))
# Fed days
fd='2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09'.split(); print('fed days',[(x,round(R[dt.date.fromisoformat(x)],2)) for x in fd if dt.date.fromisoformat(x) in R])
print('week dec7',[(str(d),round(G[d]),round(SI[d],1),round(DX[d],1),round(TN.get(d,0),2),round(INR.get(d,0),2)) for d in sorted(G) if dt.date(2026,11,30)<=d<=dt.date(2026,12,24)])
print('war window',[(str(d)[5:],round(G[d]),round(SI[d],1),round(CL[d],1),round(DX[d],1),round(TN.get(d,0),2)) for d in sorted(G) if dt.date(2026,2,20)<=d<=dt.date(2026,4,10)])
