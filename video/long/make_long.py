"""Full-length video (25 Dec 2026): one script, two files. youtube.mp4 = 1920x1080, all chapters. instagram.mp4 = 1080x1920,
the same voice clips without the extras, under 3 minutes (Instagram does not recommend longer Reels to new people).
trailer.mp4 = 1080x1920, about 30 s, posted first (YouTube Shorts and Instagram).

Usage: python3 video/long/make_long.py <out> --topic=inflation-twice [--lang=ta] [--music-dir=music] [--fake-voice] [--voice-only]
       [--only=youtube|instagram|trailer] [--shards=2]      Clips already in <out>/voice are reused (same voice, no new cost).
A topic folder holds script.py (spoken lines), screens.py (screen texts), plan.py (which words make things appear), texts.py (titles)."""
import json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); VID = os.path.dirname(HERE)
sys.path.insert(0, VID); import make_video as mv
from mix import mix, duration, INTRO
from timeline import silences

OPT = lambda k, d=None: next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith(f'--{k}=')), d)
OUT = os.path.abspath(sys.argv[1]); LANG = OPT('lang', 'ta'); TOPIC = os.path.join(HERE, OPT('topic', 'inflation-twice')); FAKE = '--fake-voice' in sys.argv
sys.path[:0] = [TOPIC, HERE]
if os.path.exists(os.path.join(TOPIC, 'lesson.py')): from kit import load; plan, screens, texts, CH = load(TOPIC)      # one-file lesson, see kit.py
else: import plan, screens, texts; from script import CH
LINES = {c[0]: c[3 if LANG == 'ta' else 4] for c in CH}; TITLES = {c[0]: c[1 if LANG == 'ta' else 2] for c in CH}
FOOT = {'ta': 'கல்விக்காக மட்டும் · SEBI பதிவு பெற்ற ஆலோசகர் இல்ல · AI குரல்', 'en': 'Education only · Not SEBI-registered · AI voice'}[LANG]
SHORT = getattr(plan, 'TRAILER_NAME', 'trailer'); EXTRA = []          # what the short vertical file is called: trailer or short
if hasattr(plan, 'IG'): LINES['igclose'] = plan.IGCLOSE[LANG]; EXTRA.append(('igclose', 0, 3))
if hasattr(plan, 'TRAILER'): LINES['trailer'] = plan.TRAILER[LANG]; EXTRA.append(('trailer', 0, len(LINES['trailer'])))
FILES = ['youtube', *(['instagram'] if hasattr(plan, 'IG') else []), *([SHORT] if hasattr(plan, 'TRAILER') else [])]
clip_text = lambda c, a, b: ' '.join(LINES[c][a:b])
run = mv.run


def voices():
    """One clip per chapter; a clip whose pace is far from the others (cut short or rambling) is asked for again once."""
    d = os.path.join(OUT, 'voice'); os.makedirs(d, exist_ok=True); clips = plan.CLIPS + EXTRA; paths = {}
    def one(k, again=False):
        o = os.path.join(d, f'{k[0]}-{k[1]}.ogg')
        if again or not os.path.exists(o): shutil.move(mv.synth([(1, clip_text(*k))], LANG, d, FAKE)[0], o)
        return o
    pace = lambda k: duration(paths[k]) / len(clip_text(*k))
    for k in clips: paths[k] = one(k)
    mid = sorted(pace(k) for k in clips)[len(clips) // 2]
    for k in clips:
        if not .7 < pace(k) / mid < 1.45: print('odd pace, asking again:', k, round(pace(k) / mid, 2)); paths[k] = one(k, True)
        print(f'  {k[0]}-{k[1]}: {duration(paths[k]):.1f} s, pace {pace(k) / mid:.2f}')
    return paths


def bed(folder):
    fs = [os.path.join(folder, f) for f in ('acoustic-guitar.mp3', 'simple-mornings.mp3') if folder and os.path.exists(os.path.join(folder, f))]
    if len(fs) < 2: return fs[0] if fs else None
    o = os.path.join(OUT, 'bed.wav')                 # both tracks in turn, so the loop is not noticed
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', fs[0], '-i', fs[1], '-filter_complex',
         '[0:a]loudnorm=I=-20,aresample=48000[a];[1:a]loudnorm=I=-20,aresample=48000[b];[a][b]acrossfade=d=3[o]', '-map', '[o]', o]); return o


def align(text, a, b, sil):
    """When each word is spoken inside a clip from a to b. Long clips drift if letters are simply spread out, so the ends of the
    phrases (, . ! ?) are matched to the real pauses by the best overall fit (dynamic programming); words are spread only in between."""
    ws = [dict(w=w, n=max(2, len(re.sub(r'[^\w]', '', w)))) for w in text.split()]
    ps = [(max(x, a), min(y, b)) for x, y in sil if x > a + .15 and y < b - .15]; ends = [i for i, w in enumerate(ws) if re.search(r'[,.!?]$', w['w'])]
    if not ends or ends[-1] != len(ws) - 1: ends.append(len(ws) - 1)
    said, acc, prev = [], 0.0, a                      # speech time before each pause, pauses not counted
    for x, y in ps: acc += x - prev; said.append(acc); prev = y
    talk = acc + b - prev; tot = sum(w['n'] for w in ws); cum = [0]
    for w in ws: cum.append(cum[-1] + w['n'])
    exp = [cum[e + 1] / tot * talk for e in ends]; M, K = len(ends), len(ps)
    lone = lambda k: 4 if ps[k][1] - ps[k][0] > .4 else 1.2 if ps[k][1] - ps[k][0] > .22 else .15       # a clear pause that ends no phrase
    skip = lambda j: 1.5 if ws[ends[j]]['w'].endswith(',') else 6                                     # a phrase end without a pause
    fit = lambda d, e: ((d - e) / (.13 * e + .12)) ** 2 if d > 0 else 1e6
    lc, sc = [0], [0]
    for k in range(K): lc.append(lc[-1] + lone(k))
    for j in range(M): sc.append(sc[-1] + skip(j))
    best = {(-1, -1): (0, None)}
    for j in range(M - 1):
        for k in range(K):
            c = min(((v[0] + fit(said[k] - (said[q] if q >= 0 else 0), exp[j] - (exp[i] if i >= 0 else 0)) + lc[k] - lc[q + 1] + sc[j] - sc[i + 1], (i, q))
                     for (i, q), v in best.items() if i < j and q < k and i > j - 6), default=None, key=lambda z: z[0])
            if c: best[(j, k)] = c
    end = min(best, key=lambda s: best[s][0] + fit(talk - (said[s[1]] if s[1] >= 0 else 0), exp[-1] - (exp[s[0]] if s[0] >= 0 else 0)) + lc[K] - lc[s[1] + 1] + sc[M - 1] - sc[s[0] + 1])
    path = []
    while end and end != (-1, -1): path.append(end); end = best[end][1]
    pts = [(-1, a, 0.0)] + [(ends[j], k, said[k]) for j, k in reversed(path)] + [(len(ws) - 1, None, talk)]

    def clock(st, after=False):                       # speech time -> time in the clip
        t, s0 = a, 0.0
        for (x, y), s1 in zip(ps, said):
            if st < s1 - 1e-6 or (not after and st <= s1 + 1e-6): return t + st - s0
            t, s0 = y, s1
        return min(b, t + st - s0)
    rate = []
    for (i0, _, s0), (i1, _, s1) in zip(pts, pts[1:]):
        g = ws[i0 + 1:i1 + 1]; n = sum(w['n'] for w in g); c = 0; rate.append(n / max(.05, s1 - s0))
        for w in g: w['t0'] = clock(s0 + (s1 - s0) * c / n, True); c += w['n']; w['t1'] = max(w['t0'] + .05, clock(s0 + (s1 - s0) * c / n))
    return ws, len(path), M - 1, rate


def captions(words, tall):
    """Wide: calm one-line subtitles, up to about 46 letters; tall: the usual 2-3 words."""
    lim, most, caps, cur = (17, 3, [], []) if tall else (44, 9, [], [])
    for i, w in enumerate(words):
        cur.append(w); nxt = words[i + 1] if i + 1 < len(words) else None
        n = sum(len(x['w']) + 1 for x in cur)
        if (not nxt or nxt['p'] != w['p'] or re.search(r'[.!?]$', w['w']) or len(cur) == most or n + len(nxt['w']) > lim or (re.search(r',$', w['w']) and n > lim * .45)):
            hi = max(range(len(cur)), key=lambda k: len(cur[k]['w'])) if tall and len(cur) > 1 else -1
            caps.append(dict(t0=cur[0]['t0'], t1=cur[-1]['t1'], words=[x['w'] for x in cur], hi=hi)); cur = []
    for x, y in zip(caps, caps[1:]): x['t1'] = min(y['t0'], max(x['t1'] + .6, x['t0'] + .4))
    return caps


def make(name, paths, music, shards):
    tall = name != 'youtube'; trailer = name == SHORT; out = os.path.join(OUT, name); os.makedirs(out, exist_ok=True)
    clips = EXTRA[-1:] if trailer else [k for c in plan.IG for k in (*plan.CLIPS, *EXTRA) if k[0] == c and (c != 'checks' or k[1] == 0)] if tall else plan.CLIPS
    raw = sum(duration(paths[k]) for k in clips)
    speed = 1.25 if trailer else round(min(1.32, max(1.1, raw / 165)) if tall else min(1.15, max(1.04, raw / getattr(plan, 'TARGET', 385))), 3)
    mv.GAP_S = .32 if tall else .6
    voice, times = mv.join_voice([paths[k] for k in clips], list(range(len(clips))), out, speed)
    audio = os.path.join(out, 'audio.m4a'); total = mix(voice, music, audio, -31.0) if music else mv.voice_only(voice, audio)
    clock = os.path.join(out, 'voice-clock.wav')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', voice, '-af', f'adelay={int(INTRO * 1000)}:all=1,apad=whole_dur={total:.3f}', '-ac', '1', '-ar', '16000', clock])
    win = [(INTRO + a, INTRO + a + n) for a, n in times]
    sil, words = silences(clock), []
    for i, (k, (a, b)) in enumerate(zip(clips, win)):
        ws, hit, of, rate = align(clip_text(*k), a, b, sil); words += [dict(w, p=i) for w in ws]
        print(f'  {k[0]}: {hit} of {of} phrase ends on a real pause, letters/s {min(rate):.0f}-{max(rate):.0f}')
    scenes, secs, cards, marks = [], [], [], []
    todo = [(p, s) for p, s in zip(plan.PLAN, screens.SCENES) if not tall or (not trailer and p[0] in plan.IG and (p[0], p[1]) != ('checks', 4))]
    if trailer: todo = list(zip(plan.TRAILER_PLAN, screens.TRAILER))
    elif tall: todo.append((('igclose', 0, 3, plan.IGBEATS), dict(screens.SCENES[-1], ch='igclose', **plan.IGTEXT[LANG])))
    for (c, a, b, beats), sc in todo:
        i = next(i for i, k in enumerate(clips) if k[0] == c and k[1] <= a and b <= k[2]); ws = [w for w in words if w['p'] == i]
        n0 = len(' '.join(LINES[c][clips[i][1]:a]).split()); txt = clip_text(c, a, b); ws = ws[n0:n0 + len(txt.split())]; p = len(scenes)
        secs.append(dict(t0=max(0, ws[0]['t0'] - .3)))
        if c not in [m[0] for m in marks]: marks.append((c, 0 if not marks else secs[-1]['t0']))
        for k, ph in beats.items():
            q = txt.find(ph)
            if q < 0: sys.exit(f'cue words not in the script: {c} {k} "{ph}"')
            cards.append(dict(p=p, beat=k, t0=round(max(0, ws[len(txt[:q].split())]['t0'] - .15), 3)))
        scenes.append(screens.pick(sc, LANG))
    data = dict(lang=LANG, tall=tall, foot=FOOT, series=getattr(screens, 'ser', {}), pos=json.load(open(os.path.join(HERE, 'props', 'pos.json'))), scenes=scenes, cover='file://' + os.path.join(OUT, 'youtube-thumbnail.jpg'))
    json.dump(data, open(os.path.join(out, 'data.json'), 'w'), ensure_ascii=False)
    json.dump(dict(dur=total, sections=secs, cards=cards, caps=captions(words, tall)), open(os.path.join(out, 'timeline.json'), 'w'), ensure_ascii=False)
    json.dump(dict(total=total, speed=speed, marks=marks), open(os.path.join(out, 'marks.json'), 'w'))
    print(f'{name}: {total:.1f} s, speed {speed}, {len(scenes)} screens')
    env = dict(os.environ, PAGE='long', VW='1080' if tall else '1920', VH='1920' if tall else '1080', THEME='')
    cap = os.path.join(VID, 'v2', 'capture2.cjs')
    cv = os.path.join(out, 'cover'); os.makedirs(cv, exist_ok=True)       # cover / thumbnail from the same look
    json.dump(dict(data, scenes=[screens.pick(texts.TRAILER_THUMB if trailer else texts.THUMB, LANG)]), open(os.path.join(cv, 'data.json'), 'w'), ensure_ascii=False); json.dump(dict(dur=2, sections=[dict(t0=0)], cards=[], caps=[]), open(os.path.join(cv, 'timeline.json'), 'w'))
    subprocess.run(['node', cap, cv, 'still', '1'], check=True, env=env); shutil.copy(os.path.join(cv, 'stills', 't1.jpg'), os.path.join(OUT, f'{name}-thumbnail.jpg'))
    if '--no-video' in sys.argv: return marks, total
    jobs = [subprocess.Popen(['node', cap, out, 'frames'], env=dict(env, SHARD=f'{k}/{shards}')) for k in range(shards)]
    if any([j.wait() for j in jobs]): sys.exit('drawing the frames failed')
    run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(mv.FPS), '-i', os.path.join(out, 'frames', '%05d.jpg'), '-i', audio, '-c:v', 'libx264', '-preset', 'medium',
         '-crf', '21', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'copy', '-t', f'{total:.3f}', '-movflags', '+faststart', os.path.join(OUT, f'{name}.mp4')])
    shutil.rmtree(os.path.join(out, 'frames')); print(f'{name}.mp4: {os.path.getsize(os.path.join(OUT, name + ".mp4")) / 1e6:.1f} MB')
    return marks, total


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); paths = voices()
    if '--voice-only' in sys.argv: sys.exit()
    music, only = bed(OPT('music-dir')), OPT('only')
    for name in FILES:
        if only and only != name: continue
        marks, total = make(name, paths, music, int(OPT('shards', '2')))
        ch = '\n'.join(f'{int(t // 60)}:{int(t % 60):02d} {TITLES[c]}' for c, t in marks if c in TITLES)
        for f, t in texts.posts(name, LANG, ch).items(): open(os.path.join(OUT, f), 'w', encoding='utf-8').write(t + '\n')
