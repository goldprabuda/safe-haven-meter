# Style lab (19 Dec 2026)

Five alternative looks for the Gold Pon Status videos, drawn by us (no stock art), with entrance animations:
`news` (TV-news), `kolam` (maroon & gold heritage), `cream` (light editorial), `chart` (30-day price line), `chat` (Ponnu, our coin mascot, answering in chat bubbles).
`data.json` is a real Tamil sample (19 Dec). Animations are CSS; frames are captured by pausing them at exact times.

    node video/style-lab/capture.cjs video/style-lab stills   # 4 stills per style
    node video/style-lab/capture.cjs video/style-lab reel     # motion frames for a short preview reel

Not used by the daily workflow yet; the live look is `video/template/slides.html` ("Gold glow").
