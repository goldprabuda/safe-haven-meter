const { chromium } = require('playwright');
const fs = require('fs');
const [html, dataFile, outPrefix] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  const data = fs.readFileSync(dataFile, 'utf8');
  await p.addInitScript(`window.DATA = ${data};`);
  await p.goto('file://' + html); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(300);
  for (const n of [1, 2, 3, 4]) { await p.evaluate(n => show(n), n); await p.screenshot({ path: `${outPrefix}-${n}.png` }); }
  await b.close();
})();
