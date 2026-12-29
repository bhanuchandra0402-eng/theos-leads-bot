// Draw an HTML page or SVG natively at the target size, saved as tiles named x_y.png.
// One 15360x8640 screenshot exceeds what Chromium can composite, hence the tiles.
const { existsSync } = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

function playwright() {
  for (const from of [__dirname, process.cwd()]) {
    try { return require(require.resolve('playwright', { paths: [from] })); } catch {}
  }
  try { return require('playwright'); } catch {}
  console.error('Playwright not found: npm i playwright && npx playwright install chromium');
  process.exit(1);
}

(async () => {
  const [input, out, cssW, W, H, wait] = process.argv.slice(2);
  const w = +cssW, scale = +W / w, h = +H / scale;
  if (!Number.isInteger(scale) || w % 8 || h % 8) {   // 8x8 tiles must land on whole CSS px
    console.error('--width must be one of 640, 1280, 1920, 2560, 3840');
    process.exit(1);
  }
  const isUrl = /^https?:/.test(input);
  if (!isUrl && !existsSync(input)) { console.error(`${input}: no such file`); process.exit(1); }
  const url = isUrl ? input : pathToFileURL(path.resolve(input)).href;
  const browser = await playwright().chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: scale });
    await page.goto(url, { waitUntil: 'load' });
    if (/\.svg$/i.test(input)) {
      await page.goto('about:blank');
      const svg = require('fs').readFileSync(input).toString('base64');
      await page.setContent(`<body style="margin:0;background:#fff"><img style="width:100vw;height:100vh;object-fit:contain;display:block" src="data:image/svg+xml;base64,${svg}">`);
    }
    await page.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map(i => i.decode().catch(() => {})));
      // Freeze motion so that every tile shows the same instant.
      for (const a of document.getAnimations()) { try { a.finish(); } catch { a.pause(); } }
    });
    await page.waitForTimeout(+wait);
    const soft = await page.evaluate(s => [...document.images]
      .filter(i => i.naturalWidth && !/svg/.test(i.currentSrc.slice(0, 40)) && !/\.svg/.test(i.currentSrc) && i.naturalWidth < i.clientWidth * s * 0.5)
      .map(i => `${i.currentSrc.slice(0, 80)} is ${i.naturalWidth}px wide, shown at ${Math.round(i.clientWidth * s)}px`), scale);
    soft.forEach(m => console.log(`warning: picture will look soft: ${m}`));
    const full = await page.evaluate(() => document.documentElement.scrollHeight);
    if (full > h + 1) console.log(`warning: page is ${full}px tall; only the first ${h}px are captured`);
    const n = 8;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      await page.screenshot({
        path: path.join(out, `${x * W / n}_${y * H / n}.png`),
        clip: { x: x * w / n, y: y * h / n, width: w / n, height: h / n },
      });
    }
    console.log(`drew ${W}x${H} natively from a ${w}x${h} layout`);
  } finally { await browser.close(); }
})().catch(e => { console.error(e.message); process.exit(1); });
