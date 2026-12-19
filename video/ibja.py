"""India gold and silver rates from IBJA (India Bullion and Jewellers Association), added 19 Dec 2026 at the user's request.

IBJA is India's benchmark: RBI prices Sovereign Gold Bonds from IBJA's 999 closing rate. We read its public rates page
once a day and quote it with attribution ("Source: IBJA"). Gold is per 10 g, silver per kg, both without 3% GST and
making charges. No rates on Saturdays, Sundays and central-government holidays. If the page can't be read or looks
wrong, latest() returns None and the video simply has no rupee card that day (no fallback to unofficial sites).
"""
import html, re, urllib.request
from datetime import date, datetime

URL = 'https://www.ibjarates.com/'
COLS = ['g999', 'g995', 'g916', 'g750', 'g585', 'ag999']


def fetch(timeout=25):
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0 (Gold Pon Status; one read a day, quoted with attribution)'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'ignore')


def table(s, tab):
    """Rows of the 'Previous Dates Rate' AM or PM table, newest first."""
    i = s.find(f'id="tab-{tab}"')
    if i < 0: return []
    seg = s[i:s.find('</table>', i)]
    rows = []
    for tr in re.findall(r'<tr[^>]*>([\s\S]*?)</tr>', seg):
        cells = [html.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in re.findall(r'<t[dh][^>]*>([\s\S]*?)</t[dh]>', tr)]
        if len(cells) >= 7 and re.fullmatch(r'\d{2}/\d{2}/\d{4}', cells[0]):
            vals = [int(re.sub(r'[^\d]', '', c) or 0) for c in cells[1:7]]
            rows.append(dict(d=datetime.strptime(cells[0], '%d/%m/%Y').date(), **dict(zip(COLS, vals))))
    return sorted(rows, key=lambda r: r['d'], reverse=True)


def sane(r):
    return (30_000 < r['g999'] < 1_000_000 and 0.88 < r['g916'] / r['g999'] < 0.94 and 20_000 < r['ag999'] < 2_000_000)


def latest(today=None, s=None):
    """Latest closing (PM) rates and the change from the closing before. None if unavailable or doubtful."""
    try:
        s = s or fetch()
        pm = [r for r in table(s, 'pm') if sane(r)]
        if len(pm) < 2: return None
        cur, prev = pm[0], pm[1]
        today = today or date.today()
        if (today - cur['d']).days > 6: return None             # stale page: say nothing rather than old numbers
        pav = lambda per10g: per10g * 0.8                         # one பவுன் (sovereign) = 8 g
        return dict(d=cur['d'].isoformat(), prevD=prev['d'].isoformat(),
                    g22=cur['g916'], g24=cur['g999'], ag=cur['ag999'],                       # per 10 g / per kg
                    g22_pavun=pav(cur['g916']), g24_pavun=pav(cur['g999']),
                    ch22_pavun=pav(cur['g916'] - prev['g916']), ch24_pavun=pav(cur['g999'] - prev['g999']),
                    ag_g=cur['ag999'] / 1000, ch_ag_kg=cur['ag999'] - prev['ag999'], src='IBJA')
    except Exception as e:
        print('::warning::IBJA rates unavailable, video without the rupee card:', e)
        return None


if __name__ == '__main__':
    import json, sys
    print(json.dumps(latest(s=open(sys.argv[1], encoding='utf-8').read() if len(sys.argv) > 1 else None), indent=1))
