'use strict';
// desk (5.40-6.60), ecu (8.00-9.00), grade (10.10-13.00): the printout on the student's desk.
// Top-down 2.5D: wood < papers < student's hands < teacher's hand, window light from the LEFT over everything.
(() => {
  function bez(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx, cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const X = u => ((ax * u + bx) * u + cx) * u, Y = u => ((ay * u + by) * u + cy) * u;
    return x => { x = clamp(x); let lo = 0, hi = 1, u = x; for (let i = 0; i < 22; i++) { u = (lo + hi) / 2; if (X(u) < x) lo = u; else hi = u; } return Y(u); };
  }
  const eo = bez(.23, 1, .32, 1), eio = bez(.77, 0, .175, 1);
  const C = { skin: '#E9B999', skinL: '#F6D3B6', skinS: '#9C6E5C', card: '#2F4F4A', cardL: '#41665F', cardS: '#18292A',
    hood: '#B9BDB6', hoodL: '#D3D6CF', hoodS: '#7E847D', sB: '#D9A47F', sBL: '#EBC09F', sBS: '#8A5C47', ink: '#1E2A55', red: '#E8413A' };

  // indieflower.woff2 is only the latin-ext subset (no a-z): add the latin subset under the same family
  const css = `
@font-face{font-family:Indie;src:url(indieflower-latin.woff2) format('woff2')}
.dk-sheet{position:absolute;left:0;top:0;width:760px;height:1075px;background-color:#FDFDFB;padding:64px 70px;font-family:Indie;color:${C.ink};transform-origin:50% 50%}
.dk-sheet .m{display:flex;justify-content:space-between;font-size:19px;opacity:.8;margin-bottom:28px}
.dk-sheet h1{font-family:Indie;font-weight:400;font-size:31px;line-height:1.25;margin-bottom:18px}
.dk-sheet p{font-size:21.5px;line-height:1.5;margin-bottom:12px}
.dk-sheet .f{position:absolute;bottom:34px;left:0;right:0;text-align:center;font-size:17px;opacity:.6}
.dk-heft{position:absolute;left:0;top:0;width:600px;height:830px;border-radius:10px;background:#3E5C76;transform-origin:50% 50%}
.dk-page{position:absolute;left:10px;top:8px;right:14px;bottom:12px;border-radius:4px;overflow:hidden;background-color:#FBFBF6;
  background-image:linear-gradient(90deg,transparent 74px,#E9B4B0 74px,#E9B4B0 77px,transparent 77px),repeating-linear-gradient(to bottom,transparent 0,transparent 41px,#C9D3DF 41px,#C9D3DF 43px);background-position:0 0,0 30px}
.dk-page img{position:absolute;left:16px;top:12px;width:1100px}
.dk-page .fb{position:absolute;left:92px;top:34px;right:10px;font-family:Kalam;font-weight:700;font-size:26px;line-height:43px;color:#24398A;opacity:.88}
.dk-page .fb div{white-space:nowrap}
.dk-page.hasimg .fb{display:none}
.dk-mac{position:absolute;left:0;white-space:nowrap;font-family:Indie;color:${C.ink}}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  ['20px Indie', '600 40px Caveat', '700 30px Kalam'].forEach(f => document.fonts.load(f));   // shots start hidden: request fonts before window.ready

  // ---------- static textures, drawn once (seeded => deterministic)
  function woodCanvas() {
    const W = 1500, H = 2400, c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'); const r = rng(77);
    const planks = [0, 330, 690, 1010, 1370, 1720, 2060, 2400];
    for (let p = 0; p < planks.length - 1; p++) {
      const y0 = planks[p], y1 = planks[p + 1], tone = (r() - .5) * 26;
      const gr = g.createLinearGradient(0, y0, 0, y1); gr.addColorStop(0, `rgb(${178 + tone},${130 + tone * .8},${88 + tone * .6})`); gr.addColorStop(1, `rgb(${166 + tone},${120 + tone * .8},${80 + tone * .6})`);
      g.fillStyle = gr; g.fillRect(0, y0, W, y1 - y0);
      g.save(); g.beginPath(); g.rect(0, y0, W, y1 - y0); g.clip();
      for (let i = 0; i < 95; i++) {             // grain: long wavy lines along x
        const yy = y0 + r() * (y1 - y0), a = 4 + r() * 14, f = 0.002 + r() * 0.004, ph = r() * 6, a2 = r() * 5, f2 = 0.01 + r() * 0.02;
        g.strokeStyle = r() < .75 ? `rgba(80,52,32,${0.05 + r() * 0.13})` : `rgba(230,190,140,${0.06 + r() * 0.08})`; g.lineWidth = 0.8 + r() * 2.6;
        g.beginPath(); for (let x = -10; x <= W + 10; x += 12) { const y = yy + a * Math.sin(x * f + ph) + a2 * Math.sin(x * f2 + ph * 2); x < 0 ? g.moveTo(x, y) : g.lineTo(x, y); } g.stroke();
      }
      if (r() < .7) {                            // a knot with rings
        const kx = 100 + r() * (W - 200), ky = mix(y0, y1, .3 + r() * .4);
        for (let k = 9; k > 0; k--) { g.strokeStyle = `rgba(70,45,28,${0.05 + 0.02 * (9 - k)})`; g.lineWidth = 1.5; g.beginPath(); g.ellipse(kx, ky, 10 + k * 12, 4 + k * 3.2, 0, 0, 7); g.stroke(); }
        g.fillStyle = 'rgba(75,45,28,.35)'; g.beginPath(); g.ellipse(kx, ky, 12, 5, 0, 0, 7); g.fill();
      }
      g.restore();
      g.fillStyle = 'rgba(40,26,16,.55)'; g.fillRect(0, y1 - 3, W, 3); g.fillStyle = 'rgba(255,220,170,.10)'; g.fillRect(0, y1, W, 2);
    }
    const im = g.getImageData(0, 0, W, H), d = im.data;
    for (let i = 0; i < d.length; i += 4) { const n = (r() - .5) * 14; d[i] += n; d[i + 1] += n; d[i + 2] += n; }
    g.putImageData(im, 0, 0); return c;
  }
  let paperURL = null;
  function paperTex() {                         // faint paper fibres, used as a tile on the printout
    if (paperURL) return paperURL;
    const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); const r = rng(9);
    for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(120,110,90,${r() * 0.05})`; g.fillRect(r() * 256, r() * 256, 1 + r() * 2, 1); }
    for (let i = 0; i < 40; i++) { g.strokeStyle = `rgba(140,130,110,${r() * 0.06})`; g.lineWidth = .6; g.beginPath(); const x = r() * 256, y = r() * 256; g.moveTo(x, y); g.lineTo(x + (r() - .5) * 30, y + (r() - .5) * 30); g.stroke(); }
    return (paperURL = c.toDataURL());
  }
  const sheetHTML = () => `<div class="m"><span>${SHEET_TEXT.meta[0]}</span><span>${SHEET_TEXT.meta[1]}</span></div><h1>${SHEET_TEXT.title}</h1>${SHEET_TEXT.paras.map(p => `<p>${p}</p>`).join('')}<div class="f">1</div>`;
  const HEFT_LINES = ['Erörterung: Richter Adam', 'In Kleists Lustspiel „Der zerbrochne', 'Krug“ geht es um den Dorfrichter Adam,', 'der selbst den Krug zerbrochen hat.', 'Er muss also über seine eigene Tat', 'urteilen. Das ist erstmal lustig, weil', 'er sich immer mehr in Ausreden ver-', 'strickt und alle es merken, nur er', 'denkt, er kommt damit durch. Aber', 'eigentlich ist es auch ernst, denn er', 'nutzt sein Amt aus und setzt Eve', 'unter Druck. Deshalb finde ich, dass', 'Adam nicht nur eine komische Figur', 'ist, sondern auch eine gefährliche.'];

  // ---------- helpers
  const mk = (parent, cls, css) => { const e = document.createElement('div'); if (cls) e.className = cls; if (css) e.style.cssText = css; parent.appendChild(e); return e; };
  const layer = root => mk(root, 'layer');
  function grad(defs, id, stops, x1, y1, x2, y2) {
    const gr = svgEl(defs, 'linearGradient', { id, gradientUnits: 'userSpaceOnUse', x1, y1, x2, y2 });
    stops.forEach(([o, c]) => svgEl(gr, 'stop', { offset: o, 'stop-color': c })); return gr;
  }
  const cap = (g, x, y, w, len, ang, attrs) => svgEl(g, 'rect', Object.assign({ x: x - w / 2, y, width: w, height: len, rx: w / 2, transform: `rotate(${ang} ${x} ${y})` }, attrs));
  // a flat hand seen from above, wrist at (0,0), fingers pointing +y, arm (sleeve) going to -y.
  // fill: a gradient url for the real hand, or a flat colour for the shadow silhouette.
  function handShape(g, skinFill, sleeveFill, curl, detail) {
    const f = 1 - 0.75 * curl;
    svgEl(g, 'path', { d: `M-60,-30 C-68,40 -72,${110 - 30 * curl} -64,${165 - 40 * curl} Q0,${182 - 40 * curl} 64,${165 - 40 * curl} C70,110 68,40 58,-30 Z`, fill: skinFill });
    const fy = 150 - 40 * curl;
    const fingers = [[-46, 33, 108, 8], [-16, 35, 126, 2], [15, 34, 120, -2], [44, 30, 96, -8]];
    fingers.forEach(([x, w, l, a]) => cap(g, x, fy - 14 * curl, w + 8 * curl, l * f + 10 * curl, a * (1 - curl), { fill: skinFill }));
    cap(g, 54, 10, 40, 118 * (1 - 0.3 * curl), -38, { fill: skinFill });
    if (detail) {
      fingers.forEach(([x, w, l, a]) => { if (curl < .5) cap(g, x, fy + l * f - 32, w * 0.6, 26, a, { fill: '#F7DDCF', opacity: .55 });
        svgEl(g, 'ellipse', { cx: x, cy: fy + 10, rx: w * .42, ry: 9, fill: detail, opacity: .16, transform: `rotate(${a} ${x} ${fy})` }); });
      [[-40, -10], [-14, -5], [14, -5], [40, -10]].forEach(([x, y]) => svgEl(g, 'path', { d: `M${x * .4},${y} Q${x * .8},70 ${x},${fy - 6}`, stroke: '#FFF3E6', 'stroke-width': 12, opacity: .05, fill: 'none', 'stroke-linecap': 'round' }));
    }
    svgEl(g, 'path', { d: 'M-104,-1000 L104,-1000 L86,-10 Q0,10 -86,-10 Z', fill: sleeveFill });
    if (detail) {                                // sleeve folds + cuff ribbing
      svgEl(g, 'path', { d: 'M-40,-420 Q-10,-300 -30,-160', stroke: '#000', 'stroke-width': 14, opacity: .10, fill: 'none', 'stroke-linecap': 'round' });
      svgEl(g, 'path', { d: 'M30,-600 Q55,-430 34,-260', stroke: '#fff', 'stroke-width': 10, opacity: .07, fill: 'none', 'stroke-linecap': 'round' });
      for (let i = -78; i <= 78; i += 13) svgEl(g, 'path', { d: `M${i},-58 L${i * 1.0},-12`, stroke: '#000', 'stroke-width': 3, opacity: .12 });
      svgEl(g, 'path', { d: 'M-90,-60 L90,-60', stroke: '#000', 'stroke-width': 4, opacity: .15 });
    }
  }
  function makeHand(svg, id, o) {
    const defs = svgEl(svg, 'defs');
    const s = o.flip ? -1 : 1;
    grad(defs, id + 'k', [[0, o.skinL], [.42, o.skin], [1, o.skinS]], -95 * s, 0, 95 * s, 0);
    grad(defs, id + 'v', [[0, o.slL], [.5, o.sl], [1, o.slS]], -110 * s, 0, 110 * s, 0);
    const g = svgEl(svg, 'g', {}); handShape(g, `url(#${id}k)`, `url(#${id}v)`, o.curl || 0, o.skinS); return g;
  }
  function makeShadow(svg, id, curl) {
    const defs = svgEl(svg, 'defs'); const f = svgEl(defs, 'filter', { id, x: '-50%', y: '-50%', width: '200%', height: '200%' });
    const blur = svgEl(f, 'feGaussianBlur', { stdDeviation: 8 });
    const g = svgEl(svg, 'g', { filter: `url(#${id})` }); handShape(g, '#0E1714', '#0E1714', curl || 0, null); return { g, blur };
  }
  // her hand holding the red ballpoint; pen tip at (0,0), pen axis up-right. (local frame rotated -35deg)
  function makePenHand(svg, id) {
    const defs = svgEl(svg, 'defs');
    grad(defs, id + 'k', [[0, C.skinL], [.45, C.skin], [1, C.skinS]], 0, -110, 0, 110);
    grad(defs, id + 'v', [[0, C.cardL], [.5, C.card], [1, C.cardS]], 0, -260, 0, 300);
    grad(defs, id + 'p', [[0, '#FF8C84'], [.35, C.red], [1, '#8E1F1A']], 0, -16, 0, 16);
    const bf = svgEl(defs, 'filter', { id: id + 'b', x: '-30%', y: '-30%', width: '160%', height: '160%' }); svgEl(bf, 'feGaussianBlur', { stdDeviation: 3 });
    const root = svgEl(svg, 'g', {}), a = svgEl(root, 'g', { transform: 'rotate(-35)' });
    const soft = svgEl(a, 'g', { filter: `url(#${id}b)` });         // the hand is nearer than the paper: a touch softer
    const K = `url(#${id}k)`;
    cap(soft, 120, 18, 36, 120, -90, { fill: K, transform: 'rotate(-80 120 18)' });          // middle finger, under the pen
    svgEl(soft, 'path', { d: 'M330,-120 L1200,-330 L1250,380 L360,150 Z', fill: `url(#${id}v)` });  // cardigan sleeve
    svgEl(soft, 'path', { d: 'M318,-112 L360,-122 L392,160 L350,152 Z', fill: C.cardS, opacity: .6 });
    svgEl(soft, 'ellipse', { cx: 270, cy: 40, rx: 70, ry: 52, fill: K });                    // ring/pinky curled
    // pen
    svgEl(a, 'path', { d: 'M0,0 L36,-11 L36,11 Z', fill: '#C9C6BD' }); svgEl(a, 'circle', { cx: 2, cy: 0, r: 3, fill: '#3a3a3a' });
    svgEl(a, 'rect', { x: 34, y: -15, width: 380, height: 30, rx: 8, fill: `url(#${id}p)` });
    svgEl(a, 'rect', { x: 34, y: -15, width: 90, height: 30, rx: 8, fill: '#000', opacity: .18 });   // rubber grip
    svgEl(a, 'rect', { x: 60, y: -10, width: 340, height: 5, rx: 2.5, fill: '#fff', opacity: .45 });  // specular
    const soft2 = svgEl(a, 'g', { filter: `url(#${id}b)` });
    svgEl(soft2, 'ellipse', { cx: 300, cy: -20, rx: 118, ry: 92, fill: K, transform: 'rotate(-6 300 -20)' });   // back of the hand
    cap(soft2, 70, -32, 34, 175, -90, { fill: K, transform: 'rotate(-92 70 -32)' });            // index finger along the pen
    cap(soft2, 100, 26, 40, 150, -90, { fill: K, transform: 'rotate(-112 100 26)' });           // thumb
    svgEl(soft2, 'ellipse', { cx: 78, cy: -32, rx: 15, ry: 11, fill: '#F7DDCF', opacity: .6 });   // index nail
    return root;
  }

  // ---------- the desk world (shared by desk and grade). World coordinates = screen coords at zoom 1.
  const W = { sheet: [690, 880, 0.92, 3.5], heft: [230, 1040, -8] };
  function buildDesk(root, id) {
    const o = { id };
    const woodL = layer(root), paperL = layer(root), studL = layer(root), handL = layer(root), lightL = layer(root);
    const wc = woodCanvas(); wc.style.cssText = 'position:absolute;left:-210px;top:-240px'; woodL.appendChild(wc);
    // exercise book: real handwriting image if present, Kalam fallback otherwise
    const heft = mk(paperL, 'dk-heft'); const page = mk(heft, 'dk-page');
    const fb = mk(page, 'fb'); fb.innerHTML = HEFT_LINES.map((l, i) => `<div style="transform:translate(${(i * 37 % 11) - 5}px,${(i * 53 % 5) - 2}px) rotate(${((i * 29 % 9) - 4) * 0.12}deg)">${l}</div>`).join('');
    const img = document.createElement('img'); img.src = '../heft_crop.png'; img.onload = () => page.classList.add('hasimg'); img.onerror = () => img.remove(); page.appendChild(img);
    heft.style.boxShadow = '16px 12px 28px rgba(14,23,20,.5), 3px 2px 4px rgba(0,0,0,.3)';
    // pencil
    const pen = svgEl(svgEl(paperL, 'svg', { width: 1080, height: 1920 }), 'g', { transform: 'translate(905,1395) rotate(-62)' });
    svgEl(pen, 'rect', { x: 8, y: 10, width: 470, height: 26, rx: 4, fill: '#000', opacity: .35, filter: 'blur(4px)' });
    svgEl(pen, 'rect', { x: 0, y: -13, width: 440, height: 26, fill: '#3F6E8C' }); svgEl(pen, 'rect', { x: 0, y: -13, width: 440, height: 8, fill: '#fff', opacity: .18 });
    svgEl(pen, 'path', { d: 'M0,-13 L-58,0 L0,13 Z', fill: '#E2C49A' }); svgEl(pen, 'path', { d: 'M-40,-4 L-58,0 L-40,4 Z', fill: '#333' });
    svgEl(pen, 'rect', { x: 440, y: -13, width: 30, height: 26, fill: '#B8B8B0' }); svgEl(pen, 'rect', { x: 470, y: -13, width: 34, height: 26, rx: 6, fill: '#D99A8F' });
    // printout
    const sheet = mk(paperL, 'dk-sheet'); sheet.innerHTML = sheetHTML(); sheet.style.backgroundImage = `url(${paperTex()})`;
    // red ink (grade), hand shadow, dust: same plane as the paper
    const top = svgEl(paperL, 'svg', { width: 1080, height: 1920 });
    const tdefs = svgEl(top, 'defs');
    const inkF = svgEl(tdefs, 'filter', { id: id + 'ink', x: '-10%', y: '-10%', width: '120%', height: '120%' });
    svgEl(inkF, 'feTurbulence', { type: 'fractalNoise', baseFrequency: .8, numOctaves: 2, seed: 4, result: 'n' });
    svgEl(inkF, 'feDisplacementMap', { in: 'SourceGraphic', in2: 'n', scale: 3.5 });
    o.ink = svgEl(top, 'g', { filter: `url(#${id}ink)` });
    o.hsh = makeShadow(top, id + 'hs', 0);
    o.dust = svgEl(top, 'g', {});
    // student's hands (light grey hoodie), at the bottom edge
    const sv = svgEl(studL, 'svg', { width: 1080, height: 1920 });
    const sOpt = { skin: C.sB, skinL: C.sBL, skinS: C.sBS, sl: C.hood, slL: C.hoodL, slS: C.hoodS, curl: .9, flip: true };
    o.sShadow = [makeShadow(sv, id + 'ss1', .9), makeShadow(sv, id + 'ss2', .9)];
    o.sHands = [makeHand(sv, id + 'sh1', sOpt), makeHand(sv, id + 'sh2', sOpt)];
    // teacher's hand
    const hv = svgEl(handL, 'svg', { width: 1080, height: 1920 });
    const hdefs = svgEl(hv, 'defs'); const mbF = svgEl(hdefs, 'filter', { id: id + 'mb', x: '-20%', y: '-40%', width: '140%', height: '180%' });
    o.handMb = svgEl(mbF, 'feGaussianBlur', { stdDeviation: '0 0' });
    o.hand = makeHand(svgEl(hv, 'g', {}), id + 'th', { skin: C.skin, skinL: C.skinL, skinS: C.skinS, sl: C.card, slL: C.cardL, slS: C.cardS, curl: 0 });
    o.penHand = makePenHand(hv, id + 'ph');
    // window light from the LEFT: soft warm pane-shaped patches + cool shade on the right
    lightL.style.mixBlendMode = 'normal';
    const lw = mk(lightL, '', 'position:absolute;inset:-300px;mix-blend-mode:screen');
    const ls = svgEl(lw, 'svg', { width: 1680, height: 2520 });
    const lf = svgEl(svgEl(ls, 'defs'), 'filter', { id: id + 'lb', x: '-30%', y: '-30%', width: '160%', height: '160%' }); svgEl(lf, 'feGaussianBlur', { stdDeviation: 22 });
    const pane = svgEl(ls, 'g', { filter: `url(#${id}lb)`, transform: 'translate(300,300) skewY(14)', fill: '#FFE9B0', opacity: .5 });
    [[-160, 330, 420, 300], [290, 330, 360, 300], [-160, 662, 420, 300], [290, 662, 360, 300]].forEach(([x, y, w, h]) => svgEl(pane, 'rect', { x, y, width: w, height: h, rx: 18 }));
    mk(lightL, '', 'position:absolute;inset:-300px;mix-blend-mode:screen;background:linear-gradient(90deg,rgba(255,233,176,.20),rgba(255,233,176,0) 50%)');
    mk(lightL, '', 'position:absolute;inset:-300px;mix-blend-mode:multiply;background:linear-gradient(90deg,rgba(30,58,54,0) 38%,rgba(30,58,54,.55) 100%)');
    Object.assign(o, { woodL, paperL, studL, handL, lightL, heft, sheet });
    o.layers = [{ el: woodL, z: 0.06 }, { el: paperL, z: 0 }, { el: studL, z: -0.28 }, { el: handL, z: 0 }, { el: lightL, z: 0 }];
    o.dustP = (() => { const r = rng(31), ps = [];             // dust kicked up along the sheet edges
      for (let i = 0; i < 26; i++) { const side = r() * 4 | 0, u = r(); const lx = side < 2 ? (u - .5) * 700 : (side === 2 ? -350 : 350), ly = side < 2 ? (side ? 494 : -494) : (u - .5) * 990;
        const c = svgEl(o.dust, 'circle', { r: 1.5 + r() * 3.5, fill: '#FFF3D6' }); ps.push({ c, lx, ly, d: 40 + r() * 120, dur: .45 + r() * .45, ph: r() }); }
      return ps; })();
    return o;
  }
  function placeSheet(o, x, y, s, rot, sx = 1, sy = 1) { o.sheet.style.transform = `translate(${x - 380}px, ${y - 537.5}px) rotate(${rot}deg) scale(${s * sx}, ${s * sy})`; }
  function placeHeft(o, dy = 0, dr = 0) { const [x, y, r] = W.heft; o.heft.style.transform = `translate(${x - 300}px, ${y - 415 + dy}px) rotate(${r + dr}deg)`; }
  function placeStudents(o, t, dy = 0) {
    const b = Math.sin(t * 1.3) * 3;
    const P = [[150, 1900 + dy + b, 160, 1.55], [930, 1935 + dy - b, 202, 1.6]];
    P.forEach(([x, y, r, s], i) => { o.sHands[i].setAttribute('transform', `translate(${x},${y}) rotate(${r}) scale(${s})`);
      o.sShadow[i].g.setAttribute('transform', `translate(${x + 26},${y + 18}) rotate(${r}) scale(${s})`); o.sShadow[i].g.setAttribute('opacity', .45); o.sShadow[i].blur.setAttribute('stdDeviation', 10); });
  }
  // teacher hand transform; h = height above the desk (0 = flat on it)
  function placeHand(o, x, y, r, s, h, op = 1) {
    o.hand.setAttribute('transform', `translate(${x},${y}) rotate(${r}) scale(${s * (1 + 0.45 * h)})`);
    o.hand.style.display = op > 0 ? 'inline' : 'none';
    o.hsh.g.setAttribute('transform', `translate(${x + 22 + 170 * h},${y + 14 + 90 * h}) rotate(${r}) scale(${s})`);
    o.hsh.g.setAttribute('opacity', op > 0 ? (0.5 - 0.3 * h).toFixed(3) : 0); o.hsh.blur.setAttribute('stdDeviation', (5 + 28 * h).toFixed(1));
  }

  // ================================================================ desk: the slap
  const D = {};
  SHOT('desk', {
    build(root) { Object.assign(D, buildDesk(root, 'dkD')); D.penHand.style.display = 'none'; },
    render(lt, t) {
      const [sx0, sy0, ss, sr] = W.sheet;
      const kf = lin(t, SH.desk[0], SLAP), fall = kf * kf, d = t - SLAP, pre = t < SLAP;
      // sheet: from above (nearer the camera, bigger) into the desk plane, accelerating
      let x = mix(sx0 + 90, sx0, fall), y = mix(-260, sy0, fall), s = ss * mix(1.5, 1, fall), r = mix(13, sr, fall), qx = 1, qy = 1;
      if (!pre) { const q = Math.pow(clamp(1 - d / 0.1), 2); qx = 1 + 0.02 * q; qy = 1 - 0.028 * q; r = sr + 1.1 * Math.exp(-d * 10) * Math.sin(d * 38); }
      placeSheet(D, x, y, s, r, qx, qy);
      const hgt = pre ? 1 - fall : 0;
      D.sheet.style.boxShadow = `${16 + 120 * hgt}px ${12 + 70 * hgt}px ${24 + 60 * hgt}px rgba(14,23,20,${(0.5 - 0.28 * hgt).toFixed(2)}), 2px 2px 4px rgba(0,0,0,${(0.3 * (1 - hgt)).toFixed(2)})`;
      const mb = pre ? 6 + 34 * kf : 0;
      D.handMb.setAttribute('stdDeviation', `0 ${mb.toFixed(1)}`);
      D.sheet.style.filter = pre ? `blur(${(mb * 0.35).toFixed(1)}px)` : 'none';
      // exercise book hops on impact
      const hb = d > 0 && d < 0.3 ? Math.sin(Math.PI * d / 0.3) * Math.exp(-d * 6) : 0;
      placeHeft(D, -10 * hb, 0.9 * hb);
      placeStudents(D, t, d > 0 && d < 0.25 ? 8 * Math.sin(Math.PI * d / 0.25) : 0);
      // her hand rides the sheet down, stays flat, then lifts off towards the camera
      const lift = eio(lin(t, 5.98, 6.30));
      const hx = x + 40 * (s / ss), hy = y - 140 * (s / ss) - 520 * lift, hr = 16 - 6 * lift;
      placeHand(D, hx + 60 * lift, hy, hr, 1.95 * (s / ss), Math.max(hgt, lift), t < 6.36 ? 1 : 0);
      D.handL.querySelector('svg > g').style.filter = mb > 0.5 ? `url(#dkDmb)` : 'none';
      // dust kicked up by the slap
      D.dustP.forEach(p => { const k = d > 0 ? clamp(d / p.dur) : 0; const e = eo(k);
        const c = Math.cos(sr * Math.PI / 180), sn = Math.sin(sr * Math.PI / 180), lx = p.lx * ss, ly = p.ly * ss;
        const n = Math.hypot(lx, ly) || 1;
        p.c.setAttribute('cx', (sx0 + lx * c - ly * sn + lx / n * p.d * e).toFixed(1)); p.c.setAttribute('cy', (sy0 + lx * sn + ly * c + ly / n * p.d * e - 30 * e * p.ph).toFixed(1));
        p.c.setAttribute('opacity', (k > 0 && k < 1 ? Math.sin(Math.PI * k) * 0.8 : 0).toFixed(2)); });
      // camera: tiny anticipation pull, the hit, then a slow push
      const sh = shake(t, SLAP, 30, 0.45), dr = drift(t, 0.6), push = eio(lin(t, SLAP + 0.08, SH.desk[1]));
      const z = pre ? mix(1.04, 1.0, fall) : 1 + 0.075 * push;
      D.layers[3].z = -0.9 * lift;
      CAM.apply(D.layers, { x: dr[0] + sh[0] - 40 * push, y: dr[1] + sh[1] + 20 * push, zoom: z, rot: -0.8 + dr[2] + sh[2] * 8, dof: 5 });
    }
  });

  // ================================================================ ecu: macro on one printed line, three identical e
  const E = {};
  const LINE_A = 'aufweist, seine Figur jedoch deutlich', LINE_F = 'ist. Gerade die Verbindung von Komik', LINE_B = 'und Ernst macht ihn zu einer der';
  const EF = 205, EY = 610;           // focus line font size and top (world, layer-local)
  SHOT('ecu', {
    build(root) {
      const bgL = layer(root), aL = layer(root), fL = layer(root), bL = layer(root), pL = layer(root), lL = layer(root);
      mk(bgL, '', `position:absolute;inset:-500px;background:#FCFBF7 url(${paperTex()});background-size:512px`);
      const mac = (L, txt, top, op) => { const e = mk(L, 'dk-mac'); e.style.cssText += `top:${top}px;font-size:${EF}px;opacity:${op}`; e.textContent = txt; return e; };
      E.a = mac(aL, LINE_A, EY - 330, .9); E.b = mac(bL, LINE_B, EY + 330, .9);
      E.f = mac(fL, LINE_F, EY, 1);
      E.fsv = svgEl(fL, 'svg', { width: 1080, height: 1920 });
      E.ghost = [0, 1, 2].map(() => { const s = mk(fL, 'dk-mac'); s.textContent = 'e'; s.style.cssText += `font-size:${EF}px;color:transparent;-webkit-text-stroke:3px #FFFFFF;opacity:0;text-shadow:0 0 18px rgba(255,255,255,.6)`; return s; });
      E.circ = [0, 1, 2].map(() => svgEl(E.fsv, 'path', { fill: 'none', stroke: C.red, 'stroke-width': 10, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', opacity: .95 }));
      const pv = svgEl(pL, 'svg', { width: 1080, height: 1920 }); E.pen = makePenHand(pv, 'dkEph');
      // light from the left, cool falloff to the right
      mk(lL, '', 'position:absolute;inset:-200px;mix-blend-mode:multiply;background:linear-gradient(100deg,rgba(255,240,210,0) 20%,rgba(30,58,54,.35) 100%)');
      mk(lL, '', 'position:absolute;inset:-200px;mix-blend-mode:screen;background:radial-gradient(ellipse 60% 45% at 18% 40%,rgba(255,233,176,.35),rgba(255,233,176,0) 70%)');
      E.root = root; const wf = svgEl(svgEl(svgEl(root, 'svg', { width: 0, height: 0 }), 'defs'), 'filter', { id: 'dkEwh', x: '-20%', y: '-5%', width: '140%', height: '110%' });
      E.mbg = svgEl(wf, 'feGaussianBlur', { stdDeviation: '0 0' });
      E.layers = [{ el: bgL, z: 0.25 }, { el: aL, z: 1.3 }, { el: fL, z: 0 }, { el: bL, z: 1.3 }, { el: pL, z: -0.35 }, { el: lL, z: 0 }];
      E.fL = fL;
    },
    measure() {                       // glyph boxes of three e in three different words: Gerad[e] di[e] V[e]rbindung
      const node = E.f.firstChild, g0 = LINE_F.indexOf('Gerade'), idx = [g0 + 5, LINE_F.indexOf('die') + 2, LINE_F.indexOf('Verbindung') + 1];
      E.f.style.left = '0px'; const save = E.fL.style.transform; E.fL.style.transform = 'none';
      E.box = idx.map(i => { const rg = document.createRange(); rg.setStart(node, i); rg.setEnd(node, i + 1); const b = rg.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; });
      E.fL.style.transform = save;
      // shift the line so the first e sits at x=300
      E.off = 250 - E.box[0].x; E.f.style.left = E.off + 'px';
      E.a.style.left = (E.off - 420) + 'px'; E.b.style.left = (E.off - 160) + 'px';
      seed = 41;
      // ink box of the glyph from canvas metrics (the range box is the whole line-height content area)
      const g = document.createElement('canvas').getContext('2d'); g.font = `${EF}px Indie`; const m = g.measureText('e');
      const gw = m.actualBoundingBoxRight + m.actualBoundingBoxLeft, gh = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
      E.glyphH = gh;
      E.box.forEach((b, i) => { const base = b.y + m.fontBoundingBoxAscent + (b.h - m.fontBoundingBoxAscent - m.fontBoundingBoxDescent) / 2;
        const cx = b.x + E.off + b.w / 2, cy = base - (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2;
        b.cx = cx; b.cy = cy; E.circ[i].setAttribute('d', handEllipse(cx, cy, gw * 0.5 + 14, gh * 0.5 + 14, 1.1, -2.3 + i * 0.4));
        E.ghost[i].style.left = (b.x + E.off) + 'px'; E.ghost[i].style.top = EY + 'px'; });
    },
    render(lt, t) {
      if (!E.box && document.fonts.status === 'loaded') this.measure();
      if (!E.box) return;
      const T3 = [[8.10, 8.31], [8.35, 8.55], [8.58, 8.79]];
      let tip = null;
      E.circ.forEach((c, i) => { const [a, b] = T3[i]; const k = eio(lin(t, a, b)); setDraw(c, t >= a ? k : 0);
        if (t >= a - 0.04 && t <= b + 0.02) { const L = c.getTotalLength(), p = c.getPointAtLength(L * k); tip = [p.x, p.y]; } });
      // travel between circles and the entry / exit of the pen
      const at = (i, k) => { const c = E.circ[i], L = c.getTotalLength(), p = c.getPointAtLength(L * k); return [p.x, p.y]; };
      if (!tip) {
        if (t < T3[0][0]) { const k = eo(lin(t, 8.0, 8.06)), p = at(0, 0); tip = [p[0] + 420 * (1 - k), p[1] + 380 * (1 - k)]; }
        else if (t < T3[1][0]) { const k = eio(lin(t, T3[0][1] + .02, T3[1][0] - .04)), p0 = at(0, 1), p1 = at(1, 0); tip = [mix(p0[0], p1[0], k), mix(p0[1], p1[1], k) - 40 * Math.sin(Math.PI * k)]; }
        else if (t < T3[2][0]) { const k = eio(lin(t, T3[1][1] + .02, T3[2][0] - .04)), p0 = at(1, 1), p1 = at(2, 0); tip = [mix(p0[0], p1[0], k), mix(p0[1], p1[1], k) - 40 * Math.sin(Math.PI * k)]; }
        else { const k = eio(lin(t, 8.81, 9.0)), p = at(2, 1); tip = [p[0] + 300 * k, p[1] + 420 * k]; }
      }
      E.pen.setAttribute('transform', `translate(${tip[0].toFixed(1)},${tip[1].toFixed(1)}) rotate(95) scale(1.2)`);
      // the proof: identical outlines flash over the three e at once
      const kg = lin(t, 8.80, 8.86) * (1 - lin(t, 8.94, 9.0));
      E.ghost.forEach(g => { g.style.opacity = (kg * 0.95).toFixed(2); });
      // camera: slow slide along the line, very shallow focus
      const k = eio(lin(t, 8.0, 9.0)), dr = drift(t, 0.35);
      const kw = Math.pow(lin(t, 8.93, 9.0), 2.4);           // outgoing whip, the klass shot whips in at 9.00
      E.mbg.setAttribute('stdDeviation', `${(60 * kw).toFixed(1)} 0`); E.root.style.filter = kw > 0.005 ? 'url(#dkEwh)' : 'none';
      CAM.apply(E.layers, { x: mix(40, -230, k) + dr[0] - 600 * kw, y: 40 + dr[1], zoom: mix(1.0, 1.05, k), rot: -2 + dr[2], dof: 7 });
    }
  });

  // ================================================================ grade: the 6 and "Ungenügend."
  const G = {};
  const SIX_D = 'M708,520 C640,540 560,640 548,760 C536,880 590,960 668,952 C748,944 772,868 744,816 C716,764 640,764 600,800 C576,822 562,850 556,880';
  const SIX_T = { x: 840, y: 610, s: 0.78 };           // world placement of the 6 (centre)
  const WORD = { x: 410, y: 1040, r: -5 };              // baseline start of the word
  SHOT('grade', {
    build(root) {
      Object.assign(G, buildDesk(root, 'dkG'));
      G.hand.style.display = 'none';
      G.sixG = svgEl(G.ink, 'g', {});
      G.six = svgEl(G.sixG, 'path', { d: SIX_D, fill: 'none', stroke: C.red, 'stroke-width': 30, 'stroke-linecap': 'round', 'stroke-linejoin': 'round',
        transform: `translate(${SIX_T.x},${SIX_T.y}) scale(${SIX_T.s}) translate(-660,-736)` });
      seed = 63;
      G.spl = [[0, 0, 7], [-30, 22, 4], [26, 30, 5], [-12, -34, 3], [38, -8, 3.5]].map(([dx, dy, r]) => svgEl(G.ink, 'circle', { cx: 0, cy: 0, r, fill: C.red, 'data-dx': dx, 'data-dy': dy }));
      const wg = svgEl(G.ink, 'g', { transform: `rotate(${WORD.r} ${WORD.x} ${WORD.y})` });
      const cp = svgEl(svgEl(G.ink, 'defs'), 'clipPath', { id: 'dkGwc' }); G.wclip = svgEl(cp, 'rect', { x: WORD.x - 20, y: WORD.y - 140, width: 0, height: 200 });
      G.word = svgEl(wg, 'text', { x: WORD.x, y: WORD.y, 'font-family': 'Caveat', 'font-weight': 600, 'font-size': 128, fill: C.red, 'clip-path': 'url(#dkGwc)' });
      G.word.textContent = 'Ungenügend.';
      G.ul = svgEl(wg, 'path', { d: wobbleLine(WORD.x + 4, WORD.y + 26, WORD.x + 590, WORD.y + 18, 4), fill: 'none', stroke: C.red, 'stroke-width': 9, 'stroke-linecap': 'round' });
      G.layers[3].z = -0.25;
    },
    render(lt, t) {
      const [sx0, sy0, ss, sr] = W.sheet;
      placeHeft(G); placeStudents(G, t); placeSheet(G, sx0, sy0, ss, sr);
      G.sheet.style.boxShadow = '16px 12px 24px rgba(14,23,20,.5), 2px 2px 4px rgba(0,0,0,.3)';
      placeHand(G, 0, 0, 0, 1, 0, 0);
      // the 6: fast stroke, then the slam (overshoot scale about its centre)
      const k6 = eio(lin(t, SIX, SIX + 0.18)); setDraw(G.six, t >= SIX ? k6 : 0);
      const di = t - (SIX + 0.18), slam = di > 0 ? 1 + 0.12 * Math.exp(-di * 14) * Math.cos(di * 30) : 1;
      G.sixG.setAttribute('transform', `translate(${SIX_T.x},${SIX_T.y}) scale(${slam}) translate(${-SIX_T.x},${-SIX_T.y})`);
      G.spl.forEach((c, i) => { const p = G.six.getPointAtLength(G.six.getTotalLength() * 0.08); const wx = SIX_T.x + (p.x - 660) * SIX_T.s, wy = SIX_T.y + (p.y - 736) * SIX_T.s;
        const k = eo(lin(di, 0, 0.12)); c.setAttribute('cx', wx + c.dataset.dx * (0.4 + k)); c.setAttribute('cy', wy + c.dataset.dy * (0.4 + k)); c.setAttribute('opacity', di > 0 ? .9 : 0); });
      // the word writes on, then one underline
      if (!G.ww) G.ww = G.word.getComputedTextLength() || 560;
      const kw = lin(t, 10.75, 11.30); G.wclip.setAttribute('width', (G.ww + 40) * kw);
      setDraw(G.ul, eio(lin(t, 11.34, 11.46)));
      // her pen hand follows the ink
      let tip;
      const sixPt = k => { const L = G.six.getTotalLength(), p = G.six.getPointAtLength(L * k); return [SIX_T.x + (p.x - 660) * SIX_T.s * slam, SIX_T.y + (p.y - 736) * SIX_T.s * slam]; };
      const rot = (x, y) => { const a = WORD.r * Math.PI / 180, dx = x - WORD.x, dy = y - WORD.y; return [WORD.x + dx * Math.cos(a) - dy * Math.sin(a), WORD.y + dx * Math.sin(a) + dy * Math.cos(a)]; };
      const wordPt = k => rot(WORD.x + G.ww * k, WORD.y - 30 - 26 * Math.sin(k * 52) * (k < 1 ? 1 : 0));
      // the 6 lands alone and stays unobstructed; the arm comes in from the right edge, below the 6
      const off = p => [p[0] + 700, p[1] + 120];
      if (t < SIX + 0.40) tip = off(wordPt(0));
      else if (t < 10.75) { const k = eio(lin(t, SIX + 0.40, 10.72)), p1 = wordPt(0), p0 = off(p1); tip = [mix(p0[0], p1[0], k), mix(p0[1], p1[1], k)]; }
      else if (t < 11.32) tip = wordPt(kw);
      else if (t < 11.48) { const k = eio(lin(t, 11.34, 11.46)); const L = G.ul.getTotalLength(), p = G.ul.getPointAtLength(L * k); tip = rot(p.x, p.y); }
      else { const k = eio(lin(t, 11.50, 11.85)), p = rot(WORD.x + 590, WORD.y + 18); tip = [p[0] + 700 * k, p[1] + 60 * k]; }
      const lifted = t > 11.50 ? eio(lin(t, 11.50, 11.85)) : 0;
      G.penHand.setAttribute('transform', `translate(${tip[0].toFixed(1)},${tip[1].toFixed(1)}) rotate(38) scale(${(0.95 * (1 + 0.25 * lifted)).toFixed(3)})`);
      G.penHand.style.display = t > SIX + 0.40 && t < 11.86 ? 'inline' : 'none';
      // camera: framed on the sheet; slam shake on the 6, then a slow push to the grade
      const sh = shake(t, SIX + 0.17, 26, 0.45), sh2 = shake(t, 11.46, 6, 0.25), dr = drift(t, 0.55);
      const push = eio(lin(t, 10.45, 13.0));
      const z = 1.06 + 0.10 * push + 0.03 * Math.exp(-Math.max(0, di) * 8) * (di > 0 ? 1 : 0);
      const P = [mix(690, 720, push), mix(860, 820, push)];
      CAM.apply(G.layers, { x: (540 - P[0]) * z + dr[0] + sh[0] + sh2[0], y: (960 - P[1]) * z + dr[1] + sh[1] + sh2[1], zoom: z, rot: 1.2 + dr[2] + (sh[2] + sh2[2]) * 8, dof: 5 });
    }
  });
})();
