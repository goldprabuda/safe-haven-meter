// Gold Pon Status: draw the video's pictures from video/template/slides.html.
// Writes bg-<n>.png (each slide, no caption) and cap-<i>.png (caption strip only, transparent) for ffmpeg.
// Usage: node video/render.cjs <data.json> <out_dir>      (data from video/make_video.py)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const [dataFile, out] = process.argv.slice(2);
const html = path.join(__dirname, 'template', 'slides.html');
(async () => {
  const D = JSON.parse(fs.readFileSync(dataFile, 'utf8'));
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.addInitScript(`window.DATA = ${JSON.stringify(D)};`);
  await p.goto('file://' + html);
  await p.evaluate(() => Promise.all([...document.fonts].map(f => f.load())));   // every bundled face, before any picture
  await p.waitForTimeout(200);
  const warn = [];
  for (const n of D.slides) {
    await p.evaluate(n => show(n), n);
    // anything (other than decoration) reaching into the area Shorts/Reels cover with their own text?
    const low = await p.evaluate(n => [...document.querySelectorAll(`#s${n} .kicker, #s${n} .low, #s${n} .cards, #s${n} .cal, #s${n} .ev, #s${n} .note, #s${n} .follow, #s${n} .disc`)]
      .map(e => [e.className, Math.round(e.getBoundingClientRect().bottom)]).filter(([, y]) => y > 1310), n);
    low.forEach(([c, y]) => warn.push(`slide ${n}: ${c} ends at ${y}px (caption starts at 1330)`));
    await p.screenshot({ path: path.join(out, `bg-${n}.png`) });
  }
  for (const [i, h] of D.capList.entries()) {
    const bottom = await p.evaluate(h => capOnly(h), h);
    if (bottom > 1560) warn.push(`caption ${i} is too tall (ends at ${Math.round(bottom)}px)`);
    await p.screenshot({ path: path.join(out, `cap-${i}.png`), omitBackground: true });
  }
  await b.close();
  warn.forEach(w => console.log('::warning::' + w));
  console.log(`drew ${D.slides.length} slides and ${D.capList.length} captions`);
})().catch(e => { console.error(e); process.exit(1); });
