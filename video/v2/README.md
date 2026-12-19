# v2 look: visuals follow the speech (prototype, 19 Dec 2026)

Modelled on two reference reels the user sent: short 2-3 word captions with one word in colour, a topic title
top-left, white explainer cards with line drawings that appear the moment the voice names the thing, light-streak
swipes between cards. No presenter on camera, so Ponnu (our coin mascot) presents: the mouth follows the voice.

    python3 video/v2/build_tl.py script.txt voice.wav data.json timeline.json   # word timing from the voice's own pauses
    node video/v2/capture2.cjs <dir> frames                                    # every frame, 30 fps (needs v2.html, data.json, timeline.json in <dir>)

Backgrounds by session (user, 19 Dec): kolam = Asia open, green = Europe open, blue = US open (`THEME=` when capturing).
Voice at 1.2x speed (atempo, pitch kept) before timing.

Card triggers are a Tamil prototype table in build_tl.py; not wired into the daily workflow yet.
