"""Build the Tamil voice-note script (and an English caption) from the meter's published data.

Reads docs/data/meter-api.json and docs/data/latest.json. Writes script.txt (one paragraph per line,
numbers written out as Tamil words so the voice reads them correctly) and caption.txt.
Wording follows what was agreed on 16 Dec 2026: "out of 100, today N, because ...", no "meter"/"reading".
Standard library only.  Usage: python voice/make_script.py <out_dir> [--lang=ta|en] [--public] [--dialect=madurai|tirunelveli|iyer]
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
HOOK = 'ஹேஏஏஏய்! இது கோல்ட் பொன் ஸ்டேட்டஸ்! இன்னைக்கு தங்கம்ம்ம்ம், தங்கம், தங்கம்!'   # channel name added 19 Dec
SPOKEN = [('ஒன்று', 'ஒண்ணு'), ('இரண்டு', 'ரெண்டு'), ('மூன்று', 'மூணு'), ('நான்கு', 'நாலு'), ('ஐந்து', 'அஞ்சு')]
PART = {'அதிகாலை': 'விடியற்காலை', 'காலை': 'காலையில', 'மதியம்': 'மதியம்', 'மாலை': 'சாயங்காலம்', 'இரவு': 'ராத்திரி'}
EVENT_TALK = {'cpi': 'அமெரிக்காவோட சி பி ஐ பணவீக்க டேட்டா', 'pce': 'பி சி இ பணவீக்க டேட்டா', 'gdp': 'அமெரிக்காவோட ஜி டி பி',
              'jobs': 'அமெரிக்காவோட வேலைவாய்ப்பு ரிப்போர்ட்', 'fomc': 'ஃபெட்டோட வட்டி முடிவு'}


def talk(t):
    """Written number words -> spoken forms (மூன்று -> மூணு ...), formal time words -> everyday ones."""
    for a, b in SPOKEN: t = re.sub(rf'(?<![\u0B80-\u0BFF]){a}(?![\u0B80-\u0BFF])', b, t)
    for a, b in PART.items(): t = re.sub(rf'(?<![\u0B80-\u0BFF]){a}(?![\u0B80-\u0BFF])', b, t)
    return t


def build_ta(api, latest, now=None):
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
    P.append(HOOK + ' இப்போ நிலைமை என்னன்னு தெரியணுமா? சொல்றேன்.')

    # 2. how gold looks today, in words only (no number out of 100)
    s = []
    if m < 45:
        s.append('இப்போ உலகத்துல தங்கத்து மேல ஆர்வம் ' + ('ரொம்ப ரொம்பக் கம்மி.' if m < 25 else 'ரொம்பக் கம்மி.'))
        s.append('அதனால பெரிய முதலீட்டாளர்கள், டாலர், பாண்ட் பக்கம் பணத்தை திருப்பலாம்.' if C.get('headwind', 0) < -2
                 else 'அதனால பெரிய முதலீட்டாளர்கள், வேற பக்கம் பணத்தை திருப்பலாம்.')
    elif m < 60:
        s.append('இப்போ உலகத்துல தங்கத்து மேல ஆர்வம் நார்மலா தான் இருக்கு.')
    elif m < 75:
        s.append('இப்போ உலகத்துல தங்கத்து மேல நல்ல ஆர்வம் இருக்கு. பாதுகாப்பு தேடி பணம் தங்கத்துக்கு வருது.')
    else:
        s.append('இப்போ உலகத்துல தங்கத்து மேல செம ஆர்வம். எல்லாரும் பாதுகாப்புக்கு தங்கத்தை தேடுறாங்க.')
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
    # level 'normal' but still below 50: the reasons explain what holds it back, so ask it that way
    ask = 'ஏன் இன்னும் மேல போகல? சொல்றேன்.' if 45 <= m < 50 else 'ஏன்னு தெரியணுமா? சொல்றேன்.'
    s = [ask] + [f'{o} {r}' for o, r in zip(ords, reasons)]
    if other:
        k, v = other[0]
        s.append(('ஆனா ஒரு நல்ல விஷயம், ' if weak else 'ஆனா ஒரு சின்ன கவலை, ') + ' '.join(says(k, v)))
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
    if trend == 'down': s.append('மார்க்கெட் இன்னும் கீழதான் போயிட்டு இருக்கு.')
    elif trend == 'up': s.append('மார்க்கெட் மேல நோக்கி போயிட்டு இருக்கு.')
    if b in ('caution', 'bearish', 'neutral'): s.append('அதனால இப்போ பெருசா வாங்க வேண்டாம்.')
    lf = pol.get('lotFactor', 1)
    if lf <= 0: s.append('இப்போதைக்கு டிரேட் பண்ணாம இருக்கறது தான் நல்லது.')
    elif lf < 0.4: s.append('டிரேட் பண்ணியே ஆகணும்னா, வழக்கமா போடுற லாட்ல கால் பங்கு மட்டும் போடுங்க.')
    elif lf < 0.9: s.append('டிரேட் பண்ணியே ஆகணும்னா, வழக்கமா போடுற லாட்ல பாதி மட்டும் போடுங்க.')
    s.append('நான் தங்கம் கணிப்புல எக்ஸ்பர்ட் தான், ஆனா செபி ரெஜிஸ்டர்டு அட்வைசர் இல்ல. இது கல்வி நோக்கத்துக்காக மட்டும் தான்.')   # user's wording, 17-18 Dec
    P.append(' '.join(s))
    P = [talk(p) for p in P]

    return '\n'.join(P) + '\n'



# ---------- English: same tone, agreed 17 Dec 2026 (Indian English voice, digits are read fine) ----------
EVENT_EN = {'cpi': 'US CPI inflation data', 'pce': 'PCE inflation data', 'gdp': 'US GDP', 'jobs': 'US jobs report',
            'fomc': "Fed's interest rate decision"}


def when_en(iso, now):
    t = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(IST)
    d = (t.date() - now.date()).days
    suf = 'th' if 11 <= t.day % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(t.day % 10, 'th')
    day = 'Today' if d == 0 else 'Tomorrow' if d == 1 else f"On {t.strftime('%B')} {t.day}{suf}"
    clock = t.strftime('%I:%M %p').lstrip('0').replace(':00', '')
    return f'{day} at {clock} India time'


def build_en(api, latest, now=None):
    now = now or datetime.now(IST)
    P = []
    m = api['meter']['value']
    F, C = api['forces'], api['contributions']['byForce']
    inp = {i['id']: i for i in api.get('inputs', [])}
    sc = lambda k: (inp.get(k) or {}).get('score')
    mv = api.get('moves')
    gold_now = api['market'].get('gold')
    gm = (latest.get('move') or {}).get('gold')

    P.append("Heyyy! This is Gold Pon Status! Today it's gold, gold, gold! Want to know where things stand right now? Let me tell you.")

    s = []
    if m < 45:
        s.append("Right now, the world's interest in gold is " + ('very, very low.' if m < 25 else 'really low.'))
        s.append('So big investors may move their money into the dollar and bonds.' if C.get('headwind', 0) < -2
                 else 'So big investors may move their money elsewhere.')
    elif m < 60: s.append("Right now, the world's interest in gold is just normal.")
    elif m < 75: s.append("Right now, there's good interest in gold around the world. Money is coming into gold for safety.")
    else: s.append('Right now, interest in gold is huge. Everyone is looking to gold for safety.')
    if mv and abs(mv['change']) >= 1:
        s.append("It's a little better than yesterday." if mv['change'] > 0 else "It's a bit weaker than yesterday.")
    if gm and gm.get('refSettled') and gm.get('chg') is not None and gold_now and abs(gm['chg']) >= 0.3:
        s.append(f"Looking at the price, gold {'rose' if gm['chg'] > 0 else 'fell'} {abs(gm['chg']):.1f} percent today, "
                 f"and it's sitting near {int(round(gold_now / 10.0)) * 10:,} dollars.")
    P.append(' '.join(s))

    def says(k, v):
        out = []
        if k == 'headwind' and v < 0:
            if api['regime']['key'] == 'tightening': out.append("the US Fed. They're still in the mood to raise interest rates.")
            if (sc('dollar') or 0) >= 70: out.append('the dollar is super strong.')
            if not out: out.append('US interest rates are still high.')
        elif k == 'headwind': out.append("US rates and the dollar are coming down, and that's good for gold.")
        elif k == 'flows' and v < 0:
            if (sc('gld_flow') or 50) < 35: out.append('money is flowing out of gold ETFs.')
            if (sc('cb_buying') or 50) < 35: out.append('central banks have cut back on buying gold.')
            if not out: out.append('fewer people are buying gold.')
        elif k == 'flows': out.append('ETFs and central banks are buying gold.')
        elif k == 'fear' and v > 0: out.append('world tensions and market fear are supporting gold.')
        elif k == 'fear': out.append("there's not much fear in the market, so less need for safety.")
        elif k == 'inflation':
            hot = F['inflation']['score'] >= 50
            if F['inflation']['effect'] < 0: out.append('prices are still rising, so people fear more rate hikes.' if hot else "price rises are slowing down a bit, and that's a small relief.")
            else: out.append('prices are rising, and that supports gold.' if hot else 'price rises are low.')
        return out
    weak = m < 50
    ranked = sorted(C.items(), key=lambda kv: -abs(kv[1]))
    same = [(k, v) for k, v in ranked if (v < 0) == weak and abs(v) >= 0.5]
    other = [(k, v) for k, v in ranked if (v < 0) != weak and abs(v) >= 0.8]
    reasons = [r for k, v in same for r in says(k, v)]
    if weak and api['gates']['credit']['stressed']: reasons.append("there's tension in the credit market, and at times like that, gold can fall first too.")
    reasons = reasons[:3]
    ask = "Why isn't it higher? Here's why." if 45 <= m < 50 else "Want to know why? Here's why."
    s = [ask] + [f'{o} {r}' for o, r in zip(['First,', 'Second,', 'Third,'], reasons)]
    if other:
        k, v = other[0]
        s.append(('But one good thing: ' if weak else 'But one small worry: ') + ' '.join(says(k, v)))
    P.append(' '.join(s))

    md = (now.month, now.day)
    if md >= (12, 15) or md <= (1, 6):
        P.append("It's the end of the year now, Christmas and New Year holiday time. The market will be quiet. "
                 'But with fewer people trading, even small news can cause big swings.')

    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    if ev:
        at = ev[0]['at']
        names = [EVENT_EN.get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at]
        names = names[:1] + [n.replace('US ', '') for n in names[1:]]
        P.append(f"What's next? {when_en(at, now)}, the {' and '.join(names)} {'come' if len(names) > 1 else 'comes'} out. Don't miss it.")

    b, pol = api['bias']['value'], api['bias']['policy']
    trend = api['market'].get('goldTrend')
    s = ['So, what should we do now?']
    s.append({'caution': 'Be a little patient.', 'bullish': "The buy side looks better. But don't forget your stop loss.",
              'bearish': 'The sell side looks better.'}.get(b, "There's no clear direction right now."))
    if trend == 'down': s.append('The market is still heading down.')
    elif trend == 'up': s.append('The market is heading up.')
    if b in ('caution', 'bearish', 'neutral'): s.append("So don't make big buys right now.")
    lf = pol.get('lotFactor', 1)
    if lf <= 0: s.append("For now, it's better not to trade.")
    elif lf < 0.4: s.append('If you really have to trade, use only a quarter of your usual lot.')
    elif lf < 0.9: s.append('If you really have to trade, use only half your usual lot.')
    s.append("I'm an expert in gold prediction, but not a SEBI-registered advisor. For educational purposes only.")
    P.append(' '.join(s))
    return '\n'.join(P) + '\n'


def summary(api, latest, now, lang_label):
    """English caption (Telegram) and a fuller info text (notification app), same numbers in both."""
    m, C, mv = api['meter']['value'], api['contributions']['byForce'], api.get('moves')
    gold_now, gm = api['market'].get('gold'), (latest.get('move') or {}).get('gold')
    b, pol, trend = api['bias']['value'], api['bias']['policy'], api['market'].get('goldTrend')
    lf = pol.get('lotFactor', 1)
    level = f"{round(m)}/100 ({api['meter']['zoneLabel']}; 50 = normal)" + (f", {mv['change']:+.1f} vs previous day" if mv else '')
    price = (f"Gold ${gold_now:,.0f}" + (f" ({gm['chg']:+.1f}% today)" if gm and gm.get('refSettled') else '') + f", trend {trend}") if gold_now else ''
    read = f"Read: {b.upper()}, lot x{lf}" + ('' if pol.get('pyramid') else ', no adding')
    cap = [f"Gold today · {now.strftime('%d %b %H:%M')} IST · {lang_label}", level,
           'Biggest pulls: ' + ', '.join(f"{k} {v:+.1f}" for k, v in sorted(C.items(), key=lambda kv: -abs(kv[1]))[:3]),
           price, read, 'Educational purposes only. Not a SEBI-registered advisor.']
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    nxt = ''
    if ev:
        at = ev[0]['at']; t = datetime.fromisoformat(at.replace('Z', '+00:00')).astimezone(IST)
        nxt = f"Next: {t.strftime('%d %b %I:%M %p')} IST - " + ' + '.join(EVENT_EN.get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at)
    why = build_en(api, latest, now).split('\n')[2].replace("Want to know why? Here's why. ", '').replace("Why isn't it higher? Here's why. ", '')
    info = [level, price, 'Why: ' + why, nxt, read, f'Voice note ({lang_label}) sent to Telegram.', 'Educational purposes only. Not a SEBI-registered advisor.']
    return '\n'.join(c for c in cap if c), '\n'.join(c for c in info if c)


# ---------- public version (Instagram / YouTube), agreed 18 Dec 2026 ----------
# Same tone, but no trade instructions (no buy/sell, no lot size: SEBI rules for people who are not
# registered advisers), no XAUUSD/forex trading talk, and ~45-60 s. Ends with "what to watch" + follow.
LEVEL_WORD = {'ta': ['ரொம்ப ரொம்பக் கம்மி', 'ரொம்பக் கம்மி', 'நார்மல்', 'நல்லா இருக்கு', 'செம ஸ்ட்ராங்'],
              'en': ['very, very low', 'very low', 'normal', 'good', 'very strong']}


def level_index(m):
    return 0 if m < 25 else 1 if m < 45 else 2 if m < 60 else 3 if m < 75 else 4


def next_event(latest, now, lang):
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    if not ev: return None
    at = ev[0]['at']
    if lang == 'ta':
        names = [EVENT_TALK.get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at]
        names = names[:1] + [n.replace('அமெரிக்காவோட ', '') for n in names[1:]]
        return talk(f"{when(at, now)}, {', '.join(names)}")
    names = [EVENT_EN.get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at]
    names = names[:1] + [n.replace('US ', '') for n in names[1:]]
    w = when_en(at, now)
    return f"{w[0].lower() + w[1:]}, the {' and '.join(names)}"


def public_script(private, latest, now, lang):
    paras = [p for p in private.split('\n') if p.strip()]
    keep = paras[:3]                                  # hook, today's level + price, why
    md = (now.month, now.day)
    holiday = md >= (12, 15) or md <= (1, 6)
    nxt = next_event(latest, now, lang)
    if lang == 'ta':
        close = (f'அடுத்து கவனிக்க வேண்டியது, {nxt}. ' if nxt else '') + \
                ('வருஷ கடைசி லீவ் நேரம், அதனால சின்ன நியூஸிலும் பெரிய ஆட்டம் வரலாம். ' if holiday else '') + \
                'தினமும் தங்கம் அப்டேட்டுக்கு, கோல்ட் பொன் ஸ்டேட்டஸ ஃபாலோ பண்ணுங்க! ' \
                'நான் தங்கம் கணிப்புல எக்ஸ்பர்ட் தான், ஆனா செபி ரெஜிஸ்டர்டு அட்வைசர் இல்ல. இது கல்வி நோக்கத்துக்காக மட்டும் தான்.'
    else:
        close = (f'What to watch next: {nxt}. ' if nxt else '') + \
                ("It's year-end holiday time, so even small news can cause big swings. " if holiday else '') + \
                'Follow Gold Pon Status for your daily gold update! ' \
                "I'm an expert in gold prediction, but not a SEBI-registered advisor. For educational purposes only."
    return '\n'.join(keep + [close]) + '\n'


def post_text(api, latest, now, lang):
    """Title + description + hashtags for Instagram / YouTube, with the AI-voice and advice disclosures."""
    m = api['meter']['value']; k = level_index(m)
    gold_now, gm = api['market'].get('gold'), (latest.get('move') or {}).get('gold')
    day = now.strftime('%d %b').lstrip('0')
    chg = f" ({gm['chg']:+.1f}%)" if gm and gm.get('refSettled') and gm.get('chg') is not None else ''
    nxt = next_event(latest, now, 'en')
    nxt = nxt[0].upper() + nxt[1:] if nxt else nxt
    if lang == 'ta':
        title = f"தங்கம் இன்று {day}: ஆர்வம் {LEVEL_WORD['ta'][k]}! ஏன்? #shorts"
        body = [f"தங்கம் ${gold_now:,.0f}{chg}" if gold_now else '', f"Next: {nxt}" if nxt else '',
                '#GoldPonStatus #தங்கம் #தங்கம்விலை #gold #goldprice #goldnews #tamil #shorts']
    else:
        title = f"Gold today, {day}: interest {LEVEL_WORD['en'][k]}. Here's why #shorts"
        body = [f"Gold ${gold_now:,.0f}{chg}" if gold_now else '', f"What to watch: {nxt}" if nxt else '',
                '#GoldPonStatus #gold #goldprice #goldnews #fed #dollar #shorts']
    body += ['AI voice. For educational purposes only, not investment advice. Not a SEBI-registered advisor.']
    return title + '\n\n' + '\n'.join(b for b in body if b)


LANGS = {'ta': ('Tamil', build_ta), 'en': ('English', build_en)}


# ---------- southern Tamil Nadu flavours, asked for 18 Dec 2026 ----------
# Word swaps on the casual Tamil text, kept light so it stays easy to follow anywhere.
# Madurai: "-ய்ங்க" plural (இருக்காய்ங்க), அவிங்க, ரெம்ப, இப்ப, அதுனால, போய்க்கிட்டு, கொறையுது, ஏத்தம், டாலரு.
# Tirunelveli: "-தேன்" (சொல்லுதேன்), "-த-" present (வாங்குதாக, ஏத்துத), "-ஆக" plural (இருக்காக), "-ல்லா" tag, -கிடுங்க.
HOOK_SOUTH = ('ஹேஏஏஏய்!', 'ஹேஏஏஏய் கோல்ட் விரும்பும் மக்களே!')          # user's wording, 18 Dec
DIALECTS = {
    'madurai': [
        HOOK_SOUTH, ('ரொம்ப ரொம்பக்', 'ரெம்ப ரெம்பக்'), ('ரொம்பக்', 'ரெம்பக்'), ('ரொம்ப', 'ரெம்ப'),
        ('இப்போ', 'இப்ப'), ('அதனால', 'அதுனால'), ('வேண்டாம்', 'வேணாம்'), ('நேத்தை விட', 'நேத்தைய விட'),
        ('என்னன்னு', 'என்னான்னு'), ('சொல்றேன்.', 'சொல்றேன், கேளுங்க.'), ('போயிட்டு இருக்கு', 'போய்க்கிட்டு இருக்கு'),
        ('இருக்காங்க', 'இருக்காய்ங்க'), ('வாங்குறாங்க', 'வாங்குறாய்ங்க'), ('தேடுறாங்க', 'தேடுறாய்ங்க'),
        ('குறைச்சிருக்காங்க', 'கொறச்சுட்டாய்ங்க'), ('வாங்குறதை', 'வாங்குறத'), ('பணத்தை', 'பணத்த'), ('குறையுது', 'கொறையுது'),
        ('அவங்க', 'அவிங்க'), ('ஏற்றம்', 'ஏத்தம்'), ('டாலர் செம', 'டாலரு செம'), ('டாலர், பாண்ட்', 'டாலரு, பாண்டு'),
        ('ஃபாலோ பண்ணுங்க', 'ஃபாலோ பண்ணிக்கோங்க'), ('வந்தாலும்', 'வந்தாக்கூட'), ('நியூஸிலும்', 'நியூஸ் வந்தாக்கூட'),
        ('இருக்கு.', 'இருக்குது.'),
    ],
    'tirunelveli': [
        HOOK_SOUTH, ('ரொம்ப ரொம்பக்', 'ரெம்ப ரெம்பக்'), ('ரொம்பக்', 'ரெம்பக்'), ('ரொம்ப', 'ரெம்ப'),
        ('இப்போ', 'இப்ப'), ('வேண்டாம்', 'வேண்டாம்'), ('நேத்தை விட', 'நேத்தைக்கு விட'), ('பரவாயில்ல', 'பரவால்ல'),
        ('என்னன்னு', 'என்னான்னு'), ('சொல்றேன்.', 'சொல்லுதேன், கேளுங்க.'), ('போயிட்டு இருக்கு', 'போய்க்கிட்டு கெடக்கு'),
        ('இருக்காங்க', 'இருக்காக'), ('வாங்குறாங்க', 'வாங்குதாக'), ('தேடுறாங்க', 'தேடுதாக'),
        ('குறைச்சிருக்காங்க', 'கொறச்சுட்டாக'), ('வாங்குறதை', 'வாங்குதத'), ('பணத்தை', 'பணத்த'), ('குறையுது', 'கொறையுது'),
        ('அவங்க', 'அவுக'), ('கொஞ்சம்', 'செத்த'), ('இறங்கி', 'எறங்கி'), ('ஏத்துற', 'ஏத்துத'), ('ஏற்றம்', 'ஏத்தம்'), ('டாலர் செம', 'டாலரு செம'), ('டாலர், பாண்ட்', 'டாலரு, பாண்டு'),
        ('ஃபாலோ பண்ணுங்க', 'ஃபாலோ பண்ணிக்கிடுங்க'), ('வந்தாலும்', 'வந்தாக்கூட'), ('நியூஸிலும்', 'நியூஸ் வந்தாக்கூட'),
        ('நார்மலா தான் இருக்கு.', 'நார்மலா தான் இருக்குல்லா.'), ('கிட்ட இருக்கு.', 'கிட்ட நிக்குது.'),
    ],
    # Iyer (Tamil Brahmin) Tamil, asked for 18 Dec: நமஸ்காரம், -ங்கோ, அவா/இருக்கா, -ண்டு, -அற/-அறது, இன்னிக்கு. Respectful, light.
    'iyer': [
        ('ஹேஏஏஏய்!', 'ஹேஏஏஏய்! கோல்ட் விரும்பற எல்லாருக்கும் நமஸ்காரம்!'), ('இன்னைக்கு', 'இன்னிக்கு'), ('இப்போ', 'இப்போ'),
        ('சொல்றேன்.', 'சொல்றேன், கேளுங்கோ.'), ('போயிட்டு இருக்கு', 'போயிண்டு இருக்கு'), ('அவங்க', 'அவா'),
        ('இருக்காங்க', 'இருக்கா'), ('வாங்குறாங்க', 'வாங்கறா'), ('தேடுறாங்க', 'தேடறா'), ('குறைச்சிருக்காங்க', 'குறைச்சிருக்கா'),
        ('வாங்குறதை', 'வாங்கறதை'), ('ஏத்துற', 'ஏத்தற'), ('மூடுல', 'மூட்ல'), ('குறையுது', 'குறையறது'), ('ஏற்றம்', 'ஏத்தம்'),
        ('செம', 'ரொம்ப'), ('ஃபாலோ பண்ணுங்க', 'ஃபாலோ பண்ணுங்கோ'), ('பார்த்தா', 'பாத்தா'), ('பரவாயில்ல', 'பரவாயில்லை'),
        ('போகல?', 'போகலை?'), ('லீவ் நேரம்', 'லீவு சமயம்'), ('அட்வைசர் இல்ல', 'அட்வைசர் இல்லை'), ('இறங்கி', 'இறங்கி'),
    ],
}


def dialect_text(text, dialect):
    for a, b in DIALECTS.get(dialect, []):
        text = re.sub(rf'(?<![\u0B80-\u0BFF]){re.escape(a)}(?![\u0B80-\u0BFF])', b, text)
    return text


def build(api, latest, now=None, lang='ta', public=False, dialect=None):
    now = now or datetime.now(IST)
    label, fn = LANGS[lang]
    caption, info = summary(api, latest, now, label + (' · public' if public else ''))
    script = fn(api, latest, now)
    if public: script = public_script(script, latest, now, lang)
    if lang == 'ta' and dialect: script = dialect_text(script, dialect)
    return script, caption, info, post_text(api, latest, now, lang)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    lang = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--lang=')), 'ta')
    public = '--public' in sys.argv
    dialect = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--dialect=')), None)
    out = args[0] if args else '.'
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'data')
    api = json.load(open(os.path.join(root, 'meter-api.json'), encoding='utf-8'))
    latest = json.load(open(os.path.join(root, 'latest.json'), encoding='utf-8'))
    script, caption, info, post = build(api, latest, lang=lang, public=public, dialect=dialect)
    os.makedirs(out, exist_ok=True)
    for name, text in (('script.txt', script), ('caption.txt', caption), ('info.txt', info), ('post.txt', post)):
        open(os.path.join(out, name), 'w', encoding='utf-8').write(text)
    print(script); print('--- caption'); print(caption); print('--- info'); print(info); print('--- post'); print(post)
