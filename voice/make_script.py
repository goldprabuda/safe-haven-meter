"""Build the Tamil voice-note script (and an English caption) from the meter's published data.

Reads docs/data/meter-api.json and docs/data/latest.json. Writes script.txt (one paragraph per line,
numbers written out as Tamil words so the voice reads them correctly) and caption.txt.
Wording follows what was agreed on 16 Dec 2026: "out of 100, today N, because ...", no "meter"/"reading".
Standard library only.  Usage: python voice/make_script.py <out_dir>
"""
import json, sys, os, re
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
    day = 'இன்று' if d == 0 else 'நாளை' if d == 1 else f'{MONTHS[t.month - 1]} {num(t.day)}'   # a date is clearer than "Wednesday"
    h = t.hour
    part = 'அதிகாலை' if h < 5 else 'காலை' if h < 12 else 'மதியம்' if h < 16 else 'மாலை' if h < 19 else 'இரவு'
    h12 = h % 12 or 12
    mins = '' if t.minute == 0 else ' முப்பது' if t.minute == 30 else f' {num(t.minute)}'
    return f'{day} {part} {num(h12)}{mins} மணிக்கு'


EVENT = {'cpi': 'அமெரிக்க சி பி ஐ பணவீக்கம்', 'pce': 'அமெரிக்க பி சி இ பணவீக்கம்', 'gdp': 'அமெரிக்க ஜி டி பி',
         'jobs': 'அமெரிக்க வேலைவாய்ப்பு அறிக்கை', 'fomc': 'ஃபெட் வட்டி முடிவு'}


# Everyday spoken Tamil (17 Dec 2026): how a friend would say it, not a translation.
HOOK = 'ஹேஏஏஏய்! இன்னைக்கு தங்கம்ம்ம்ம், தங்கம், தங்கம்!'
SPOKEN = [('ஒன்று', 'ஒண்ணு'), ('இரண்டு', 'ரெண்டு'), ('மூன்று', 'மூணு'), ('நான்கு', 'நாலு'), ('ஐந்து', 'அஞ்சு')]
PART = {'அதிகாலை': 'விடியற்காலை', 'காலை': 'காலையில', 'மதியம்': 'மதியம்', 'மாலை': 'சாயங்காலம்', 'இரவு': 'ராத்திரி'}
EVENT_TALK = {'cpi': 'அமெரிக்காவோட சி பி ஐ பணவீக்க டேட்டா', 'pce': 'பி சி இ பணவீக்க டேட்டா', 'gdp': 'அமெரிக்காவோட ஜி டி பி',
              'jobs': 'அமெரிக்காவோட வேலைவாய்ப்பு ரிப்போர்ட்', 'fomc': 'ஃபெட்டோட வட்டி முடிவு'}


def talk(t):
    """Written number words -> spoken forms (மூன்று -> மூணு ...), formal time words -> everyday ones."""
    for a, b in SPOKEN: t = re.sub(rf'(?<![\u0B80-\u0BFF]){a}(?![\u0B80-\u0BFF])', b, t)
    for a, b in PART.items(): t = re.sub(rf'(?<![\u0B80-\u0BFF]){a}(?![\u0B80-\u0BFF])', b, t)
    return t


def build(api, latest, now=None):
    """Casual spoken Tamil: hook, how gold looks today (in words), "want to know why?", the season,
    what's next, what to do. About a minute."""
    now = now or datetime.now(IST)
    P = []
    m = api['meter']['value']
    F, C = api['forces'], api['contributions']['byForce']
    inp = {i['id']: i for i in api.get('inputs', [])}
    sc = lambda k: (inp.get(k) or {}).get('score')
    mv = api.get('moves')
    gold_now = api['market'].get('gold')
    gm = (latest.get('move') or {}).get('gold')

    # 1. hook
    P.append(HOOK + ' இப்போ நிலைமை என்னன்னு தெரியணுமா? சொல்றேன், கேளுங்க!')

    # 2. how gold looks today, in words only (no number out of 100)
    s = []
    if m < 45:
        s.append('இப்போ தங்கத்து மேல ஆர்வம் ' + ('ரொம்ப ரொம்பக் கம்மி.' if m < 25 else 'ரொம்பக் கம்மி.'))
        s.append('அதனால பெரிய முதலீட்டாளர்கள், டாலர், பாண்ட் பக்கம் பணத்தை திருப்பலாம்.' if C.get('headwind', 0) < -2
                 else 'அதனால பெரிய முதலீட்டாளர்கள், வேற பக்கம் பணத்தை திருப்பலாம்.')
    elif m < 60:
        s.append('இப்போ தங்கத்து மேல ஆர்வம் நார்மலா தான் இருக்கு.')
    elif m < 75:
        s.append('இப்போ தங்கத்து மேல நல்ல ஆர்வம் இருக்கு. பாதுகாப்பு தேடி பணம் தங்கத்துக்கு வருது.')
    else:
        s.append('இப்போ தங்கத்து மேல செம ஆர்வம். எல்லாரும் பாதுகாப்புக்கு தங்கத்தை தேடுறாங்க.')
    if mv and abs(mv['change']) >= 1:
        s.append('நேத்தை விட கொஞ்சம் பரவாயில்ல.' if mv['change'] > 0 else 'நேத்தை விட இன்னும் கொஞ்சம் குறைஞ்சிருக்கு.')
    if gm and gm.get('refSettled') and gm.get('chg') is not None and gold_now and abs(gm['chg']) >= 0.3:
        s.append(f"விலையைப் பார்த்தா, இன்னைக்கு {pct(gm['chg'])} {'ஏறி' if gm['chg'] > 0 else 'இறங்கி'}, {dollars(gold_now)} கிட்ட இருக்கு.")
    P.append(' '.join(s))

    # 3. why: forces pushing the same way as the reading, strongest first; one counterpoint
    def says(k, v):
        out = []
        if k == 'headwind' and v < 0:
            if api['regime']['key'] == 'tightening': out.append('அமெரிக்க ஃபெட். அவங்க இன்னும் வட்டியை ஏத்துற மூடுல தான் இருக்காங்க.')
            if (sc('dollar') or 0) >= 70: out.append('டாலர் செம ஸ்ட்ராங்கா இருக்கு.')
            if not out: out.append('அமெரிக்காவுல வட்டி இன்னும் உயரத்துல இருக்கு.')
        elif k == 'headwind': out.append('அமெரிக்க வட்டியும், டாலரும் இறங்குது. அது தங்கத்துக்கு நல்லது.')
        elif k == 'flows' and v < 0:
            if (sc('gld_flow') or 50) < 35: out.append('கோல்ட் ஈ டி எஃப்ல இருந்து பணம் வெளியே போயிட்டு இருக்கு.')
            if (sc('cb_buying') or 50) < 35: out.append('மத்திய வங்கிகள் தங்கம் வாங்குறதை குறைச்சிருக்காங்க.')
            if not out: out.append('தங்கம் வாங்குறவங்க கம்மியா இருக்காங்க.')
        elif k == 'flows': out.append('ஈ டி எஃப், மத்திய வங்கிகள்னு எல்லாரும் தங்கம் வாங்குறாங்க.')
        elif k == 'fear' and v > 0: out.append('உலகத்துல பதற்றம், மார்க்கெட்ல பயம், இது ரெண்டும் தங்கத்துக்கு சப்போர்ட்.')
        elif k == 'fear': out.append('மார்க்கெட்ல பெருசா பயம் இல்ல, அதனால பாதுகாப்பு தேவையும் கம்மி.')
        elif k == 'inflation':
            hot = F['inflation']['score'] >= 50
            if F['inflation']['effect'] < 0: out.append('விலைவாசி இன்னும் ஏறிட்டே இருக்கு, அதனால வட்டி உயர்வு பயம்.' if hot else 'விலைவாசி ஏற்றம் கொஞ்சம் குறையுது, அது ஒரு ஆறுதல்.')
            else: out.append('விலைவாசி ஏறுது, அது தங்கத்துக்கு சப்போர்ட்.' if hot else 'விலைவாசி ஏற்றம் கம்மியா இருக்கு.')
        return out
    weak = m < 50
    ranked = sorted(C.items(), key=lambda kv: -abs(kv[1]))
    same = [(k, v) for k, v in ranked if (v < 0) == weak and abs(v) >= 0.5]
    other = [(k, v) for k, v in ranked if (v < 0) != weak and abs(v) >= 0.8]
    reasons = [r for k, v in same for r in says(k, v)]
    if weak and api['gates']['credit']['stressed']: reasons.append('கடன் மார்க்கெட்ல டென்ஷன். அப்படி நேரத்துல, தங்கமும் முதல்ல விழலாம்.')
    reasons = reasons[:3]
    ords = ['முதல்ல,', 'ரெண்டாவது,', 'மூணாவது,']
    s = ['ஏன்னு தெரியணுமா? சொல்றேன்.'] + [f'{o} {r}' for o, r in zip(ords, reasons)]
    if other:
        k, v = other[0]
        s.append(('ஆனா ஒரு நல்ல விஷயம், ' if weak else 'ஆனா ஒரு சின்ன கவலை, ') + ' '.join(says(k, v)))
    if mv and mv.get('echoInputs') and abs(mv['change']) >= 2:
        s.append('இன்னைக்கு வந்த மாற்றம் கூட, பெரும்பாலும் பழைய கணக்கு மாற்றம் தான், புது நியூஸ் இல்ல.')
    P.append(' '.join(s))

    # 4. season: year-end holidays thin the market
    md = (now.month, now.day)
    if md >= (12, 15) or md <= (1, 6):
        P.append('இப்போ வருஷ கடைசி, கிறிஸ்துமஸ், நியூ இயர் லீவ் டைம். மார்க்கெட் அமைதியா தான் இருக்கும். '
                 'ஆனா ஆளுங்க கம்மியா இருக்கறதால, சின்ன நியூஸ் வந்தாலும் பெரிய ஆட்டம் வரலாம்.')

    # 5. what's next
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    if ev:
        at = ev[0]['at']
        names = [EVENT_TALK.get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at]
        names = names[:1] + [n.replace('அமெரிக்காவோட ', '') for n in names[1:]]
        P.append(f"அடுத்து என்ன? {when(at, now)}, {', '.join(names)} வருது. அதை மிஸ் பண்ணாதீங்க.")

    # 6. what to do, from the bot read
    b, pol = api['bias']['value'], api['bias']['policy']
    trend = api['market'].get('goldTrend')
    s = ['சரி, இப்போ நாம என்ன பண்ணலாம்?']
    s.append({'caution': 'கொஞ்சம் பொறுமையா இருங்க.', 'bullish': 'வாங்குற சைடு சாதகமா இருக்கு. ஆனா ஸ்டாப் லாஸ் மறக்காதீங்க.',
              'bearish': 'விக்குற சைடு தான் சாதகமா இருக்கு.'}.get(b, 'இப்போ தெளிவான திசை இல்ல.'))
    if trend == 'down': s.append('மார்க்கெட் இன்னும் கீழ நோக்கித்தான் போயிட்டு இருக்கு.')
    elif trend == 'up': s.append('மார்க்கெட் மேல நோக்கி போயிட்டு இருக்கு.')
    if b in ('caution', 'bearish', 'neutral'): s.append('அதனால இப்போ பெருசா வாங்க வேண்டாம்.')
    lf = pol.get('lotFactor', 1)
    if lf <= 0: s.append('இப்போதைக்கு டிரேட் பண்ணாம இருக்கறது தான் நல்லது.')
    elif lf < 0.4: s.append('டிரேட் பண்ணியே ஆகணும்னா, வழக்கமா போடுற லாட்ல கால் பங்கு மட்டும் போடுங்க.')
    elif lf < 0.9: s.append('டிரேட் பண்ணியே ஆகணும்னா, வழக்கமா போடுற லாட்ல பாதி மட்டும் போடுங்க.')
    s.append('இது என்னோட பார்வை மட்டும் தான், முதலீட்டு ஆலோசனை இல்ல. சரியா? நாளைக்கு மீட் பண்ணலாம், பை!')
    P.append(' '.join(s))
    P = [talk(p) for p in P]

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
