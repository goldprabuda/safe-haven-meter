"""Speech-synced timeline for the v2 video look (prototype, 19 Dec 2026).
Words are timed from the voice track itself: speech is spread over the spoken stretches by length,
then every phrase end (, . ! ?) is snapped to the nearest real pause. Cards and section titles fire
on the words that name them; the mouth of Ponnu follows the loudness of the voice.
Usage: python3 build_tl.py <script.txt> <voice audio> <data.json> <out timeline.json>"""
import json, re, subprocess, sys, wave, array, math

script, audio, dataf, out = sys.argv[1:5]
D = json.load(open(dataf))
FPS = 30

# ---- pauses in the voice ----
log = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', audio, '-af', 'highpass=f=200,silencedetect=n=-32dB:d=0.12', '-f', 'null', '-'],
                     capture_output=True, text=True).stderr
sil = [(float(a), float(b)) for a, b in re.findall(r'silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)', log)]
dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', audio], capture_output=True, text=True).stdout)
speech, t = [], 0.0
for a, b in sil:
    if a > t + 0.05: speech.append((t, a))
    t = b
if dur > t + 0.05: speech.append((t, dur))
speech = [s for s in speech if s[1] - s[0] > 0.12]
S = sum(b - a for a, b in speech)

def real(st):   # speech-time -> clock time
    for a, b in speech:
        if st <= b - a: return a + st
        st -= b - a
    return speech[-1][1]

# ---- words ----
paras = [p.strip() for p in open(script, encoding='utf-8').read().strip().split('\n') if p.strip()]
words = []
for pi, p in enumerate(paras):
    for w in p.split():
        words.append(dict(w=w, p=pi, n=max(2, len(re.sub(r'[^\w]', '', w)))))
total = sum(w['n'] for w in words)
c = 0
for w in words:
    w['t0'] = real(S * c / total); c += w['n']; w['t1'] = real(S * c / total)
# snap phrase ends to pauses, then re-spread the words of each phrase
pauses = [a for a, b in sil if a > 0.3] ; pend = {a: b for a, b in sil}
start = 0; i0 = 0
for i, w in enumerate(words):
    if re.search(r'[,.!?]$', w['w']) or i == len(words) - 1:
        s0 = words[i0]['t0']
        cand = [a for a in pauses if a > s0 + 0.15]
        near = min(cand, key=lambda a: abs(a - w['t1'])) if cand else None
        end = near if near is not None and abs(near - w['t1']) < 0.8 else w['t1']
        grp = words[i0:i + 1]; n = sum(x['n'] for x in grp); acc = 0
        for x in grp:
            x['t0'] = s0 + (end - s0) * acc / n; acc += x['n']; x['t1'] = s0 + (end - s0) * acc / n
        if i + 1 < len(words):
            nxt = pend.get(near, end) if near is not None and abs(near - end) < 1e-6 else end
            words[i + 1]['t0'] = max(nxt, end)
        i0 = i + 1

# ---- captions: 2-3 words, one highlighted ----
KEY = ['தங்கம்', 'ஆர்வம்', 'டாலர்', 'ஃபெட்', 'ETF', 'எஃப்ல', 'வங்கிகள்', 'விலைவாசி', 'டிசம்பர்', 'கோல்ட்', 'ஸ்டேட்டஸ்', 'செபி', 'ஃபாலோ', 'ஆசிய', 'கம்மி', 'லீவு', 'ஏன்னு', 'முதல்ல', 'ரெண்டாவது', 'மூணாவது']
caps, cur = [], []
for i, w in enumerate(words):
    cur.append(i)
    end_phrase = re.search(r'[,.!?]$', w['w'])
    if end_phrase or len(cur) == 3 or sum(len(words[k]['w']) for k in cur) > 17 or (i + 1 < len(words) and words[i + 1]['p'] != w['p']):
        ws = [words[k] for k in cur]
        hi = next((k for k, x in enumerate(ws) if any(x['w'].startswith(kk) for kk in KEY)), max(range(len(ws)), key=lambda k: len(ws[k]['w'])))
        caps.append(dict(t0=ws[0]['t0'], t1=ws[-1]['t1'], words=[x['w'] for x in ws], hi=hi))
        cur = []
for a, b in zip(caps, caps[1:]): a['t1'] = max(a['t1'], min(b['t0'], a['t1'] + 0.6))

# ---- cards fire on the word that names them (prototype trigger table, Tamil) ----
TRIG = [('asia', 'ஆசிய'), ('level', 'ஆர்வம்'), ('money', 'முதலீட்டாளர்கள்'), ('price', 'நேத்து'), ('why', 'ஏன்னு'),
        ('etf', 'எஃப்ல'), ('cb', 'மத்திய'), ('fed', 'ஃபெட்'), ('infl', 'விலைவாசி'), ('event', 'டிசம்பர்'), ('holiday', 'லீவு'),
        ('follow', 'ஃபாலோ'), ('sebi', 'செபி')]
cards, k0 = [], 0
for kind, key in TRIG:
    for k in range(k0, len(words)):
        if words[k]['w'].startswith(key):
            cards.append(dict(kind=kind, t0=max(0, words[k]['t0'] - 0.2), p=words[k]['p'])); k0 = k + 1; break
for a, b in zip(cards, cards[1:]): a['t1'] = b['t0']
cards[-1]['t1'] = dur - 1.0

# ---- section titles, one per paragraph ----
sections = [dict(t0=max(0.0, words[[w['p'] for w in words].index(p)]['t0'] - 0.3), p=p) for p in range(len(paras))]

# ---- loudness for the mouth (per video frame) ----
w = wave.open(audio.replace('.m4a', '.wav') if audio.endswith('.m4a') else audio)
sr = w.getframerate(); x = array.array('h', w.readframes(w.getnframes())); hop = sr // FPS
env = []
for f in range(len(x) // hop):
    seg = x[f * hop:(f + 1) * hop]; rms = math.sqrt(sum(v * v for v in seg) / len(seg)) / 32768
    db = 20 * math.log10(rms + 1e-9); env.append(round(min(1, max(0, (db + 34) / 16)), 2))

json.dump(dict(dur=dur, words=words, caps=caps, cards=cards, sections=sections, env=env), open(out, 'w'), ensure_ascii=False)
print(f'{len(words)} words, {len(caps)} captions, {len(cards)} cards: ' + ', '.join(f"{c['kind']}@{c['t0']:.1f}" for c in cards))
