from m1 import *
import csv
def fr(s): return {dt.date.fromisoformat(a):float(b) for a,b in list(csv.reader(open(f'f_{s}.csv')))[1:] if b not in('','.')}
print('\n=====M4')
def first(d): x=bar(HG,d,8); y=bar(HS,d,8); return (round((x[3]/x[0]-1)*100,2),round((y[3]/y[0]-1)*100,2)) if x and y else None
R=ret(G); RS=ret(SI)
for k in('Retail','PPI','GDP','Jobs','CPI'): print(k,[(str(d)[2:],first(d),round(R.get(d,0),1),round(RS.get(d,0),1)) for d in v[k] if d>=dt.date(2025,12,1) and first(d)])
rs=fr('RSAFS'); ks=sorted(rs); print([(str(ks[i])[:7],round((rs[ks[i]]/rs[ks[i-1]]-1)*100,1)) for i in range(len(ks)-14,len(ks))])
print('dec16',[(h,round(bar(HG,dt.date(2026,12,16),h)[0]),round(bar(HG,dt.date(2026,12,16),h)[3])) for h in range(3,17) if bar(HG,dt.date(2026,12,16),h)])
fed=[dt.date.fromisoformat(x) for x in '2024-09-18 2024-11-07 2024-12-18 2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10 2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09'.split()]
print('fed 2pm..4pm',[(str(d),round((bar(HG,d,15)[3]/bar(HG,d,14)[0]-1)*100,2),round(rng(bar(HG,d,14)),2)) for d in fed if bar(HG,d,14) and bar(HG,d,15)])
# war days hourly weekend open
print('jan30',[(str(d),round(G[d]),round(SI[d],1)) for d in sorted(G) if dt.date(2026,1,20)<=d<=dt.date(2026,2,6)])
# ISM days
D2=sorted(d for d in G if d.year>=2024); m={}
for d in D2: m.setdefault((d.year,d.month),[]).append(d)
print('ism factory hr10',[(str(L[0])[2:],round((bar(HG,L[0],10)[3]/bar(HG,L[0],10)[0]-1)*100,2),round((bar(HS,L[0],10)[3]/bar(HS,L[0],10)[0]-1)*100,2)) for k,L in m.items() if k>=(2026,1) and bar(HG,L[0],10) and bar(HS,L[0],10)])
# yearly avg silver/gold beta & worst days
z=sorted((RS[d],str(d),round(R.get(d,0),1)) for d in RS if d.year>=2013)[:5]; print('worst silver days',z)
z=sorted((R[d],str(d)) for d in R if d.year>=2000)[:5]; print('worst gold days',z)
# claims thursdays 2026 up/down gold; jobs hits: day direction vs surprise n/a
print('gold up share on jobs days',sum(R[d]>0 for d in v['Jobs'] if d in R),len([d for d in v['Jobs'] if d in R]))
