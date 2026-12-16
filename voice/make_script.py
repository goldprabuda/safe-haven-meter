"""Build the Tamil voice-note script (and an English caption) from the meter's published data.

Reads docs/data/meter-api.json and docs/data/latest.json. Writes script.txt (one paragraph per line,
numbers written out as Tamil words so the voice reads them correctly) and caption.txt.
Wording follows what was agreed on 16 Dec 2026: "out of 100, today N, because ...", no "meter"/"reading".
Standard library only.  Usage: python voice/make_script.py <out_dir>
"""
import json, sys, os
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

# ---------- numbers as Tamil words (0..9999), colloquial "-த்தி" joins ----------
ONES = ['பூஜ்ஜியம்', 'ஒன்று', 'இரண்டு', 'மூன்று', 'நான்கு', 'ஐந்து', 'ஆறு', 'ஏழு', 'எட்டு', 'ஒன்பது']
TEENS = {10: 'பத்து', 11: 'பதினொன்று', 12: 'பன்னிரண்டு', 13: 'பதிமூன்று', 14: 'பதினான்கு', 15: 'பதினைந்து',
         16: 'பதினாறு', 17: 'பதினேழு', 18: 'பதினெட்டு', 19: 'பத்தொன்பது'}
TENS = {2: ('இருபது', 'இருபத்தி'), 3: ('முப்பது', 'முப்பத்தி'), 4: ('நாற்பது', 'நாற்பத்தி'), 5: ('ஐம்பது', 'ஐம்பத்தி'),
        6: ('அறுபது', 'அறுபத்தி'), 7: ('எழுபது', 'எழுபத்தி'), 8: ('எண்பது', 'எண்பத்தி'), 9: ('தொண்ணூறு', 'தொண்ணூற்றி')}
HUND = {1: ('நூறு', 'நூற்றி'), 2: ('இருநூறு', 'இருநூற்றி'), 3: ('முந்நூறு', 'முந்நூற்றி'), 4: ('நானூறு', 'நானூற்றி'),
        5: ('ஐநூறு', 'ஐநூற்றி'), 6: ('அறுநூறு', 'அறுநூற்றி'), 7: ('எழுநூறு', 'எழுநூற்றி'), 8: ('எண்ணூறு', 'எண்ணூற்றி'),
        9: ('தொள்ளாயிரம்', 'தொள்ளாயிரத்து')}
THOU = {1: ('ஆயிரம்', 'ஆயிரத்து'), 2: ('இரண்டாயிரம்', 'இரண்டாயிரத்து'), 3: ('மூவாயிரம்', 'மூவாயிரத்து'),
        4: ('நான்காயிரம்', 'நான்காயிரத்து'), 5: ('ஐந்தாயிரம்', 'ஐந்தாயிரத்து'), 6: ('ஆறாயிரம்', 'ஆறாயிரத்து'),
        7: ('ஏழாயிரம்', 'ஏழாயிரத்து'), 8: ('எட்டாயிரம்', 'எட்டாயிரத்து'), 9: ('ஒன்பதாயிரம்', 'ஒன்பதாயிரத்து')}


def num(n):
    n = int(n)
    if n < 0: return 'மைனஸ் ' + num(-n)
    if n < 10: return ONES[n]
    if n < 20: return TEENS[n]
    if n < 100:
        t, u = divmod(n, 10)
        return TENS[t][0] if u == 0 else f'{TENS[t][1]} {ONES[u]}'
    if n < 1000:
        h, r = divmod(n, 100)
        return HUND[h][0] if r == 0 else f'{HUND[h][1]} {num(r)}'
    if n < 10000:
        th, r = divmod(n, 1000)
        return THOU[th][0] if r == 0 else f'{THOU[th][1]} {num(r)}'
    return str(n)


def count(n, noun):            # "one point" -> ஒரு புள்ளி, else number + noun
    n = int(n)
    return f'ஒரு {noun}' if n == 1 else f'{num(n)} {noun}'


def pct(x):
    x = round(abs(x), 1)
    if x == int(x): return count(int(x), 'சதவீதம்')
    return f'{num(int(x))} புள்ளி {ONES[int(round(x * 10)) % 10]} சதவீதம்'


def dollars(x, case=''):       # spoken to the nearest 10; case: '' | 'from' (டாலரில்) | 'to' (டாலருக்கு)
    return f"{num(int(round(x / 10.0)) * 10)} {dict(frm='டாலரில்', to='டாலருக்கு').get(case, 'டாலர்')}"


MONTHS = ['ஜனவரி', 'பிப்ரவரி', 'மார்ச்', 'ஏப்ரல்', 'மே', 'ஜூன்', 'ஜூலை', 'ஆகஸ்ட்', 'செப்டம்பர்', 'அக்டோபர்', 'நவம்பர்', 'டிசம்பர்']
DAYS = ['திங்கள்', 'செவ்வாய்', 'புதன்', 'வியாழன்', 'வெள்ளி', 'சனி', 'ஞாயிறு']


def when(iso, now):
    t = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(IST)
    d = (t.date() - now.date()).days
    day = 'இன்று' if d == 0 else 'நாளை' if d == 1 else f'{DAYS[t.weekday()]}கிழமை' if d < 7 else f'{MONTHS[t.month - 1]} {num(t.day)}'
    h = t.hour
    part = 'அதிகாலை' if h < 5 else 'காலை' if h < 12 else 'மதியம்' if h < 16 else 'மாலை' if h < 19 else 'இரவு'
    h12 = h % 12 or 12
    mins = '' if t.minute == 0 else ' முப்பது' if t.minute == 30 else f' {num(t.minute)}'
    return f'{day} {part} {num(h12)}{mins} மணிக்கு'


EVENT = {'cpi': 'அமெரிக்க சி பி ஐ பணவீக்கம்', 'pce': 'அமெரிக்க பி சி இ பணவீக்கம்', 'gdp': 'அமெரிக்க ஜி டி பி',
         'jobs': 'அமெரிக்க வேலைவாய்ப்பு அறிக்கை', 'fomc': 'ஃபெட் வட்டி முடிவு'}


def build(api, latest, now=None):
    now = now or datetime.now(IST)
    P = []                                    # paragraphs
    m = api['meter']['value']
    # 1. today's number
    s = ['வணக்கம். தங்கம், இன்றைய நிலவரம்.', f'நூற்றுக்கு, இன்று {num(round(m))}.', 'ஐம்பது தான் சாதாரணம்.']
    s.append('அதனால், தங்கத்துக்கு ஆதரவு மிகவும் குறைவு.' if m < 25 else
             'அதனால், இப்போது தங்கத்துக்கு ஆதரவு குறைவு.' if m < 45 else
             'அதனால், ஆதரவு சாதாரண அளவில் இருக்கிறது.' if m < 60 else
             'அதனால், தங்கத்துக்கு நல்ல ஆதரவு இருக்கிறது.' if m < 75 else 'அதனால், தங்கத்துக்கு மிக வலுவான ஆதரவு.')
    mv = api.get('moves')
    if mv and round(abs(mv['change'])) >= 1:
        s.append(f"முந்தைய நாளை விட, {count(round(abs(mv['change'])), 'புள்ளி')} {'ஏறியது' if mv['change'] > 0 else 'இறங்கியது'}.")
    P.append(' '.join(s))

    # 2. why: the two forces that move it most, plus regime / credit stress / echo
    F, C = api['forces'], api['contributions']['byForce']
    lines = []
    for k, v in sorted(C.items(), key=lambda kv: -abs(kv[1]))[:2]:
        if abs(v) < 0.5: continue
        pts = count(round(abs(v)), 'புள்ளி') if round(abs(v)) >= 1 else 'கொஞ்சம்'
        if k == 'headwind':
            lines.append(f'அமெரிக்க வட்டி விகிதமும், டாலரும் தங்கத்துக்கு எதிராக இருக்கின்றன. இது மட்டுமே {pts} கீழே இழுக்கிறது.' if v < 0
                         else f'வட்டி விகிதமும், டாலரும் குறைந்து, தங்கத்துக்கு {pts} உதவுகின்றன.')
        elif k == 'flows':
            lines.append(f'தங்க ஈ டி எஃப், மத்திய வங்கி வாங்குதல் பலவீனமாக இருக்கிறது. இது {pts} கீழே இழுக்கிறது.' if v < 0
                         else f'முதலீட்டாளர்களும், மத்திய வங்கிகளும் தங்கம் வாங்குகிறார்கள். இது {pts} மேலே தள்ளுகிறது.')
        elif k == 'fear':
            lines.append(f'உலக பதற்றமும், மார்க்கெட் பயமும் தங்கத்துக்கு {pts} ஆதரவு தருகின்றன.' if v > 0
                         else 'மார்க்கெட்டில் பயம் குறைவு, அதனால் பாதுகாப்பு தேவை குறைவு.')
        elif k == 'inflation':
            hot = F['inflation']['score'] >= 50
            if F['inflation']['effect'] < 0:
                lines.append('பணவீக்கம் அதிகம், அதனால் வட்டி உயர்வு பயம் தொடர்கிறது.' if hot else 'பணவீக்கம் குறைவது, வட்டி உயர்வு பயத்தை கொஞ்சம் குறைக்கிறது.')
            else:
                lines.append('பணவீக்கம் அதிகம், அது தங்கத்துக்கு ஆதரவு.' if hot else 'பணவீக்கம் குறைவாக இருக்கிறது.')
    reg = api['regime']['key']
    if reg == 'tightening': lines.append('ஃபெட் வட்டியை உயர்த்தும் நிலையில் இருக்கிறது.')
    elif reg == 'easing': lines.append('ஃபெட் வட்டியை குறைக்கும் நிலையில் இருக்கிறது.')
    if api['gates']['credit']['stressed']: lines.append('கடன் சந்தையில் அழுத்தம் இருப்பதால், தங்கமும் முதலில் விழலாம்.')
    if mv and mv.get('echoInputs') and mv['change'] > 0:
        lines.append('இன்றைய ஏற்றத்தில் ஒரு பகுதி, பழைய பெரிய நாள் கணக்கில் இருந்து வெளியேறியதால் வந்தது, புது செய்தி இல்லை.')
    elif mv and mv.get('echoInputs') and mv['change'] < 0:
        lines.append('இன்றைய இறக்கத்தில் ஒரு பகுதி, பழைய பெரிய நாள் கணக்கில் இருந்து வெளியேறியதால் வந்தது, புது செய்தி இல்லை.')
    P.append('ஏன் என்றால், ' + ' '.join(lines) if lines else 'ஏன் என்றால், எந்த ஒரு காரணமும் பெரிதாக இல்லை.')

    # 3. comparison: a week ago vs now, and gold's price
    days = [d for d in api.get('days', []) if d.get('meter') is not None]
    gold_now = api['market'].get('gold')
    s = ['ஒப்பீடு.']
    if len(days) >= 6:
        d0 = days[-6]
        s.append(f"ஒரு வாரத்துக்கு முன், {num(round(d0['meter']))}. இப்போது {num(round(m))}.")
        if d0.get('gold') and gold_now:
            s.append(f"அதே நேரத்தில் தங்க விலை, {dollars(d0['gold'], 'frm')} இருந்து, {dollars(gold_now, 'to')} {'ஏறியது' if gold_now > d0['gold'] else 'இறங்கியது'}.")
    gm = (latest.get('move') or {}).get('gold')
    if gm and gm.get('chg') is not None and gm.get('refSettled') and abs(gm['chg']) >= 0.1:
        s.append(f"இன்று மட்டும், {pct(gm['chg'])} {'ஏற்றம்' if gm['chg'] > 0 else 'இறக்கம்'}.")
    P.append(' '.join(s))

    # 4. coming up: next three release times (IST), same-time releases grouped
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    groups = []
    for e in ev:
        name = EVENT.get(e.get('kind'), e.get('name', ''))
        if groups and groups[-1][0] == e['at']: groups[-1][1].append(name.replace('அமெரிக்க ', ''))
        else: groups.append((e['at'], [name]))
    if groups:
        P.append('வரும் நாட்கள். ' + ' '.join(f"{when(at, now)}, {' மற்றும் '.join(n)}." for at, n in groups[:3]))

    # 5. trade suggestion from the bot read
    b, pol = api['bias']['value'], api['bias']['policy']
    trend = api['market'].get('goldTrend')
    s = ['டிரேட் சஜஷன்.']
    s.append({'caution': 'இப்போது கவனம் தேவை.', 'bullish': 'வாங்கும் பக்கம் சாதகம்.', 'bearish': 'விற்கும் பக்கம் சாதகம்.'}.get(b, 'தெளிவான திசை இல்லை.'))
    s.append({'down': 'டிரெண்ட் இன்னும் கீழே தான்.', 'up': 'டிரெண்ட் மேலே இருக்கிறது.'}.get(trend, 'டிரெண்ட் தெளிவாக இல்லை.'))
    if b in ('caution', 'bearish', 'neutral'): s.append('பெரிய புது வாங்குதல் வேண்டாம்.')
    lf = pol.get('lotFactor', 1)
    if lf <= 0: s.append('இப்போது டிரேட் வேண்டாம்.')
    elif lf < 0.4: s.append('டிரேட் செய்தால், வழக்கமான லாட்டில் கால் பங்கு மட்டும்.')
    elif lf < 0.9: s.append('டிரேட் செய்தால், வழக்கமான லாட்டில் பாதி மட்டும்.')
    if not pol.get('allowLong'): s.append('வாங்க வேண்டாம்.')
    if not pol.get('allowShort'): s.append('ஷார்ட் செல் வேண்டாம்.')
    if not pol.get('pyramid'): s.append('பொசிஷனில் சேர்க்க வேண்டாம்.')
    closes = [d['gold'] for d in days[-5:] if d.get('gold')]
    if closes and gold_now:
        low = min(closes)
        s.append(f'தங்கம், இந்த வாரத்தின் குறைந்த விலைக்கு கீழே வந்துவிட்டது. கவனமாக இருங்கள்.' if gold_now < low
                 else f'இந்த வாரத்தின் குறைந்த விலை, சுமார் {dollars(low)}. அதை கவனியுங்கள்.')
    s.append('இது நிதி ஆலோசனை அல்ல. நன்றி.')
    P.append(' '.join(s))

    # English caption with the numbers
    cap = [f"Gold today · {now.strftime('%d %b %H:%M')} IST",
           f"{round(m)}/100 ({api['meter']['zoneLabel']}; 50 = normal)" + (f", {mv['change']:+.1f} vs previous day" if mv else ''),
           'Biggest pulls: ' + ', '.join(f"{k} {v:+.1f}" for k, v in sorted(C.items(), key=lambda kv: -abs(kv[1]))[:3]),
           (f"Gold ${gold_now:,.0f}" + (f" ({gm['chg']:+.1f}% today)" if gm and gm.get('refSettled') else '') + f", trend {trend}") if gold_now else '',
           f"Read: {b.upper()}, lot x{lf}" + ('' if pol.get('pyramid') else ', no adding'),
           'Not financial advice.']
    return '\n'.join(P) + '\n', '\n'.join(c for c in cap if c)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'data')
    api = json.load(open(os.path.join(root, 'meter-api.json'), encoding='utf-8'))
    latest = json.load(open(os.path.join(root, 'latest.json'), encoding='utf-8'))
    script, caption = build(api, latest)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'script.txt'), 'w', encoding='utf-8').write(script)
    open(os.path.join(out, 'caption.txt'), 'w', encoding='utf-8').write(caption)
    print(script); print('---'); print(caption)
