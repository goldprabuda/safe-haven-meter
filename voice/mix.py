"""Put a music bed softly under a voice note (agreed 18 Dec 2026).

The music is levelled to a quiet target, fades in over 1 s, plays alone for a short intro, then dips
further whenever she speaks (sidechain ducking) and comes back up in the pauses, and fades out at the
end. The voice stays in front at about -16 LUFS. Output format from the file extension (.ogg Opus for
Telegram, .m4a AAC for video, .mp3 for previews).

Usage: python voice/mix.py <voice.wav> <music.mp3> <out.ogg|.m4a|.mp3> [music_lufs=-30]
Needs ffmpeg. Standard library only.
"""
import json, subprocess, sys

INTRO, OUTRO = 1.2, 2.5          # seconds of music before the voice starts / after it ends


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)['format']['duration'])


def mix(voice, music, out, music_lufs=-30.0):
    total = INTRO + duration(voice) + OUTRO
    ms = int(INTRO * 1000)
    graph = (
        f"[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,adelay={ms}|{ms},apad=whole_dur={total:.2f},asplit=2[v][key];"
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I={music_lufs}:TP=-6:LRA=7,"
        f"atrim=0:{total:.2f},afade=t=in:d=1.0,afade=t=out:st={total - OUTRO:.2f}:d={OUTRO}[m];"
        "[m][key]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=450:makeup=1[bed];"
        "[v][bed]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    )
    codec = {'ogg': ['-c:a', 'libopus', '-b:a', '64k'], 'm4a': ['-c:a', 'aac', '-b:a', '160k'],
             'mp3': ['-c:a', 'libmp3lame', '-b:a', '160k']}[out.rsplit('.', 1)[1].lower()]
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', voice, '-stream_loop', '-1', '-i', music,
                    '-filter_complex', graph, '-map', '[out]', '-t', f'{total:.2f}', '-ar', '48000', *codec, out], check=True)
    return total


if __name__ == '__main__':
    v, m, o = sys.argv[1:4]
    lufs = float(sys.argv[4]) if len(sys.argv) > 4 else -30.0
    print(f'{o}: {mix(v, m, o, lufs):.0f} s')
