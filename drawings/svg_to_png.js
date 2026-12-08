// Рендер чертежей drawings/*.svg в PNG (drawings/png/) для вставки в Word-документы.
// Использует Playwright + Chromium: node drawings/svg_to_png.js [масштаб, по умолчанию 2]
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const dir = __dirname;
  const out = path.join(dir, 'png');
  const scale = Number(process.argv[2] || 2);
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const files = fs.readdirSync(dir).filter(f => f.endsWith('.svg')).sort();
  for (const f of files) {
    const svg = fs.readFileSync(path.join(dir, f), 'utf8');
    const m = svg.match(/<svg[^>]*\swidth="([\d.]+)"[^>]*\sheight="([\d.]+)"/);
    const width = m ? Math.ceil(+m[1]) : 1600;
    const height = m ? Math.ceil(+m[2]) : 1131;
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
    await page.setContent(
      `<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#fff}svg{display:block}</style></head><body>${svg}</body></html>`,
      { waitUntil: 'load' });
    const dst = path.join(out, f.split('_')[0] + '.png');  // ASCII-имя по шифру листа: A-01.png
    await page.screenshot({ path: dst, clip: { x: 0, y: 0, width, height } });
    await page.close();
    console.log(`${f} -> png/${path.basename(dst)} (${width * scale}×${height * scale})`);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
