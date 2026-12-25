// node capture2.cjs <dir> [fromSec toSec step]  -> frames/NNNNN.jpg (30 fps) or stills at given seconds
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
const [dir, mode, ...ts] = process.argv.slice(2);
(async () => {
  const D = fs.readFileSync(path.join(dir, 'data.json'), 'utf8'), TL = fs.readFileSync(path.join(dir, process.env.TLF || 'timeline.json'), 'utf8');
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: +(process.env.VW || 1080), height: +(process.env.VH || 1920) } });
  await p.addInitScript(`window.DATA = ${D}; window.TL = ${TL}; window.THEME = ${JSON.stringify(process.env.THEME || 'kolam')};`);
  await p.goto('file://' + path.join(__dirname, process.env.PAGE === 'real' ? '../real/real.html' : process.env.PAGE === 'long' ? '../long/long.html' : 'v2.html'));
  await p.evaluate(() => Promise.all([...document.fonts].map(f => f.load())));
  await p.evaluate(() => fit());
  const out = path.join(dir, (mode === 'still' ? 'stills' : 'frames') + (process.env.THEME ? '-' + process.env.THEME : '')); fs.mkdirSync(out, { recursive: true });
  const times = mode === 'still' ? ts.map(Number) : [...Array(Math.ceil(Math.min(JSON.parse(TL).dur, Number(process.env.MAXS || 9999)) * 30)).keys()].map(i => i / 30);
  const first = times[0] || 0; await p.evaluate(ms => at(ms), first * 1000); await p.waitForTimeout(200);      // warm-up: the very first picture could catch a card half faded in
  const [si, sn] = (process.env.SHARD || '0/1').split('/').map(Number);              // SHARD=k/n: the k-th of n stretches, for several browsers side by side
  for (const [i, t] of times.entries()) {
    if (Math.floor(i * sn / times.length) !== si) continue;
    await p.evaluate(ms => at(ms), t * 1000);
    await p.screenshot({ path: path.join(out, (mode === 'still' ? `t${t}` : String(i).padStart(5, '0')) + '.jpg'), type: 'jpeg', quality: 88 });
  }
  await b.close(); console.log('frames', times.length);
})().catch(e => { console.error(e); process.exit(1); });
