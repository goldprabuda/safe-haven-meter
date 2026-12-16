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
    day = 'இன்று' if d == 0 else 'நாளை' if d == 1 else f'{MONTHS[t.month - 1]} {num(t.day)}'   # a date is clearer than "Wednesday"
    h = t.hour
    part = 'அதிகாலை' if h < 5 else 'காலை' if h < 12 else 'மதியம்' if h < 16 else 'மாலை' if h < 19 else 'இரவு'
    h12 = h % 12 or 12
    mins = '' if t.minute == 0 else ' முப்பது' if t.minute == 30 else f' {num(t.minute)}'
    return f'{day} {part} {num(h12)}{mins} மணிக்கு'


EVENT = {'cpi': 'அமெரிக்க சி பி ஐ பணவீக்கம்', 'pce': 'அமெரிக்க பி சி இ பணவீக்கம்', 'gdp': 'அமெரிக்க ஜி டி பி',
         'jobs': 'அமெரிக்க வேலைவாய்ப்பு அறிக்கை', 'fomc': 'ஃபெட் வட்டி முடிவு'}


def build(api, latest, now=None):
    """Conversational spoken Tamil, agreed 17 Dec 2026: hook, today's number out of 100 and what it means,
    "want to know why?" with numbered reasons, the season, what's next, what to do. Aim: about a minute."""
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
    P.append('ஹேய்! இன்னைக்கு தங்கம், தங்கம், தங்கம்! இப்போ நிலைமை என்னன்னு தெரிஞ்சுக்கணுமா? இதோ!')

    # 2. the number and what it means
    s = [f'நூற்றுக்கு {num(round(m))}.']
    if m < 45:
        s.append(f'{num(45)}க்கும் கீழே. அதாவது, தங்கத்து மேல ஈர்ப்பு ' + ('ரொம்ப ரொம்பக் குறைவு.' if m < 25 else 'ரொம்பக் குறைவு.'))
        s.append('அதனால, முதலீட்டாளர்கள் டாலர், பாண்ட் மாதிரி வேற பக்கம் போகலாம்.' if C.get('headwind', 0) < -2
                 else 'அதனால, முதலீட்டாளர்கள் வேற முதலீடுகள் பக்கம் போகலாம்.')
    elif m < 60:
        s.append('இது சாதாரண அளவு. தங்கத்து மேல ஈர்ப்பு நார்மலா இருக்கு.')
    elif m < 75:
        s.append(f'{num(60)}க்கும் மேலே. தங்கத்து மேல நல்ல ஈர்ப்பு. பாதுகாப்பு தேடி பணம் தங்கத்துக்கு வருது.')
    else:
        s.append(f'{num(75)}க்கும் மேலே. தங்கத்து மேல ரொம்ப வலுவான ஈர்ப்பு.')
    if mv and round(abs(mv['change'])) >= 1:
        s.append(f"முந்தைய நாளை விட, {count(round(abs(mv['change'])), 'புள்ளி')} {'ஏறியிருக்கு' if mv['change'] > 0 else 'இறங்கியிருக்கு'}.")
    if gm and gm.get('refSettled') and gm.get('chg') is not None and gold_now and abs(gm['chg']) >= 0.3:
        s.append(f"தங்க விலை இன்னைக்கு {pct(gm['chg'])} {'ஏறி' if gm['chg'] > 0 else 'இறங்கி'}, சுமார் {dollars(gold_now)}.")
    P.append(' '.join(s))

    # 3. why: forces pushing the same way as the reading, strongest first; one counterpoint
    def says(k, v):
        out = []
        if k == 'headwind' and v < 0:
            if api['regime']['key'] == 'tightening': out.append('ஃபெட். வட்டியை உயர்த்துற மூடுல இருக்காங்க, இன்னும் உயர்வு வரலாம்.')
            if (sc('dollar') or 0) >= 70: out.append('டாலர் ரொம்ப வலுவா இருக்கு.')
            if not out: out.append('அமெரிக்க வட்டி விகிதம் உயர்ந்து இருக்கு.')
        elif k == 'headwind': out.append('அமெரிக்க வட்டியும், டாலரும் குறையுது. அது தங்கத்துக்கு நல்லது.')
        elif k == 'flows' and v < 0:
            if (sc('gld_flow') or 50) < 35: out.append('கோல்ட் ஈ டி எஃப்ல இருந்து பணம் வெளியே போகுது.')
            if (sc('cb_buying') or 50) < 35: out.append('மத்திய வங்கிகள் தங்கம் வாங்குறது குறைஞ்சிருக்கு.')
            if not out: out.append('தங்கம் வாங்குறவங்க குறைவு.')
        elif k == 'flows': out.append('ஈ டி எஃப், மத்திய வங்கிகள் தங்கம் வாங்குறாங்க.')
        elif k == 'fear' and v > 0: out.append('உலக பதற்றமும், மார்க்கெட் பயமும் தங்கத்துக்கு ஆதரவு தருது.')
        elif k == 'fear': out.append('மார்க்கெட்ல பயம் குறைவு, பாதுகாப்பு தேவை குறைவு.')
        elif k == 'inflation':
            hot = F['inflation']['score'] >= 50
            if F['inflation']['effect'] < 0: out.append('பணவீக்கம் இன்னும் அதிகம், அதனால வட்டி உயர்வு பயம்.' if hot else 'பணவீக்கம் குறையுது, அது கொஞ்சம் ஆறுதல்.')
            else: out.append('பணவீக்கம் அதிகம், அது தங்கத்துக்கு ஆதரவு.' if hot else 'பணவீக்கம் குறைவா இருக்கு.')
        return out
    weak = m < 50
    same = [(k, v) for k, v in sorted(C.items(), key=lambda kv: -abs(kv[1])) if (v < 0) == weak and abs(v) >= 0.5]
    other = [(k, v) for k, v in sorted(C.items(), key=lambda kv: -abs(kv[1])) if (v < 0) != weak and abs(v) >= 0.8]
    reasons = [r for k, v in same for r in says(k, v)]
    if weak and api['gates']['credit']['stressed']: reasons.append('கடன் சந்தையில அழுத்தம், அதனால தங்கமும் முதல்ல விழலாம்.')
    reasons = reasons[:3]
    ords = ['முதல் காரணம்,', 'ரெண்டாவது,', 'மூணாவது,']
    s = ['ஏன்னு தெரிஞ்சுக்கணுமா?'] + [f'{o} {r}' for o, r in zip(ords, reasons)]
    if other:
        k, v = other[0]
        s.append(('ஆனா ஒரு நல்ல விஷயம், ' if weak else 'ஆனா ஒரு கவலை, ') + ' '.join(says(k, v)))
    if mv and mv.get('echoInputs') and abs(mv['change']) >= 2:
        s.append('இன்னைக்கு மாற்றத்துல ஒரு பகுதி பழைய கணக்கு மாற்றம் தான், புது செய்தி இல்ல.')
    P.append(' '.join(s))

    # 4. season: year-end holidays thin the market
    md = (now.month, now.day)
    if md >= (12, 15) or md <= (1, 6):
        P.append('இப்போ வருஷ கடைசி, கிறிஸ்துமஸ், புத்தாண்டு விடுமுறை நேரம். மார்க்கெட் அமைதியா இருக்கும். '
                 'ஆனா ஆட்கள் குறைவா இருக்கறதால, சின்ன செய்தியிலும் பெரிய அசைவு வரலாம்.')

    # 5. what's next: the next release time
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    if ev:
        at = ev[0]['at']
        names = [EVENT.get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at]
        names = names[:1] + [n.replace('அமெரிக்க ', '') for n in names[1:]]
        P.append(f"அடுத்து என்ன? {when(at, now)}, {' மற்றும் '.join(names)}.")

    # 6. what to do, from the bot read
    b, pol = api['bias']['value'], api['bias']['policy']
    trend = api['market'].get('goldTrend')
    s = ['அப்போ என்ன பண்ணலாம்?']
    s.append({'caution': 'கவனமா இருங்க.', 'bullish': 'வாங்குற பக்கம் சாதகம், ஆனா ஸ்டாப் லாஸ் மறக்காதீங்க.',
              'bearish': 'விக்குற பக்கம் சாதகம்.'}.get(b, 'தெளிவான திசை இல்ல.'))
    if trend == 'down': s.append('டிரெண்ட் இன்னும் கீழே தான்.')
    elif trend == 'up': s.append('டிரெண்ட் மேலே இருக்கு.')
    if b in ('caution', 'bearish', 'neutral'): s.append('பெரிய புது வாங்குதல் வேண்டாம்.')
    lf = pol.get('lotFactor', 1)
    if lf <= 0: s.append('இப்போ டிரேட் வேண்டாம்.')
    elif lf < 0.4: s.append('டிரேட் பண்ணா, கால் லாட் மட்டும்.')
    elif lf < 0.9: s.append('டிரேட் பண்ணா, பாதி லாட் மட்டும்.')
    s.append('இது நிதி ஆலோசனை இல்லை. நன்றி, நாளைக்கு பார்க்கலாம்!')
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
