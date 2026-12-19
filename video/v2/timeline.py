"""Timing for the v2 look (agreed 19 Dec 2026): words, 2-3 word captions, cards, section titles, mascot mood and mouth.

Each paragraph's window is known exactly (one voice clip per paragraph). Inside a window the words are spread over
the spoken stretches by length, then every phrase end (, . ! ?) is snapped to the nearest real pause, so captions
and cards land on the words that name them. Cards are cued by (paragraph, sentence) from make_video.py.
"""
import array, math, re, subprocess, wave

KEY = {'ta': ['தங்கம்', 'ஆர்வம்', 'டாலர்', 'ஃபெட்', 'எஃப்ல', 'வங்கிகள்', 'விலைவாசி', 'டிசம்பர்', 'ஜனவரி', 'கோல்ட்', 'ஸ்டேட்டஸ்',
              'செபி', 'ஃபாலோ', 'ஆசிய', 'கம்மி', 'லீவு', 'முதல்ல', 'ரெண்டாவது', 'மூணாவது', 'வார', 'பவுன்', 'வெள்ளி', 'கேரட்'],
       'en': ['gold', 'Gold', 'interest', 'dollar', 'Fed', 'ETF', 'ETFs', 'central', 'prices', 'December', 'January', 'GDP',
              'PCE', 'CPI', 'SEBI', 'Follow', 'First,', 'Second,', 'Third,', 'Asian', 'weekend', 'low', 'high', 'sovereign.', 'Silver', '22-carat']}


def silences(wav, d=0.12):
    log = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', wav, '-af', f'highpass=f=150,silencedetect=n=-34dB:d={d}',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    return [(float(a), float(b)) for a, b in re.findall(r'silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)', log)]


def _words(text, a, b, sil):
    ws = [dict(w=w, n=max(2, len(re.sub(r'[^\w]', '', w)))) for w in text.split()]
    sp, t = [], a
    for s0, s1 in sil:
        if s1 <= a or s0 >= b: continue
        s0, s1 = max(s0, a), min(s1, b)
        if s0 > t + 0.05: sp.append((t, s0))
        t = max(t, s1)
    if b > t + 0.05: sp.append((t, b))
    sp = sp or [(a, b)]
    S = sum(y - x for x, y in sp)

    def real(st):
        for x, y in sp:
            if st <= y - x: return x + st
            st -= y - x
        return sp[-1][1]
    total, c = sum(w['n'] for w in ws), 0
    for w in ws:
        w['t0'] = real(S * c / total); c += w['n']; w['t1'] = real(S * c / total)
    pauses = [(x, y) for x, y in sil if a + 0.2 < x < b - 0.1]
    i0 = 0
    for i, w in enumerate(ws):
        if re.search(r'[,.!?]$', w['w']) or i == len(ws) - 1:
            s0 = ws[i0]['t0']
            if i == len(ws) - 1:
                end, nxt = min(b, max(w['t1'], s0 + 0.2)), None
            else:
                cand = [p for p in pauses if p[0] > s0 + 0.15]
                near = min(cand, key=lambda p: abs(p[0] - w['t1'])) if cand else None
                end, nxt = (near if near and abs(near[0] - w['t1']) < 0.8 else (w['t1'], w['t1']))
            grp = ws[i0:i + 1]; n = sum(x['n'] for x in grp); acc = 0
            for x in grp:
                x['t0'] = s0 + (end - s0) * acc / n; acc += x['n']; x['t1'] = s0 + (end - s0) * acc / n
            if nxt is not None: ws[i + 1]['t0'] = max(nxt, end)
            i0 = i + 1
    return ws


def envelope(wav, fps=30):
    w = wave.open(wav); sr = w.getframerate(); x = array.array('h', w.readframes(w.getnframes())); hop = sr // fps
    out = []
    for f in range(len(x) // hop):
        seg = x[f * hop:(f + 1) * hop]; rms = math.sqrt(sum(v * v for v in seg) / len(seg)) / 32768
        out.append(round(min(1, max(0, (20 * math.log10(rms + 1e-9) + 34) / 16)), 2))
    return out


def timeline(paras, windows, wav, dur, cues, sections, moods, lang):
    """paras: paragraph texts; windows: (start, end) of each in the final audio; wav: mono 16 kHz voice on the
    final clock; cues: dicts with p, s (sentence) and the card's look; sections/moods: one per paragraph."""
    sil = silences(wav)
    words = []
    for p, (text, (a, b)) in enumerate(zip(paras, windows)):
        s = 0
        for w in _words(text, a, b, sil):
            w.update(p=p, s=s); words.append(w)
            if re.search(r'[.!?]$', w['w']): s += 1
    lim = 17 if lang == 'ta' else 24
    caps, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if (re.search(r'[,.!?]$', w['w']) or len(cur) == 3 or sum(len(words[k]['w']) for k in cur) > lim
                or i + 1 == len(words) or words[i + 1]['p'] != w['p']):
            ws = [words[k] for k in cur]
            hi = next((k for k, x in enumerate(ws) if any(x['w'].startswith(kk) for kk in KEY[lang])),
                      max(range(len(ws)), key=lambda k: len(ws[k]['w'])))
            caps.append(dict(t0=ws[0]['t0'], t1=ws[-1]['t1'], words=[x['w'] for x in ws], hi=hi)); cur = []
    for x, y in zip(caps, caps[1:]): x['t1'] = max(x['t1'], min(y['t0'], x['t1'] + 0.6))
    cards = []
    for c in cues:
        w = next((w for w in words if w['p'] == c['p'] and w['s'] == c['s']), None)
        if w: cards.append(dict(c, t0=max(0.0, w['t0'] - 0.2)))
    cards.sort(key=lambda c: c['t0'])
    for x, y in zip(cards, cards[1:]): x['t1'] = y['t0']
    if cards: cards[-1]['t1'] = dur - 0.8
    cards = [c for c in cards if c['t1'] - c['t0'] >= 0.9]          # too short to read: skip
    for x, y in zip(cards, cards[1:]): x['t1'] = y['t0']
    secs = [dict(sections[p], t0=max(0.0, windows[p][0] - 0.3)) for p in range(len(paras))]
    mds = [dict(t0=max(0.0, windows[p][0] - 0.3), m=moods[p]) for p in range(len(paras))]
    return dict(dur=dur, words=words, caps=caps, cards=cards, sections=secs, moods=mds, env=envelope(wav))
