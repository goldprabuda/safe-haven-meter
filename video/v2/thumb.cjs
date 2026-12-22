// Daily thumbnail / Reel cover: node thumb.cjs <out dir>  (reads <out>/thumb.json, writes <out>/thumb.jpg, 1080x1920)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');

(async () => {
  const out = path.resolve(process.argv[2] || '.');
  const T = JSON.parse(fs.readFileSync(path.join(out, 'thumb.json'), 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.addInitScript(t => { window.THUMB = t; }, T);
  await page.goto('file://' + path.join(__dirname, 'thumb.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForFunction(() => window.FITTED === true, null, { timeout: 30000 });
  await page.waitForTimeout(100);
  await page.screenshot({ path: path.join(out, 'thumb.jpg'), type: 'jpeg', quality: 92 });
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
