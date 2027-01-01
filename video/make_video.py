"""Gold Pon Status: a vertical (1080x1920) Shorts/Reels video at each market-session open. Agreed 19 Dec 2026.

  asia    Tokyo 09:00 (5:30 AM IST)                     full update: level + price, why, what to watch, follow (~60 s)
  europe  London 08:00 (1:30 PM IST, 12:30 in summer)    short: level + move since the Asia open, what to watch, follow
  us      COMEX 08:20 New York (6:50 PM IST, 5:50 summer) short: level + move since the Europe open, what to watch, follow

Public rules (SEBI finfluencer, 18 Dec): no buy/sell or lot talk, no forex talk, AI voice labelled, disclaimer at the end.
Voice: one Gemini request per paragraph (voice/google_tts.py), so slide changes and captions follow her speech.
Pictures: video/render.cjs draws the slides and caption strips; ffmpeg adds a slow zoom, cross-fades and the captions;
voice/mix.py lays the music under her (acoustic guitar on low days, Simple Mornings otherwise; the user's choice).

Usage: python3 video/make_video.py <out_dir> --session=asia|europe|us [--lang=ta|en] [--dialect=iyer]
         [--music-dir=DIR] [--prices=session-prices.json] [--record] [--fake-voice]
  --record      save this session's opening price in --prices (scheduled runs), for the next session's "since" line
  --fake-voice  tones instead of Gemini: layout and timing tests at no cost
"""
import html, json, os, re, shutil, subprocess, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'voice'))
import make_script as ms                      # noqa: E402
from mix import mix, duration, INTRO, OUTRO   # noqa: E402
sys.path.insert(0, os.path.join(HERE, 'v2'))
from timeline import timeline                 # noqa: E402
sys.path.insert(0, HERE)
import ibja, tnboard                          # noqa: E402

SESSIONS = {'asia': ('Asia/Tokyo', 9, 0), 'europe': ('Europe/London', 8, 0), 'us': ('America/New_York', 8, 20)}
PREV = {'europe': 'asia', 'us': 'europe'}
FPS, XF = 30, 0.3                 # frames per second, cross-fade between slides (s)
GAP_P, GAP_S = 0.2, 0.35          # silence between paragraphs on one slide / between slides (s)
CAP_MAX = {'ta': 60, 'en': 90}    # characters per caption strip (three lines at most)
MUSIC = ('acoustic-guitar.mp3', 'simple-mornings.mp3')   # low days / normal and better (user, 18-19 Dec)

T = {
    'ta': dict(
        kicker={'weekend': 'வார இறுதி', 'asia': 'இன்றைய தங்கம்', 'europe': 'ஐரோப்பா ஓப்பன்', 'us': 'அமெரிக்க ஓப்பன்'},
        hookSub='தங்கம் இப்போ எப்படி?',
        session={'weekend': 'வார இறுதி அப்டேட்!', 'asia': '', 'europe': 'ஐரோப்பா மார்க்கெட் இப்போ தான் திறக்குது!',
                 'us': 'அமெரிக்க மார்க்கெட் இப்போ தான் திறக்குது!'},
        since={'europe': 'ஆசிய மார்க்கெட் ஆரம்பத்துல இருந்து', 'us': 'ஐரோப்பா மார்க்கெட் ஆரம்பத்துல இருந்து'},
        sinceLabel={'europe': 'ஆசிய ஓப்பன் முதல்', 'us': 'ஐரோப்பா ஓப்பன் முதல்'},
        levelSub=['பணம் வேற பக்கம் போகுது', 'பணம் வேற பக்கம் போகலாம்', 'பெருசா மாற்றம் இல்ல',
                  'பாதுகாப்புக்கு பணம் தங்கத்துக்கு வருது', 'எல்லாரும் தங்கத்தை தேடுறாங்க'],
        why='ஏன்?', whySub=['ஒரு காரணம்', 'ரெண்டு காரணம்', 'மூணு காரணம்'],
        watch='அடுத்து கவனிக்க', watchSub='இது தான் அடுத்த திசை',
        holiday='வருஷ கடைசி லீவ் நேரம்: சின்ன நியூஸிலும் பெரிய ஆட்டம்',
        close='தினமும் காலை அப்டேட்', closeSub='ஆசிய மார்க்கெட் ஓப்பனிங்கில்',
        follow='ஃபாலோ பண்ணுங்க!',
        disc='AI குரல். கல்வி நோக்கத்துக்காக மட்டும், முதலீட்டு ஆலோசனை இல்ல. செபி ரெஜிஸ்டர்டு அட்வைசர் இல்ல.',
        follow_mark='தினமும் தங்கம் அப்டேட்டுக்கு', price_mark='விலையைப் பார்த்தா', ask_mark=' இப்போ நிலைமை',
        good_mark='ஆனா ஒரு நல்ல விஷயம்', warn_mark='ஆனா ஒரு சின்ன கவலை',
        ev={'cpi': 'அமெரிக்க CPI பணவீக்கம்', 'pce': 'PCE பணவீக்கம்', 'gdp': 'அமெரிக்க GDP',
            'jobs': 'அமெரிக்க வேலைவாய்ப்பு டேட்டா', 'fomc': 'ஃபெட் வட்டி முடிவு'},
        brand=['கோல்ட் பொன் ஸ்டேட்டஸ', 'தங்கம்ம்ம்ம், தங்கம், தங்கம்'],
    ),
    'en': dict(
        kicker={'weekend': 'Weekend', 'asia': "Today's gold", 'europe': 'Europe open', 'us': 'US open'},
        hookSub="How's gold right now?",
        session={'weekend': "Here's your weekend update.", 'asia': '', 'europe': 'The European market is just opening.',
                 'us': 'The US market is just opening.'},
        since={'europe': 'Since the Asian open', 'us': 'Since the European open'},
        sinceLabel={'europe': 'since Asia open', 'us': 'since Europe open'},
        levelSub=['Money is moving elsewhere', 'Money may move elsewhere', 'No big change',
                  'Money is coming in for safety', 'Everyone wants gold'],
        why='Why?', whySub=['One reason', 'Two reasons', 'Three reasons'],
        watch='What to watch', watchSub='This could set the next move',
        holiday='Year-end holidays: small news, big swings',
        close='Every morning', closeSub='At the Asian market open',
        follow='Follow for more!',
        disc='AI voice. For educational purposes only, not investment advice. Not a SEBI-registered advisor.',
        follow_mark='Follow Gold Pon Status', price_mark='Looking at the price', ask_mark=' Want to know where',
        good_mark='But one good thing', warn_mark='But one small worry',
        ev={k: v.replace(' data', '').replace("Fed's interest rate decision", 'Fed rate decision') for k, v in ms.EVENT_EN.items()},
        brand=['Gold Pon Status', 'gold, gold, gold'],
    ),
}
# reason sentences (exactly as make_script writes them, before any dialect) -> short card labels
REASONS = {
    'ta': {
        'அமெரிக்க ஃபெட். அவங்க இன்னும் வட்டியை ஏத்துற மூடுல தான் இருக்காங்க.': 'ஃபெட்: வட்டி உயர்வு மூட்',
        'டாலர் செம ஸ்ட்ராங்கா இருக்கு.': 'டாலர் செம ஸ்ட்ராங்',
        'அமெரிக்காவுல வட்டி இன்னும் உயரத்துல இருக்கு.': 'அமெரிக்க வட்டி இன்னும் உயரம்',
        'அமெரிக்க வட்டியும், டாலரும் இறங்குது. அது தங்கத்துக்கு நல்லது.': 'வட்டி, டாலர் இறங்குது',
        'கோல்ட் ஈ டி எஃப்ல இருந்து பணம் வெளியே போயிட்டு இருக்கு.': 'கோல்ட் ETF-ல இருந்து பணம் வெளியே',
        'மத்திய வங்கிகள் தங்கம் வாங்குறதை குறைச்சிருக்காங்க.': 'மத்திய வங்கிகள் வாங்குறது குறைவு',
        'தங்கம் வாங்குறவங்க கம்மியா இருக்காங்க.': 'தங்கம் வாங்குறவங்க கம்மி',
        'ஈ டி எஃப், மத்திய வங்கிகள்னு எல்லாரும் தங்கம் வாங்குறாங்க.': 'ETF, மத்திய வங்கிகள் வாங்குறாங்க',
        'உலகத்துல பதற்றம், மார்க்கெட்ல பயம், இது ரெண்டும் தங்கத்துக்கு சப்போர்ட்.': 'உலக பதற்றம், மார்க்கெட் பயம்',
        'மார்க்கெட்ல பெருசா பயம் இல்ல, அதனால பாதுகாப்பு தேவையும் கம்மி.': 'மார்க்கெட்ல பயம் இல்ல',
        'விலைவாசி இன்னும் ஏறிட்டே இருக்கு, அதனால வட்டி உயர்வு பயம்.': 'விலைவாசி ஏற்றம்: வட்டி பயம்',
        'விலைவாசி ஏற்றம் கொஞ்சம் குறையுது, அது ஒரு ஆறுதல்.': 'விலைவாசி ஏற்றம் குறையுது',
        'விலைவாசி ஏறுது, அது தங்கத்துக்கு சப்போர்ட்.': 'விலைவாசி ஏற்றம்: தங்கத்துக்கு சப்போர்ட்',
        'விலைவாசி ஏற்றம் கம்மியா இருக்கு.': 'விலைவாசி ஏற்றம் கம்மி',
        'கடன் மார்க்கெட்ல டென்ஷன். அப்படி நேரத்துல, தங்கமும் முதல்ல விழலாம்.': 'கடன் மார்க்கெட்ல டென்ஷன்',
    },
    'en': {
        "the US Fed. They're still in the mood to raise interest rates.": 'Fed still in rate-hike mood',
        'the dollar is super strong.': 'The dollar is very strong',
        'US interest rates are still high.': 'US rates are still high',
        "US rates and the dollar are coming down, and that's good for gold.": 'US rates and the dollar falling',
        'money is flowing out of gold ETFs.': 'Money leaving gold ETFs',
        'central banks have cut back on buying gold.': 'Central banks buying less',
        'fewer people are buying gold.': 'Fewer people buying gold',
        'ETFs and central banks are buying gold.': 'ETFs and central banks buying',
        'world tensions and market fear are supporting gold.': 'World tension and market fear',
        "there's not much fear in the market, so less need for safety.": 'Little fear in markets',
        'prices are still rising, so people fear more rate hikes.': 'Inflation is still hot',
        "price rises are slowing down a bit, and that's a small relief.": 'Inflation is easing',
        'prices are rising, and that supports gold.': 'Rising prices support gold',
        'price rises are low.': 'Inflation is low',
        "there's tension in the credit market, and at times like that, gold can fall first too.": 'Credit market stress',
    },
}
REASON_ICON = ['fed', 'dollar', 'rates', 'ratesdown', 'etf', 'cb', 'buyers', 'cbbuy', 'fear', 'calm', 'influp', 'infldown', 'influpg', 'infllow', 'credit']
V2 = {   # words on the v2 cards and section labels
    'ta': dict(sess={'asia': ('ஆசிய மார்க்கெட்', 'இப்போ திறக்குது'), 'weekend': ('வார இறுதி', 'மார்க்கெட் லீவு · திங்கள் திறக்கும்')},
               meter='ஆர்வம் மீட்டர்', now='தங்கம் இப்போ', world='உலக அளவில்', reason='காரணம் {}', good='ஆனா ஒரு நல்ல விஷயம்', warn='ஒரு சின்ன கவலை',
               holiday=('வருஷ கடைசி லீவு', 'சின்ன நியூஸ், பெரிய ஆட்டம்'), daily='தினமும் காலை அப்டேட்', edu=('கல்விக்காக மட்டும்', 'செபி ரெஜிஸ்டர்டு அட்வைசர் இல்லை · AI குரல்'),
               next='அடுத்து', sebi='செபி', ords=['முதல்ல', 'ரெண்டாவது', 'மூணாவது'], other='ஆனா ஒரு', bigInv='பெரிய முதலீட்டாளர்கள்'),
    'en': dict(sess={'asia': ('Asian market', 'Opening now'), 'weekend': ('Weekend', 'Markets closed · open Monday')},
               meter='INTEREST METER', now='Gold right now', world='worldwide', reason='Reason {}', good='One good thing', warn='One small worry',
               holiday=('Year-end holidays', 'Small news, big swings'), daily='Every morning', edu=('Educational only', 'Not a SEBI-registered advisor · AI voice'),
               next='NEXT', sebi='SEBI', ords=['First', 'Second', 'Third'], other='But one', bigInv='Big investors'),
}
KIZHAMAI = ['திங்கட்கிழமை', 'செவ்வாய்க்கிழமை', 'புதன்கிழமை', 'வியாழக்கிழமை', 'வெள்ளிக்கிழமை', 'சனிக்கிழமை', 'ஞாயிற்றுக்கிழமை']
KIZH_ACC = ['திங்களை', 'செவ்வாயை', 'புதனை', 'வியாழனை', 'வெள்ளியை', 'சனியை', 'ஞாயிறை']   # 'than Monday' etc., for the thumbnail
WEEKDAY = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def run(cmd):
    subprocess.run(cmd, check=True)


# ---------- price: live spot now, and the price at the previous session's open ----------
def live_gold(api):
    try:
        req = urllib.request.Request('https://api.gold-api.com/price/XAU', headers={'User-Agent': 'gold-pon-status'})
        with urllib.request.urlopen(req, timeout=15) as r:
            p = float(json.load(r)['price'])
        if p > 0: return p
    except Exception as e:
        print('live gold price unavailable, using the meter price:', e)
    return float(api['market']['gold'])


HOLIDAYS = {   # world gold market closed on a weekday: (kicker, greeting in the hook, card title, card line)
    '01-01': dict(ta=('புது வருஷம்', 'இனிய புத்தாண்டு வாழ்த்துகள்!'), en=('New Year', 'Happy New Year!')),
    '12-25': dict(ta=('கிறிஸ்துமஸ்', 'இனிய கிறிஸ்துமஸ் வாழ்த்துகள்!'), en=('Christmas', 'Merry Christmas!')),
    '2027-03-26': dict(ta=('குட் ஃப்ரைடே', 'இன்னிக்கு குட் ஃப்ரைடே!'), en=('Good Friday', "It's Good Friday!"))}


def holiday_words(now, lang):
    h = HOLIDAYS.get(now.strftime('%Y-%m-%d')) or HOLIDAYS.get(now.strftime('%m-%d'))
    if not h: return False
    name, greet = h[lang]
    T[lang]['kicker']['weekend'], T[lang]['session']['weekend'] = name, greet
    V2[lang]['sess']['weekend'] = (name, 'உலக மார்க்கெட் லீவு' if lang == 'ta' else 'World markets closed')
    return True


ASK = dict(ta=['நீங்க தங்கம் வாங்கினா நகையாவா, காயினாவா?', 'உங்க ஊர் எது? கமெண்ட்ல சொல்லுங்க.', 'தங்கமா, வெள்ளியா? உங்க சாய்ஸ் என்ன?', 'கடைசியா எப்போ தங்கம் வாங்கினீங்க?',
               'மாசா மாசம் நகை சீட்டு போடறீங்களா? ஆமா / இல்ல.', 'தங்கம் வாங்க உங்களுக்கு பிடிச்ச நாள் எது?', 'நாளைக்கு எந்த நேரத்துல ரேட் வேணும்: காலையா, மாலையா?'],
           en=['Jewellery or coin: what would you buy?', 'Which city are you watching from?', 'Gold or silver: what is your pick?', 'When did you last buy gold?',
               'Do you have a monthly gold savings plan? Yes or no.', 'Which day do you like to buy gold on?', 'When do you want the rate: morning or evening?'])


def captions(lang, data, latest, now, ib, tn, price):
    """Ready-to-paste texts for YouTube and Instagram (user, 1 Jan 2027). An older Chennai rate always carries its day."""
    ta = lang == 'ta'; R = lambda n: f"₹{int(round(n)):,}"; iso = now.date().isoformat()
    day = f"{now.day} {ms.MONTHS[now.month - 1]}" if ta else f"{now.day} {now.strftime('%B')}"
    mv = lambda c: '' if c is None else ((' (மாற்றம் இல்லை)' if ta else ' (no change)') if abs(c) < 0.5 else f" ({'+' if c > 0 else '-'}{R(abs(c))})")
    fresh = bool(tn) and tn['d'] == iso; when = ''
    if tn and not fresh:
        d = date.fromisoformat(tn['d']); when = f" ({d.day} {ms.MONTHS[d.month - 1]} ரேட்)" if ta else f" ({d.day} {d.strftime('%b')} rate)"
    w = thumb_data(lang, data, latest, now, ib, tn, price)['world']
    world = f"${price:,.0f}" + (f" ({w['ref']} {w['chg']:+.1f}%)" if ta else f" ({w['chg']:+.1f}% {w['ref']})") if w.get('chg') is not None else f"${price:,.0f}"
    rows = []
    if tn:
        rows += [f"சென்னை 22K{when}: 1 கிராம் {R(tn['g22'])}{mv(tn.get('ch22'))} · 1 பவுன் {R(tn['g22'] * 8)}" if ta else
                 f"Chennai 22K{when}: {R(tn['g22'])} per gram{mv(tn.get('ch22'))}, {R(tn['g22'] * 8)} for 8 grams"]
        if tn.get('ag'): rows += [f"வெள்ளி: {R(tn['ag'])}/கிராம்" if ta else f"Silver, Chennai: {R(tn['ag'])} per gram"]
    if ib and (not ta or not tn):
        d = date.fromisoformat(ib['d']); dd = f"{d.day} {ms.MONTHS[d.month - 1]}" if ta else f"{d.day} {d.strftime('%b')}"
        rows += [f"IBJA ({dd}): 24K {R(ib['g24'] / 10)} · 22K {R(ib['g22'] / 10)}/" + ('கிராம்' if ta else 'gram') + mv(ib['ch22_pavun'] / 8)]
    rows += [('உலக தங்கம்: ' if ta else 'World gold: ') + world]
    kd = [f"{c['day']} {c['mon'] if ta else c['mon'].title()}: {c['title']}" + (f", {c['sub']}" if 'IST' in c['sub'] else '') for _, c in key_dates(latest, now, lang, 3)]
    ask = ASK[lang][now.toordinal() % 7]; rate = f"22K {R(tn['g22'])}" if tn else f"22K {R(ib['g22'] / 10)}" if ib else ''
    hol = HOLIDAYS.get(now.strftime('%m-%d')); greet = f"{hol[lang][1]} 🎉\n\n" if hol else ''
    note = 'AI குரல் · கல்விக்காக மட்டும் · Not SEBI-registered' if ta else 'AI voice · Educational only · Not SEBI-registered'
    gst = 'GST, சேதாரம் சேர்க்கவில்லை.' if ta else 'Rates are without GST and making charges.'
    tags = '#GoldPonStatus #தங்கம்விலை #goldratetoday #chennaigoldrate ' if ta else '#GoldPonStatus #goldratetoday #goldprice #chennaigoldrate '
    if ta: title = f"{'இன்றைய தங்கம் விலை' if fresh else 'தங்கம் காலை அப்டேட்'} {day} | சென்னை {rate}{when} | Gold rate today #shorts"
    else: title = f"{'Gold Rate Today' if fresh else 'Gold Morning Update'} {day} | Chennai {rate}{when} #shorts"
    dates = ('\n\n' + ('அடுத்த முக்கிய தேதிகள்:' if ta else 'Dates to watch (India time):') + '\n' + '\n'.join(kd)) if kd else ''
    return dict(title=title, desc=greet + '\n'.join(rows) + dates + f'\n\n{gst}\n{note}\n\n{tags}#shorts', pin=rows[0] + f'\n{ask} 👇',
                ig=(f'தங்கம் விலை · {day} ✨' if ta else f'Gold rate · {day} ✨') + '\n\n' + greet + '\n'.join(rows) + f"\n\n{gst} " +
                   ('தங்கம் வாங்க யோசிக்கற நண்பருக்கு அனுப்புங்க.' if ta else 'Send this to someone planning to buy gold.') + f'\n{ask} 👇\n\n{note}\n\n{tags}' + ('#tamilreels' if ta else '#reels'))


def check_move(latest, price):
    """The % move comes from COMEX futures, the dollar price from spot. They normally differ by about 0.3%. If they are
    more than 0.8% apart, the futures price is old: show no % at all, never a wrong one (31 Dec 2026)."""
    gm = (latest.get('move') or {}).get('gold') or {}
    if gm.get('now') and gm.get('chg') is not None and abs(gm['now'] / price - 1) > 0.008:
        print(f"::warning::gold % left out: futures {gm['now']:.0f} is too far from spot {price:.0f} (old price?)")
        gm['chg'], gm['refSettled'] = None, False


def day_note(now, lang):
    """One hand-checked line for one date (video/day_note.json): why gold moved today. Ignored on every other day."""
    try:
        n = json.load(open(os.path.join(HERE, 'day_note.json'), encoding='utf-8'))
        return n[lang] if n.get('d') == now.date().isoformat() else None
    except Exception:
        return None


def previous_open(prices, session, now_utc):
    want = PREV.get(session)
    for e in reversed(prices):
        at = datetime.fromisoformat(e['at'])
        if e['s'] == want and timedelta(0) < now_utc - at < timedelta(hours=14):
            return e['p']
    return None


# ---------- words ----------
def ta_pct(x):
    x = round(abs(x), 1)
    return ms.pct(x) if x >= 1 else f'புள்ளி {ms.ONES[int(round(x * 10)) % 10]} சதவீதம்'


def r10(p):
    return int(round(p / 10.0)) * 10


def move_line(lang, session, latest, now, price, prev):
    """The price sentence for this session, and (change %, label) for the slide."""
    if session in ('asia', 'weekend'):
        gm = (latest.get('move') or {}).get('gold')
        if gm and gm.get('refSettled') and gm.get('chg') is not None:
            c, d = gm['chg'], date.fromisoformat(gm['d'])
            days = (now.date() - d).days
            if days == 0 and gm.get('prevD'):   # the move is still running today: say "since <last close>", not "yesterday" (22 Dec fix)
                pd = date.fromisoformat(gm['prevD']); pdays = (now.date() - pd).days
                if lang == 'ta':
                    ref = ('நேத்து' if pdays <= 1 else KIZHAMAI[pd.weekday()]) + ' க்ளோஸை விட'
                    s = (f"{ref}, தங்கம் {ta_pct(c)} {'ஏறியிருக்கு' if c > 0 else 'இறங்கியிருக்கு'}." if abs(c) >= 0.2
                         else f'{ref}, தங்கம் பெருசா நகரல.') + f' இப்போ {ms.dollars(price)} கிட்ட இருக்கு.'
                    return ms.talk(s), (c, ref)
                ref = f"since {'yesterday' if pdays <= 1 else WEEKDAY[pd.weekday()]}'s close"
                s = (f"{ref[0].upper() + ref[1:]}, gold is {'up' if c > 0 else 'down'} {abs(c):.1f} percent." if abs(c) >= 0.2
                     else f'{ref[0].upper() + ref[1:]}, gold has hardly moved.') + f" Right now it's near {r10(price):,} dollars."
                return s, (c, ref)
            if lang == 'ta':
                ref = 'நேத்து' if days <= 1 else KIZHAMAI[d.weekday()]
                s = (f"{ref} தங்கம் {ta_pct(c)} {'ஏறிச்சு' if c > 0 else 'இறங்கிச்சு'}." if abs(c) >= 0.2 else f'{ref} தங்கம் பெருசா நகரல.') + \
                    f' இப்போ {ms.dollars(price)} கிட்ட இருக்கு.'
                return ms.talk(s), (c, ref)
            ref = 'Yesterday' if days <= 1 else f'On {WEEKDAY[d.weekday()]}'
            s = (f"{ref}, gold {'rose' if c > 0 else 'fell'} {abs(c):.1f} percent." if abs(c) >= 0.2 else f'{ref}, gold hardly moved.') + \
                f" Right now it's near {r10(price):,} dollars."
            return s, (c, ref.lower())
    elif prev:
        c = (price / prev - 1) * 100
        since = T[lang]['since'][session]
        if lang == 'ta':
            s = (f"{since}, தங்கம் {ta_pct(c)} {'ஏறி' if c > 0 else 'இறங்கி'}, இப்போ {ms.dollars(price)} கிட்ட இருக்கு." if abs(c) >= 0.1
                 else f'{since}, தங்கம் பெருசா நகரல. இப்போ {ms.dollars(price)} கிட்ட இருக்கு.')
            return ms.talk(s), (c, T[lang]['sinceLabel'][session])
        s = (f"{since}, gold is {'up' if c > 0 else 'down'} {abs(c):.1f} percent, near {r10(price):,} dollars." if abs(c) >= 0.1
             else f"{since}, gold has hardly moved. It's near {r10(price):,} dollars.")
        return s, (c, T[lang]['sinceLabel'][session])
    s = ms.talk(f'இப்போ தங்கம் {ms.dollars(price)} கிட்ட இருக்கு.') if lang == 'ta' else f"Gold is near {r10(price):,} dollars right now."
    return s, (None, '')


# ---------- script + slide data ----------
# ---------- India rates (IBJA), added 19 Dec at the user's request ----------
def ta_amount(n):
    """Rupee amounts in Tamil words, up to lakhs (make_script's num() stops at 9,999)."""
    n = int(n)
    if n >= 100000:
        l, r = divmod(n, 100000)
        head = 'ஒரு லட்சம்' if l == 1 else f'{ta_amount(l)} லட்சம்'
        return head if r == 0 else head[:-2] + 'த்து ' + ta_amount(r)
    if n >= 10000:
        th, r = divmod(n, 1000)
        w = ms.num(th)
        base = w[:-1] + 'ா' if w.endswith('ு') else w + ' ஆ'
        return base + ('யிரம்' if r == 0 else 'யிரத்து ' + ms.num(r))
    return ms.num(n)


def ib_ref(lang, ib, now, evening=True):
    d = date.fromisoformat(ib['d']); days = (now.date() - d).days
    if lang == 'ta':
        return ('நேத்து' if days <= 1 else KIZHAMAI[d.weekday()]) + (' மாலை' if evening else '')
    return ('yesterday' if days <= 1 else f'on {WEEKDAY[d.weekday()]}') + (' evening' if evening else '')


def rate_para(lang, ib, now):
    """22K per sovereign (8 g) and its change, silver per gram, and the GST/making-charges note."""
    p22, c22, ag = r10(ib['g22_pavun']), r10(ib['ch22_pavun']), int(round(ib['ag_g']))
    if lang == 'ta':
        s = (f"இந்தியாவுல, ஐ பி ஜே ஏ விலைப்படி, {ib_ref('ta', ib, now)}, இருபத்தி இரண்டு கேரட் தங்கம் ஒரு பவுன், {ta_amount(p22)} ரூபாய். "
             + ('முந்தின நாளை விட பெருசா மாற்றம் இல்ல. ' if abs(c22) < 10 else
                f"முந்தின நாளை விட, {ta_amount(abs(c22))} ரூபாய் {'கூடுதல்' if c22 > 0 else 'குறைவு'}. ")
             + f'வெள்ளி ஒரு கிராம், {ta_amount(ag)} ரூபாய். கடை விலையில, ஜி எஸ் டி, சேதாரம் சேரும்.')
        return ms.talk(s)
    return (f"In India, as per IBJA, {ib_ref('en', ib, now)}, 22-carat gold was {p22:,} rupees a sovereign. "
            + ('About the same as the day before. ' if abs(c22) < 10 else
               f"That's {abs(c22):,} rupees {'more' if c22 > 0 else 'less'} than the day before. ")
            + f'Silver was {ag} rupees a gram. Shop prices add GST and making charges.')


def ib_card(lang, ib, now):
    if not ib: return None
    d = date.fromisoformat(ib['d'])
    day = f"{d.day} {ms.MONTHS[d.month - 1]}" if lang == 'ta' else d.strftime('%d %b').lstrip('0').upper()
    u = (dict(flat='மாற்றம் இல்ல', pavun='பவுன்', gram='1 கிராம்', g10='10 கிராம்', kg='கிலோ', world='உலக விலை', head=f'IBJA · {day} மாலை', silver='வெள்ளி · IBJA',
              note='GST, சேதாரம் சேர்க்கவில்லை') if lang == 'ta' else
         dict(flat='no change', pavun='sovereign', gram='1 g', g10='10 g', kg='kg', world='World price', head=f'IBJA · {day} CLOSING', silver='SILVER · IBJA',
              note='Without GST & making charges'))
    return dict(ib, u=u)


def build(api, latest, now, lang, session, dialect, price, prev, ib=None):
    L = T[lang]
    base = ms.LANGS[lang][1](api, latest, now)                    # private note, before any dialect
    pub = ms.public_script(base, latest, now, lang).strip().split('\n')
    hook, level, why, close = pub[0], pub[1], pub[2], pub[-1]
    brand = 'இது கோல்ட் பொன் ஸ்டேட்டஸ்!' if lang == 'ta' else 'This is Gold Pon Status!'
    hook = hook.replace(brand, (brand + ' ' + L['session'][session]).strip())
    if L['ask_mark'] in hook:              # videos get to the point: no "want to know how things stand?" (first 3 s matter)
        hook = hook[:hook.index(L['ask_mark'])]
    i = level.find(L['price_mark'])
    level = (level[:i] if i >= 0 else level).strip()
    line, (chg, chg_label) = move_line(lang, session, latest, now, price, prev)
    level = f'{level} {line}'
    i = close.find(L['follow_mark'])
    watch, follow = close[:i].strip(), close[i:].strip()

    paras, roles = [(1, hook), (1, level)], ['hook', 'level']
    if ib: paras.insert(1, (1, rate_para(lang, ib, now))); roles.insert(1, 'rate')
    if session in ('asia', 'weekend'): paras.append((2, why)); roles.append('why')
    if watch: paras.append((3, watch)); roles.append('watch')
    paras.append((4, follow)); roles.append('follow')
    n_line = len(re.split(r'(?<=[.!?])\s+', line.strip()))
    if lang == 'ta' and dialect:
        paras = [(s, ms.dialect_text(t, dialect)) for s, t in paras]

    # reason cards from the private note's "why" paragraph (sentences are a fixed set)
    w = base.split('\n')[2]
    cut = min([w.find(m) for m in (L['good_mark'], L['warn_mark']) if w.find(m) >= 0] or [len(w)])
    found = sorted((w.find(k), k) for k in REASONS[lang] if w.find(k) >= 0)
    reasons = [REASONS[lang][k] for pos, k in found if pos < cut][:3]
    other = [REASONS[lang][k] for pos, k in found if pos > cut][:1]
    kind = 'good' if w.find(L['good_mark']) >= 0 else 'warn'
    keys = list(REASONS[lang])
    icons = [REASON_ICON[keys.index(k)] for pos, k in found if pos < cut][:3]
    other_icon = ([REASON_ICON[keys.index(k)] for pos, k in found if pos > cut] or [''])[0]

    m = api['meter']['value']; k = ms.level_index(m)
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and e.get('hoursAway', 0) >= 0]
    evd = None
    if ev and watch:
        at = ev[0]['at']; t = datetime.fromisoformat(at.replace('Z', '+00:00')).astimezone(ms.IST)
        names = [L['ev'].get(e.get('kind'), e.get('name', '')) for e in ev if e['at'] == at]
        evd = dict(mon=ms.MONTHS[t.month - 1] if lang == 'ta' else t.strftime('%b').upper(), day=str(t.day),
                   time=t.strftime('%I:%M %p').lstrip('0') + ' IST', name=' + '.join(names))
    if not evd:                                   # nothing on the calendar: the holiday line goes on the last slide
        paras = [(4 if s == 3 else s, t) for s, t in paras]
    if session in ('asia', 'weekend') and not reasons:
        print('::warning::no reason card matched the "why" paragraph; check REASONS in video/make_video.py')
    md = (now.month, now.day)
    labels = dict(hook=L['kicker'][session], hookSub=L['hookSub'],
                  levelWord=(f"ஆர்வம் {ms.LEVEL_WORD['ta'][k]}" if lang == 'ta' else f"Interest: {ms.LEVEL_WORD['en'][k]}"),
                  levelSub=L['levelSub'][k], why=L['why'], whySub=L['whySub'][max(0, len(reasons) - 1)],
                  watch=L['watch'], watchSub=L['watchSub'],
                  holiday=L['holiday'] if (md >= (12, 15) or md <= (1, 6)) else '',
                  close=L['close'], closeSub=L['closeSub'], follow=L['follow'], disc=L['disc'])
    if lang == 'ta' and dialect:
        labels = {a: ms.dialect_text(b, dialect) for a, b in labels.items()}
        reasons = [ms.dialect_text(r, dialect) for r in reasons]
        other = [ms.dialect_text(r, dialect) for r in other]
    data = dict(brand='GOLD PON STATUS', date=now.strftime('%d %b %Y').lstrip('0'), level=m, gold=price,
                chg=None if chg is None else round(chg, 2), chgLabel=chg_label, t=labels, reasons=reasons,
                good=other[0] if other else '', goodKind=kind, ev=evd,
                slides=sorted({s for s, _ in paras}), ibja=ib_card(lang, ib, now), roles=roles, icons=icons, otherIcon=other_icon, nLine=n_line, k=k, session=session)
    return paras, data, (k, chg, chg_label)


# ---------- captions ----------
def chunks(text, limit):
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    merged = []
    for p in parts:
        if merged and len(merged[-1]) < 14: merged[-1] += ' ' + p      # "Heyyy!" joins the next sentence
        else: merged.append(p)
    out = []
    for s in merged:
        while len(s) > limit:
            cut = s.rfind(', ', 0, limit)
            if cut < limit // 3: cut = s.rfind(' ', 0, limit)
            if cut <= 0: break
            out.append(s[:cut + 1].strip()); s = s[cut + 1:].strip()
        out.append(s)
    return [c for c in out if c]


def mark(text, lang, level_word):
    h = html.escape(text, quote=False)
    for phrase in T[lang]['brand'] + [level_word]:
        h = re.sub(re.escape(html.escape(phrase, quote=False)) + r'\S*', lambda m: f'<em>{m.group(0)}</em>', h, count=1)
    return h


# ---------- voice ----------
def synth(paras, lang, out, fake):
    files = []
    for i, (_, text) in enumerate(paras):
        t, o = os.path.join(out, f'p{i}.txt'), os.path.join(out, f'p{i}.ogg')
        open(t, 'w', encoding='utf-8').write(text + '\n')
        if fake:
            secs = max(1.5, len(text.replace(' ', '')) * (0.075 if lang == 'ta' else 0.055))
            run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', f'sine=frequency=330:duration={secs:.2f}',
                 '-af', 'volume=0.15', '-c:a', 'libopus', o])
        else:
            loc = 'ta-IN' if lang == 'ta' else 'en-IN'
            run([sys.executable, os.path.join(ROOT, 'voice', 'google_tts.py'), t, o,
                 f"{loc}-Chirp3-HD-{os.environ.get('VOICE') or 'Leda'}", os.environ.get('RATE') or '1.0',
                 '--model=' + (os.environ.get('TTS_MODEL') or 'gemini-2.5-flash-tts')])
        files.append(o)
    return files


def join_voice(files, slides, out, speed=1.0):
    """Paragraph clips joined with short pauses -> voice.wav; returns each paragraph's (start, length) in it."""
    trim = 'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08'
    ins, graph, labels, t, times = [], [], [], 0.0, []
    for i, f in enumerate(files):
        w = f.rsplit('.', 1)[0] + '.wav'                         # paragraph without the silence at its ends
        run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f, '-af', f'aresample=48000,aformat=channel_layouts=mono,atempo={speed},{trim},areverse,{trim},areverse', w])
        if i:
            gap = GAP_S if slides[i] != slides[i - 1] else GAP_P
            graph.append(f'anullsrc=r=48000:cl=mono,atrim=0:{gap}[g{i}]'); labels.append(f'[g{i}]'); t += gap
        ins += ['-i', w]
        graph.append(f'[{i}:a]anull[a{i}]'); labels.append(f'[a{i}]')
        d = duration(w); times.append((t, d)); t += d
    graph.append(''.join(labels) + f'concat=n={len(labels)}:v=0:a=1[v]')
    path = os.path.join(out, 'voice.wav')
    run(['ffmpeg', '-y', '-loglevel', 'error', *ins, '-filter_complex', ';'.join(graph), '-map', '[v]', '-c:a', 'pcm_s16le', path])
    return path, times


def voice_only(voice, out):
    total = INTRO + duration(voice) + OUTRO; d = int(INTRO * 1000)
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', voice, '-af',
         f'aresample=48000,pan=stereo|c0=c0|c1=c0,adelay={d}|{d},apad=whole_dur={total:.2f},loudnorm=I=-16:TP=-1.5:LRA=11',
         '-t', f'{total:.2f}', '-c:a', 'aac', '-b:a', '160k', out])
    return total


# ---------- video ----------
def make(paras, data, lang, level_word, out, fake, music):
    out = os.path.abspath(out)                    # the caption list names files by full path
    os.makedirs(out, exist_ok=True)
    slide_of = [s for s, _ in paras]
    files = synth(paras, lang, out, fake)
    voice, times = join_voice(files, slide_of, out)
    audio = os.path.join(out, 'audio.m4a')
    total = mix(voice, music, audio) if music else voice_only(voice, audio)

    # slide spans: a slide starts halfway through the pause before its first paragraph
    order = data['slides']
    starts = [0.0] + [INTRO + times[slide_of.index(s)][0] - GAP_S / 2 for s in order[1:]]
    ends = starts[1:] + [total]
    # captions: sentences spread over each paragraph by length; each stays up until the next one
    caps, plist = [], []
    for i, (s, text) in enumerate(paras):
        p0 = INTRO + times[i][0]
        p1 = INTRO + times[i + 1][0] if i + 1 < len(paras) and slide_of[i + 1] == s else ends[order.index(s)]
        cs = chunks(text, CAP_MAX[lang]); w = [max(4, len(c.replace(' ', ''))) for c in cs]
        speak = times[i][1]; t = p0
        for j, (c, n) in enumerate(zip(cs, w)):
            t1 = p1 if j == len(cs) - 1 else t + speak * n / sum(w)
            caps.append((s, t, t1, len(plist))); plist.append(mark(c, lang, level_word)); t = t1
    data = dict(data, capList=plist)
    dj = os.path.join(out, 'slides.json')
    json.dump(data, open(dj, 'w', encoding='utf-8'), ensure_ascii=False)
    run(['node', os.path.join(HERE, 'render.cjs'), dj, out])

    ins, graph, n = [], [], 0
    for k, s in enumerate(order):
        span = ends[k] - starts[k]; L = span + (XF if k < len(order) - 1 else 0)
        ins += ['-i', os.path.join(out, f'bg-{s}.png')]
        N = max(1, round(L * FPS))
        graph.append(f"[{n}:v]scale=1620:2880,zoompan=z='1+0.035*on/{N}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                     f":d={N}:s=1080x1920:fps={FPS},setsar=1,trim=duration={L:.3f},format=yuv420p[s{k}]")
        n += 1
    cur, off = 's0', 0.0
    for k in range(1, len(order)):
        off += ends[k - 1] - starts[k - 1]
        graph.append(f'[{cur}][s{k}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{k}]'); cur = f'x{k}'
    blank = os.path.join(out, 'cap-blank.png')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=0x00000000:s=1080x1920,format=rgba', '-frames:v', '1', blank])
    lines, t = ['ffconcat version 1.0'], 0.0
    for (_, t0, t1, ci) in sorted(caps, key=lambda c: c[1]):
        if t0 > t + 0.01: lines += [f"file '{blank}'", f'duration {t0 - t:.3f}']
        lines += [f"file '{os.path.join(out, f'cap-{ci}.png')}'", f'duration {t1 - max(t0, t):.3f}']; t = t1
    lines += [f"file '{blank}'", f'duration {max(0.1, total - t):.3f}', f"file '{blank}'"]
    open(os.path.join(out, 'caps.ffconcat'), 'w').write('\n'.join(lines) + '\n')
    ins += ['-f', 'concat', '-safe', '0', '-i', os.path.join(out, 'caps.ffconcat')]
    graph.append(f'[{n}:v]fps={FPS},format=rgba[cc];[{cur}][cc]overlay=0:0:eof_action=pass,format=yuv420p[v]'); n += 1
    mp4 = os.path.join(out, 'video.mp4')
    run(['ffmpeg', '-y', '-loglevel', 'error', *ins, '-i', audio, '-filter_complex', ';'.join(graph),
         '-map', '[v]', '-map', f'{n}:a', '-t', f'{total:.3f}', '-r', str(FPS),
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'copy',
         '-movflags', '+faststart', mp4])
    return mp4, total


# ---------- v2 script: rates first, short on quiet days (user, 19 Dec afternoon) ----------
QUIET_PCT, QUIET_METER = 0.5, 3.0     # 22K gram move under 0.5% and meter move under 3 points = quiet day: short video


def tn_ref(lang, tn, now):
    d = date.fromisoformat(tn['d']); days = (now.date() - d).days
    part = {'Morning': ('காலை', 'morning'), 'Evening': ('மதியம்', 'afternoon')}.get(tn['slot'], ('', ''))
    if lang == 'ta':
        return (('இன்னைக்கு' if days == 0 else 'நேத்து' if days == 1 else KIZHAMAI[d.weekday()]) + ' ' + part[0]).strip()
    return ('this ' + part[1] if days == 0 else ('yesterday ' if days == 1 else f'on {WEEKDAY[d.weekday()]} ') + part[1]).strip()


def change_words(lang, c, vs_ta, vs_en):
    c = int(round(c))
    if lang == 'ta':
        return f'{vs_ta} மாற்றம் இல்ல' if c == 0 else f"{vs_ta}, {ta_amount(abs(c))} ரூபாய் {'கூடுதல்' if c > 0 else 'குறைவு'}"
    return f'the same as {vs_en}' if c == 0 else f"{abs(c):,} rupees {'more' if c > 0 else 'less'} than {vs_en}"


def ibja_para(lang, ib, now):
    g24, g22, c22 = round(ib['g24'] / 10), round(ib['g22'] / 10), (ib['ch22_pavun'] / 8)
    if lang == 'ta':
        return ms.talk(f"ஐ பி ஜே ஏ விலைப்படி, {ib_ref('ta', ib, now)}, {ms.num(24)} கேரட் ஒரு கிராம், {ta_amount(g24)} ரூபாய். "
                       f"{ms.num(22)} கேரட் ஒரு கிராம், {ta_amount(g22)} ரூபாய், {change_words('ta', c22, 'முந்தின நாளை விட', '')}.")
    return (f"As per IBJA, {ib_ref('en', ib, now)}, 24-carat gold was {g24:,} rupees a gram, and 22-carat {g22:,} rupees a gram, "
            f"{change_words('en', c22, '', 'the day before')}.")


def tn_para(lang, tn, now):
    g22, ag = int(round(tn['g22'])), (int(round(tn['ag'])) if tn.get('ag') else None)
    if lang == 'ta':
        s = f"தமிழ்நாடு போர்டு ரேட், {tn_ref('ta', tn, now)}, {ms.num(22)} கேரட் ஒரு கிராம், {ta_amount(g22)} ரூபாய்"
        s += f", {change_words('ta', tn['ch22'], 'முந்தைய ரேட்டை விட', '')}." if tn.get('ch22') is not None else '.'
        if ag: s += f' வெள்ளி ஒரு கிராம், {ta_amount(ag)} ரூபாய்.'
        return ms.talk(s + ' இதுல ஜி எஸ் டி, சேதாரம் சேரல.')
    s = f"Tamil Nadu board rate, {tn_ref('en', tn, now)}: 22-carat gold {g22:,} rupees a gram"
    s += f", {change_words('en', tn['ch22'], '', 'the previous rate')}." if tn.get('ch22') is not None else '.'
    if ag: s += f' Silver {ag:,} rupees a gram.'
    return s + ' GST and making charges are extra.'


FLASH = {   # spoken flash lines, one per card (user, 19 Dec: "reasons a little more, faster, with flash cards")
    'ta': dict(why='ஏன்? ஃபாஸ்டா பார்க்கலாம்!', dates='முக்கிய தேதிகள்!', world='உலக சந்தையில, ', but='ஆனா, ',
               money=['பெரிய முதலீட்டாளர்கள், பணத்தை டாலர், பாண்ட் பக்கம் திருப்பலாம்.', 'பாதுகாப்புக்காக பணம் தங்கத்து பக்கம் வருது.'],
               moneyCard=['பணம் டாலர், பாண்ட் பக்கம்', 'பணம் தங்கத்து பக்கம்'],
               r=dict(fed='அமெரிக்க ஃபெட் இன்னும் வட்டி உயர்வு மூட்ல இருக்கு.', dollar='டாலர் செம ஸ்ட்ராங், பணம் டாலர் பக்கம் போகுது.',
                      rates='அமெரிக்க வட்டி இன்னும் உயரத்துல, தங்கத்துக்கு அழுத்தம்.', ratesdown='அமெரிக்க வட்டியும் டாலரும் இறங்குது, தங்கத்துக்கு நல்லது.',
                      etf='கோல்ட் ஈ டி எஃப்ல இருந்து பணம் வெளியே போகுது.', cb='மத்திய வங்கிகள் தங்கம் வாங்குறது குறைஞ்சிருக்கு.',
                      buyers='தங்கம் வாங்குறவங்க கம்மியா இருக்காங்க.', cbbuy='ஈ டி எஃப், மத்திய வங்கிகள் தங்கம் வாங்குறாங்க.',
                      fear='உலக பதற்றம், மார்க்கெட் பயம், தங்கத்துக்கு சப்போர்ட்.', calm='மார்க்கெட்ல பெருசா பயம் இல்ல, பாதுகாப்பு தேவை கம்மி.',
                      influp='விலைவாசி இன்னும் ஏறுது, வட்டி உயர்வு பயம்.', infldown='விலைவாசி ஏத்தம் கொஞ்சம் குறையுது.',
                      influpg='விலைவாசி ஏறுது, அது தங்கத்துக்கு சப்போர்ட்.', infllow='விலைவாசி ஏத்தம் கம்மியா இருக்கு.',
                      credit='கடன் மார்க்கெட்ல டென்ஷன், தங்கமும் முதல்ல விழலாம்.'),
               hol={(12, 25): 'கிறிஸ்துமஸ்', (1, 1): 'புது வருஷம்'}, closed='உலக தங்கம் மார்க்கெட் லீவு', closedCard='உலக மார்க்கெட் லீவு'),
    'en': dict(why="Why? Here's the quick list.", dates='Key dates!', world='In world markets, ', but='But ',
               money=['Big investors may move money to the dollar and bonds.', 'Money is coming into gold for safety.'],
               moneyCard=['Money to dollar & bonds', 'Money into gold'],
               r=dict(fed='The US Fed is still in rate-hike mood.', dollar='The dollar is very strong, and money is moving to it.',
                      rates='US interest rates are still high, which weighs on gold.', ratesdown='US rates and the dollar are falling, good for gold.',
                      etf='Money is flowing out of gold ETFs.', cb='Central banks are buying less gold.', buyers='Fewer people are buying gold.',
                      cbbuy='ETFs and central banks are buying gold.', fear='World tension and market fear support gold.',
                      calm='Little fear in markets, so less need for safety.', influp='Prices are still rising, so people fear rate hikes.',
                      infldown='Price rises are easing a little.', influpg='Rising prices support gold.', infllow='Price rises are low.',
                      credit='Credit markets are tense, and gold can dip first.'),
               hol={(12, 25): 'Christmas', (1, 1): "New Year's Day"}, closed='world gold markets closed', closedCard='World markets closed'),
}


def key_dates(latest, now, lang, n):
    """Next US data / Fed dates (grouped by time) and world gold-market holidays, soonest first, within 3 weeks."""
    F, out = FLASH[lang], []
    ev = [e for e in (latest.get('calendar') or {}).get('upcoming', []) if e.get('at') and 0 <= e.get('hoursAway', -1) <= 21 * 24]
    for at in sorted({e['at'] for e in ev}):
        grp = [e for e in ev if e['at'] == at]; t = datetime.fromisoformat(at.replace('Z', '+00:00')).astimezone(ms.IST)
        card = ' + '.join(T[lang]['ev'].get(e.get('kind'), e.get('name', '')) for e in grp)
        if lang == 'ta':
            names = [ms.EVENT_TALK.get(e.get('kind'), e.get('name', '')) for e in grp]
            names = names[:1] + [x.replace('அமெரிக்காவோட ', '') for x in names[1:]]
            line = ms.talk(f"{ms.when(at, now)}, {', '.join(names)}.")
        else:
            names = [ms.EVENT_EN.get(e.get('kind'), e.get('name', '')) for e in grp]
            names = names[:1] + [x.replace('US ', '') for x in names[1:]]
            line = f"{ms.when_en(at, now)}, the {' and '.join(names)}."
        out.append((t.date(), line, dict(icon='event', title=card, sub=t.strftime('%I:%M %p').lstrip('0') + ' IST',
                                         mon=ms.MONTHS[t.month - 1] if lang == 'ta' else t.strftime('%b').upper(), day=str(t.day))))
    for k in range(1, 15):
        d = (now + timedelta(days=k)).date()
        if (d.month, d.day) in F['hol']:
            name = F['hol'][(d.month, d.day)]
            line = (ms.talk(f"{ms.MONTHS[d.month - 1]} {ms.num(d.day)}, {name}, {F['closed']}.") if lang == 'ta'
                    else f"{d.strftime('%B')} {d.day}: {name}, {F['closed']}.")
            out.append((d, line, dict(icon='event', title=name, sub=F['closedCard'],
                                      mon=ms.MONTHS[d.month - 1] if lang == 'ta' else d.strftime('%b').upper(), day=str(d.day))))
    return [(line, card) for _, line, card in sorted(out, key=lambda x: x[0])[:n]]


def flash_para(paras, roles, flash, role, items, lang):
    """One paragraph of quick lines; each line after the intro gets its own card, numbered 1/n."""
    body = [x for x in items if x[1]]
    if not body: return
    text, cues, idx, k = [], [], 0, 0
    for line, card in items:
        if card:
            k += 1; cues.append(dict(card, s=idx, flash=f'{k}/{len(body)}'))
        text.append(line); idx += len(sentences(line))
    flash[len(paras)] = cues
    paras.append((2, ' '.join(text))); roles.append(role)


def build_v2(api, latest, now, lang, session, dialect, price, prev, ib, tn):
    """Hook, IBJA rate, Tamil Nadu board rate, the meter in a sentence, then either one reason (quiet day)
    or the world price move, three reasons and the next event (move day), then follow + disclaimer."""
    L = T[lang]
    _, data, extra = build(api, latest, now, lang, session, None, price, prev, ib)   # labels, reasons, event (no dialect yet)
    base = ms.LANGS[lang][1](api, latest, now)
    pub = ms.public_script(base, latest, now, lang).strip().split('\n')
    hook, follow = pub[0], pub[-1][pub[-1].find(L['follow_mark']):]
    brand = 'இது கோல்ட் பொன் ஸ்டேட்டஸ்!' if lang == 'ta' else 'This is Gold Pon Status!'
    hook = hook.replace(brand, (brand + ' ' + L['session'][session]).strip())
    if L['ask_mark'] in hook: hook = hook[:hook.index(L['ask_mark'])].strip()
    lv = sentences(base.split('\n')[1])[0]
    why = base.split('\n')[2]
    o = V2[lang]['ords']; i = why.find(o[0])
    reasons_txt = why[i:] if i >= 0 else ''
    j = min([x for x in [reasons_txt.find(o[1]), reasons_txt.find(V2[lang]['other'])] if x > 0] or [len(reasons_txt)])
    first = reasons_txt[len(o[0]):j].lstrip(' ,')
    c22 = abs(ib['ch22_pavun'] / 8) / (ib['g22'] / 10) * 100 if ib else abs((latest.get('move') or {}).get('gold', {}).get('chg') or 0)
    mv = abs((api.get('moves') or {}).get('change') or 0)
    quiet = c22 < QUIET_PCT and mv < QUIET_METER
    paras, roles, flash = [(1, hook)], ['hook'], {}
    use_ib = ib and (lang != 'ta' or not tn)          # Tamil: Chennai board rate only (user, 19 Dec); IBJA only if it's missing
    if use_ib: paras.append((1, ibja_para(lang, ib, now))); roles.append('ibja')
    if tn: paras.append((1, tn_para(lang, tn, now))); roles.append('tn')
    elif use_ib: paras[-1] = (1, paras[-1][1] + (' கடை விலையில, ஜி எஸ் டி, சேதாரம் சேரும்.' if lang == 'ta' else ' Shop prices add GST and making charges.'))
    paras.append((2, lv)); roles.append('meter')
    # flash cards: why the rate is where it is (user: "money moves to dollar"), then the important dates
    k = extra[0]; F = FLASH[lang]; items = [(F['why'], None)]
    if k != 2: items.append((F['money'][0 if k <= 1 else 1], dict(icon='money_out' if k <= 1 else 'money_in', title=F['moneyCard'][0 if k <= 1 else 1], sub='')))
    gm = (latest.get('move') or {}).get('gold') or {}
    if not quiet and abs(gm.get('chg') or 0) >= 0.5:
        line, _ = move_line(lang, session, latest, now, price, prev)
        items.append((F['world'] + (line[0].lower() + line[1:] if lang == 'en' else line), dict(icon='price', title='price', sub='')))
    note = day_note(now, lang)
    if note: items.append((note['line'], dict(icon=note['icon'], title=note['title'], sub=note.get('sub', ''))))
    for r, ic in list(zip(data['reasons'], data['icons']))[:2 if note else 3]:
        items.append((F['r'][ic], dict(icon=ic, title=r, sub='')))
    if data['good'] and not quiet:
        g, rr = data['goodKind'] == 'good', F['r'][data['otherIcon']]
        items.append((F['but'] + (rr[0].lower() + rr[1:] if lang == 'en' else rr),
                      dict(icon=data['otherIcon'], title=data['good'], sub=V2[lang]['good'] if g else V2[lang]['warn'], cls='gr' if g else '')))
    flash_para(paras, roles, flash, 'flashwhy', items, lang)
    flash_para(paras, roles, flash, 'flashdates', [(F['dates'], None)] + key_dates(latest, now, lang, 3 if quiet else 4), lang)
    paras.append((4, follow)); roles.append('follow')
    if lang == 'ta' and dialect:
        paras = [(s_, ms.dialect_text(t, dialect)) for s_, t in paras]
        data['t'] = {a: ms.dialect_text(b, dialect) for a, b in data['t'].items()}
        data['reasons'] = [ms.dialect_text(r, dialect) for r in data['reasons']]
        data['good'] = ms.dialect_text(data['good'], dialect) if data['good'] else ''
    data.update(roles=roles, quiet=quiet, tn=tn_card(lang, tn, now), mode='quiet' if quiet else 'move', flash=flash)
    return paras, data, extra


def tn_card(lang, tn, now):
    if not tn: return None
    d = date.fromisoformat(tn['d'])
    day = f"{d.day} {ms.MONTHS[d.month - 1]}" if lang == 'ta' else d.strftime('%d %b').lstrip('0').upper()
    slot = {'Morning': ('காலை', 'MORNING'), 'Evening': ('மதியம்', 'AFTERNOON')}.get(tn['slot'], ('', ''))[0 if lang == 'ta' else 1]
    u = (dict(flat='மாற்றம் இல்ல', head=f'MJDTA · {day} {slot}', g='1 கிராம்', g10='10 கிராம்', kg='1 கிலோ', silver='வெள்ளி',
              note='சென்னை நகை வியாபாரிகள் சங்கம் · GST, சேதாரம் சேர்க்கவில்லை') if lang == 'ta' else
         dict(flat='no change', head=f'MJDTA · {day} {slot}', g='1 g', g10='10 g', kg='1 kg', silver='Silver',
              note='Chennai jewellers association · Without GST & making charges'))
    return dict(tn, u=u)


# ---------- v2 look: cards follow the speech (user, 19 Dec: kolam background, voice 1.2x, one video a day) ----------
def sentences(text):
    return re.split(r'(?<=[.!?])\s+', text.strip())


def v2_spec(paras, data, lang):
    """Which card appears on which sentence, the section title of each paragraph and Ponnu's mood."""
    V, t, k = V2[lang], data['t'], data['k']
    cues, secs, moods = [], [], []

    def at(p, *keys):
        return next((i for i, sn in enumerate(sentences(paras[p][1])) if any(x in sn for x in keys)), None)

    def cue(p, i, icon, title, sub='', cls=''):
        if i is not None and title: cues.append(dict(p=p, s=i, icon=icon, title=title, sub=sub, cls=cls))
    for p, role in enumerate(data['roles']):
        if role == 'hook':
            secs.append(dict(pill='GOLD PON STATUS', head=t['hook'])); moods.append(1)
            se = data['session']
            if se in V['sess']:
                key = {'asia': ('ஆசிய', 'Asian'), 'weekend': ('வார', 'weekend')}[se][0 if lang == 'ta' else 1]
                cue(p, at(p, key, 'புத்தாண்டு', 'New Year', 'கிறிஸ்துமஸ்', 'Christmas', 'Good Friday', 'குட் ஃப்ரைடே'), se, *V['sess'][se])
        elif role == 'ibja':
            u = data['ibja']['u']
            secs.append(dict(pill='IBJA · ' + ('இந்தியா' if lang == 'ta' else 'INDIA'), head='தங்கம் விலை' if lang == 'ta' else 'Gold rate')); moods.append(0)
            cue(p, 0, 'rate', u['note'], u['head'])
        elif role == 'tn':
            u = data['tn']['u']
            secs.append(dict(pill='MJDTA · ' + ('சென்னை' if lang == 'ta' else 'CHENNAI'), head='தமிழ்நாடு போர்டு ரேட்' if lang == 'ta' else 'Tamil Nadu board rate')); moods.append(0)
            cue(p, 0, 'tn', u['note'], u['head'])
        elif role == 'meter':
            secs.append(dict(pill=V['meter'], head=V['now'])); moods.append(-1 if k <= 1 else 0 if k == 2 else 1)
            cue(p, 0, 'level', t['levelWord'], V['world'])
        elif role in ('flashwhy', 'flashdates'):
            fl = 'ஃபிளாஷ் அப்டேட்' if lang == 'ta' else 'FLASH UPDATE'
            head = ('ஏன் இந்த நிலைமை?' if lang == 'ta' else 'Why?') if role == 'flashwhy' else ('முக்கிய தேதிகள்' if lang == 'ta' else 'Key dates')
            secs.append(dict(pill=fl, head=head)); moods.append(-1 if (role == 'flashwhy' and k <= 1) else 0)
            for c in data['flash'].get(p, []):
                cues.append(dict(c, p=p, cls=c.get('cls', '')))
        elif role == 'news':
            n = data['news'][p]
            secs.append(dict(pill=n['pill'], head=n['head'])); moods.append(n.get('mood', 0))
            for c in n['cues']: cues.append(dict(c, p=p, cls=c.get('cls', ''), sub=c.get('sub', '')))
        elif role == 'rate':
            u = data['ibja']['u']
            secs.append(dict(pill='IBJA · ' + ('இந்தியா' if lang == 'ta' else 'INDIA'), head='தங்கம் விலை' if lang == 'ta' else 'Gold rate')); moods.append(0)
            cue(p, 0, 'rate', u['note'], u['head'])
            cue(p, at(p, 'வெள்ளி', 'Silver'), 'silver', u['note'], u['silver'])
        elif role == 'level':
            secs.append(dict(pill=V['meter'], head=V['now'])); moods.append(-1 if k <= 1 else 0 if k == 2 else 1)
            n = len(sentences(paras[p][1])); pi = n - data['nLine']
            cue(p, 0, 'level', t['levelWord'], V['world'])
            if pi >= 2: cue(p, 1, 'money_out' if k <= 1 else 'money_mid' if k == 2 else 'money_in', t['levelSub'], V['bigInv'] if k != 2 else '')
            cues.append(dict(p=p, s=max(1, pi), icon='price', title='price', sub='', cls=''))
        elif role == 'why':
            secs.append(dict(pill=t['whySub'], head=t['why'])); moods.append(0)
            if not data.get('mode'): cue(p, 0, 'why', t['why'], t['whySub'])
            for j, (r, ic) in enumerate(zip(data['reasons'], data['icons'])):
                cue(p, at(p, V['ords'][j]), ic, r, V['reason'].format(j + 1))
            if data['good']:
                g = data['goodKind'] == 'good'
                cue(p, at(p, V['other']), data['otherIcon'], data['good'], V['good'] if g else V['warn'], 'gr' if g else '')
        elif role == 'watch':
            ev = data['ev']
            secs.append(dict(pill=f"{ev['day']} {ev['mon']}" if ev else V['next'], head=t['watch'])); moods.append(0)
            if ev: cue(p, 0, 'event', ev['name'], ev['time'])
            if t['holiday']: cue(p, at(p, 'லீவு', 'holiday', 'Holiday'), 'holiday', *V['holiday'])
        else:
            secs.append(dict(pill=V['daily'], head=t['follow'])); moods.append(1)
            cue(p, 0, 'follow', t['follow'], V['daily'])
            cue(p, at(p, V['sebi']), 'sebi', *V['edu'])
    return cues, secs, moods


def make_v2(paras, data, lang, out, fake, music, theme='kolam', speed=1.2):
    out = os.path.abspath(out); os.makedirs(out, exist_ok=True)
    files = synth(paras, lang, out, fake)
    voice, times = join_voice(files, list(range(len(paras))), out, speed)
    audio = os.path.join(out, 'audio.m4a')
    total = mix(voice, music, audio) if music else voice_only(voice, audio)
    clock = os.path.join(out, 'voice-clock.wav')      # the voice alone on the final clock: for timing and the mouth
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', voice, '-af', f'adelay={int(INTRO * 1000)}:all=1,apad=whole_dur={total:.3f}',
         '-ac', '1', '-ar', '16000', clock])
    windows = [(INTRO + a, INTRO + a + n) for a, n in times]
    cues, secs, moods = v2_spec(paras, data, lang)
    shown = [t for _, t in paras]                      # captions show letters as letters: "IBJA", not "ஐ பி ஜே ஏ"
    for spoken, seen in [('ஐ பி ஜே ஏ', 'IBJA'), ('ஜி எஸ் டி', 'GST'), ('ஈ டி எஃப்ல', 'ETF-ல'), ('ஜி டி பி', 'GDP'), ('பி சி இ', 'PCE'),
                         ('சி பி ஐ', 'CPI'), ('ஈ டி எஃப்', 'ETF')]:
        shown = [t.replace(spoken, seen) for t in shown]
    tl = timeline(shown, windows, clock, total, cues, secs, moods, lang)
    data['foot'] = ('AI குரல் · கல்வி நோக்கத்துக்காக மட்டும் · Not SEBI-registered' if lang == 'ta'
                    else 'AI voice · Educational purposes only · Not a SEBI-registered advisor')
    json.dump(data, open(os.path.join(out, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(tl, open(os.path.join(out, 'timeline.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    subprocess.run(['node', os.path.join(HERE, 'v2', 'capture2.cjs'), out, 'frames'], check=True, env=dict(os.environ, THEME=theme, PAGE='real' if data.get('page') == 'real' else ''))
    frames = os.path.join(out, f'frames-{theme}')
    mp4 = os.path.join(out, 'video.mp4')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(frames, '%05d.jpg'), '-i', audio,
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-t', f'{total:.3f}',
         '-movflags', '+faststart', mp4])
    shutil.rmtree(frames)
    print('cards: ' + ', '.join(f"{c['icon']}@{c['t0']:.1f}" for c in tl['cards']))
    return mp4, total


def sms_text(lang, data, latest, now, ib, tn):
    """Short message to forward (SMS / WhatsApp), added 21 Dec at the user's request: rate, interest level, top reason,
    next key date, the GST note and the educational line. Plain +/- so it reads the same on every phone."""
    R = lambda n: f"₹{int(round(n)):,}"
    sg0 = lambda c: '' if c is None else f" ({'+' if c >= 0 else '-'}{R(abs(c))})"
    sg = lambda c: (' (மாற்றம் இல்ல)' if lang == 'ta' else ' (no change)') if c is not None and abs(c) < 0.5 else sg0(c)   # 26 Dec: never "+₹0"
    day = f"{now.day} {'டிச' if lang == 'ta' else now.strftime('%b')}"
    old = lambda t: '' if t['d'] == now.date().isoformat() else f" ({tn_ref(lang, t, now).removeprefix('on ')})"   # say when, if not today
    lines = []
    if lang == 'ta':
        lines.append(f'தங்கம் இன்று ({day})')
        if tn: lines.append(f"சென்னை 22K {R(tn['g22'])}/கிராம்{sg(tn.get('ch22'))}" + (f" · வெள்ளி {R(tn['ag'])}/கிராம்" if tn.get('ag') else '') + old(tn))
        elif ib: lines.append(f"IBJA ({ib_ref('ta', ib, now)}) 22K {R(ib['g22'] / 10)}/கிராம்{sg(ib['ch22_pavun'] / 8)} · 24K {R(ib['g24'] / 10)}/கிராம்")
        lines.append(f"உலக ஆர்வம்: {ms.LEVEL_WORD['ta'][data['k']]}" + (f" · காரணம்: {data['reasons'][0]}" if data['reasons'] else ''))
    else:
        lines.append(f'Gold today ({day})')
        if ib: lines.append(f"IBJA ({date.fromisoformat(ib['d']).strftime('%a')} close) 24K {R(ib['g24'] / 10)}/g · 22K {R(ib['g22'] / 10)}/g{sg(ib['ch22_pavun'] / 8)}")
        if tn: lines.append(f"Chennai 22K {R(tn['g22'])}/g{sg(tn.get('ch22'))}" + (f" · Silver {R(tn['ag'])}/g" if tn.get('ag') else '') + old(tn))
        lines.append(f"World interest: {ms.LEVEL_WORD['en'][data['k']]}" + (f" · Why: {data['reasons'][0]}" if data['reasons'] else ''))
    kd = key_dates(latest, now, lang, 1)
    if kd:
        c = kd[0][1]; lines.append(('அடுத்து: ' if lang == 'ta' else 'Next: ') + f"{c['day']} {c['mon'].title() if lang == 'en' else c['mon']} · {c['title']}" + (f" · {c['sub']}" if 'IST' in c['sub'] else ''))
    lines.append('GST, சேதாரம் தனி · கல்விக்காக மட்டும் · Gold Pon Status' if lang == 'ta' else 'GST & making extra · Educational only · Gold Pon Status')
    return '\n'.join(lines)


def thumb_data(lang, data, latest, now, ib, tn, price):
    """Daily thumbnail / Reel cover (added 22 Dec at the user's request): today's gold rate per gram (Chennai board rate,
    else IBJA), 8 g, the world gold price in $ with its last settled move, and the world-interest level."""
    ta = lang == 'ta'
    t = dict(lang=lang, k=data['k'], level=ms.LEVEL_WORD[lang][data['k']], levelLabel='உலக ஆர்வம்' if ta else 'World interest',
             date=f"{now.day} {ms.MONTHS[now.month - 1]} · {KIZHAMAI[now.weekday()]}" if ta else f"{now.strftime('%a')} {now.day} {now.strftime('%b')}",
             title=('இன்றைய தங்கம் விலை' if ta else 'Gold rate today') if not tn or tn['d'] == now.date().isoformat() else ('தங்கம் காலை அப்டேட்' if ta else 'Gold morning update'),
             foot='கல்விக்காக மட்டும் · Not SEBI-registered · AI குரல்' if ta else 'Educational only · Not SEBI-registered · AI voice')
    common = dict(unit='/கி' if ta else '/g', flatWord='மாற்றம் இல்லை' if ta else 'No change',
                  chWord='முந்தைய ரேட்டை விட' if ta else 'vs last rate', secLb='1 பவுன் (8 கி)' if ta else '8 g (1 sovereign)')
    if tn:
        when = '' if tn['d'] == now.date().isoformat() else f" ({tn_ref(lang, tn, now).removeprefix('on ')})"
        t['hero'] = dict(common, src='MJDTA', g=tn['g22'], ch=tn.get('ch22'),
                         lb=('சென்னை · 22 கேரட் · 1 கிராம்' if ta else 'Chennai · 22K · 1 gram') + when)
    elif ib:
        t['hero'] = dict(common, src='IBJA', g=ib['g22'] / 10, ch=ib['ch22_pavun'] / 8,
                         lb=('22 கேரட் · 1 கிராம் · ' if ta else '22K · 1 gram · ') + ib_ref(lang, ib, now).removeprefix('on '))
    t['world'] = dict(lb='உலக தங்கம் · 1 அவுன்ஸ்' if ta else 'World gold · per ounce', p=price)
    gm = (latest.get('move') or {}).get('gold') or {}
    if gm.get('refSettled') and gm.get('chg') is not None:   # move from the last settled close (prevD) to the latest price
        d = date.fromisoformat(gm.get('prevD') or gm['d']); days = (now.date() - d).days
        t['world'].update(chg=round(gm['chg'], 1),
                          ref=('நேற்றை விட' if days <= 1 else KIZH_ACC[d.weekday()] + ' விட') if ta else ('vs yesterday' if days <= 1 else f'vs {WEEKDAY[d.weekday()][:3]}'))
    return t


def post(api, latest, now, lang, session, k, price, chg, chg_label, ib=None, tn=None):
    """Title + description for YouTube / Instagram (no trade calls; AI voice and not-advice notes)."""
    day = now.strftime('%d %b').lstrip('0')
    word = ms.LEVEL_WORD[lang][k]
    body = ms.post_text(api, latest, now, lang).split('\n\n', 1)[1].split('\n')
    body = [b for b in body if not b.startswith(('தங்கம் $', 'Gold $'))]
    pc = f' ({chg:+.1f}% {re.sub(r'(mon|tues|wednes|thurs|fri|satur|sun)day', lambda m: m[0].capitalize(), chg_label)})' if chg is not None else ''
    if lang == 'ta':
        title = f"தங்கம் · {T['ta']['kicker'][session]} · {day}: ஆர்வம் {word}! #shorts"
        body.insert(0, f'தங்கம் ${price:,.0f}{pc}')
    else:
        title = (f"Gold weekend update, {day}: interest {word} #shorts" if session == 'weekend' else
                 f"Gold at the {T['en']['kicker'][session].replace(' open', '')} open, {day}: interest {word} #shorts")
        body.insert(0, f'Gold ${price:,.0f}{pc}')
    if tn and session == 'asia' and tn['d'] == now.date().isoformat():   # daily title: today's rate + the words people search for
        c = tn.get('ch22'); mv = f" ({'▲' if c > 0 else '▼'}₹{abs(c):,.0f})" if c else ''
        title = (f"இன்றைய தங்கம் விலை ₹{tn['g22']:,.0f}{mv} | Chennai Gold Rate Today {day} #shorts" if lang == 'ta' else
                 f"Gold Rate Today {day}: Chennai 22K ₹{tn['g22']:,.0f}/g{mv} #shorts")
    elif lang == 'en' and session == 'asia': title = f'Gold Rate Today {day}: world interest {word} #shorts'
    if ib and not (lang == 'ta' and tn):   # India rates for the description (Tamil: Chennai board rate only, like the video)
        def f(x):        # Indian grouping: 1,47,330
            n = str(int(round(abs(x)))); head, tail = n[:-3], n[-3:]
            head = ','.join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
            return ('-' if x < 0 else '') + '₹' + (head + ',' + tail if head else tail)
        dd = date.fromisoformat(ib['d']).strftime('%d %b').lstrip('0')
        if lang == 'ta':
            body.insert(1, f"IBJA ({dd} மாலை, GST/சேதாரம் இல்லாமல்): 24K {f(ib['g24'] / 10)}/கிராம் · 22K {f(ib['g22'] / 10)}/கிராம் "
                           f"({'+' if ib['ch22_pavun'] >= 0 else ''}{f(ib['ch22_pavun'] / 8)}) · வெள்ளி {f(ib['ag'])}/கிலோ")
        else:
            body.insert(1, f"IBJA ({dd} closing, without GST/making): 24K {f(ib['g24'] / 10)}/g · 22K {f(ib['g22'] / 10)}/g "
                           f"({'+' if ib['ch22_pavun'] >= 0 else ''}{f(ib['ch22_pavun'] / 8)}) · Silver {f(ib['ag'])}/kg")
    if tn:
        tl = f"MJDTA ({tn['d'][8:]}/{tn['d'][5:7]} {tn['slot']} {tn['time']}): 22K ₹{tn['g22']:,.0f}/g" + ('' if tn.get('ch22') is None else f" ({tn['ch22']:+,.0f})" if abs(tn['ch22']) >= 0.5 else ' (மாற்றம் இல்ல)' if lang == 'ta' else ' (no change)') + (f" · Silver ₹{tn['ag']:,.0f}/g" if tn.get('ag') else '')
        body.insert(2 if ib else 1, ('தமிழ்நாடு போர்டு ரேட் · ' if lang == 'ta' else 'Tamil Nadu board rate · ') + tl)
    return title + '\n\n' + '\n'.join(body)


def news_paras(spec, data, lang, latest, now, price):
    """News special (user, 23 Dec: US data, its impact and what may come next). The script is hand-written per event in
    video/news/<file>.json: paras of [line, card]; {world} becomes the live gold sentence. Scenarios only, no trade calls."""
    paras, data['news'] = [], []
    for p in spec['paras']:
        text, cues, idx = [], [], 0
        for line, card in p['items']:
            if '{world}' in line: line = line.replace('{world}', move_line(lang, 'asia', latest, now, price, None)[0])
            if card: cues.append(dict(card, s=idx))
            text.append(line); idx += len(sentences(line))
        paras.append((1, ' '.join(text))); data['news'].append(dict(pill=p['pill'], head=p['head'], mood=p.get('mood', 0), cues=cues))
    data['roles'] = ['news'] * len(paras)
    data.update(page=spec.get('page'), scenes=[p.get('scene') for p in spec['paras']], spark=spec.get('spark'), lang=lang)   # page 'real': video/real/real.html
    return paras


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opt = lambda k, d=None: next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith(f'--{k}=')), d)
    out, session, lang = args[0], opt('session', 'asia'), opt('lang', 'ta')
    dialect = opt('dialect') if lang == 'ta' else None
    data_dir = os.path.join(ROOT, 'docs', 'data')
    api = json.load(open(os.path.join(data_dir, 'meter-api.json'), encoding='utf-8'))
    latest = json.load(open(os.path.join(data_dir, 'latest.json'), encoding='utf-8'))
    now_utc = datetime.now(timezone.utc); now = now_utc.astimezone(ms.IST)
    pfile = opt('prices'); prices = json.load(open(pfile)) if pfile and os.path.exists(pfile) else []
    price = float(opt('price') or 0) or live_gold(api)
    check_move(latest, price)
    prev = previous_open(prices, session, now_utc)
    if session == 'asia' and holiday_words(now, lang): session = 'weekend'      # world holiday: greeting instead of "weekend update"
    if session == 'asia' and now.weekday() >= 5: session = 'weekend'      # markets shut: say so, don't say "opening now"
    ib = None if '--no-ibja' in sys.argv else ibja.latest(now.date())
    if ib:
        try:
            req = urllib.request.Request('https://api.gold-api.com/price/XAG', headers={'User-Agent': 'gold-pon-status'})
            with urllib.request.urlopen(req, timeout=15) as r: ib['agWorld'] = float(json.load(r)['price'])
        except Exception as e:
            print('world silver price unavailable:', e)
    tn = None if '--no-tn' in sys.argv else tnboard.latest(now.date())
    if opt('look', 'v2') == 'v2':
        if opt('news'):   # one live move everywhere: sentence, price card and thumbnail
            gm = (latest.get('move') or {}).get('gold') or {}
            if gm.get('prev'): gm['chg'] = (price / gm['prev'] - 1) * 100
        paras, data, (k, chg, chg_label) = build_v2(api, latest, now, lang, session, dialect, price, prev, ib, tn)
        data['kolamDay'] = now.date().isoformat()   # a new kolam every day (video and thumbnail)
        news = json.load(open(opt('news'), encoding='utf-8'))[lang] if opt('news') else None
        if news: paras = news_paras(news, data, lang, latest, now, price)
    else:
        paras, data, (k, chg, chg_label) = build(api, latest, now, lang, session, dialect, price, prev, ib)
    music = None
    if opt('music-dir'):
        m = os.path.join(opt('music-dir'), MUSIC[0] if k <= 1 else MUSIC[1])
        music = m if os.path.exists(m) else None
    if opt('look', 'v2') == 'v2':
        mp4, total = make_v2(paras, data, lang, out, '--fake-voice' in sys.argv, music, opt('theme', 'kolam'), float(opt('speed', '1.2')))
    else:
        mp4, total = make(paras, data, lang, data['t']['levelWord'].split(': ')[-1].replace('ஆர்வம் ', ''),
                          out, '--fake-voice' in sys.argv, music)
    open(os.path.join(out, 'post.txt'), 'w', encoding='utf-8').write(news['post'] if opt('news') else post(api, latest, now, lang, session, k, price, chg, chg_label, ib, tn))
    if opt('look', 'v2') == 'v2':
        try: json.dump((news or {}).get('captions') or captions(lang, data, latest, now, ib, tn, price), open(os.path.join(out, 'captions.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception as e: print('::warning::captions not made:', e)
        open(os.path.join(out, 'sms.txt'), 'w', encoding='utf-8').write(news['sms'] if news else sms_text(lang, data, latest, now, ib, tn))
        try:   # a thumbnail problem must never stop the video
            json.dump(dict(thumb_data(lang, data, latest, now, ib, tn, price), theme=opt('theme', 'kolam'), kolamDay=now.date().isoformat(), **(news['thumb'] if news else {})), open(os.path.join(out, 'thumb.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            subprocess.run(['node', os.path.join(HERE, 'v2', 'thumb.cjs'), out], check=True, timeout=180)
        except Exception as e:
            print('thumbnail not made:', e)
    open(os.path.join(out, 'script.txt'), 'w', encoding='utf-8').write('\n'.join(t for _, t in paras) + '\n')
    if '--record' in sys.argv and pfile:
        prices = [e for e in prices if now_utc - datetime.fromisoformat(e['at']) < timedelta(days=4)]
        if not any(e['s'] == session and e['at'][:10] == now_utc.isoformat()[:10] for e in prices):
            prices.append(dict(s=session, at=now_utc.isoformat(timespec='seconds'), p=round(price, 2)))
        json.dump(prices, open(pfile, 'w'), indent=0)
    size = os.path.getsize(mp4) / 1e6
    print(f'{mp4}: {total:.0f} s, {size:.1f} MB, session {session}, {lang}, slides {data["slides"]}, '
          f'music {os.path.basename(music) if music else "none"}, price {price:,.1f}, prev {prev}')
