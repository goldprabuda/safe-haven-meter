"""Tamil Nadu board rate: the MJDTA rate (The Jewellers and Diamond Traders Association, Madras), added 19 Dec 2026.

MJDTA publishes South India's jewellery benchmark twice a day (about 9:30 AM and 3:30 PM IST): 22K, 18K, 14K gold and
silver, per gram. Retail jewellers in Tamil Nadu quote it as the board rate. We read its public home page once a day
and quote the 22K and silver figures with attribution ("MJDTA, Chennai"), as Tamil news outlets do. MJDTA asks for a
licence from its technology partner (Logimax) for valuation, pricing or transactions; quoting the published rate in an
educational video is none of those, but written permission is the safer footing (see DECISIONS.md, 19 Dec).
If the page can't be read or looks wrong, latest() returns None and the video has no board-rate card that day.
"""
import re, urllib.request
from datetime import date, datetime

URL = 'https://thejewellersassociation.org/'


def fetch(timeout=25):
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0 (Gold Pon Status; one read a day, quoted with attribution)'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'ignore')


def latest(today=None, s=None):
    try:
        s = s or fetch()
        g22 = re.search(r"\$\('#goldrate_22ct'\)\.html\(\"([\d.]+)\"\)", s)
        d22 = re.search(r'var goldrate_22ctdiff = "(-?[\d.]+)"', s)
        ag = re.search(r'<span class="silver_rate">([\d.]+)</span>', s)
        dag = re.search(r'var silverrate_1gmdiff = parseFloat\("(-?[\d.]+)"\)', s)
        ut = re.search(r"\$\('#updatetime'\)\.html\(\"(\d{2}/\d{2}/\d{4})\s*(Morning|Evening)?\s*([\d:]+\s*[AP]M)?", s)
        if not (g22 and ut): return None
        d = datetime.strptime(ut.group(1), '%d/%m/%Y').date()
        today = today or date.today()
        out = dict(d=d.isoformat(), slot=ut.group(2) or '', time=(ut.group(3) or '').strip(), g22=float(g22.group(1)),
                   ch22=float(d22.group(1)) if d22 else None, ag=float(ag.group(1)) if ag else None,
                   chag=float(dag.group(1)) if dag else None, src='MJDTA')
        if not (3000 < out['g22'] < 100000) or (out['ag'] is not None and not (20 < out['ag'] < 5000)): return None
        if (today - d).days > 3: return None                                  # stale: say nothing
        return out
    except Exception as e:
        print('::warning::Tamil Nadu board rate unavailable, video without that card:', e)
        return None


if __name__ == '__main__':
    import json, sys
    print(json.dumps(latest(s=open(sys.argv[1], encoding='utf-8').read() if len(sys.argv) > 1 else None), indent=1))
