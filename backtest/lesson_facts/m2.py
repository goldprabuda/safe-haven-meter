from base import *
import csv
R=ret(G); RS=ret(SI); RI=ret(INR); RD=ret(DX); RC=ret(CL)
def fr(s): return {dt.date.fromisoformat(a):float(b) for a,b in list(csv.reader(open(f'f_{s}.csv')))[1:] if b not in('','.')}
def near(S,d,back=True):
    for k in range(20):
        e=d-dt.timedelta(k) if back else d+dt.timedelta(k)
        if e in S: return S[e],e
# 2026 path and record
D=sorted(G); mx=max((G[d],d) for d in D); print('gold record close',mx); mxs=max((SI[d],d) for d in SI); print('silver record',mxs)
L=[d for d in D if d.year==2026]; print('2026 months',[(m,round(G[[d for d in L if d.month==m][-1]]),round(SI[[d for d in SI if d.year==2026 and d.month==m][-1]],1),round(TN[[d for d in TN if d.year==2026 and d.month==m][-1]],2),round(CL[[d for d in CL if d.year==2026 and d.month==m][-1]]),round(INR[[d for d in INR if d.year==2026 and d.month==m][-1]],1)) for m in range(1,13)])
# rupee gold
X={d:G[d]*INR[near(INR,d)[1]] for d in D if near(INR,d) and d>=dt.date(2004,1,1)}; RX=ret(X)
dn=[d for d in RX if d in R and R[d]<0 and d.year>=2013]; print('INR: world gold fell days',len(dn),'rupee gold rose on',round(100*sum(RX[d]>0 for d in dn)/len(dn),1))
for y in range(2012,2027):
    a=[d for d in X if d.year==y-1]; b=[d for d in X if d.year==y]
    if a and b: print(y,'world',round((G[max(b)]/G[max(a)]-1)*100,1),'rupee',round((X[max(b)]/X[max(a)]-1)*100,1),end=' | ')
print()
# monthly
import collections
def mon(S): 
    e={}
    for d in sorted(S): e[(d.year,d.month)]=S[d]
    k=sorted(e); return {k[i]:(e[k[i]]/e[k[i-1]]-1)*100 for i in range(1,len(k))}
MG,MX=mon(G),mon(X); f=[m for m in MX if MG[m]<0 and m>=(2013,1)]; print('months world gold fell',len(f),'rupee gold rose',sum(MX[m]>0 for m in f))
# yields/dollar by period
for a,b in((2013,2021),(2022,2026),(2023,2025),(2026,2026)):
    u=[d for d in R if d in RD and a<=d.year<=b and RD[d]>=.3]; print(a,b,'dollar up>=.3: n',len(u),'gold fell',round(100*sum(R[d]<0 for d in u)/len(u)), end='; ')
    T=sorted(TN); dy={T[i]:TN[T[i]]-TN[T[i-1]] for i in range(1,len(T))}; u=[d for d in R if d in dy and a<=d.year<=b and dy[d]>=.05]; print('10y up>=5bp n',len(u),'gold fell',round(100*sum(R[d]<0 for d in u)/len(u)))
for a in(('2022-10-20','2025-12-31'),('2026-01-01','2026-12-24')):
    x,y=[near(S,dt.date.fromisoformat(a[0]),False)[0] for S in(G,TN)],[near(S,dt.date.fromisoformat(a[1]))[0] for S in(G,TN)]; print(a,'gold',[round(v) for v in(x[0],y[0])],'10y',[round(v,2) for v in(x[1],y[1])])
# ratio
r={d:G[d]/SI[d] for d in G if d in SI}; print('ratio now',round(r[max(r)],1),'max',max((round(v,1),str(d)) for d,v in r.items()),'min',min((round(v,1),str(d)) for d,v in r.items()),'median since 2000',round(st.median(r.values()),1)); print('ratio 2025-26 extremes',max((round(v,1),str(d)) for d,v in r.items() if d.year>=2025),min((round(v,1),str(d)) for d,v in r.items() if d.year>=2025))
# oil
o=[d for d in R if d in RC and d.year>=2013 and RC[d]>=3 and abs(RC[d])<40]; print('oil up>=3%: n',len(o),'gold rose',round(100*sum(R[d]>0 for d in o)/len(o)),'dollar..; 2026:',len(q:=[d for d in o if d.year==2026]),round(100*sum(R[d]>0 for d in q)/max(1,len(q))))
al=[d for d in R if d.year>=2013]; print('all days gold rose',round(100*sum(R[d]>0 for d in al)/len(al)))
# silver
b=[d for d in R if d in RS and d.year>=2013]; print('same dir',round(100*sum(R[d]*RS[d]>0 for d in b)/len(b)),'big gold days >=1% silver avg',round(st.mean(abs(RS[d]) for d in b if abs(R[d])>=1)/st.mean(abs(R[d]) for d in b if abs(R[d])>=1),2))
# crises
def seg(S,a,b): x,y=near(S,dt.date.fromisoformat(a)),near(S,dt.date.fromisoformat(b)); return round(x[0],1),round(y[0],1),round((y[0]/x[0]-1)*100,1)
for n,a,b in(('covid crash','2020-03-09','2020-03-18'),('covid to aug','2020-03-18','2020-08-06'),('2008 crash','2008-10-09','2008-10-24'),('2008 mar-oct','2008-03-17','2008-10-24'),('2008-10 to 2009-12','2008-10-24','2009-12-02'),('ukraine','2022-02-10','2022-03-08'),('ukr after','2022-03-08','2022-04-28'),('oct 2023','2023-10-06','2023-10-27')): print(n,'gold',seg(G,a,b),'silver',seg(SI,a,b))
# shutdowns
for n,a,b in(('2013','2013-09-30','2013-10-16'),('2018-19','2018-12-21','2019-01-25'),('2025','2025-09-30','2025-11-12'),('2026a','2026-01-30','2026-02-03')): print('shutdown',n,seg(G,a,b))
