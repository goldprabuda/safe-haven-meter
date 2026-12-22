const { chromium } = require('playwright');
const [html, outDir, ...only] = process.argv.slice(2);   // optional ids to render, e.g. logota logota2
(async () => {
  const b = await chromium.launch();
  const all = [['logo', 800, 800], ['banner', 2560, 1440], ['logota', 1080, 1080], ['logota2', 1080, 1080]];
  for (const [id, w, h] of all.filter(([id]) => !only.length || only.includes(id))) {
    const p = await b.newPage({ viewport: { width: w, height: h } });
    await p.goto('file://' + html); await p.evaluate(() => document.fonts.ready);
    await p.evaluate(id => show(id), id); await p.waitForTimeout(300);
    await p.screenshot({ path: `${outDir}/gold-pon-status-${id}.png` }); await p.close();
  }
  await b.close();
})();
