"""Speak script.txt with Google Cloud Text-to-Speech (Chirp 3 HD, Tamil) and write an Opus .ogg for Telegram.

The API key comes from the GOOGLE_TTS_API_KEY environment variable (a GitHub secret) and is sent in a
header, never printed. One request per paragraph (the API takes up to 5,000 bytes of text per request),
joined with short pauses so the speech flows like one recording.

Usage: python voice/google_tts.py <script.txt> <out.ogg> [voice] [speaking_rate] [--first-paragraph]
       [--model=gemini-2.5-flash-tts] [--prompt="how to say it"]  (or the TTS_PROMPT environment variable)
Voice default: ta-IN-Chirp3-HD-Leda.  Needs ffmpeg.  Standard library only.
"""
import base64, io, json, os, re, subprocess, sys, time, urllib.error, urllib.request, wave

API = 'https://texttospeech.googleapis.com/v1/text:synthesize'
RATE_HZ = 24000
MAX_BYTES = 4500


def request(text, voice, rate, key, model=None, prompt=None):
    """Chirp 3 HD: voice = full name (ta-IN-Chirp3-HD-Leda). Gemini-TTS: model = e.g. gemini-2.5-flash-tts,
    voice = short name (Leda) plus languageCode, and an optional style prompt (how to say it)."""
    if model:
        lang = '-'.join(voice.split('-')[:2]) if '-' in voice else 'ta-IN'
        name = voice.split('-')[-1]
        inp = {'text': text, **({'prompt': prompt} if prompt else {})}
        body = {'input': inp, 'voice': {'languageCode': lang, 'name': name, 'modelName': model},
                'audioConfig': {'audioEncoding': 'LINEAR16', 'sampleRateHertz': RATE_HZ}}
    else:
        body = {'input': {'text': text}, 'voice': {'languageCode': '-'.join(voice.split('-')[:2]), 'name': voice},
                'audioConfig': {'audioEncoding': 'LINEAR16', 'sampleRateHertz': RATE_HZ, 'speakingRate': rate}}
    # Gemini voices need a Google identity (service account) rather than an API key: when GitHub has signed in
    # keylessly (google-github-actions/auth), use that short-lived token for Gemini; Chirp keeps the API key.
    token, project = os.environ.get('GOOGLE_OAUTH_TOKEN', '').strip(), os.environ.get('GOOGLE_PROJECT', '').strip()
    headers = {'Content-Type': 'application/json; charset=utf-8'}
    if model and token:
        headers.update({'Authorization': f'Bearer {token}', **({'x-goog-user-project': project} if project else {})})
    else:
        headers['X-Goog-Api-Key'] = key
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method='POST', headers=headers)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                return base64.b64decode(json.load(r)['audioContent'])
        except urllib.error.HTTPError as e:
            msg = e.read().decode('utf-8', 'replace')[:400]
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(5 * (attempt + 1)); continue
            sys.exit(f'Google TTS error {e.code}: {msg}')
        except urllib.error.URLError as e:
            if attempt < 3: time.sleep(5 * (attempt + 1)); continue
            sys.exit(f'Google TTS unreachable: {e.reason}')


def chunks(paragraph):
    """Split a paragraph into pieces under the request limit, on sentence ends."""
    if len(paragraph.encode()) <= MAX_BYTES: return [paragraph]
    out, cur = [], ''
    for s in re.split(r'(?<=[.?!])\s+', paragraph):
        if cur and len((cur + ' ' + s).encode()) > MAX_BYTES: out.append(cur); cur = s
        else: cur = (cur + ' ' + s).strip()
    return out + ([cur] if cur else [])


def pcm(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, 'expected 16-bit mono'
        return w.readframes(w.getnframes()), w.getframerate()


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    first_only = '--first-paragraph' in sys.argv
    opt = lambda k: next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith(f'--{k}=')), None)
    model, prompt = opt('model'), os.environ.get('TTS_PROMPT') or opt('prompt')
    src, out = args[0], args[1]
    voice = args[2] if len(args) > 2 and args[2] else 'ta-IN-Chirp3-HD-Leda'
    rate = float(args[3]) if len(args) > 3 and args[3] else 1.0
    key = os.environ.get('GOOGLE_TTS_API_KEY', '').strip()
    if not key and not (model and os.environ.get('GOOGLE_OAUTH_TOKEN')): sys.exit('GOOGLE_TTS_API_KEY is not set')
    paras = [p.strip() for p in open(src, encoding='utf-8').read().split('\n') if p.strip()]
    if first_only: paras = paras[:1]
    frames, sr = [], RATE_HZ
    if model and len('\n'.join(paras).encode()) <= 3900:
        # Gemini: the whole note in one request, so tone and rhythm carry across paragraphs
        data, sr = pcm(request(' [medium pause] '.join(paras), voice, rate, key, model, prompt))
        frames += [data]
    else:
        for p in paras:
            for c in chunks(p):
                data, sr = pcm(request(c, voice, rate, key, model, prompt))
                frames += [data, b'\x00\x00' * int(sr * 0.12)]
            frames.append(b'\x00\x00' * int(sr * 0.30))      # a breath between paragraphs
    wav_path = out.rsplit('.', 1)[0] + '.wav'
    with wave.open(wav_path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(b''.join(frames))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav_path, '-af', 'loudnorm=I=-16:TP=-1.5',
                    '-ar', '48000', '-ac', '1', '-c:a', 'libopus', '-b:a', '48k', '-application', 'voip', out], check=True)
    secs = sum(len(f) for f in frames) / 2 / sr
    print(f'{out}: {secs:.0f} s, ' + (f'Gemini {model}, voice {voice.split("-")[-1]}, style prompt {"yes" if prompt else "no"}' if model else f'voice {voice}, rate {rate}'))
