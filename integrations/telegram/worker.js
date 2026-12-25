// Telegram commands for the gold safe-haven meter, as a free Cloudflare Worker.
//
//   /meter   current reading (from the last run)
//   /run     start a fresh run now; the new reading arrives in about a minute
//   /signal  what the meter currently tells your bots (DollarDesk EA)
//   /help    list the commands
//
// Daily video timer: a Cron Trigger "15 4 * * mon-fri" (Cloudflare cron is UTC, so 9:45 AM IST, Mon-Fri) refreshes the
// meter, then starts the Gold Pon Status video (video.yml), which waits for today's Chennai board rate. If GitHub refuses,
// a message comes to your chat. Added 21 Dec 2026: GitHub's own schedule started the video 2.5 h late.
// Meter timer (25 Dec 2026): a second Cron Trigger "8,38 * * * mon-fri" refreshes the meter every 30 minutes.
//
// Only chats listed in ALLOWED_CHAT_ID get an answer; everyone else is ignored.
// Secrets (Worker > Settings > Variables and Secrets):
//   TELEGRAM_TOKEN   the bot token (same bot as your alerts)
//   ALLOWED_CHAT_ID  your chat id (same value as the TELEGRAM_CHAT_ID GitHub secret); comma-separate several
//   WEBHOOK_SECRET   any random string; also passed to Telegram's setWebhook as secret_token
//   GITHUB_TOKEN     fine-grained token: only goldprabuda/safe-haven-meter, permission "Actions: Read and write"
// Setup steps: integrations/telegram/README.md

const REPO = 'goldprabuda/safe-haven-meter';
const WORKFLOW = 'meter.yml';
const RAW = `https://raw.githubusercontent.com/${REPO}/main/docs/data`;
const DASHBOARD = 'https://goldprabuda.github.io/safe-haven-meter/';

const HELP = [
  'Gold safe-haven meter',
  '/meter - current reading',
  '/run - refresh now (new reading in about a minute)',
  '/signal - what the meter tells your bots',
  '/help - this list',
].join('\n');

export default {
  async scheduled(controller, env, ctx) {
    // two timers: the daily video (15 4 * * mon-fri); any other one, e.g. "8,38 * * * mon-fri", only refreshes the meter
    ctx.waitUntil(controller.cron.startsWith('15 4 ') ? dailyVideo(env) : refreshMeter(env));
  },

  async fetch(request, env) {
    if (request.method !== 'POST') return new Response('Gold meter bot is running.');
    if (!env.WEBHOOK_SECRET || request.headers.get('X-Telegram-Bot-Api-Secret-Token') !== env.WEBHOOK_SECRET) {
      return new Response('forbidden', { status: 403 });
    }
    let update;
    try { update = await request.json(); } catch { return new Response('ok'); }

    const msg = update.message ?? update.edited_message;
    const chatId = msg?.chat?.id;
    const text = String(msg?.text ?? '').trim();
    if (!chatId || !text.startsWith('/')) return new Response('ok');

    const allowed = String(env.ALLOWED_CHAT_ID ?? '').split(',').map(s => s.trim()).filter(Boolean);
    if (!allowed.includes(String(chatId))) return new Response('ok');   // strangers get no reply

    const cmd = text.split(/[\s@]/)[0].toLowerCase();
    let reply;
    try {
      if (cmd === '/meter' || cmd === '/start') reply = await meterText();
      else if (cmd === '/signal') reply = await signalText();
      else if (cmd === '/run') reply = await startRun(env);
      else reply = HELP;
    } catch (err) {
      reply = `Couldn't do that: ${err.message}`;
    }
    await send(env, chatId, reply);
    return new Response('ok');   // always 200, so Telegram doesn't retry
  },
};

async function getJson(name) {
  const res = await fetch(`${RAW}/${name}?t=${Date.now()}`, { headers: { 'Cache-Control': 'no-cache' } });
  if (!res.ok) throw new Error(`${name} returned HTTP ${res.status}`);
  return res.json();
}

const num = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(Number(v)) ? '-'
  : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));

// "29 Nov 18:31 UTC, 2 h ago" plus IST, without relying on time-zone data.
function when(iso) {
  const t = new Date(iso);
  const mins = Math.round((Date.now() - t.getTime()) / 60000);
  const ago = mins < 90 ? `${mins} min ago` : `${Math.round(mins / 60)} h ago`;
  const ist = new Date(t.getTime() + 330 * 60000);
  const mon = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][ist.getUTCMonth()];
  const hh = String(ist.getUTCHours()).padStart(2, '0'), mm = String(ist.getUTCMinutes()).padStart(2, '0');
  return `${ist.getUTCDate()} ${mon} ${hh}:${mm} IST (${ago})`;
}

async function meterText() {
  const j = await getJson('latest.json');
  const g = j.gauges ?? {};
  const gold = j.market?.gold, silver = j.market?.silver;
  return [
    `Gold meter ${num(j.meter)}/100 - ${j.zone?.label ?? '-'}`,
    `${j.regime?.label ?? 'Fed regime -'} | read: ${String(j.read?.bias ?? '-').toUpperCase()}`,
    j.read?.text ?? '',
    j.move?.short ?? '',
    j.positioning?.short ?? '',
    j.positioning?.comex?.summary ?? '',
    j.forecasts?.short ?? '',
    `Fear ${num(g.fear?.score)} | Headwind ${num(g.headwind?.score)} | Inflation ${num(g.inflation?.score)} | Flows ${num(g.flows?.score)}`,
    `Gold $${num(gold?.price, 2)} (trend ${gold?.trend?.state ?? '-'}) | Silver $${num(silver?.price, 2)} | G/S ${num(j.silver?.ratio, 1)}`,
    nextEvent(j.calendar),
    `Updated ${when(j.generatedAt)}`,
    DASHBOARD,
  ].filter(Boolean).join('\n');
}

function nextEvent(cal) {
  const e = (cal?.upcoming ?? []).find(x => new Date(x.at).getTime() > Date.now());
  if (!e) return '';
  const h = (new Date(e.at).getTime() - Date.now()) / 36e5;
  return `Next: ${e.name}, ${when(e.at).replace(/ \(.*\)$/, '')} (in ${h < 24 ? Math.round(h) + ' h' : Math.round(h / 24) + ' d'})`;
}

async function signalText() {
  const s = await getJson('signal.json');
  const yn = v => (Number(v) === 1 ? 'yes' : 'NO');
  return [
    `Bot signal: ${String(s.bias ?? '-').toUpperCase()} (meter ${num(s.meter)}, Fed ${s.regime ?? '-'})`,
    `New longs: ${yn(s.allowLong)} | New shorts: ${yn(s.allowShort)} | Pyramid adds: ${yn(s.pyramid)} | Lot size x${s.lotFactor ?? '-'}`,
    s.flags ? `Flags: ${String(s.flags).replace(/_/g, ' ')}` : '',
    s.shadowBias ? `Trial rules (not traded): ${String(s.shadowBias).toUpperCase()} | longs ${Number(s.shadowLong) === 1 ? 'x' + s.shadowLotLong : 'NO'} | shorts ${Number(s.shadowShort) === 1 ? 'x' + s.shadowLotShort : 'NO'}` : '',
    `Updated ${when(s.generatedAt)}`,
  ].filter(Boolean).join('\n');
}

async function dispatch(env, workflow, inputs) {
  return fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'gold-meter-telegram-bot',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ ref: 'main', inputs }),
  });
}

async function startRun(env) {
  if (!env.GITHUB_TOKEN) return 'GITHUB_TOKEN is not set on the Worker, so /run is off. /meter still works.';
  const res = await dispatch(env, WORKFLOW, { summary: 'true' });
  if (res.status === 204) return 'Started a fresh run. The new reading will arrive here in about a minute (GitHub sometimes needs 2-3).';
  return trouble(res);
}

async function trouble(res) {
  if (res.status === 401) return 'GitHub rejected the token (expired or wrong). Make a new one and update GITHUB_TOKEN on the Worker.';
  if (res.status === 403 || res.status === 404) return 'The token can\'t start this workflow. It needs access to safe-haven-meter with "Actions: Read and write".';
  return `GitHub answered HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`;
}

// 9:45 AM IST, Mon-Fri: fresh meter reading first (the video waits for it), then the daily video.
// GitHub's own 30-minute schedule really starts about 4-6 times a day (measured 29 Nov - 25 Dec 2026: 5.3 h between runs), so this timer
// asks for the run. Silent: a failure shows in /meter as an old "Updated" time.
async function refreshMeter(env) {
  if (!env.GITHUB_TOKEN) return;
  try { await dispatch(env, WORKFLOW, {}); } catch { /* the next one comes in 30 minutes */ }
}

async function dailyVideo(env) {
  const chat = String(env.ALLOWED_CHAT_ID ?? '').split(',')[0].trim();
  const tell = text => (env.TELEGRAM_TOKEN && chat ? send(env, chat, text) : null);
  if (!env.GITHUB_TOKEN) return tell('Daily video timer: GITHUB_TOKEN is not set on the Worker, so today\'s video did not start.');
  try {
    await dispatch(env, WORKFLOW, {});
    const res = await dispatch(env, 'video.yml', { session: 'asia', languages: 'Tamil and English', music: true, auto: true });
    if (res.status !== 204) await tell(`Daily video did not start. ${await trouble(res)} A backup run tries at about 11:15 AM.`);
  } catch (e) {
    await tell(`Daily video did not start (${e}). A backup run tries at about 11:15 AM.`);
  }
}

async function send(env, chatId, text) {
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat_id: chatId, text: text.slice(0, 4000), disable_web_page_preview: true }),
  });
}
