const { chromium } = require('playwright');
const [html, outDir, ...only] = process.argv.slice(2);   // optional ids to render, e.g. logota logota2
(async () => {
  const b = await chromium.launch();
  const all = [['logo', 800, 800], ['banner', 2560, 1440], ['logota', 1080, 1080], ['logota2', 1080, 1080]];
  // ids may carry a colour theme: logota:maroon logota2:blue ... (file: gold-pon-status-logota-maroon.png)
  const jobs = only.length ? only.map(x => x.split(':')) : all.map(([id]) => [id]);
  for (const [id, theme] of jobs) {
    const [, w, h] = all.find(([x]) => x === id);
    const p = await b.newPage({ viewport: { width: w, height: h } });
    await p.goto('file://' + html); await p.evaluate(() => document.fonts.ready);
    await p.evaluate(([id, theme]) => show(id, theme), [id, theme]); await p.waitForTimeout(300);
    await p.screenshot({ path: `${outDir}/gold-pon-status-${id}${theme ? '-' + theme : ''}.png` }); await p.close();
  }
  await b.close();
})();
