# Telegram commands for the meter

Talk to the meter from the same Telegram bot that sends your alerts:

| Command | What you get |
|---|---|
| `/meter` | The current reading: meter, zone, Fed regime, trade read, gauges, gold and silver, last update time, dashboard link |
| `/run` | Starts a fresh run on GitHub; the new reading arrives in about a minute |
| `/signal` | What the meter tells your bots (DollarDesk): new longs, new shorts, pyramid adds, lot size |
| `/help` | The command list |

GitHub can't listen for messages, so a small free **Cloudflare Worker** ([`worker.js`](worker.js)) receives them. It answers only your chat and ignores everyone else.

## Setup (about 15 minutes, free)

**1. GitHub token** (lets `/run` start the workflow)
- github.com → your photo → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
- Name: `gold-meter-telegram`. Expiration: up to 1 year; note the date.
- Repository access: **Only select repositories → safe-haven-meter**.
- Permissions → Repository permissions → **Actions: Read and write**. Nothing else.
- Generate, then copy the token. It starts with `github_pat_`.

**2. Cloudflare Worker**
- Sign up free at dash.cloudflare.com, then open **Workers & Pages → Create → Create Worker**.
- Name it `gold-meter-bot` → **Deploy**.
- Click **Edit code**, delete everything, paste the whole of `worker.js`, then **Deploy**.
- Note its address, for example `https://gold-meter-bot.yourname.workers.dev`. Opening it in a browser shows *Gold meter bot is running.*

**3. Worker secrets.** Under **Settings → Variables and Secrets → Add**, type *Secret*:

| Name | Value |
|---|---|
| `TELEGRAM_TOKEN` | your bot token (the same value as the GitHub secret) |
| `ALLOWED_CHAT_ID` | your chat id (the same value as the `TELEGRAM_CHAT_ID` GitHub secret) |
| `WEBHOOK_SECRET` | any random text of letters, digits, `_` and `-`, e.g. `gm_7Hq2xP9vL` |
| `GITHUB_TOKEN` | the token from step 1 |

**4. Connect Telegram to the Worker.** Open this in a browser, with your values in place:
```
https://api.telegram.org/bot<TELEGRAM_TOKEN>/setWebhook?url=<WORKER_URL>&secret_token=<WEBHOOK_SECRET>
```
It should answer `{"ok":true,"result":true,"description":"Webhook was set"}`.

**5. Optional command menu.** In @BotFather: `/setcommands` → pick your bot → paste:
```
meter - Current gold meter reading
run - Refresh the meter now
signal - What the meter tells your bots
help - List commands
```

**6. Test.** Send `/meter` to your bot, then `/run` and wait about a minute for *Gold meter now*.

**7. Daily video timer (9:45 AM IST, Mon–Fri).** The same Worker starts the daily Gold Pon Status video, after the Chennai board rate is out.
- Worker → **Settings → Triggers → Cron Triggers → Add** → enter `15 4 * * mon-fri` → **Add**. Cloudflare uses UTC, so 04:15 is 9:45 AM IST. Use `mon-fri` in letters: in Cloudflare's numbers, 1 is Sunday.
- It uses the same `GITHUB_TOKEN` (step 1). If GitHub refuses (for example, the token expired), the bot messages you, and a backup GitHub run tries at about 11:15 AM.
- **Add a second trigger for the meter: `8,38 * * * mon-fri`.** It refreshes the reading every 30 minutes. GitHub's own 30-minute schedule really starts only about 4–6 times a day (measured in December 2026: 5.3 hours between runs), so alerts and the data-day card can be hours late without it.
- If the Worker was set up before 25 Dec 2026, paste the current `worker.js` first (**Edit code → paste → Deploy**): the old one would start the video on every trigger.
- To pause it, delete the cron trigger. Videos by hand (GitHub → Actions → *Video for Shorts / Reels* → Run workflow) keep working.

## Good to know

- **Alerts are unaffected.** Your alerts and the gold pipeline only *send* through the bot, so connecting the Worker changes nothing for them. It does stop `getUpdates` from working for this bot. If you ever need it, for example to look up a chat id, open `https://api.telegram.org/bot<TOKEN>/deleteWebhook`, and redo step 4 afterwards.
- **`/run` uses GitHub's queue.** It usually starts within a minute, but can take 2–3 at busy times.
- **When the token expires** (step 1), `/run` replies that GitHub rejected it. Make a new token and update `GITHUB_TOKEN` on the Worker. `/meter` and `/signal` keep working without it.
- **Cost:** Cloudflare's free plan allows 100,000 requests a day; this uses a handful. The two timers are two Cron Triggers; the free plan allows several.
