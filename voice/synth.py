"""Speak script.txt in Tamil with AI4Bharat Indic-TTS (FastPitch + HiFi-GAN, MIT licence) and write an
Opus .ogg for Telegram. Voice agreed 16 Dec 2026: the model's female speaker, slightly higher and younger
(pitch +0.15, flatter melody, formants +6%), a light breathy "husky" texture and a small presence lift.

Usage: python voice/synth.py <model_dir: .../ta> <script.txt> <out.ogg>
Needs ffmpeg with the rubberband filter (Ubuntu's ffmpeg has it).
"""
import sys, os, json, subprocess, tempfile
import numpy as np, soundfile as sf, torch
from scipy.signal import butter, sosfiltfilt
from TTS.utils.synthesizer import Synthesizer

VOICE = dict(speaker='female', pitch_shift=0.15, pitch_var=0.9, pace=1.03, breath=0.10, formant=1.06)


def synthesize(root, text_path, wav_path):
    fp, hg = os.path.join(root, 'fastpitch'), os.path.join(root, 'hifigan')
    cfg = json.load(open(os.path.join(fp, 'config.json')))
    spk = os.path.join(fp, 'speakers.pth')
    cfg['speakers_file'] = spk
    if isinstance(cfg.get('model_args'), dict): cfg['model_args']['speakers_file'] = spk
    cfg_path = os.path.join(tempfile.mkdtemp(), 'config.json'); json.dump(cfg, open(cfg_path, 'w'))
    syn = Synthesizer(tts_checkpoint=os.path.join(fp, 'best_model.pth'), tts_config_path=cfg_path, tts_speakers_file=spk,
                      vocoder_checkpoint=os.path.join(hg, 'best_model.pth'), vocoder_config=os.path.join(hg, 'config.json'), use_cuda=False)
    m = syn.tts_model
    orig = m.pitch_predictor.forward
    def shaped(*a, **k):                      # flatter, slightly higher melody
        o = orig(*a, **k); mu = o.mean()
        return (o - mu) * VOICE['pitch_var'] + mu + VOICE['pitch_shift']
    m.pitch_predictor.forward = shaped
    m.length_scale = 1.0 / VOICE['pace']
    sr = syn.output_sample_rate
    parts = []
    for para in open(text_path, encoding='utf-8').read().split('\n'):
        para = para.strip()
        if not para: continue
        w = np.array(syn.tts(para, speaker_name=VOICE['speaker'], split_sentences=False), dtype=np.float32)
        parts += [w, np.zeros(int(sr * 0.35), dtype=np.float32)]
    x = np.concatenate(parts)
    # light breath noise that follows the speech envelope (2-7 kHz), then gentle saturation
    env = sosfiltfilt(butter(2, 25, 'low', fs=sr, output='sos'), np.abs(x)); env = np.clip(env / (env.max() + 1e-9), 0, 1)
    n = sosfiltfilt(butter(4, [2000, 7000], 'band', fs=sr, output='sos'), np.random.default_rng(7).standard_normal(len(x)))
    y = x / (np.abs(x).max() + 1e-9) + VOICE['breath'] * n / (np.abs(n).max() + 1e-9) * env
    y = np.tanh(1.3 * y) / np.tanh(1.3); y = y / (np.abs(y).max() + 1e-9) * 0.9
    sf.write(wav_path, y, sr)
    return len(y) / sr


if __name__ == '__main__':
    root, text, out = sys.argv[1:4]
    wav = out.rsplit('.', 1)[0] + '.wav'
    secs = synthesize(root, text, wav)
    af = (f"rubberband=pitch={VOICE['formant']}:formant=shifted,highpass=f=90,"
          "equalizer=f=3500:t=q:w=1.2:g=2,equalizer=f=250:t=q:w=1:g=-1.5,loudnorm=I=-16:TP=-1.5")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-af', af, '-ar', '48000', '-ac', '1',
                    '-c:a', 'libopus', '-b:a', '48k', '-application', 'voip', out], check=True)
    print(f'{out}: {secs:.0f} s')
