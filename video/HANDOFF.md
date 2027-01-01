# Gold Pon Status videos: handover for the video chat (24 Dec 2026)

Two chats share this repo. **Main chat:** the gold safe-haven meter (model, macro analysis). **Video chat:** YouTube / Instagram
videos, thumbnails, logos, captions, posting. The video chat does not change the meter's model; the main chat supplies the analysis.

## Making the daily video (changed 1 Jan 2027: every day, before the market opens, no Claude tokens)
- `daily-start.yml` starts at night (or after a night meter run), waits until 7:40 AM IST, refreshes the meter, then starts `video.yml`
  with `auto=true`. In Telegram by about 8 AM, 7 days a week. Holidays and weekends get a "markets closed" version.
- The Chennai rate (MJDTA) comes out around 10 AM, so the morning video shows the last rate with its day; the title then says "morning update".
- Telegram also gets the YouTube title, description, pinned comment and the Instagram caption in tap-to-copy boxes (`captions.json`).
- By hand: run "Daily video alarm clock", or `video.yml` with `auto=true`. It skips if today's video exists.
- **Special occasions (one extra video):** write `video/news/<YYYY-MM-DD>-<topic>.json` (copy 2027-01-01-gold-2026-review.json, with `captions`).
  A file dated ahead is made by itself that morning after the daily one. For US data (after 7 PM IST) dispatch it by hand with `news=<file>`.
- `gh workflow run` is blocked here; use `gh api -X POST repos/<repo>/actions/workflows/video.yml/dispatches`.
- Results: Telegram (video, thumbnail, SMS) and the run's artifact (kept 1 day): `video.mp4`, `thumb.png`, `sms.txt`, `post.txt`, `script.txt`.
- Hand over each day: both videos, both thumbnails, and per language a title, a caption (SMS text + at most 5 hashtags) and a pinned
  comment that ends in an easy question. Look at sample frames first.
- News special: write `video/news/<date>-<topic>.json` (copy the 23 Dec one), dispatch with `news=<file>`, `auto=false`. Big US events only.

## Agreed look and voice
Navy theme; a new kolam every day (`v2/daykolam.js`); Ponnu mascot; 1.2x speed; Tamil in Iyer style, Gemini voice Leda. Tamil shows the
Chennai (MJDTA) rate only; English shows IBJA and Chennai. Logos in `brand/`. No numbers "out of 100" in the voice.

## Rules
- No trade calls, no price targets, no claimed predictions. "If this, then that" scenarios only. Educational, not SEBI-registered, AI voice.
- Rates only from IBJA and MJDTA pages; if missing, skip, never use unofficial sites. Never bypass a site's access controls.
- Never commit the music files, keys or the EA. Never force-push. Do not link the dashboard publicly (it shows bot settings).

## Open questions for the owner
1. DONE 25 Dec (user said proceed): the daily videos now say "We share gold rates for learning only. We're not SEBI-registered advisors."
   (YouTube does not pay AI personas presenting as experts on financial topics.) The private voice note keeps the old wording.
2. Cut the daily videos to about 45 s? Open with the price change? English: one rate only?
3. Send the pinned comment, Instagram caption and correct title to Telegram each day?
4. Written permission from MJDTA for the board rate; Cloudflare timer steps; hide the bot panel on the public dashboard.

## Link with the main chat
Before every video: `git pull`, then read `video/BRIEF.md`. The main chat writes the agreed facts and message there; the live numbers come
from `docs/data/latest.json`. Questions about why gold moves go back to the main chat.

## Full-length videos (25 Dec 2026)
`video/long/`: `long.html` (screens, wide and tall), `props_wide.py` (3D backgrounds), `make_long.py` (voice, timing, three files), one folder per topic
(`script.py` spoken lines, `screens.py` screen texts, `plan.py` cue words, `texts.py` titles and captions). Workflow "Full video (YouTube + Instagram)":
1) run with voice_only; 2) check locally with `make_long.py <out> --no-video` and look at stills; 3) run with voice_run=<id>, telegram=false; 4) check the
files; 5) run with send_run=<id>. Only Tamil cue words exist so far; English needs its own PLAN phrases.

## Lesson series (25 Dec 2026)
All 24 lessons are written. Lesson 1 is finished (video sent). For 2 to 24: read the user's marks first (`reviews` in the review page's database), change `lesson.py` if asked,
then run `video-long.yml` twice: `voice_only=true`, and after a look at the timing with `voice_run=<id>`, `telegram=false`; check the files; send with `send_run=<id>`.
Test build without cost: `video/long/review/lt.sh 05-dollar` (contact sheet), format of a lesson: `video/long/kit.py`.
