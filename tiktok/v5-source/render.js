// Render frames of main.html or intro.html at given times (seconds) with Playwright, pipe to ffmpeg.
// usage: node render.js <page.html> video <out.mp4> <times.json>      times.json: [t0, t1, ...] one per output frame
//        node render.js <page.html> stills <prefix> t1,t2,...
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path'); const fs = require('fs');
(async () => {
  const [page, mode, out, arg] = process.argv.slice(2);
  const b = await chromium.launch({ args: ['--allow-file-access-from-files', '--font-render-hinting=none'] });
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => console.error('PAGEERR', e.message));
  p.on('console', m => { if (m.type() === 'error') console.error('CONSOLE', m.text()); });
  await p.goto('file://' + path.resolve(page));
  await p.evaluate(() => window.ready);
  await p.waitForTimeout(200);
  const draw = t => p.evaluate(t => (window.renderFrame || window.render)(t), t);
  if (mode === 'stills') {
    for (const t of arg.split(',').map(Number)) { await draw(t); await p.screenshot({ path: `${out}_${t.toFixed(2)}.png` }); }
    await b.close(); return;
  }
  const times = JSON.parse(fs.readFileSync(arg, 'utf8'));
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'png', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', '30', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let f = 0; f < times.length; f++) {
    await draw(times[f]);
    const buf = await p.screenshot({ type: 'png' });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (f % 150 === 0) console.log(`${path.basename(out)} frame ${f}/${times.length} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r)); await b.close(); console.log('done', out);
})();
