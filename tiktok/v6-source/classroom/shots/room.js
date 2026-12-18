'use strict';
// room shot (scene 2.00-5.40): POV from your seat in the back row, looking toward the board.
// Geography (shared with klass.js via window.ClassroomKit): world metres, X right, Y up, Z away from you.
//   camera = your eyes, seated: (0.3, 1.15, 0), yawed 11 deg to the LEFT so the window wall shows on the left.
//   back wall + board at Z 7.6, window wall X -3.0 (low sun from the left, falls right and toward you),
//   three rows of pupils in front of you (Z 5.6 / 4.1 / 2.8), aisle at X ~0.05, your desk Z 0.35..0.95.
// Layers (CAM 2.5D, z = (Z - 4.2) / 1.7): back wall 2.0, floor 0.8, teacher's desk 1.4, row A 0.8, row B -0.1,
//   rays 0.6 (screen), row C -0.8, dust -0.2, her (z follows her Z, parallax neutral), your desk -1.5 (always blurred).
(function () {
  const W = 1080, H = 1920, F = v => (+v).toFixed(1);
  const KIT = {};
  // ---------- projection ----------
  // yaw + = looking left, pitch + = looking down. Returns screen x, y, px-per-metre k, camera depth zr.
  KIT.makeP = ({ f = 1300, y0 = 900, cx = 0.3, cy = 1.15, yaw = 0, pitch = 0 }) => {
    const s = Math.sin(yaw), c = Math.cos(yaw), sp = Math.sin(pitch), cp = Math.cos(pitch);
    return (X, Y, Z) => { const dx = X - cx, xr = dx * c + Z * s, z1 = -dx * s + Z * c, up = Y - cy;
      const zr = Math.max(0.05, z1 * cp - up * sp), yu = up * cp + z1 * sp, k = f / zr; return { x: 540 + xr * k, y: y0 - yu * k, k, zr }; };
  };
  KIT.zc = Z => (Z - 4.2) / 1.7;
  KIT.layer = (root, list, z, extraBlur = 0, zIndex = 0, cls = '') => {
    const d = document.createElement('div'); d.className = 'layer ' + cls; d.style.zIndex = zIndex; root.appendChild(d);
    const s = document.createElementNS(NS, 'svg'); s.setAttribute('width', W); s.setAttribute('height', H); s.setAttribute('viewBox', `0 0 ${W} ${H}`); d.appendChild(s);
    const L = { el: d, z, extraBlur, svg: s, defs: svgEl(s, 'defs') }; list.push(L); return L;
  };
  const lg = (defs, id, x1, y1, x2, y2, stops, units = 'userSpaceOnUse') => { const g = svgEl(defs, 'linearGradient', { id, gradientUnits: units, x1, y1, x2, y2 });
    stops.forEach(([o, c, a]) => svgEl(g, 'stop', { offset: o, 'stop-color': c, 'stop-opacity': a ?? 1 })); return `url(#${id})`; };
  const rg = (defs, id, cx, cy, r, stops, extra = {}) => { const g = svgEl(defs, 'radialGradient', Object.assign({ id, gradientUnits: 'userSpaceOnUse', cx, cy, r }, extra));
    stops.forEach(([o, c, a]) => svgEl(g, 'stop', { offset: o, 'stop-color': c, 'stop-opacity': a ?? 1 })); return `url(#${id})`; };
  KIT.lg = lg; KIT.rg = rg;
  const pts = (P, list) => list.map(([X, Y, Z]) => { const p = P(X, Y, Z); return F(p.x) + ',' + F(p.y); }).join(' ');
  KIT.poly = (parent, P, list, attrs) => svgEl(parent, 'polygon', Object.assign({ points: pts(P, list) }, attrs));
  KIT.blurF = (defs, id, sd) => { const f = svgEl(defs, 'filter', { id, x: '-50%', y: '-50%', width: '200%', height: '200%' }); svgEl(f, 'feGaussianBlur', { stdDeviation: sd }); return `url(#${id})`; };

  // ---------- room constants ----------
  const R = KIT.R = { wallX: -3.0, rightX: 3.4, backZ: 7.6, ceil: 3.1, deskY: 0.74 };
  // windows on the left wall (Z ranges), glass Y 0.95..2.75; sun direction (to the right, down, toward camera)
  R.windows = [[6.9, 5.8], [5.2, 4.1], [3.5, 2.4], [1.8, 0.7]]; R.winY = [0.95, 2.75]; R.sun = [1, -0.62, -0.3];
  // panes of one window (mullion in Z, transom in Y)
  const panes = ([za, zb]) => { const zm = (za + zb) / 2, [y0, y1] = R.winY, ym = 2.2;
    return [[za, zm + 0.04, ym + 0.03, y1], [zm - 0.04, zb, ym + 0.03, y1], [za, zm + 0.04, y0, ym - 0.03], [zm - 0.04, zb, y0, ym - 0.03]]; };
  // a window point (on X=wallX) projected along the sun onto the plane Y=py
  const onPlane = (Y, Z, py) => { const t = (Y - py) / -R.sun[1]; return [R.wallX + R.sun[0] * t, py, Z + R.sun[2] * t]; };
  KIT.sunQuads = py => { const out = []; for (const w of R.windows) for (const [za, zb, ya, yb] of panes(w)) out.push([onPlane(yb, za, py), onPlane(yb, zb, py), onPlane(ya, zb, py), onPlane(ya, za, py)]); return out; };

  // ---------- the shell: ceiling, walls, windows, board, clock, floor ----------
  KIT.buildShell = (Lb, P, U, opt = {}) => {
    const g = Lb.svg, D = Lb.defs, { wallX: XL, rightX: XR, backZ: ZB, ceil: C } = R;
    const pb = P(0, 0, ZB), ptop = P(0, C, ZB);
    // ceiling
    KIT.poly(g, P, [[XL, C, 0.3], [XR, C, 0.3], [XR, C, ZB], [XL, C, ZB]], { fill: lg(D, U + 'ceil', 0, 0, 0, ptop.y, [[0, '#3f4038'], [1, '#8e8a78']]) });
    // ceiling light panels (off, morning)
    for (const z of [2.2, 4.4, 6.4]) for (const x of [-1.6, 1.2])
      KIT.poly(g, P, [[x - 0.55, C - 0.01, z - 0.2], [x + 0.55, C - 0.01, z - 0.2], [x + 0.55, C - 0.01, z + 0.2], [x - 0.55, C - 0.01, z + 0.2]], { fill: '#c9c6b6', opacity: 0.55 });
    // back wall: warm near the window, cooler to the right
    const bl = P(XL, 0, ZB), br = P(XR, 0, ZB);
    KIT.poly(g, P, [[XL, 0, ZB], [XR, 0, ZB], [XR, C, ZB], [XL, C, ZB]], { fill: lg(D, U + 'bw', bl.x, 0, br.x, 0, [[0, '#E6D9BA'], [0.45, '#D2CBB5'], [1, '#98A08F']]) });
    KIT.poly(g, P, [[XL, 0, ZB], [XR, 0, ZB], [XR, C, ZB], [XL, C, ZB]], { fill: lg(D, U + 'bwv', 0, ptop.y, 0, pb.y, [[0, '#3a3b33', 0.35], [0.35, '#3a3b33', 0], [1, '#2b2e28', 0.25]]) });
    KIT.poly(g, P, [[XL, 0, ZB - 0.01], [XR, 0, ZB - 0.01], [XR, 0.12, ZB - 0.01], [XL, 0.12, ZB - 0.01]], { fill: '#4a4438' });
    // left (window) wall: it's the shadow side, windows glow
    const lwn = P(XL, 1.5, 0.6), lwf = P(XL, 1.5, ZB);
    KIT.poly(g, P, [[XL, 0, 0.4], [XL, 0, ZB], [XL, C, ZB], [XL, C, 0.4]], { fill: lg(D, U + 'lw', lwn.x, 0, lwf.x, 0, [[0, '#4d4f44'], [1, '#a39d86']]) });
    const glowF = KIT.blurF(D, U + 'wglow', 14);
    const gl = svgEl(g, 'g', { filter: glowF, opacity: 0.9 }), wg = svgEl(g, 'g');
    for (const w of R.windows) {
      const [za, zb] = w, [y0, y1] = R.winY;
      KIT.poly(gl, P, [[XL, y0 - 0.06, za + 0.06], [XL, y0 - 0.06, zb - 0.06], [XL, y1 + 0.06, zb - 0.06], [XL, y1 + 0.06, za + 0.06]], { fill: '#FFE9B0' });
      KIT.poly(wg, P, [[XL, y0 - 0.06, za + 0.06], [XL, y0 - 0.06, zb - 0.06], [XL, y1 + 0.06, zb - 0.06], [XL, y1 + 0.06, za + 0.06]], { fill: '#d9d4c3' });
      const top = P(XL, y1, (za + zb) / 2), bot = P(XL, y0, (za + zb) / 2);
      const sky = lg(D, U + 'sky' + za, 0, top.y, 0, bot.y, [[0, '#FFF8E4'], [0.55, '#FFEFC8'], [1, '#F6E2B0']]);
      for (const [a, b, c, d] of panes(w)) KIT.poly(wg, P, [[XL, c, a], [XL, c, b], [XL, d, b], [XL, d, a]], { fill: sky });
      // sill
      KIT.poly(wg, P, [[XL + 0.18, y0 - 0.06, za + 0.1], [XL + 0.18, y0 - 0.06, zb - 0.1], [XL, y0 - 0.06, zb - 0.1], [XL, y0 - 0.06, za + 0.1]], { fill: '#efe6cf' });
    }
    // board: aluminium frame, board.png texture, chalk
    const bx0 = opt.boardX0 ?? -2.6, bx1 = opt.boardX1 ?? 0.4, by0 = 0.85, by1 = 2.2;
    KIT.poly(g, P, [[bx0 - 0.06, by0 - 0.06, ZB - 0.02], [bx1 + 0.06, by0 - 0.06, ZB - 0.02], [bx1 + 0.06, by1 + 0.06, ZB - 0.02], [bx0 - 0.06, by1 + 0.06, ZB - 0.02]], { fill: '#8f9188' });
    const TL = P(bx0, by1, ZB - 0.03), TR = P(bx1, by1, ZB - 0.03), BL = P(bx0, by0, ZB - 0.03);
    const BWu = 1000, BHu = 1000 * (by1 - by0) / (bx1 - bx0);
    const bm = `matrix(${(TR.x - TL.x) / BWu} ${(TR.y - TL.y) / BWu} ${(BL.x - TL.x) / BHu} ${(BL.y - TL.y) / BHu} ${TL.x} ${TL.y})`;
    const bg = svgEl(g, 'g', { transform: bm });
    const clip = svgEl(D, 'clipPath', { id: U + 'bclip' }); svgEl(clip, 'rect', { x: 0, y: 0, width: BWu, height: BHu });
    const bi = svgEl(bg, 'g', { 'clip-path': `url(#${U}bclip)` });
    svgEl(bi, 'rect', { x: 0, y: 0, width: BWu, height: BHu, fill: '#2E4A3E' });
    const img = svgEl(bi, 'image', { x: 0, y: -620, width: BWu, height: BWu * 1920 / 1080, preserveAspectRatio: 'none' }); img.setAttributeNS('http://www.w3.org/1999/xlink', 'href', '../board.png'); img.setAttribute('href', '../board.png');
    svgEl(bi, 'rect', { x: 0, y: 0, width: BWu, height: BHu, fill: lg(D, U + 'bsh', 0, 0, BWu, 0, [[0, '#FFE9B0', 0.10], [0.5, '#000', 0], [1, '#000', 0.22]]) });
    const ch = svgEl(D, 'filter', { id: U + 'chalk', x: '-5%', y: '-10%', width: '110%', height: '120%' });
    svgEl(ch, 'feTurbulence', { type: 'fractalNoise', baseFrequency: '0.9', numOctaves: 2, seed: 4, result: 'n' });
    svgEl(ch, 'feColorMatrix', { in: 'n', type: 'matrix', values: '0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 -2.2 1.75', result: 'm' });
    svgEl(ch, 'feComposite', { in: 'SourceGraphic', in2: 'm', operator: 'in' });
    const cg = svgEl(bg, 'g', { filter: `url(#${U}chalk)`, fill: '#EEF1EA', opacity: 0.92 });
    svgEl(cg, 'text', { x: 190, y: 175, 'font-family': 'Kalam', 'font-weight': 700, 'font-size': 128, transform: 'rotate(-1.5 190 175)' }, 'Abgabe: heute!');
    svgEl(cg, 'path', { d: 'M200 206 C 390 196, 610 200, 830 190', stroke: '#EEF1EA', 'stroke-width': 9, fill: 'none', 'stroke-linecap': 'round' });
    svgEl(cg, 'text', { x: 196, y: 310, 'font-family': 'Kalam', 'font-weight': 700, 'font-size': 64, opacity: 0.8 }, 'Erörterung · Kleist');
    svgEl(cg, 'text', { x: 40, y: 70, 'font-family': 'Kalam', 'font-weight': 700, 'font-size': 46, opacity: 0.7 }, 'Mo 14.10.');
    // chalk tray
    KIT.poly(g, P, [[bx0, by0 - 0.06, ZB - 0.02], [bx1, by0 - 0.06, ZB - 0.02], [bx1, by0 - 0.06, ZB - 0.12], [bx0, by0 - 0.06, ZB - 0.12]], { fill: '#b8b9ae' });
    // a poster / notice board to the right
    KIT.poly(g, P, [[1.2, 1.1, ZB - 0.01], [2.4, 1.1, ZB - 0.01], [2.4, 1.95, ZB - 0.01], [1.2, 1.95, ZB - 0.01]], { fill: '#9c7a55' });
    for (const [x, y, w, h, c] of [[1.3, 1.5, 0.3, 0.38, '#efe9da'], [1.68, 1.6, 0.26, 0.28, '#e9d98f'], [2.0, 1.25, 0.32, 0.4, '#dfe6e0'], [1.4, 1.17, 0.36, 0.25, '#f1ece0']])
      KIT.poly(g, P, [[x, y, ZB - 0.02], [x + w, y, ZB - 0.02], [x + w, y + h, ZB - 0.02], [x, y + h, ZB - 0.02]], { fill: c, opacity: 0.9 });
    // clock above the board
    const ck = P(opt.clockX ?? -0.9, 2.68, ZB - 0.03), r = ck.k * 0.2;
    svgEl(g, 'circle', { cx: F(ck.x + r * 0.08), cy: F(ck.y + r * 0.12), r: F(r * 1.04), fill: '#1c1f1a', opacity: 0.25 });
    svgEl(g, 'circle', { cx: F(ck.x), cy: F(ck.y), r: F(r), fill: '#2b2d29' });
    svgEl(g, 'circle', { cx: F(ck.x), cy: F(ck.y), r: F(r * 0.88), fill: rg(D, U + 'ckf', ck.x - r * 0.4, ck.y - r * 0.4, r * 1.5, [[0, '#fbf8ef'], [1, '#d6d2c4']]) });
    for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6, r0 = r * (i % 3 ? 0.74 : 0.66);
      svgEl(g, 'line', { x1: F(ck.x + Math.sin(a) * r0), y1: F(ck.y - Math.cos(a) * r0), x2: F(ck.x + Math.sin(a) * r * 0.82), y2: F(ck.y - Math.cos(a) * r * 0.82), stroke: '#2b2d29', 'stroke-width': F(Math.max(1, r * (i % 3 ? 0.03 : 0.06))) }); }
    const hand = (len, w, col) => svgEl(g, 'line', { x1: F(ck.x), y1: F(ck.y + len * 0.15), x2: F(ck.x), y2: F(ck.y - len), stroke: col, 'stroke-width': F(w), 'stroke-linecap': 'round' });
    const hH = hand(r * 0.45, r * 0.08, '#222'), hM = hand(r * 0.7, r * 0.055, '#222'), hS = hand(r * 0.78, Math.max(1, r * 0.025), '#E8413A');
    svgEl(g, 'circle', { cx: F(ck.x), cy: F(ck.y), r: F(r * 0.06), fill: '#222' });
    return {
      clock(t) { // 08:07:20 at scene t=0, second hand ticks once per second (pure function of t)
        const sec = 20 + Math.floor(t) - 1 + eOut(lin(t - Math.floor(t), 0, 0.07)), m = 7 + sec / 60, h = 8 + m / 60;
        hS.setAttribute('transform', `rotate(${F(sec * 6)} ${F(ck.x)} ${F(ck.y)})`);
        hM.setAttribute('transform', `rotate(${F(m * 6)} ${F(ck.x)} ${F(ck.y)})`);
        hH.setAttribute('transform', `rotate(${F(h * 30)} ${F(ck.x)} ${F(ck.y)})`);
      }
    };
  };
  KIT.buildFloor = (Lf, P, U) => {
    const g = Lf.svg, D = Lf.defs, { wallX: XL, rightX: XR, backZ: ZB } = R;
    const pn = P(0, 0, 0.6), pf = P(0, 0, ZB);
    KIT.poly(g, P, [[XL, 0, 0.3], [XR, 0, 0.3], [XR, 0, ZB], [XL, 0, ZB]], { fill: lg(D, U + 'fl', 0, pf.y, 0, pn.y, [[0, '#8a8370'], [0.5, '#6a6656'], [1, '#3b3a32']]) });
    // linoleum seams toward the board
    for (let x = -2.5; x <= 3; x += 0.9) KIT.poly(g, P, [[x, 0, 0.5], [x + 0.012, 0, 0.5], [x + 0.012, 0, ZB], [x, 0, ZB]], { fill: '#2e2d27', opacity: 0.18 });
    // sun patches
    const sg = svgEl(g, 'g', { filter: KIT.blurF(D, U + 'fpb', 3), opacity: 0.55 });
    const sp = lg(D, U + 'fsp', 0, 0, 1, 0, [[0, '#FFE9B0', 0.9], [1, '#FFD98A', 0.75]], 'objectBoundingBox');
    for (const q of KIT.sunQuads(0)) KIT.poly(sg, P, q, { fill: sp });
    return g;
  };
  // god rays: convex hull of each window and its floor patch
  const hull = ps => { ps = ps.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]); const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], up = []; for (const p of ps) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
    for (const p of ps.slice().reverse()) { while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
    return lo.slice(0, -1).concat(up.slice(0, -1)); };
  KIT.buildRays = (Lr, P, U, op = 1) => {
    const g = Lr.svg, D = Lr.defs; Lr.el.style.mixBlendMode = 'screen';
    for (const w of R.windows) {
      const [za, zb] = w, [y0, y1] = R.winY;
      const win = [[R.wallX, y1, za], [R.wallX, y1, zb], [R.wallX, y0, zb], [R.wallX, y0, za]];
      const fl = [onPlane(y1, za, 0), onPlane(y1, zb, 0), onPlane(y0, zb, 0), onPlane(y0, za, 0)];
      const sp = win.concat(fl).map(p => { const q = P(...p); return [q.x, q.y]; });
      const hp = hull(sp), a = P(R.wallX, y1, (za + zb) / 2), b = P(...onPlane(y0, (za + zb) / 2, 0));
      const near = clamp(1.2 - (za - 3) / 4, 0.25, 1); // near windows: thinner haze (big on screen)
      svgEl(g, 'polygon', { points: hp.map(p => F(p[0]) + ',' + F(p[1])).join(' '), opacity: F(op * (1 - 0.45 * near)),
        fill: lg(D, U + 'ray' + za, a.x, a.y, b.x, b.y, [[0, '#FFE9B0', 0.75], [0.55, '#FFDFA0', 0.28], [1, '#FFD98A', 0.06]]) });
    }
  };
  // a desk (top + front edge + legs); patches of sun clipped to the top
  KIT.desk = (g, D, P, U, x0, x1, z0, z1, wood = ['#B98A5E', '#5B4636']) => {
    const Y = R.deskY, id = U + 'dk' + Math.round((x0 + 5) * 100) + '_' + Math.round(z0 * 100);
    const pa = P(x0, Y, z1), pbn = P(x0, Y, z0);
    for (const [x, z] of [[x0 + 0.05, z0 + 0.05], [x1 - 0.05, z0 + 0.05], [x0 + 0.05, z1 - 0.05], [x1 - 0.05, z1 - 0.05]]) {
      const a = P(x, Y, z), b = P(x, 0, z); svgEl(g, 'line', { x1: F(a.x), y1: F(a.y), x2: F(b.x), y2: F(b.y), stroke: '#3c3f3a', 'stroke-width': F(Math.max(1.5, a.k * 0.03)) });
    }
    const top = [[x0, Y, z0], [x1, Y, z0], [x1, Y, z1], [x0, Y, z1]];
    KIT.poly(g, P, top, { fill: lg(D, id + 'g', pbn.x, 0, P(x1, Y, z0).x, 0, [[0, wood[0]], [1, hexMix(wood[0], wood[1], 0.35)]]) });
    const cp = svgEl(D, 'clipPath', { id: id + 'c' }); KIT.poly(cp, P, top, {});
    const sg = svgEl(g, 'g', { 'clip-path': `url(#${id}c)`, opacity: 0.6 });
    for (const q of KIT.sunQuads(Y)) KIT.poly(sg, P, q, { fill: '#FFE9B0' });
    KIT.poly(g, P, [[x0, Y, z0], [x1, Y, z0], [x1, Y - 0.035, z0], [x0, Y - 0.035, z0]], { fill: wood[1] });
    KIT.poly(g, P, [[x0, Y - 0.035, z0 + 0.03], [x1, Y - 0.035, z0 + 0.03], [x1, Y - 0.2, z0 + 0.05], [x0, Y - 0.2, z0 + 0.05]], { fill: '#2f322d', opacity: 0.85 });
  };
  const hexMix = (a, b, k) => { const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)); const A = p(a), B = p(b);
    return '#' + A.map((v, i) => Math.round(mix(v, B[i], k)).toString(16).padStart(2, '0')).join(''); };
  KIT.hexMix = hexMix;
  KIT.floorShadow = (g, P, filt, X, Z, w, op = 0.35) => { const p = P(X, 0, Z); svgEl(g, 'ellipse', { cx: F(p.x), cy: F(p.y), rx: F(p.k * w), ry: F(p.k * w * 0.16), fill: '#141612', opacity: op, filter: filt }); };
  // dust motes inside the sun beams (world positions drift slowly; pure in t)
  KIT.buildDust = (Ld, P, U, n = 70, seedN = 7) => {
    const r = rng(seedN), motes = [];
    for (let i = 0; i < n; i++) { const w = R.windows[Math.floor(r() * 3)], Z = mix(w[0], w[1], r()), Y = mix(R.winY[0], R.winY[1], r()), s = 0.3 + r() * 2.6;
      const p0 = [R.wallX + R.sun[0] * s, Y + R.sun[1] * s, Z + R.sun[2] * s];
      motes.push({ p0, v: [(r() - 0.5) * 0.06, -0.01 - r() * 0.03, (r() - 0.5) * 0.05], ph: r() * 6.28, sz: 0.004 + r() * 0.008,
        el: svgEl(Ld.svg, 'circle', { fill: '#FFF3D0' }) }); }
    return t => { for (const m of motes) { const q = P(m.p0[0] + m.v[0] * t + 0.03 * Math.sin(t * 0.7 + m.ph), m.p0[1] + m.v[1] * t, m.p0[2] + m.v[2] * t);
      m.el.setAttribute('cx', F(q.x)); m.el.setAttribute('cy', F(q.y)); m.el.setAttribute('r', F(Math.max(0.8, q.k * m.sz)));
      m.el.setAttribute('opacity', (0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 1.7 + m.ph * 3))).toFixed(2)); } };
  };
  // your own desk, near foreground (blurred by its layer)
  KIT.buildOwnDesk = (Lo, P, U) => {
    const g = Lo.svg, D = Lo.defs, Y = R.deskY;
    KIT.poly(g, P, [[-0.6, Y, 0.25], [1.3, Y, 0.25], [1.3, Y, 0.9], [-0.6, Y, 0.9]], { fill: lg(D, U + 'od', 0, P(0, Y, 0.9).y, 0, 1920, [[0, '#c4976a'], [1, '#6e5440']]) });
    KIT.poly(g, P, [[-0.6, Y, 0.9], [1.3, Y, 0.9], [1.3, Y - 0.03, 0.9], [-0.6, Y - 0.03, 0.9]], { fill: '#e7c59b', opacity: 0.8 });
    const cp = svgEl(D, 'clipPath', { id: U + 'odc' }); KIT.poly(cp, P, [[-0.6, Y, 0.25], [1.3, Y, 0.25], [1.3, Y, 0.9], [-0.6, Y, 0.9]], {});
    const sg = svgEl(g, 'g', { opacity: 0.4, 'clip-path': `url(#${U}odc)` }); for (const q of KIT.sunQuads(Y)) if (q.every(p => p[2] > 0.2)) KIT.poly(sg, P, q, { fill: '#FFE9B0' });
    // pencil + eraser + exercise-book corner
    KIT.poly(g, P, [[0.42, Y + 0.002, 0.55], [0.75, Y + 0.002, 0.72], [0.757, Y + 0.002, 0.705], [0.427, Y + 0.002, 0.535]], { fill: '#E8B23A' });
    KIT.poly(g, P, [[-0.35, Y + 0.004, 0.3], [0.2, Y + 0.004, 0.3], [0.2, Y + 0.004, 0.62], [-0.35, Y + 0.004, 0.62]], { fill: '#3a5d8c' });
    KIT.poly(g, P, [[-0.33, Y + 0.006, 0.3], [0.18, Y + 0.006, 0.3], [0.18, Y + 0.006, 0.6], [-0.33, Y + 0.006, 0.6]], { fill: '#efece2' });
    const v = svgEl(g, 'rect', { x: 0, y: 1400, width: W, height: 520, fill: lg(D, U + 'odv', 0, 1400, 0, 1920, [[0, '#0E1714', 0], [1, '#0E1714', 0.55]]) });
    return v;
  };
  window.ClassroomKit = KIT;

  // =========================== the room shot ===========================
  const P = KIT.makeP({ f: 1300, y0: 900, cx: 0.3, yaw: 11 * Math.PI / 180 });
  const ROWS = [5.6, 4.1, 2.8];
  // [row, X, opts]; aisle X -0.35..0.45
  const KIDS = [
    [0, -1.45, { hair: 'ponytail', skin: 'A', top: '#7c8f9e' }], [0, 0.75, { hair: 'curly', skin: 'C', top: '#a35f4c' }], [0, 1.55, { hair: 'short', skin: 'B', top: '#d6c39a' }],
    [1, -1.45, { hair: 'bun', skin: 'A', top: '#9a4d55' }], [1, -0.65, { hair: 'hood', skin: 'B', top: '#4f5d4a' }], [1, 0.75, { hair: 'braids', skin: 'C', top: '#56607a' }],
    [2, -0.65, { hair: 'short', skin: 'A', top: '#3f4a5c', hairColor: '#6b4a2e' }], [2, 0.75, { hair: 'ponytail', skin: 'B', top: '#c47a4a', hairColor: '#2a1d16' }]];
  KIT.KIDS = KIDS; KIT.ROWS = ROWS;
  const X_BOARD = 0.3, Z_BOARD = 6.9, X_AISLE = 0.05, Z_END = 1.35;
  const STEP_W = [0.19, 0.205, 0.21, 0.205, 0.19];
  const advAt = t => { let a = 0; STEPS.forEach((s, i) => { a += STEP_W[i] * eIO(lin(t, s - 0.2, s + 0.1)); }); return a; };
  // her depth is interpolated in inverse depth (screen size grows evenly per step, no lunge)
  const herZ = t => 1 / mix(1 / Z_BOARD, 1 / Z_END, advAt(t));
  // lens: starts zoomed in 2x on her at the board (a longer focal length = uniform scale about a fixed origin),
  // then opens up while she walks so that her on-screen size still grows evenly (a gentle dolly-zoom).
  const S0 = 1.9;
  const lensAt = adv => { const q = mix(1 / Z_BOARD, 1 / Z_END, adv), g = mix(S0 / Z_BOARD, 1 / Z_END, adv); return g / q; };
  let L = [], shell, dust, T, tL, kids = [], rowL = [], ownV, lens, LO;
  SHOT('room', {
    build(root0) {
      const U = 'rm_';
      lens = document.createElement('div'); lens.style.cssText = 'position:absolute;inset:0;'; root0.appendChild(lens);
      const root = lens;
      { const h0 = P(X_BOARD, 1.1, Z_BOARD); LO = [S0 * h0.x / (S0 - 1) - 760 / (S0 - 1), S0 * h0.y / (S0 - 1) - 860 / (S0 - 1)]; } // her chest lands at (760, 860), the chalk line stays in frame
      lens.style.transformOrigin = `${LO[0].toFixed(1)}px ${LO[1].toFixed(1)}px`;
      const Lb = KIT.layer(root, L, KIT.zc(7.6), 0, 1);
      shell = KIT.buildShell(Lb, P, U);
      const Lf = KIT.layer(root, L, 0.8, 0, 2); KIT.buildFloor(Lf, P, U);
      // teacher's desk (front right) with papers and a mug
      const Lt = KIT.layer(root, L, KIT.zc(6.6), 0, 3);
      { const g = Lt.svg, D = Lt.defs, Y = 0.76, x0 = 1.15, x1 = 2.6, z0 = 6.25, z1 = 6.95;
        KIT.floorShadow(g, P, KIT.blurF(D, U + 'tds', 6), (x0 + x1) / 2, (z0 + z1) / 2, 0.9, 0.3);
        KIT.poly(g, P, [[x0, Y, z0], [x1, Y, z0], [x1, Y, z1], [x0, Y, z1]], { fill: '#a87d55' });
        const sg = svgEl(g, 'g', { opacity: 0.5 }); for (const q of KIT.sunQuads(Y)) KIT.poly(sg, P, q, { fill: '#FFE9B0' });
        KIT.poly(g, P, [[x0, Y, z0], [x1, Y, z0], [x1, 0.05, z0], [x0, 0.05, z0]], { fill: lg(D, U + 'tdf', P(x0, 0, z0).x, 0, P(x1, 0, z0).x, 0, [[0, '#7a5a3e'], [1, '#4a3a2c']]) });
        KIT.poly(g, P, [[x0 + 0.2, Y + 0.01, z0 + 0.15], [x0 + 0.55, Y + 0.01, z0 + 0.12], [x0 + 0.56, Y + 0.01, z0 + 0.4], [x0 + 0.21, Y + 0.01, z0 + 0.42]], { fill: '#f4f1e8' });
        const m = P(x0 + 0.85, Y, z0 + 0.3); svgEl(g, 'rect', { x: F(m.x - m.k * 0.04), y: F(m.y - m.k * 0.1), width: F(m.k * 0.08), height: F(m.k * 0.1), rx: 2, fill: '#c9483f' }); }
      // pupil rows (far to near), each with its desks
      ROWS.forEach((Z, ri) => {
        const Lr = KIT.layer(root, L, KIT.zc(Z), 0, 10 + ri * 10); rowL.push(Lr);
        const g = Lr.svg, D = Lr.defs, sh = KIT.blurF(D, U + 'sh' + ri, 5);
        for (const [x0, x1] of [[-1.85, -0.25], [0.35, 1.95]]) { KIT.floorShadow(g, P, sh, (x0 + x1) / 2, Z + 0.5, 0.8); KIT.desk(g, D, P, U + ri, x0, x1, Z + 0.25, Z + 0.8); }
        for (const [r, X, o] of KIDS) if (r === ri) {
          KIT.floorShadow(g, P, sh, X, Z - 0.05, 0.3, 0.3);
          const h = CAST.pupilBack(g, o), p = P(X, 0.98, Z);
          kids.push({ h, row: r, X, side: X < X_AISLE ? 1 : -1, p, near: Math.abs(X - X_AISLE) < 0.9, ph: X * 3.1 + r });
        }
      });
      // rays over the rows, dust, her, your desk
      const Lr = KIT.layer(root, L, 0.6, 4, 25); KIT.buildRays(Lr, P, U);
      const Ld = KIT.layer(root, L, -0.2, 0, 40); dust = KIT.buildDust(Ld, P, U);
      tL = KIT.layer(root, L, 1.6, 0, 5);
      T = CAST.teacher(tL.svg, { shadow: true });
      const Lo = KIT.layer(root, L, -1.0, 10, 60); ownV = KIT.buildOwnDesk(Lo, P, U);
      // when does she pass each row? (sampled, deterministic)
      const cross = Z => { for (let t = 3.8; t < 5.4; t += 0.004) if (herZ(t) < Z + 0.35) return t; return 9; };
      kids.forEach(k => { k.tc = cross(ROWS[k.row]); });
      // stagger inside a row: aisle-near first, 40-90 ms
      ROWS.forEach((_, ri) => { const ks = kids.filter(k => k.row === ri).sort((a, b) => Math.abs(a.X - X_AISLE) - Math.abs(b.X - X_AISLE));
        ks.forEach((k, i) => { k.t0 = k.tc - 0.32 + [0, 0.055, 0.135][i]; }); });
    },
    render(lt, t) {
      shell.clock(t); dust(t);
      // ---- her ----
      const adv = advAt(t), Z = herZ(t), walking = t > STEPS[0] - 0.16;
      const walk = walking ? Math.min(5, (t - (STEPS[0] - 0.15)) / 0.3) : 0;
      const X = mix(X_BOARD, X_AISLE, eIO(clamp(adv * 3.2))) + (walking && walk < 5 ? 0.035 * Math.cos(Math.PI * walk) : 0);
      const bob = walking && walk < 5 ? 0.028 * (0.5 + 0.5 * Math.cos(2 * Math.PI * (walk - 0.5))) : 0;
      // anticipation: weight shifts back a touch before the first step; settle forward after the last
      const ant = -0.012 * Math.sin(Math.PI * lin(t, 3.7, 3.95)) + 0.02 * eOut(lin(t, 5.22, 5.4));
      const pf = P(X, -bob, Z - ant);
      const sc = pf.k / 595;
      T.g.setAttribute('transform', `translate(${F(pf.x)} ${F(pf.y)}) scale(${sc.toFixed(4)})`);
      const up = eIO(lin(t, 2.4, 3.0)) * (1 - eIO(lin(t, 3.0, 3.3)));
      const look = eOut(lin(t, 3.28, 3.45));               // eyes snap to you
      const gy = mix(-0.55, 0, look) - clamp((2.2 - Z) / 1.5, 0, 0.3) * look;  // (gaze y + = up) down at the printout, then at you (a little down once she is close)
      const blink = Math.pow(Math.sin(Math.PI * lin(t, 3.62, 3.76)), 2) + Math.pow(Math.sin(Math.PI * lin(t, 5.28, 5.38)), 2) * 0;
      T.set({ walk, stride: walking ? 1 : 0, papers: up, headTurn: mix(-0.25, 0, eIO(lin(t, 2.0, 2.45))), headTilt: mix(4, 0, look) - 1.5 * look * clamp(1 - Z / 3),
        gaze: [0, up > 0.5 ? 0.05 : gy], expr: { suspicious: 0.6 * eOut(lin(t, 3.3, 3.7)), stern: 0.4 * eIO(lin(t, 4.25, 5.15)) },
        glint: Math.exp(-Math.pow((t - 3.34) / 0.07, 2)) + 0.6 * Math.exp(-Math.pow((t - 5.3) / 0.06, 2)), light: mix(0.85, 0.55, adv), blink });
      // occlusion: she stands in front of the rows she has passed
      const hz = KIT.zc(Z); tL.z = hz;
      tL.el.style.zIndex = Z > ROWS[0] ? 5 : Z > ROWS[1] ? 15 : Z > ROWS[2] ? 26 : 50;
      // ---- pupils: idle until she looks up, then heads turn toward the aisle as she passes ----
      for (const k of kids) {
        const q = eOut(lin(t, k.t0, k.t0 + 0.38)), after = eIO(lin(t, k.tc + 0.05, k.tc + 0.6));
        const idle = 1 - lin(t, 3.25, 3.45);
        k.h.set({ turn: k.side * (k.near ? 1 : 0.75) * q, look: (k.near ? 0.75 : 0.45) * q + 0.25 * after, light: 0.75 });
        // idle fidget until she looks up; then the body leans a little toward the aisle with the head
        const sw = idle * 1.6 * Math.sin(t * 1.3 + k.ph) + k.side * 6 * q * k.p.k / 1300, dy = idle * 2 * Math.sin(t * 0.9 + k.ph * 2);
        k.h.g.setAttribute('transform', `translate(${F(k.p.x + sw)} ${F(k.p.y + dy)}) rotate(${F(sw * 0.4 + k.side * 2.5 * q)}) scale(${(k.p.k / 700).toFixed(4)})`);
      }
      // ---- camera: slow push at the board, then creep forward/down while she walks; focus pulls to her ----
      const [dx, dy, dr] = drift(t, 0.7);
      const push = eIO(lin(t, 2.0, 3.9)), recentre = eIO(lin(t, 3.9, 4.9));   // push toward her at the board, then let her come to centre
      let zoom = 1 + 0.06 * push + 0.04 * eIO(lin(t, 3.9, 5.4));
      let cy = dy - 28 * eIO(lin(t, 3.9, 5.4)), cx = dx;
      STEPS.forEach((s, i) => { const [a, b] = shake(t, s, 1 + i * 0.9, 0.22); cx += a; cy += b; });
      const pull = eIO(lin(t, 3.55, 4.0)), focus = mix(KIT.zc(7.6), hz, pull);
      // entry: carry the previous shot's fast upward push, settling in 0.15 s with a fading blur
      const ent = 1 - eOut(lin(t, 2.0, 2.15)); cy += 90 * ent;
      lens.style.transform = `scale(${lensAt(adv).toFixed(4)})`;
      lens.style.filter = ent > 0.02 ? `blur(${(10 * ent).toFixed(1)}px)` : 'none';
      CAM.apply(L, { x: cx, y: cy, zoom, rot: dr, focus, dof: 2.4 });
      tL.el.style.transform = `translate(${cx.toFixed(2)}px, ${cy.toFixed(2)}px) rotate(${dr.toFixed(3)}deg) scale(${zoom.toFixed(4)})`;
    }
  });
})();
