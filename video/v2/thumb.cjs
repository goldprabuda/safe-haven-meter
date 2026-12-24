// Daily thumbnail / Reel cover: node thumb.cjs <out dir>  (reads <out>/thumb.json, writes <out>/thumb.png, 1080x1920, about 1 MB)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');

(async () => {
  const out = path.resolve(process.argv[2] || '.');
  const T = JSON.parse(fs.readFileSync(path.join(out, 'thumb.json'), 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.addInitScript(t => { window.THUMB = t; }, T);
  await page.goto('file://' + path.join(__dirname, T.page === 'real' ? '../real/thumb.html' : 'thumb.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForFunction(() => window.FITTED === true, null, { timeout: 30000 });
  await page.waitForTimeout(100);
  await page.screenshot({ path: path.join(out, 'thumb.png'), type: 'png' });   // PNG: every phone gallery and upload picker takes it
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
