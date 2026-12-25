import json,re,datetime as dt,statistics as st,urllib.request
from zoneinfo import ZoneInfo
NY=ZoneInfo('America/New_York'); IST=ZoneInfo('Asia/Kolkata')
def day(f,k='close'):
    r=json.load(open(f'y_{f}.json'))['chart']['result'][0]; q=r['indicators']['quote'][0]
    return {dt.datetime.fromtimestamp(t,NY).date():c for t,c in zip(r['timestamp'],q[k]) if c}
G,SI,INR,DX,TN,CL,GLD,SLV=[day(x) for x in('GC=F','SI=F','INR=X','DX-Y.NYB','%5ETNX','CL=F','GLD','SLV')]
def vint(s): return sorted({dt.date.fromisoformat(x) for x in re.findall(r'20[012]\d-[01]\d-[0-3]\d',open(f'v_{s}.html').read())})
def ret(S): 
    D=sorted(S); return {D[i]:(S[D[i]]/S[D[i-1]]-1)*100 for i in range(1,len(D))}
