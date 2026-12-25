from m4 import *
from m2 import X
print('\n=====M5')
def two(d,h0,h1): a,b=bar(HG,d,h0),bar(HG,d,h1); c,e=bar(HS,d,h0),bar(HS,d,h1); return round((b[3]/a[0]-1)*100,2),round((e[3]/c[0]-1)*100,2)
for d in((2026,6,17),(2026,7,29),(2026,9,16),(2026,10,28),(2026,12,9)): print(d,'gold,silver 2h',two(dt.date(*d),14,15))
T=sorted(TN); dy={T[i]:TN[T[i]]-TN[T[i-1]] for i in range(1,len(T))}; RD=ret(DX)
for n,S in(('gold',R),('silver',RS)):
    u=[d for d in S if d in RD and d.year>=2013 and RD[d]>=.3]; w=[d for d in S if d in dy and d.year>=2013 and dy[d]>=.05]; print(n,'dollar up days',len(u),round(100*sum(S[d]<0 for d in u)/len(u)),'yield up days',len(w),round(100*sum(S[d]<0 for d in w)/len(w)))
def p(S,d):
    d=dt.date.fromisoformat(d); 
    while d not in S: d-=dt.timedelta(1)
    return S[d]
for a,b in(('2025-12-31','2026-12-24'),('2026-12-04','2026-12-11'),('2026-02-27','2026-03-23'),('2026-02-27','2026-04-07')): print(a,b,{n:(round(p(S,a),2),round(p(S,b),2),round((p(S,b)/p(S,a)-1)*100,1)) for n,S in(('gold',G),('silver',SI),('oil',CL),('dxy',DX),('10y',TN),('inr',INR),('rupee gold',X))})
# lines for charts (weekly / daily points)
def line(S,a,b,step=1): 
    q=[(d,S[d]) for d in sorted(S) if dt.date.fromisoformat(a)<=d<=dt.date.fromisoformat(b)][::step]; return [round(v,2) for _,v in q],str(q[0][0]),str(q[-1][0]),len(q)
json.dump({k:line(*v) for k,v in dict(gold2026=(G,'2025-12-31','2026-12-24',5),gold_war=(G,'2026-02-20','2026-04-10'),oil_war=(CL,'2026-02-20','2026-04-10'),gold_2224=(G,'2022-10-20','2025-12-31',20),covid=(G,'2020-02-20','2020-08-10',3),jan30=(G,'2026-01-15','2026-02-06'),sil2026=(SI,'2025-12-31','2026-12-24',5),week=(G,'2026-12-03','2026-12-14')).items()},open('lines.json','w'))
r={d:G[d]/SI[d] for d in G if d in SI}; print('ratio jan26',round(r[dt.date(2026,1,26)],1),'now',round(r[max(r)],1))
print('hours 4 dec',[(h,round(bar(HG,dt.date(2026,12,4),h)[2]),round(bar(HG,dt.date(2026,12,4),h)[1])) for h in(8,9)],'dec7-11 hourly high/low',max((bar(HG,dt.date(2026,12,9),h)[1],h) for h in range(14,17)))
