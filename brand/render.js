const { chromium } = require('playwright');
const [html, outDir] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  for (const [id, w, h] of [['logo', 800, 800], ['banner', 2560, 1440]]) {
    const p = await b.newPage({ viewport: { width: w, height: h } });
    await p.goto('file://' + html); await p.evaluate(() => document.fonts.ready);
    await p.evaluate(id => show(id), id); await p.waitForTimeout(300);
    await p.screenshot({ path: `${outDir}/gold-pon-status-${id}.png` }); await p.close();
  }
  await b.close();
})();
