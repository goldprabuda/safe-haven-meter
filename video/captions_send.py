"""Sends the ready-to-paste YouTube and Instagram texts to Telegram, each in its own tap-to-copy box (user, 1 Jan 2027)."""
import html, json, os, sys, urllib.parse, urllib.request
d = sys.argv[1]; c = json.load(open(os.path.join(d, 'captions.json'), encoding='utf-8'))
L = 'Tamil' if os.path.basename(d.rstrip('/')) == 'ta' else 'English'
box = lambda h, t: f'<b>{h}</b>\n<pre>{html.escape(t)}</pre>'
for msg in (f'▶️ <b>YouTube · {L}</b>\n\n' + '\n\n'.join([box('Title', c['title']), box('Description', c['desc']), box('Pinned comment', c['pin'])]),
            f'📸 <b>Instagram · {L}</b>\n\n' + box('Caption', c['ig'])):
    data = urllib.parse.urlencode(dict(chat_id=os.environ['TELEGRAM_CHAT_ID'], text=msg, parse_mode='HTML')).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage", data, timeout=30) as r: print(L, 'texts: HTTP', r.status)
    except Exception as e: print('::warning::texts not sent:', L, getattr(e, 'code', type(e).__name__))
