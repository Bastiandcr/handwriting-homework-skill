// usage: node render.js <out.mp4> [fps] [from] [to] [step]   (also writes sfx.json)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path'); const fs = require('fs');
const V = '/tmp/claude-0/s/298263313523/scratchpad/vid';
(async () => {
  const out = process.argv[2]; const fps = +(process.argv[3] || 30);
  const b = await chromium.launch({ args: ['--allow-file-access-from-files', '--font-render-hinting=none'] });
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => console.error('PAGEERR', e.message)); p.on('console', m => { if (m.type() === 'error') console.error('CONSOLE', m.text()); });
  await p.goto('file://' + V + '/index.html'); await p.evaluate(() => window.ready);
  const total = await p.evaluate(() => TL.total);
  fs.writeFileSync(V + '/sfx.json', JSON.stringify(await p.evaluate(() => collectSfx())));
  const from = +(process.argv[4] || 0), to = +(process.argv[5] || total), step = +(process.argv[6] || 0);
  if (step) { // stills
    for (let t = from; t <= to; t += step) { await p.evaluate(t => renderFrame(t), t); await p.screenshot({ path: `${out}_${t.toFixed(2)}.png` }); }
    await b.close(); return;
  }
  const n = Math.round((to - from) * fps);
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let f = 0; f < n; f++) {
    await p.evaluate(t => renderFrame(t), from + f / fps);
    const buf = await p.screenshot({ type: 'jpeg', quality: 94 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (f % 150 === 0) console.log(`frame ${f}/${n} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r)); await b.close(); console.log('done', out);
})();
