// Style samples: stills of every slide (animations finished) + motion frames for a short reel.
// node capture.cjs <lab_dir> [stills|reel]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const dir = process.argv[2], mode = process.argv[3] || 'stills';
const STYLES = { news: ['1 · செய்தி (Newsroom)', 'Bold TV-news look, LIVE tag, ticker'], kolam: ['2 · கோலம் (Heritage)', 'Maroon & gold, kolam lines, temple border'],
  cream: ['3 · பேப்பர் (Editorial)', 'Light cream newspaper look, big serif price'], chart: ['4 · சார்ட் (Chart story)', '30-day gold price line drawn on screen'],
  chat: ['5 · பொன்னு சாட் (Chat)', 'Our own coin mascot answers in chat bubbles'] };
(async () => {
  const data = fs.readFileSync(path.join(dir, 'data.json'), 'utf8');
  const b = await chromium.launch();
  const out = path.join(dir, mode === 'reel' ? 'reel' : 'stills'); fs.mkdirSync(out, { recursive: true });
  let f = 0;
  const shot = async (p, ms) => { await p.evaluate(ms => at(ms), ms); await p.screenshot({ path: path.join(out, String(f++).padStart(5, '0') + '.png') }); };
  for (const [st, [name, sub]] of Object.entries(STYLES)) {
    const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
    await p.addInitScript(`window.DATA = ${data}; window.STYLE = ${JSON.stringify(st)};`);
    await p.goto('file://' + path.join(dir, 'lab.html'));
    await p.evaluate(() => Promise.all([...document.fonts].map(x => x.load())));
    if (mode === 'stills') {
      for (const n of [1, 2, 3, 4]) {
        await p.evaluate(n => show(n), n); await p.evaluate(() => at(7000)); await p.waitForTimeout(150);
        await p.screenshot({ path: path.join(out, `${st}-${n}.png`) });
      }
    } else {
      await p.evaluate(([a, b]) => title(a, b), [name, sub]);
      const t0 = f; await p.screenshot({ path: path.join(out, String(f++).padStart(5, '0') + '.png') });
      for (let i = 1; i < 36; i++) fs.copyFileSync(path.join(out, String(t0).padStart(5, '0') + '.png'), path.join(out, String(f++).padStart(5, '0') + '.png'));
      for (const [n, secs] of [[1, 3.6], [2, 3.2]]) {
        await p.evaluate(n => show(n), n);
        for (let k = 0; k < secs * 30; k++) await shot(p, k * 1000 / 30);
      }
    }
    await p.close();
  }
  await b.close();
  console.log(mode, 'done', f, 'frames');
})().catch(e => { console.error(e); process.exit(1); });
