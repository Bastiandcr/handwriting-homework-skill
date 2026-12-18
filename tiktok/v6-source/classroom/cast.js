'use strict';
/* cast.js - the classroom cast, drawn in SVG (semi-realistic, painted, no outlines). Runs after lib.js.
 * Light: warm window key from the LEFT of frame, cool green-teal shadow side, thin warm rim on the left edges.
 * Every builder appends a <g> to `parent` (an SVG element) and returns a handle {g, set(p)}; set() is pure.
 * Position a handle with h.g.setAttribute('transform', 'translate(x y) scale(s)').
 *
 * CAST.teacher(parent, opts) -> {g, set(p)}      full-body Frau Brandt
 *   origin = point between her feet, ~1000 units tall at scale 1 (top of hair at y=-1000), faces the viewer.
 *   opts: {shadow:true}  (soft contact shadow on the floor, falls to the right)
 *   set p: walk  number; frac = phase of one step (0 and 1 = feet together, .5 = full stride),
 *                floor() parity picks the leading leg, so pass stepIndex + phase to alternate legs
 *          stride 0..1, papers 0 (printout at her hip) .. 1 (lifted in both hands in front of her face),
 *          headTurn -1..1, headTilt deg, gaze [x,y] -1..1, expr {suspicious, stern} 0..1,
 *          glint 0..1, light 0..1 (window key strength: rim + overall exposure), blink 0..1
 *
 * CAST.teacherFace(parent, opts) -> {g, set(p)}  close-up head + shoulders, same identity
 *   origin = middle of the eye line. Head: crown y=-290, chin y=+286 (eyes at half head height),
 *   hair to y=-335, shoulders reach x=+-450 at y~+640, clothes end at y=+760. ~900 wide.
 *   set p: expr {suspicious, stern}, viseme ''|'a'|'e'|'i'|'o'|'m' OR weights {a:.4, e:.6},
 *          mouthOpen 0..1 (default 1), blink 0..1, gaze [x,y], headTurn -1..1, headTilt deg,
 *          glint 0..1, pitch 0..1 (seen from below: nostrils/under-chin more visible)
 *
 * CAST.pupilBack(parent, opts) -> {g, set(p)}    pupil seen from behind at a desk
 * CAST.pupilFront(parent, opts) -> {g, set(p)}   pupil turned round in their seat, facing camera
 *   origin = middle of the shoulder line; head top ~y=-285, shoulders +-170, body/chair to y=+300.
 *   opts: {hair:'ponytail'|'short'|'curly'|'hood'|'braids'|'bun', skin:'A'|'B'|'C', top:'#css', hairColor?:'#hex',
 *          chair:true}
 *   pupilBack.set:  {turn -1..1 (head toward the aisle, + = to the right of frame), look 0..1 (more profile)}
 *   pupilFront.set: {expr {curious, shocked, smirk} 0..1, gaze [x,y], blink 0..1, headTilt deg, headTurn -1..1}
 *
 * Ids are unique per instance; deterministic (rng only).
 */
(function () {
let CN = 0;
const uid = p => 'cst' + p + (++CN) + '_';
const F = v => (+v).toFixed(1);
const P2 = p => F(p[0]) + ' ' + F(p[1]);
function smooth(pts, closed = false, k = 1) {
  const n = pts.length; const get = i => closed ? pts[((i % n) + n) % n] : pts[Math.max(0, Math.min(n - 1, i))];
  let d = 'M' + P2(pts[0]); const segs = closed ? n : n - 1;
  for (let i = 0; i < segs; i++) {
    const p0 = get(i - 1), p1 = get(i), p2 = get(i + 1), p3 = get(i + 2);
    d += 'C' + P2([p1[0] + (p2[0] - p0[0]) * k / 6, p1[1] + (p2[1] - p0[1]) * k / 6]) + ' ' +
      P2([p2[0] - (p3[0] - p1[0]) * k / 6, p2[1] - (p3[1] - p1[1]) * k / 6]) + ' ' + P2(p2);
  }
  return closed ? d + 'Z' : d;
}
// closed shape from two open edges a (forward) and b (forward, same direction): a, then b reversed
const join = (a, b) => smooth(a) + 'L' + smooth(b.slice().reverse()).slice(1) + 'Z';
const mixP = (a, b, k) => a.map((p, i) => [mix(p[0], b[i][0], k), mix(p[1], b[i][1], k)]);
const mirror = pts => pts.map(([x, y]) => [-x, y]);
const sym = half => half.concat(half.slice(1, -1).reverse().map(([x, y]) => [-x, y])); // half: top->bottom on +x side
function hexMix(a, b, k) {
  const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const A = p(a), B = p(b); return '#' + A.map((v, i) => Math.round(mix(v, B[i], k)).toString(16).padStart(2, '0')).join('');
}
function lg(defs, id, x1, y1, x2, y2, stops) {
  const e = svgEl(defs, 'linearGradient', { id, gradientUnits: 'userSpaceOnUse', x1, y1, x2, y2 });
  stops.forEach(([o, c, a]) => svgEl(e, 'stop', { offset: o, 'stop-color': c, 'stop-opacity': a ?? 1 })); return e;
}
function rg(defs, id, cx, cy, r, stops, bbox) {
  const e = svgEl(defs, 'radialGradient', bbox ? { id, cx, cy, r } : { id, gradientUnits: 'userSpaceOnUse', cx, cy, r });
  stops.forEach(([o, c, a]) => svgEl(e, 'stop', { offset: o, 'stop-color': c, 'stop-opacity': a ?? 1 })); return e;
}
const REG = { filterUnits: 'userSpaceOnUse', x: -1600, y: -1600, width: 3200, height: 3200 };
function blurs(defs, U, list = [1, 2, 4, 8, 14, 24]) {
  for (const s of list) { const f = svgEl(defs, 'filter', Object.assign({ id: U + 'b' + s }, REG)); svgEl(f, 'feGaussianBlur', { stdDeviation: s * 0.9 }); }
}
// warm rim inside the left edge of the silhouette + exposure (slope) control
function rimFilter(defs, id, dx, dy, sd) {
  const f = svgEl(defs, 'filter', Object.assign({ id, 'color-interpolation-filters': 'sRGB' }, REG));
  const ct = svgEl(f, 'feComponentTransfer', { in: 'SourceGraphic', result: 'lit' });
  const fs = ['feFuncR', 'feFuncG', 'feFuncB'].map(n => svgEl(ct, n, { type: 'linear', slope: 1 }));
  svgEl(f, 'feOffset', { in: 'SourceAlpha', dx, dy, result: 'o' });
  svgEl(f, 'feComposite', { in: 'SourceAlpha', in2: 'o', operator: 'out', result: 'e' });
  svgEl(f, 'feGaussianBlur', { in: 'e', stdDeviation: sd, result: 'eb' });
  svgEl(f, 'feComposite', { in: 'eb', in2: 'SourceAlpha', operator: 'in', result: 'ec' });
  const fl = svgEl(f, 'feFlood', { 'flood-color': '#FFD9A0', 'flood-opacity': 0.5, result: 'fl' });
  svgEl(f, 'feComposite', { in: 'fl', in2: 'ec', operator: 'in', result: 'rim' });
  const m = svgEl(f, 'feMerge'); svgEl(m, 'feMergeNode', { in: 'lit' }); svgEl(m, 'feMergeNode', { in: 'rim' });
  return { set(light) { fl.setAttribute('flood-opacity', (0.1 + 0.45 * light).toFixed(3)); fs.forEach(e => e.setAttribute('slope', (0.8 + 0.25 * light).toFixed(3))); } };
}
const SKINS = {
  A: { l: '#F6CFAE', m: '#E9B999', s: '#9C6E5C', d: '#6A4A43', lip: '#B9675D', lipS: '#7A413B', blush: '#DA7F6E', brow: '#33241d' },
  B: { l: '#EAB791', m: '#D9A47F', s: '#8A5C47', d: '#5A3B30', lip: '#B4695A', lipS: '#6E3C31', blush: '#CB765E', brow: '#2a1d16' },
  C: { l: '#A9724F', m: '#8D5B3E', s: '#4B2F22', d: '#2B1A13', lip: '#83493A', lipS: '#46251D', blush: '#94503B', brow: '#140d0a' },
};
const TEAL = '#1E3A36', SUN = '#FFE9B0', DARK = '#0E1714';
const ADULT = { ex: 88, ey: 0, ew: 82, eh: 21, ir: 15.5, bx0: 38, bx1: 150, by: -56, barch: 11, bth: 12.5, my: 180, mw: 1.1, lu: 16, ll: 21, chin: 286, lash: 1,
  face: sym([[0, -290], [108, -275], [174, -210], [194, -112], [195, -14], [187, 66], [169, 138], [137, 202], [88, 254], [37, 281], [0, 286]]) };
const TEEN = { ex: 85, ey: 6, ew: 86, eh: 25, ir: 17.5, bx0: 40, bx1: 146, by: -50, barch: 9, bth: 11, my: 182, mw: 0.9, lu: 15, ll: 21, chin: 274, lash: 0.75,
  face: sym([[0, -290], [110, -275], [176, -210], [195, -112], [194, -14], [187, 66], [171, 136], [142, 196], [95, 242], [42, 266], [0, 272]]) };

/* ================================= HEAD (front) ================================= */
function buildHead(parent, U, cfg) {
  const T = cfg.teen ? TEEN : ADULT, S = SKINS[cfg.skin || 'A'];
  const g = svgEl(parent, 'g'); const defs = svgEl(g, 'defs'); blurs(defs, U);
  const rim = cfg.rim !== false ? rimFilter(defs, U + 'rim', cfg.rimDx || 7, cfg.rimDy || 2.5, 1.8) : null;
  const coolS = hexMix(S.s, '#4f6a62', 0.22), coolD = hexMix(S.d, '#2e4440', 0.25);
  lg(defs, U + 'sk', -205, -30, 205, 30, [[0, hexMix(S.l, '#ffe2b8', 0.2)], [0.2, S.l], [0.38, hexMix(S.l, S.m, 0.5)], [0.5, S.m], [0.55, hexMix(S.m, S.s, 0.12)],
    [0.6, hexMix(S.m, coolS, 0.4)], [0.65, hexMix(S.m, coolS, 0.75)], [0.7, coolS], [0.85, hexMix(coolS, coolD, 0.5)], [1, coolD]]);
  lg(defs, U + 'amb', -80, 0, 240, 0, [[0, TEAL, 0], [0.4, TEAL, 0], [0.6, TEAL, 0.06], [0.8, TEAL, 0.14], [1, TEAL, 0.24]]);
  lg(defs, U + 'neck', -60, 180, 60, 440, [[0, S.d], [0.5, S.s], [1, hexMix(S.m, S.s, 0.55)]]);
  lg(defs, U + 'lipU', -70, 0, 70, 0, [[0, hexMix(S.lip, S.lipS, 0.15)], [0.6, hexMix(S.lip, S.lipS, 0.5)], [1, S.lipS]]);
  lg(defs, U + 'lipL', -70, 0, 70, 0, [[0, hexMix(S.lip, S.l, 0.12)], [0.55, S.lip], [1, hexMix(S.lip, S.lipS, 0.7)]]);
  lg(defs, U + 'brow', -150, 0, 150, 0, [[0, hexMix(S.brow, '#7a5a44', 0.35)], [0.5, S.brow], [1, hexMix(S.brow, '#000000', 0.3)]]);
  rg(defs, U + 'scl', 0.42, 0.45, 0.65, [[0, '#F1ECE4'], [0.7, '#DCD2C8'], [1, '#B9ABA2']], true);
  const irisC = cfg.iris || ['#8C7B50', '#5A4E30', '#2C271B'];
  rg(defs, U + 'iris', 0.5, 0.5, 0.5, [[0, irisC[0]], [0.55, irisC[1]], [0.92, irisC[2]], [1, '#1a140f']], true);
  const clip = svgEl(defs, 'clipPath', { id: U + 'fc' }); svgEl(clip, 'path', { d: smooth(T.face, true) });
  const root = svgEl(g, 'g', rim ? { filter: `url(#${U}rim)` } : {});
  const hb = svgEl(root, 'g');                       // hair behind
  svgEl(root, 'path', { d: smooth([[-80, 170], [-86, 300], [-102, 445], [102, 445], [86, 300], [80, 170]], true), fill: `url(#${U}neck)` });
  { const nc = svgEl(defs, 'clipPath', { id: U + 'nc' }); svgEl(nc, 'path', { d: smooth([[-80, 170], [-86, 300], [-102, 445], [102, 445], [86, 300], [80, 170]], true) });
    svgEl(svgEl(root, 'g', { 'clip-path': `url(#${U}nc)` }), 'ellipse', { cx: 25, cy: 285, rx: 110, ry: 46, fill: S.d, opacity: 0.5, filter: `url(#${U}b14)` }); }
  const earG = svgEl(root, 'g');
  for (const s of [-1, 1]) {
    svgEl(earG, 'ellipse', { cx: s * 196, cy: 42, rx: 22, ry: 50, fill: s < 0 ? S.m : S.s });
    svgEl(earG, 'path', { d: `M${s * 192} 12 Q${s * 210} 40 ${s * 196} 80`, stroke: S.d, 'stroke-width': 5, fill: 'none', opacity: 0.4, filter: `url(#${U}b2)` });
  }
  svgEl(root, 'path', { d: smooth(T.face, true), fill: `url(#${U}sk)` });
  // ---- shading, clipped to the face
  const shC = svgEl(root, 'g', { 'clip-path': `url(#${U}fc)` });
  svgEl(shC, 'path', { d: smooth(T.face, true), fill: 'none', stroke: S.d, 'stroke-width': 46, opacity: 0.28, filter: `url(#${U}b14)` });
  svgEl(shC, 'rect', { x: -300, y: -400, width: 600, height: 800, fill: `url(#${U}amb)`, style: 'mix-blend-mode:multiply' });
  const FS = svgEl(shC, 'g');                         // feature-following shading
  const b14 = svgEl(FS, 'g', { filter: `url(#${U}b14)` });
  const E = (p, cx, cy, rx, ry, fill, op) => svgEl(p, 'ellipse', { cx, cy, rx, ry, fill, opacity: op });
  E(b14, -T.ex, T.ey - 8, 70, 40, S.d, 0.2); E(b14, T.ex, T.ey - 8, 70, 40, S.d, 0.34);
  E(svgEl(FS, 'g', { filter: `url(#${U}b24)` }), -95, -150, 120, 90, S.l, 0.38); E(b14, -120, 52, 52, 36, S.l, 0.4); E(b14, 150, 85, 58, 95, S.d, 0.22);
  const blushL = E(b14, -112, 102, 50, 30, S.blush, 0.2), blushR = E(b14, 112, 102, 48, 30, S.blush, 0.15);
  E(b14, -16, T.chin - 34, 40, 20, S.l, 0.35);
  E(b14, -128, 128, 34, 46, S.s, cfg.teen ? 0.06 : 0.16); E(b14, 132, 128, 36, 50, S.d, cfg.teen ? 0.1 : 0.25);
  E(b14, 120, 225, 60, 40, S.d, 0.25); E(b14, -170, -60, 30, 80, S.s, 0.12);
  const sock = E(b14, 0, -40, 60, 22, S.d, 0);       // brow-pinch shadow (stern)
  const b8 = svgEl(FS, 'g', { filter: `url(#${U}b8)` });
  const nsc = cfg.teen ? 0.85 : 1;
  const uLip = E(b8, 6, T.my + 36, 44, 10, S.d, 0.38);
  const fold = svgEl(b8, 'g', { stroke: S.d, 'stroke-width': 6, fill: 'none', 'stroke-linecap': 'round' });
  svgEl(fold, 'path', { d: smooth([[-38, 114], [-60, 150], [-76, 205]]), opacity: 0.6 }); svgEl(fold, 'path', { d: smooth([[38, 114], [60, 150], [76, 205]]) });
  const frown = svgEl(b8, 'g', { stroke: S.d, 'stroke-width': 5, fill: 'none', 'stroke-linecap': 'round' });
  svgEl(frown, 'path', { d: 'M-15 -64 Q-9 -46 -11 -26' }); svgEl(frown, 'path', { d: 'M15 -64 Q9 -46 11 -26' });
  const marion = svgEl(b8, 'g', { stroke: S.d, 'stroke-width': 5, fill: 'none', 'stroke-linecap': 'round' });
  const mar = [svgEl(marion, 'path'), svgEl(marion, 'path')];
  const b4 = svgEl(FS, 'g', { filter: `url(#${U}b4)` });
  // nose from planes: lit side plane, shadow side plane, bridge, tip ball, underside, wings; cast shadow; philtrum
  const ny = cfg.teen ? 11 : 0, nx = v => v * nsc, NY = v => v * nsc + ny;
  const pp = pts => smooth(pts.map(([x, y]) => [nx(x), NY(y)]), true);
  svgEl(b4, 'path', { d: pp([[-8, -40], [-20, 30], [-36, 96], [-30, 112], [-12, 50]]), fill: hexMix(S.m, S.s, 0.25), opacity: 0.45 });
  svgEl(b4, 'path', { d: pp([[9, -42], [24, -42], [32, 40], [46, 98], [40, 120], [18, 114], [13, 40]]), fill: hexMix(S.s, '#4f6a62', 0.15), opacity: 0.6 });
  const nCast = svgEl(b4, 'path', { d: pp([[8, 124], [40, 122], [58, 132], [44, 146], [14, 140]]), fill: S.d, opacity: 0.5 });
  const b2s = svgEl(FS, 'g', { filter: `url(#${U}b2)` });
  svgEl(b2s, 'path', { d: pp([[-7, -36], [1, -36], [0, 70], [-9, 70]]), fill: S.l, opacity: 0.7 });
  E(b2s, nx(-2), NY(104), nx(16), nx(14), hexMix(S.m, S.l, 0.5), 0.55); E(b2s, nx(-8), NY(98), nx(6), nx(5), '#fff3e4', 0.55);
  E(b2s, nx(2), NY(120), nx(17), nx(5), S.d, 0.4);
  E(b2s, nx(-30), NY(112), nx(12), nx(10), S.m, 0.45); E(b2s, nx(31), NY(112), nx(12), nx(10), S.s, 0.55);
  // philtrum: lit left ridge, shaded right ridge, soft groove
  svgEl(b2s, 'path', { d: `M${nx(-8)} ${NY(128)} L-12 ${T.my - 16}`, stroke: S.l, 'stroke-width': 4, opacity: 0.45 });
  svgEl(b2s, 'path', { d: `M${nx(9)} ${NY(128)} L13 ${T.my - 16}`, stroke: S.s, 'stroke-width': 4, opacity: 0.4 });
  E(b2s, 2, (NY(128) + T.my - 16) / 2, 6, 14, S.s, 0.18);
  // brows cast a soft shadow onto the upper lids (updated in set)
  const browSh = [svgEl(b2s, 'path', { fill: S.d, opacity: 0.3, transform: 'translate(7 14)' }), svgEl(b2s, 'path', { fill: S.d, opacity: 0.42, transform: 'translate(7 14)' })];
  const alar = svgEl(b2s, 'g', { stroke: S.d, 'stroke-width': 4, fill: 'none' });
  const alarP = [svgEl(alar, 'path', { opacity: 0.3 }), svgEl(alar, 'path', { opacity: 0.55 })];
  const shGl = svgEl(FS, 'g', { filter: `url(#${U}b4)`, opacity: cfg.glasses ? 0.25 : 0, transform: 'translate(6 11)' });
  // ---- features
  const FG = svgEl(root, 'g');
  const nosG = svgEl(FG, 'g', { filter: `url(#${U}b4)` });
  const nos = [svgEl(nosG, 'ellipse', { fill: '#5a3028', opacity: 0.45 }), svgEl(nosG, 'ellipse', { fill: '#3a1d19', opacity: 0.6 })];
  const eyes = [-1, 1].map(s => {
    const eg = svgEl(FG, 'g');
    const cp = svgEl(defs, 'clipPath', { id: U + 'ec' + s }); const cpp = svgEl(cp, 'path');
    const crease = svgEl(eg, 'path', { fill: 'none', stroke: S.d, 'stroke-width': 3.5, opacity: 0.5, filter: `url(#${U}b2)` });
    const bag = svgEl(eg, 'path', { fill: 'none', stroke: S.d, 'stroke-width': 4, opacity: cfg.teen ? 0.08 : 0.22, filter: `url(#${U}b4)` });
    const sc = svgEl(eg, 'path', { fill: `url(#${U}scl)`, opacity: s > 0 ? 0.9 : 1 });
    const ig = svgEl(eg, 'g', { 'clip-path': `url(#${U}ec${s})` });
    const iris = svgEl(ig, 'circle', { r: T.ir, fill: `url(#${U}iris)` });
    const pup = svgEl(ig, 'circle', { r: T.ir * 0.4, fill: '#0f0b09' });
    const lidSh = svgEl(ig, 'path', { fill: 'none', stroke: '#3b2420', 'stroke-width': 10, opacity: 0.5, filter: `url(#${U}b2)` });
    const cl = svgEl(ig, 'circle', { r: T.ir * 0.2, fill: '#fff', opacity: 0.9 });
    const cl2 = svgEl(ig, 'rect', { width: T.ir * 0.5, height: T.ir * 0.7, fill: '#fff', opacity: 0.18, filter: `url(#${U}b1)` });
    const lower = svgEl(eg, 'path', { fill: 'none', stroke: S.s, 'stroke-width': 2.4, opacity: 0.45, filter: `url(#${U}b1)` });
    const lash = svgEl(eg, 'path', { fill: cfg.teen ? '#2a1c17' : '#1f1411' });
    return { s, cpp, crease, bag, sc, iris, pup, lidSh, cl, cl2, lower, lash };
  });
  const brows = [-1, 1].map(s => ({ soft: svgEl(FG, 'path', { fill: S.brow, opacity: 0.35, filter: `url(#${U}b4)` }),
    main: svgEl(FG, 'path', { fill: `url(#${U}brow)`, filter: `url(#${U}b1)` }) }));
  const mG = svgEl(FG, 'g');
  const mIn = svgEl(mG, 'path', { fill: '#2a1210' });
  const teeth = svgEl(mG, 'path', { fill: '#d6cbbb', opacity: 0.85, filter: `url(#${U}b1)` });
  const mUp = svgEl(mG, 'path', { fill: `url(#${U}lipU)`, filter: `url(#${U}b1)` });
  const mLo = svgEl(mG, 'path', { fill: `url(#${U}lipL)`, filter: `url(#${U}b1)` });
  const mLine = svgEl(mG, 'path', { fill: 'none', stroke: '#3a1915', 'stroke-width': 2.6, 'stroke-linecap': 'round', filter: `url(#${U}b1)` });
  const mHi = svgEl(mG, 'ellipse', { fill: '#fff', opacity: 0.22, filter: `url(#${U}b2)` });
  const mCor = [svgEl(mG, 'circle', { r: 5, fill: S.d, opacity: 0.45, filter: `url(#${U}b2)` }), svgEl(mG, 'circle', { r: 5, fill: S.d, opacity: 0.5, filter: `url(#${U}b2)` })];
  // ---- hair shadow on face, hair front, glasses
  const hsh = svgEl(root, 'g', { 'clip-path': `url(#${U}fc)` });
  const hshG = svgEl(hsh, 'g', { filter: `url(#${U}b14)`, opacity: 0.5, transform: 'translate(10 14)' });
  const hf = svgEl(root, 'g');
  let gl = null;
  if (cfg.glasses) gl = buildGlasses(root, FG, shGl, U, defs, T);
  const hair = HAIR_FRONT[cfg.hair || 'bob'](hb, hf, hshG, U, defs, cfg, S);
  if (gl) root.appendChild(gl.front);               // frames over the fringe

  function set(L) {
    const tx = (L.turn || 0) * 30, pitch = L.pitch || 0;
    const ft = `translate(${F(tx)} ${F(-pitch * 8)})`;
    FG.setAttribute('transform', ft); FS.setAttribute('transform', ft);
    if (gl) gl.g.setAttribute('transform', ft), gl.front.setAttribute('transform', ft), shGl.setAttribute('transform', `translate(${F(6 + tx)} ${F(11 - pitch * 8)})`);
    if (hair.set) hair.set(L);
    g.setAttribute('transform', `rotate(${F(L.tilt || 0)} 0 260)`);
    earG.setAttribute('transform', `translate(${F(-tx * 0.4)} 0)`);
    // eyes
    const gz = L.gaze || [0, 0];
    eyes.forEach((e, i) => {
      const s = e.s, o = L.lidU[i], lo = L.lidL[i];
      const xi = s * (T.ex - T.ew / 2), xo = s * (T.ex + T.ew / 2), yi = T.ey + 3, yo = T.ey - 2;
      const N = 9, up = [], dn = [], cr = [], bg = [], lsh = [];
      const bp = Math.max(0, L.brows[i].inY) * 0.5;
      for (let j = 0; j <= N; j++) {
        const u = j / N, x = mix(xi, xo, u), b = mix(yi, yo, u);
        const shU = Math.sin(Math.PI * Math.pow(u, 0.85)), shL = Math.sin(Math.PI * Math.pow(u, 1.15));
        const closed = b + T.eh * 0.3 * shL;
        const yU = mix(closed, b - T.eh * 0.95 * shU, o);
        const yL = Math.max(yU, mix(closed, b + T.eh * 0.55 * lo * shL, Math.min(1, o * 1.6)));
        up.push([x, yU]); dn.push([x, yL]);
        cr.push([x + s * 2, Math.min(yU - 4, b - T.eh * (0.95 + 0.85 * Math.min(o, 1.2)) * shU + bp * (1 - u * 0.6))]);
        bg.push([x - s * 4, b + T.eh * 1.35 * shL + 2]);
        lsh.push([x, yU - (1.2 + 4.5 * Math.pow(u, 1.5)) * T.lash]);
      }
      const flick = [xo + s * 9 * T.lash, yo - 6 * T.lash];
      const shape = join(up, dn);
      e.cpp.setAttribute('d', shape); e.sc.setAttribute('d', shape);
      e.crease.setAttribute('d', smooth(cr.slice(1, -1)));
      e.bag.setAttribute('d', smooth(bg.slice(2, -1)));
      e.lower.setAttribute('d', smooth(dn.slice(1).map(p => [p[0], p[1] + 1.5])));
      e.lidSh.setAttribute('d', smooth(up));
      e.lash.setAttribute('d', smooth(up) + 'L' + P2(flick) + 'L' + smooth(lsh.slice().reverse()).slice(1) + 'Z');
      const ix = s * T.ex + gz[0] * T.ew * 0.2 + tx * 0, iy = T.ey + gz[1] * T.eh * 0.45 - 1;
      e.iris.setAttribute('cx', F(ix)); e.iris.setAttribute('cy', F(iy));
      e.pup.setAttribute('cx', F(ix)); e.pup.setAttribute('cy', F(iy));
      e.pup.setAttribute('r', F(T.ir * (0.38 + 0.05 * (L.pupil || 0))));
      e.cl.setAttribute('cx', F(ix - T.ir * 0.36)); e.cl.setAttribute('cy', F(iy - T.ir * 0.38));
      e.cl2.setAttribute('x', F(ix + T.ir * 0.1)); e.cl2.setAttribute('y', F(iy + T.ir * 0.05));
    });
    // brows
    brows.forEach((b, i) => {
      const s = i ? 1 : -1, B = L.brows[i], N = 8, top = [], bot = [];
      for (let j = 0; j <= N; j++) {
        const u = j / N;
        const x = s * (mix(T.bx0, T.bx1, u) - B.inX * (1 - u));
        const y = T.by - T.barch * Math.sin(Math.PI * Math.pow(u, 0.72)) + mix(B.inY, B.outY, u) - B.arch * Math.sin(Math.PI * u) + (u > 0.8 ? (u - 0.8) * 20 : 0);
        const th = T.bth * (1.05 - 0.8 * Math.pow(u, 1.4)) * (u < 0.08 ? 0.75 + u * 3 : 1);
        top.push([x, y - th * 0.6]); bot.push([x, y + th * 0.4]);
      }
      const d = join(top, bot); b.main.setAttribute('d', d); b.soft.setAttribute('d', d); browSh[i].setAttribute('d', d);
    });
    // nose
    const nf = 1 + 0.35 * (L.nostril || 0) + 0.4 * pitch, nsY = (cfg.teen ? 132 : 121);
    nos.forEach((n, i) => { const s = i ? 1 : -1; n.setAttribute('cx', F(s * 19 * (1 + 0.1 * (L.nostril || 0)))); n.setAttribute('cy', nsY);
      n.setAttribute('rx', F(9 * nsc * nf)); n.setAttribute('ry', F(4.8 * nsc * (1 + 0.6 * pitch + 0.15 * (L.nostril || 0)))); });
    alarP.forEach((p, i) => { const s = i ? 1 : -1, w = 38 * nsc * (1 + 0.12 * (L.nostril || 0));
      p.setAttribute('d', `M${F(s * w)} ${nsY - 26} Q${F(s * (w + 9))} ${nsY - 2} ${F(s * (w - 9))} ${nsY + 6}`); });
    nCast.setAttribute('opacity', F(0.5 * (1 - 0.6 * pitch)));
    fold.setAttribute('opacity', F(clamp((L.fold || 0) * 0.55)));
    frown.setAttribute('opacity', F(clamp((L.frown || 0) * 0.6)));
    sock.setAttribute('opacity', F(clamp((L.frown || 0) * 0.25)));
    // mouth
    const m = L.mouth, W = 62 * T.mw * m.width, y0 = T.my;
    const gap = 46 * m.open, gu = gap * 0.28, gl2 = gap * 0.72;
    const uT = T.lu * (1 - 0.55 * m.press) * (1 + 0.3 * m.round), lT = T.ll * (1 - 0.5 * m.press) * (1 + 0.25 * m.round);
    const cyL = y0 + m.cL, cyR = y0 + m.cR, midY = y0 + 2 - (m.cL + m.cR) * 0.12 + gl2 * 0.0;
    const ex = mix(2.4, 1.6, m.round), N = 12;
    const UI = [], LI = [], UO = [], LO = [];
    for (let j = 0; j <= N; j++) {
      const x = mix(-W, W, j / N), a = Math.abs(x) / W;
      const base = x < 0 ? mix(midY, cyL, a * a) : mix(midY, cyR, a * a);
      const pr = 1 - Math.pow(a, ex);
      const ui = base - gu * pr, li = base + gl2 * pr;
      const cup = 1 - 0.16 * Math.exp(-Math.pow(x / (0.11 * W), 2)) + 0.07 * Math.exp(-Math.pow((a - 0.24) / 0.12, 2));
      UI.push([x, ui]); LI.push([x, li]);
      UO.push([x, ui - uT * (0.12 + 0.88 * Math.pow(1 - a * a, 0.8)) * cup]);
      LO.push([x, li + lT * (0.1 + 0.9 * Math.pow(1 - Math.pow(a, 1.8), 0.9))]);
    }
    mUp.setAttribute('d', join(UO, UI)); mLo.setAttribute('d', join(LI, LO));
    mIn.setAttribute('d', gap > 0.5 ? join(UI, LI) : 'M0 0');
    const th = 11 * (m.teeth || 0) * clamp(gap / 12);
    teeth.setAttribute('d', gap > 0.5 && th > 0.5 ? join(UI.slice(2, -2), UI.slice(2, -2).map(p => [p[0], p[1] + th])) : 'M0 0');
    teeth.setAttribute('clip-path', '');
    mLine.setAttribute('d', smooth(UI)); mLine.setAttribute('opacity', F(0.9 - 0.5 * clamp(gap / 10)));
    const lc = LI[6][1] + lT * 0.45;
    mHi.setAttribute('cx', F(-W * 0.28)); mHi.setAttribute('cy', F(lc)); mHi.setAttribute('rx', F(W * 0.26)); mHi.setAttribute('ry', 3.5);
    mCor[0].setAttribute('cx', F(-W - 2)); mCor[0].setAttribute('cy', F(cyL)); mCor[1].setAttribute('cx', F(W + 2)); mCor[1].setAttribute('cy', F(cyR));
    uLip.setAttribute('cy', F(LO[6][1] + 10));
    const md = clamp((m.cL + m.cR) / 20);
    mar[0].setAttribute('d', `M${F(-W - 6)} ${F(cyL + 4)} Q${F(-W - 14)} ${F(cyL + 24)} ${F(-W - 10)} ${F(cyL + 48)}`);
    mar[1].setAttribute('d', `M${F(W + 6)} ${F(cyR + 4)} Q${F(W + 14)} ${F(cyR + 24)} ${F(W + 10)} ${F(cyR + 48)}`);
    marion.setAttribute('opacity', F(md * 0.4));
    if (gl) gl.set(L.glint || 0);
  }
  return { g, set, rim };
}

function buildGlasses(root, FG, shG, U, defs, T) {
  const g = svgEl(root, 'g'), front = svgEl(root, 'g');
  lg(defs, U + 'lens', -150, -40, 150, 40, [[0, '#ffffff', 0.10], [0.5, '#cfe2de', 0.04], [1, '#9fc0ba', 0.08]]);
  const lens = s => { const x0 = s < 0 ? -152 : 28, x1 = s < 0 ? -28 : 152, y0 = -40, y1 = 30, r = 11;
    return `M${x0 + r} ${y0 - 1}L${x1 - r} ${y0 - 1}Q${x1} ${y0} ${x1 + s * 0 + (s < 0 ? 0 : 0)} ${y0 + r}L${x1 - (s < 0 ? 2 : 2)} ${y1 - r}Q${x1 - 3} ${y1} ${x1 - r - 3} ${y1}L${x0 + r + 3} ${y1}Q${x0 + 3} ${y1} ${x0 + 2} ${y1 - r}L${x0} ${y0 + r}Q${x0} ${y0} ${x0 + r} ${y0 - 1}Z`; };
  for (const s of [-1, 1]) svgEl(g, 'path', { d: `M${s * 150} -28 L${s * 197} -22`, stroke: '#2a211e', 'stroke-width': 5, 'stroke-linecap': 'round' });
  for (const s of [-1, 1]) svgEl(shG, 'path', { d: lens(s), fill: 'none', stroke: '#2a1a14', 'stroke-width': 6 });
  const cp = svgEl(defs, 'clipPath', { id: U + 'lc' }); for (const s of [-1, 1]) svgEl(cp, 'path', { d: lens(s) });
  for (const s of [-1, 1]) svgEl(front, 'path', { d: lens(s), fill: `url(#${U}lens)` });
  const refl = svgEl(front, 'g', { 'clip-path': `url(#${U}lc)` });
  for (const s of [-1, 1]) svgEl(refl, 'path', { d: `M${s * 90 - 46} -44 L${s * 90 - 22} -44 L${s * 90 - 52} 34 L${s * 90 - 76} 34Z`, fill: '#ffffff', opacity: s < 0 ? 0.13 : 0.07 });
  const glint = svgEl(refl, 'g');
  svgEl(glint, 'path', { d: 'M-118 -46 L-84 -46 L-128 36 L-162 36Z', fill: '#ffffff', opacity: 0.85 });
  svgEl(glint, 'path', { d: 'M-72 -46 L-62 -46 L-104 36 L-114 36Z', fill: '#ffffff', opacity: 0.6 });
  const bloom = svgEl(front, 'circle', { cx: -136, cy: -34, r: 30, fill: '#FFF4D8', filter: `url(#${U}b8)` });
  for (const s of [-1, 1]) {
    svgEl(front, 'path', { d: lens(s), fill: 'none', stroke: '#2b211d', 'stroke-width': 5 });
    const x0 = s < 0 ? -152 : 28, x1 = s < 0 ? -28 : 152;
    svgEl(front, 'path', { d: `M${x0 + 6} -41.5 L${x1 - 8} -41.5`, stroke: '#1c1512', 'stroke-width': 4.5, 'stroke-linecap': 'round' });
    svgEl(front, 'path', { d: `M${x0 + 2} 20 L${x0 + 1} -28 Q${x0 + 2} -40 ${x0 + 14} -42 L${x1 - 14} -42`, stroke: '#cdb99d', 'stroke-width': 1.6, fill: 'none', opacity: s < 0 ? 0.65 : 0.3 });
  }
  svgEl(front, 'path', { d: 'M-28 -20 Q0 -32 28 -20', stroke: '#2b211d', 'stroke-width': 4.5, fill: 'none' });
  return { g, front, set(k) { glint.setAttribute('opacity', F(clamp(k))); bloom.setAttribute('opacity', F(clamp(k) * 0.9)); bloom.setAttribute('r', F(14 + 26 * k)); } };
}

/* ---------- hair (front view). each returns {set?}. hb = behind face, hf = over face, hsh = cast shadow group ---------- */
function strands(parent, inE, outE, n, cols, seed, w = 2) {
  const r = rng(seed);
  for (let i = 0; i < n; i++) {
    const k = (i + 0.5) / n + (r() - 0.5) * 0.04; const pts = mixP(inE, outE, clamp(k)).map(([x, y]) => [x + (r() - 0.5) * 3, y]);
    const c = cols[i % cols.length];
    svgEl(parent, 'path', { d: smooth(pts), fill: 'none', stroke: c[0], 'stroke-width': w * (0.6 + r() * 0.9), opacity: c[1] * (0.6 + 0.6 * r()), 'stroke-linecap': 'round' });
  }
}
function hairGrad(defs, U, base, lit, dark) {
  lg(defs, U + 'hg', -260, -80, 260, 80, [[0, lit], [0.33, base], [0.68, hexMix(base, dark, 0.6)], [1, dark]]);
  lg(defs, U + 'hov', -260, 0, 260, 0, [[0, SUN, 0.1], [0.42, '#ffffff', 0], [0.7, TEAL, 0.12], [1, TEAL, 0.28]]);
  return `url(#${U}hg)`;
}
const HAIR_FRONT = {
  bob(hb, hf, hsh, U, defs, cfg) {
    const fill = hairGrad(defs, U, '#2c201a', '#3e2e24', '#120d0b');
    lg(defs, U + 'hb', -260, 0, 260, 0, [[0, '#33251e'], [1, '#120d0b']]);
    svgEl(hb, 'path', { d: smooth([[-236, 230], [-256, 90], [-256, -60], [-226, -212], [-130, -330], [0, -350], [140, -318], [236, -202], [254, -40], [252, 120], [232, 236], [150, 242], [60, 236], [-60, 236], [-150, 242]], true), fill: `url(#${U}hb)` });
    const inL = [[52, -284], [-18, -222], [-96, -166], [-154, -104], [-186, -36], [-198, 30], [-196, 100], [-204, 170], [-226, 226]];
    const outL = [[46, -336], [-36, -346], [-130, -322], [-210, -250], [-248, -140], [-258, -20], [-257, 90], [-254, 168], [-238, 230]];
    const inR = [[58, -284], [110, -240], [156, -190], [186, -124], [196, -44], [196, 40], [192, 128], [199, 188], [218, 230]];
    const outR = [[60, -336], [142, -312], [202, -246], [240, -150], [252, -40], [252, 72], [248, 160], [240, 214], [228, 234]];
    for (const [a, b] of [[inL, outL], [inR, outR]]) svgEl(hsh, 'path', { d: join(a, b), fill: '#1a0f0a' });
    const panels = [[inL, outL, 3], [inR, outR, 7]];
    for (const [a, b, sd] of panels) {
      const d = join(a, b); svgEl(hf, 'path', { d, fill });
      const cid = U + 'hp' + sd; const cp = svgEl(defs, 'clipPath', { id: cid }); svgEl(cp, 'path', { d });
      const sg = svgEl(hf, 'g', { 'clip-path': `url(#${cid})` });
      const ext = (e, k) => e.map(([x, y], i) => [x, y + (i === e.length - 1 ? 8 : 0)]);
      // matte masses: soft lighter clump crowns, dark grooves between clumps, a few strand groups
      const A = ext(a), B = ext(b);
      for (const k of [0.16, 0.45, 0.74]) svgEl(sg, 'path', { d: smooth(mixP(A, B, k)), stroke: sd === 3 ? '#4a372b' : '#2b221d', 'stroke-width': 16, fill: 'none', opacity: 0.3, filter: `url(#${U}b8)` });
      for (const k of [0.31, 0.6, 0.88]) svgEl(sg, 'path', { d: smooth(mixP(A, B, k)), stroke: '#0c0807', 'stroke-width': 5, fill: 'none', opacity: 0.4, filter: `url(#${U}b2)` });
      strands(sg, mixP(A, B, 0.05), mixP(A, B, 0.35), 4, [['#120c09', 0.3]], sd * 101, 1.2);
      strands(sg, mixP(A, B, 0.5), mixP(A, B, 0.8), 4, [['#120c09', 0.3]], sd * 103, 1.2);
      if (sd === 7) {
        // grey streak over her left temple: one matte lock
        const s1 = mixP(a, b, 0.3).slice(0, 7), s2 = mixP(a, b, 0.54).slice(0, 7);
        svgEl(sg, 'path', { d: join(s1, s2), fill: '#8C857C', opacity: 0.9, filter: `url(#${U}b1)` });
        svgEl(sg, 'path', { d: smooth(mixP(s1, s2, 0.55)), stroke: '#5e5851', 'stroke-width': 3, fill: 'none', opacity: 0.45, filter: `url(#${U}b2)` });
        svgEl(sg, 'path', { d: smooth(s2), stroke: '#0c0807', 'stroke-width': 6, fill: 'none', opacity: 0.35, filter: `url(#${U}b2)` });
      }
      svgEl(sg, 'path', { d, fill: `url(#${U}hov)` });
    }
    // side-swept fringe: lowers the hairline over her right brow side (frame left)
    const fIn = [[72, -292], [30, -238], [-30, -200], [-100, -174], [-160, -142], [-194, -92], [-200, -40]];
    const fOut = [[72, -334], [8, -338], [-84, -322], [-164, -276], [-210, -206], [-222, -120], [-214, -40]];
    const fd = join(fIn, fOut);
    svgEl(hsh, 'path', { d: fd, fill: '#1a0f0a' });
    svgEl(hf, 'path', { d: fd, fill });
    const fcp = svgEl(defs, 'clipPath', { id: U + 'hpf' }); svgEl(fcp, 'path', { d: fd });
    const fg = svgEl(hf, 'g', { 'clip-path': `url(#${U}hpf)` });
    for (const k of [0.2, 0.55]) svgEl(fg, 'path', { d: smooth(mixP(fIn, fOut, k)), stroke: '#4a372b', 'stroke-width': 14, fill: 'none', opacity: 0.32, filter: `url(#${U}b8)` });
    for (const k of [0.38, 0.74]) svgEl(fg, 'path', { d: smooth(mixP(fIn, fOut, k)), stroke: '#0c0807', 'stroke-width': 5, fill: 'none', opacity: 0.4, filter: `url(#${U}b2)` });
    strands(fg, mixP(fIn, fOut, 0.08), mixP(fIn, fOut, 0.5), 4, [['#120c09', 0.3]], 977, 1.2);
    svgEl(fg, 'path', { d: smooth(fIn), stroke: '#0c0807', 'stroke-width': 6, fill: 'none', opacity: 0.35, filter: `url(#${U}b2)` });
    svgEl(fg, 'path', { d: fd, fill: `url(#${U}hov)` });
    return {};
  },
};
// teen hair (front): simple caps with shading overlay
function teenHairFront(style, col) {
  return function (hb, hf, hsh, U, defs, cfg) {
    const dark = hexMix(col, '#000000', 0.55), lit = hexMix(col, '#e8c9a0', 0.25);
    const fill = hairGrad(defs, U, col, lit, dark);
    rg(defs, U + 'curl', 0.36, 0.32, 0.75, [[0, '#ffffff', 0.14], [0.55, '#ffffff', 0], [1, '#000000', 0.22]], true);
    const shape = (p, d, sd, nstr) => {
      svgEl(p, 'path', { d, fill });
      if (nstr) { const cid = U + 'tc' + sd; const cp = svgEl(defs, 'clipPath', { id: cid }); svgEl(cp, 'path', { d });
        const sg = svgEl(p, 'g', { 'clip-path': `url(#${cid})` }); nstr(sg); svgEl(sg, 'path', { d, fill: `url(#${U}hov)` }); }
      else svgEl(p, 'path', { d, fill: `url(#${U}hov)` });
    };
    const curl = (p, cx, cy, r) => { svgEl(p, 'circle', { cx, cy, r, fill }); svgEl(p, 'circle', { cx, cy, r, fill: `url(#${U}curl)` }); };
    const outC = [[-197, 30], [-205, -120], [-160, -256], [-60, -306], [60, -306], [160, -256], [205, -120], [197, 30]];
    const inC = [[-183, 30], [-184, -100], [-146, -200], [-70, -246], [0, -254], [70, -246], [146, -200], [184, -100], [183, 30]];
    const flowStr = (sg, a, b, sd) => strands(sg, a, b, 16, [[lit, 0.35], [dark, 0.45]], sd, 2);
    const capStr = (sg) => { for (let i = 0; i < 12; i++) { const x = -170 + i * 31; svgEl(sg, 'path', { d: `M${x * 0.3} -300 Q${x} -250 ${x * 1.08} ${-120 + Math.abs(x) * 0.4}`, stroke: i % 2 ? lit : dark, 'stroke-width': 2, fill: 'none', opacity: 0.35 }); } };
    if (style === 'short') {
      const inS = [[-185, 30], [-184, -80], [-150, -172], [-104, -200], [-64, -184], [-24, -212], [24, -194], [74, -214], [126, -190], [170, -150], [186, -80], [186, 30]];
      const d = join(outC.map(([x, y]) => [x * 1.01, y - 4]), inS.length === outC.length ? inS : inS); // shapes differ in length: fine for join
      shape(hf, smooth(outC.map(([x, y]) => [x * 1.01, y - 4])) + 'L' + smooth(inS.slice().reverse()).slice(1) + 'Z', 1, capStr);
      svgEl(hsh, 'path', { d: smooth(inS) + 'L0 -320Z', fill: '#1a0f0a' });
    } else if (style === 'ponytail' || style === 'bun') {
      if (style === 'ponytail') shape(hb, smooth([[-150, -150], [-232, -10], [-242, 170], [-205, 268], [-182, 160], [-172, 0]], true), 2, sg => strands(sg, [[-150, -150], [-180, 0], [-190, 160], [-200, 260]], [[-160, -140], [-236, 0], [-240, 170], [-205, 266]], 9, [[lit, 0.4], [dark, 0.5]], 5, 2));
      else { curl(hb, 12, -322, 80); for (let i = 0; i < 6; i++) svgEl(hb, 'path', { d: `M${-50 + i * 20} -360 Q${12 + (i - 3) * 6} -300 ${-40 + i * 18} -270`, stroke: i % 2 ? lit : dark, 'stroke-width': 2, fill: 'none', opacity: 0.35 }); }
      shape(hf, join(outC.slice(0, 4).concat([[0, -308]]).concat(outC.slice(4)), outC.map(() => 0).length ? inC.slice(0, 4).concat([[0, -254]]).concat(inC.slice(5)) : inC), 3,
        sg => { for (let i = 0; i < 14; i++) { const x = -180 + i * 26; svgEl(sg, 'path', { d: `M${x} ${-150 + Math.abs(x) * 0.6} Q${x * 0.8} -260 ${(style === 'bun' ? 12 : -60) + x * 0.15} -320`, stroke: i % 2 ? lit : dark, 'stroke-width': 2, fill: 'none', opacity: 0.4 }); } });
      svgEl(hsh, 'path', { d: smooth(inC) + 'L0 -330Z', fill: '#1a0f0a' });
    } else if (style === 'braids') {
      const o2 = [[-201, 70], [-206, -120], [-160, -256], [-60, -306], [0, -308], [60, -306], [160, -256], [206, -120], [201, 70]];
      const i2 = [[-186, 70], [-188, -90], [-150, -192], [-80, -246], [0, -262], [80, -246], [150, -192], [188, -90], [186, 70]];
      shape(hf, join(o2, i2), 4, sg => { flowStr(sg, i2.slice(0, 5).reverse(), o2.slice(0, 5).reverse(), 41); flowStr(sg, i2.slice(4), o2.slice(4), 43); });
      svgEl(hf, 'path', { d: 'M0 -262 L2 -306', stroke: hexMix(col, '#000', 0.7), 'stroke-width': 4 });
      for (const s of [-1, 1]) for (let i = 0; i < 9; i++) {
        const cx = s * (190 - i * 2), cy = 70 + i * 44;
        const e = svgEl(hf, 'ellipse', { cx, cy, rx: 30 - i * 0.8, ry: 30, fill, transform: `rotate(${i % 2 ? 22 : -22} ${cx} ${cy})` });
        svgEl(hf, 'ellipse', { cx, cy, rx: 30 - i * 0.8, ry: 30, fill: `url(#${U}curl)`, transform: `rotate(${i % 2 ? 22 : -22} ${cx} ${cy})` });
      }
      svgEl(hsh, 'path', { d: smooth(i2) + 'L0 -330Z', fill: '#1a0f0a' });
    } else if (style === 'curly') {
      const r = rng(31);
      for (let i = 0; i < 26; i++) { const a = Math.PI * (0.95 + 1.1 * i / 25); curl(hb, Math.cos(a) * 225 + (r() - 0.5) * 20, -70 + Math.sin(a) * 255 + (r() - 0.5) * 20, 48 + r() * 16); }
      for (let i = 0; i < 9; i++) curl(hb, -150 + i * 37, 120 + (i % 2) * 20 - 0, 0.01);
      svgEl(hb, 'path', { d: smooth([[-250, 200], [-260, -80], [-200, -280], [0, -340], [200, -280], [260, -80], [250, 200]], true), fill, opacity: 1 }).parentNode.insertBefore(hb.lastChild, hb.firstChild);
      for (let i = 0; i < 10; i++) { const x = -175 + i * 39; curl(hf, x, -232 + Math.pow(x / 175, 2) * 70 + (i % 2) * 10, 30 + (i % 3) * 5); }
      for (const s of [-1, 1]) for (let i = 0; i < 4; i++) curl(hf, s * (200 + (i % 2) * 14), -120 + i * 60, 30);
      svgEl(hsh, 'path', { d: smooth(inC) + 'L0 -330Z', fill: '#1a0f0a' });
    } else if (style === 'hood') {
      const tc = cfg.top || '#4a5560';
      lg(defs, U + 'hoodg', -280, 0, 280, 0, [[0, hexMix(tc, '#fff2d8', 0.2)], [0.45, tc], [1, hexMix(tc, '#000', 0.5)]]);
      svgEl(hb, 'path', { d: smooth([[-262, 470], [-286, 120], [-262, -150], [-160, -340], [0, -380], [160, -340], [262, -150], [286, 120], [262, 470]], true), fill: `url(#${U}hoodg)` });
      svgEl(hb, 'path', { d: smooth([[-262, 470], [-286, 120], [-262, -150], [-160, -340], [0, -380], [160, -340], [262, -150], [286, 120], [262, 470]], true), fill: `url(#${U}hov)` });
      svgEl(hf, 'path', { d: smooth([[-150, -198], [-60, -240], [40, -246], [140, -206], [158, -170], [80, -196], [10, -188], [-70, -196], [-140, -168]], true), fill });
      const oH = [[-236, 330], [-250, 60], [-232, -160], [-140, -306], [0, -334], [140, -306], [232, -160], [250, 60], [236, 330]];
      const iH = [[-196, 300], [-204, 50], [-192, -150], [-122, -262], [0, -290], [122, -262], [192, -150], [204, 50], [196, 300]];
      svgEl(hf, 'path', { d: join(oH, iH), fill: `url(#${U}hoodg)` });
      svgEl(hf, 'path', { d: smooth(iH), fill: 'none', stroke: hexMix(tc, '#000', 0.6), 'stroke-width': 10, opacity: 0.5, filter: `url(#${U}b4)` });
      svgEl(hsh, 'path', { d: smooth(iH) + 'L0 -400Z', fill: '#0a0807' });
    }
    return {};
  };
}
for (const st of ['short', 'ponytail', 'bun', 'braids', 'curly', 'hood']) HAIR_FRONT[st] = null;
const HAIRCOL = { ponytail: '#7a4e2c', short: '#2a1e18', curly: '#1d1411', hood: '#2a1e18', braids: '#1f1511', bun: '#5c3b23' };

/* ---------- expression -> low-level ---------- */
const VIS = { '': [0, 1, 0, 0, 0], a: [1, 1.02, 0.1, 0, 0.5], e: [0.5, 1.12, 0, 0, 0.9], i: [0.3, 1.16, 0, 0, 1], o: [0.85, 0.64, 1, 0, 0.25], m: [0, 0.96, 0, 1, 0] };
function visemeMouth(v, open, base) {
  const w = typeof v === 'string' ? (v ? { [v]: 1 } : {}) : (v || {});
  let tot = 0; const acc = [0, 0, 0, 0, 0];
  for (const k in w) { if (!VIS[k]) continue; tot += w[k]; VIS[k].forEach((x, i) => acc[i] += x * w[k]); }
  if (tot < 1) VIS[''].forEach((x, i) => acc[i] += x * (1 - tot)); else acc.forEach((x, i) => acc[i] = x / tot);
  const op = acc[0] * (open ?? 1);
  return { open: op, width: base.width * acc[1], round: acc[2], press: Math.max(base.press * (1 - clamp(op * 2)), acc[3]), teeth: acc[4], cL: base.cL * (1 - 0.4 * clamp(op)), cR: base.cR * (1 - 0.4 * clamp(op)) };
}
function teacherLow(p) {
  const ex = p.expr || {}, su = ex.suspicious || 0, st = ex.stern || 0, bl = p.blink || 0;
  const lidU = [(1 - 0.42 * su - 0.22 * st) * (1 - bl), (1 - 0.1 * su - 0.2 * st) * (1 - bl)];
  return {
    brows: [{ inY: 17 * su + 22 * st, inX: 3 * su + 12 * st, arch: -4 * su - 4 * st, outY: 9 * su - 2 * st },
            { inY: -10 * su + 22 * st, inX: 12 * st, arch: 8 * su - 3 * st, outY: -5 * su - 2 * st }],
    lidU, lidL: [1 - 0.5 * su - 0.4 * st, 1 - 0.22 * su - 0.38 * st],
    gaze: p.gaze || [0, 0],
    mouth: visemeMouth(p.viseme || '', p.mouthOpen, { width: 1 - 0.07 * su - 0.05 * st, press: 0.5 * su + 0.45 * st, cL: 3 * su + 14 * st, cR: -3 * su + 13 * st }),
    nostril: 0.9 * st, frown: 0.45 * su + st, fold: 0.35 + 0.55 * st, turn: p.headTurn || 0, tilt: p.headTilt || 0, glint: p.glint || 0, pitch: p.pitch || 0,
  };
}
function pupilLow(p) {
  const ex = p.expr || {}, cu = ex.curious || 0, sh = ex.shocked || 0, sm = ex.smirk || 0, bl = p.blink || 0;
  const mouth = { open: 0.12 * cu + 0.95 * sh, width: (1 - 0.05 * cu - 0.36 * sh + 0.06 * sm), round: sh, press: 0.35 * sm, teeth: 0.2 * cu + 0.15 * sh, cL: 2 * sm - 3 * cu * 0, cR: -11 * sm };
  return {
    brows: [{ inY: -8 * cu - 16 * sh + 3 * sm, inX: 0, arch: 3 * cu + 5 * sh, outY: -3 * cu - 9 * sh + 2 * sm },
            { inY: -5 * cu - 16 * sh - 6 * sm, inX: 0, arch: 4 * cu + 5 * sh + 3 * sm, outY: -5 * cu - 9 * sh - 2 * sm }],
    lidU: [(1 + 0.08 * cu + 0.32 * sh - 0.15 * sm) * (1 - bl), (1 + 0.08 * cu + 0.32 * sh - 0.1 * sm) * (1 - bl)],
    lidL: [1 + 0.1 * sh - 0.3 * sm, 1 + 0.1 * sh - 0.35 * sm], gaze: p.gaze || [0, 0], mouth,
    nostril: 0.2 * sh, frown: 0, fold: 0.1 * sm, turn: p.headTurn || 0, tilt: p.headTilt || 0, glint: 0, pitch: 0, pupil: sh,
  };
}
const TEACHER_HEAD = { skin: 'A', glasses: true, hair: 'bob', iris: ['#7f7a55', '#4e4a30', '#27261a'] };

/* ================================= TEACHER FACE ================================= */
function teacherFace(parent, opts = {}) {
  const U = uid('tf'); const g = svgEl(parent, 'g'); const defs = svgEl(g, 'defs'); blurs(defs, U, [6, 14, 30]);
  lg(defs, U + 'car', -460, 0, 460, 0, [[0, '#4a6e66'], [0.3, '#2F4F4A'], [0.65, '#203836'], [1, '#18292A']]);
  lg(defs, U + 'bl', -200, 0, 200, 0, [[0, '#F2EBDC'], [0.45, '#D9D2C2'], [1, '#9AA095']]);
  lg(defs, U + 'sh', 0, 440, 0, 780, [[0, DARK, 0], [1, DARK, 0.5]]);
  lg(defs, U + 'chest', -120, 0, 120, 0, [[0, '#E9B999'], [0.5, '#C99079'], [1, '#8a6052']]);
  const body = svgEl(g, 'g');
  const blouse = smooth([[-120, 360], [0, 380], [120, 360], [190, 400], [270, 780], [-270, 780], [-190, 400]], true);
  svgEl(body, 'path', { d: blouse, fill: `url(#${U}bl)` });
  svgEl(body, 'path', { d: 'M-104 380 L104 380 L0 560Z', fill: `url(#${U}chest)` });
  svgEl(body, 'path', { d: 'M-100 400 L100 400 L0 560Z', fill: DARK, opacity: 0.3, filter: `url(#${U}b14)` });
  const colL = [[-100, 370], [-124, 398], [-108, 462], [-56, 516], [-4, 566]], colLi = [[-96, 378], [-74, 430], [-36, 500], [-4, 566], [-4, 566]];
  svgEl(body, 'path', { d: 'M-150 410 L-10 590 L10 590 L150 410', stroke: DARK, 'stroke-width': 18, fill: 'none', opacity: 0.25, filter: `url(#${U}b6)` });
  svgEl(body, 'path', { d: join(colL, colLi), fill: '#F1EADB' });
  svgEl(body, 'path', { d: join(mirror(colL), mirror(colLi)), fill: '#A7AC9F' });
  const cL = [[-96, 362], [-205, 400], [-335, 452], [-420, 532], [-458, 650], [-470, 780]], cLi = [[-90, 366], [-170, 440], [-190, 540], [-196, 660], [-200, 780], [-200, 780]];
  const car = [join(cL, cLi), join(mirror(cL), mirror(cLi))];
  for (const d of car) svgEl(body, 'path', { d, fill: `url(#${U}car)` });
  const rib = svgEl(body, 'g', { opacity: 0.2, stroke: '#0c1514', 'stroke-width': 3 });
  for (let i = 0; i < 9; i++) for (const s of [-1, 1]) svgEl(rib, 'path', { d: `M${s * (172 + i * 2.6)} ${452 + i * 36} L${s * (198 + i * 0.6)} ${452 + i * 36}`, fill: 'none' });
  svgEl(body, 'path', { d: smooth([[-180, 420], [-330, 470], [-420, 570]]), stroke: '#86ada3', 'stroke-width': 18, fill: 'none', opacity: 0.35, filter: `url(#${U}b14)` });
  for (const d of car.concat([blouse])) svgEl(body, 'path', { d, fill: `url(#${U}sh)` });
  svgEl(body, 'ellipse', { cx: 30, cy: 380, rx: 160, ry: 46, fill: DARK, opacity: 0.35, filter: `url(#${U}b30)` });  // head shadow on chest
  const head = buildHead(g, U + 'h', Object.assign({}, TEACHER_HEAD, { rim: true, rimDx: 5, rimDy: 1.5 }));
  return { g, head, set(p = {}) { head.set(teacherLow(p)); if (head.rim) head.rim.set(p.light ?? 1); } };
}

/* ================================= TEACHER FULL BODY ================================= */
function teacher(parent, opts = {}) {
  const U = uid('tb'); const g = svgEl(parent, 'g'); const defs = svgEl(g, 'defs'); blurs(defs, U, [1, 2, 4, 6, 12]);
  const rim = rimFilter(defs, U + 'rim', 2, 0.6, 1);
  lg(defs, U + 'car', -130, 0, 130, 0, [[0, '#4d726a'], [0.35, '#2F4F4A'], [0.7, '#203836'], [1, '#18292A']]);
  lg(defs, U + 'bl', -90, 0, 90, 0, [[0, '#F3ECDD'], [0.5, '#DCD5C5'], [1, '#9AA095']]);
  lg(defs, U + 'tr', -110, 0, 110, 0, [[0, '#454b52'], [0.4, '#2b3036'], [1, '#14171a']]);
  lg(defs, U + 'sk', -130, 0, 130, 0, [[0, '#F6CFAE'], [0.45, '#E9B999'], [1, '#9C6E5C']]);
  const sng = lg(defs, U + 'sng', 0, 0, 0, 1, [[0, '#0b0d12', 0], [0.3, '#0b0d12', 0.75], [0.55, '#0b0d12', 1], [1, '#0b0d12', 0.8]]); sng.removeAttribute('gradientUnits');
  lg(defs, U + 'pp', -70, 0, 70, 0, [[0, '#FDFDFB'], [0.6, '#ECEBE4'], [1, '#B9BDB2']]);
  if (opts.shadow !== false) svgEl(g, 'ellipse', { cx: 40, cy: 2, rx: 150, ry: 16, fill: DARK, opacity: 0.5, filter: `url(#${U}b12)` });
  const root = svgEl(g, 'g', { filter: `url(#${U}rim)` });
  const legsG = svgEl(root, 'g');
  const legs = [-1, 1].map(s => ({ s, tr: svgEl(legsG, 'path', { fill: `url(#${U}tr)` }), sh: svgEl(legsG, 'path', { fill: '#2a1d18' }), hi: svgEl(legsG, 'path', { fill: 'none', stroke: '#7a5e50', 'stroke-width': 2, opacity: 0.6 }), sn: svgEl(legsG, 'path', { fill: `url(#${U}sng)` }) }));
  const upper = svgEl(root, 'g');
  const headG = svgEl(upper, 'g');
  const head = buildHead(headG, U + 'h', Object.assign({}, TEACHER_HEAD, { rim: false }));
  // torso
  const torso = svgEl(upper, 'g');
  svgEl(torso, 'path', { d: smooth([[-40, -846], [-100, -810], [-96, -700], [-84, -590], [-94, -470], [94, -470], [84, -590], [96, -700], [100, -810], [40, -846]], true), fill: `url(#${U}bl)` });
  svgEl(torso, 'path', { d: 'M-25 -846 L0 -792 L25 -846Z', fill: `url(#${U}sk)` });
  svgEl(torso, 'path', { d: 'M-27 -848 L-36 -828 L-6 -790 L0 -788Z', fill: '#F4EDDF' }); svgEl(torso, 'path', { d: 'M27 -848 L36 -828 L6 -790 L0 -788Z', fill: '#B4B8AC' });
  const cLo = [[-40, -850], [-100, -818], [-112, -780], [-100, -700], [-88, -590], [-100, -470], [-102, -446]], cLi = [[-30, -850], [-22, -760], [-17, -650], [-21, -550], [-30, -446]];
  svgEl(torso, 'path', { d: join(cLo, cLi.concat([[-31, -446], [-102, -446]]).slice(0, cLi.length)), fill: `url(#${U}car)` });
  svgEl(torso, 'path', { d: join(mirror(cLo), mirror(cLi)), fill: `url(#${U}car)` });
  svgEl(torso, 'path', { d: 'M-100 -456 L-30 -456 M30 -456 L100 -456', stroke: '#0e1a19', 'stroke-width': 12, opacity: 0.35 });
  svgEl(torso, 'path', { d: smooth([[-70, -800], [-96, -720], [-86, -600]]), stroke: '#83aa9f', 'stroke-width': 8, fill: 'none', opacity: 0.35, filter: `url(#${U}b4)` });
  svgEl(torso, 'path', { d: 'M-80 -560 L-40 -560 M40 -560 L80 -560', stroke: '#0e1a19', 'stroke-width': 3, opacity: 0.4 });
  // arms, paper, hands
  const arms = [-1, 1].map(s => ({ s, up: svgEl(upper, 'path', { stroke: `url(#${U}car)`, 'stroke-width': 40, 'stroke-linecap': 'round', fill: 'none' }),
    lo: svgEl(upper, 'path', { stroke: `url(#${U}car)`, 'stroke-width': 33, 'stroke-linecap': 'round', fill: 'none' }),
    cuff: svgEl(upper, 'path', { stroke: '#1b2e2c', 'stroke-width': 34, fill: 'none' }) }));
  const paper = svgEl(upper, 'g');
  svgEl(paper, 'rect', { x: -62, y: -86, width: 124, height: 172, fill: `url(#${U}pp)` });
  for (let i = 0; i < 12; i++) svgEl(paper, 'rect', { x: -48 + (i % 3) * 2, y: -66 + i * 11, width: 92 - (i % 4) * 9, height: 2.2, fill: '#1E2A55', opacity: 0.12 });
  svgEl(paper, 'rect', { x: -62, y: -86, width: 124, height: 172, fill: 'none', stroke: '#ffffff', 'stroke-width': 1.5, opacity: 0.5 });
  const hands = [-1, 1].map(s => svgEl(upper, 'ellipse', { rx: 12, ry: 16, fill: `url(#${U}sk)` }));
  function ik(S, H, L1, L2, s) {
    const dx = H[0] - S[0], dy = H[1] - S[1]; let d = Math.hypot(dx, dy); d = Math.min(d, L1 + L2 - 0.5);
    const a = Math.acos(clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1)), b = Math.atan2(dy, dx);
    const e1 = [S[0] + L1 * Math.cos(b + a), S[1] + L1 * Math.sin(b + a)], e2 = [S[0] + L1 * Math.cos(b - a), S[1] + L1 * Math.sin(b - a)];
    const sc = e => s * e[0] * 0.6 + e[1]; return sc(e1) > sc(e2) ? e1 : e2;
  }
  function set(p = {}) {
    const w = p.walk || 0, step = Math.floor(w), ph = w - step, lead = step % 2 ? 1 : -1;
    const sd = p.stride ?? (w ? 1 : 0), k = Math.sin(Math.PI * ph) * sd;
    // gait phase per leg (two steps = one cycle): 0 swing passing, .25 heel strike in front, .5 stance passing, .75 toe-off behind
    const gp = s => (s === lead ? ph / 2 : 0.5 + ph / 2);
    const leg = s => { const g = gp(s), fw = Math.sin(2 * Math.PI * g);
      return { fw: fw * sd, lift: Math.pow(Math.max(0, Math.cos(2 * Math.PI * g)), 1.3) * sd, heel: Math.max(0, -fw) * sd, front: Math.max(0, fw) * sd }; };
    const LG = { '-1': leg(-1), '1': leg(1) };
    const impact = Math.pow(Math.sin(Math.PI * lin(ph, 0.5, 0.72)), 2) * sd;          // heel-strike settle
    const bob = 11 * k + 3 * impact;                                                   // low at double support, high at passing
    const sway = -lead * 6 * Math.cos(Math.PI * ph) * sd;                               // weight over the stance leg
    const hipDrop = s => 8 * LG[s].lift + 3 * impact * (LG[s].front > 0.3 ? 0 : 1);     // pelvis drops on the swing side
    const pp = clamp(p.papers || 0), pp2 = clamp((pp - 0.2) / 0.8);
    legs.forEach(L => {
      const s = L.s, G = LG[s];
      const hip = [s * 40 + sway * 0.6, -470 + bob + hipDrop(s)];
      const ank = [s * (36 - 5 * sd) + sway * 0.15 - s * 4 * G.lift, -34 + 16 * G.front - 12 * G.heel - 64 * G.lift];
      // passing leg: thigh swings toward camera (foreshortened, knee rises) and the knee bends out a little
      const knee = [mix(hip[0], ank[0], 0.5) + s * 17 * G.lift - s * 2 * G.heel, mix(hip[1], ank[1], 0.5) - 56 * G.lift - 6 * G.heel + 4 * G.front];
      const wd = [31, 24 + 4 * G.lift + 2 * G.heel, 23];
      const lE = [[hip[0] - wd[0], hip[1] - 20], [knee[0] - wd[1], knee[1]], [ank[0] - wd[2], ank[1]]], rE = [[hip[0] + wd[0], hip[1] - 20], [knee[0] + wd[1], knee[1]], [ank[0] + wd[2], ank[1]]];
      L.tr.setAttribute('d', join(lE, rE));
      // bent knee: shin angles away from camera, so it falls into shade below a soft crease
      const kk = G.lift, sA = [[knee[0] - wd[1], knee[1] - 14], [mix(knee[0], ank[0], 0.5) - mix(wd[1], wd[2], 0.5), mix(knee[1], ank[1], 0.5)], [ank[0] - wd[2], ank[1]]];
      const sB = sA.map(([x, y], i) => [x + 2 * [wd[1], mix(wd[1], wd[2], 0.5), wd[2]][i], y]);
      L.sn.setAttribute('d', join(sA, sB)); L.sn.setAttribute('opacity', F(0.42 * kk));
      const fl = 1 + 0.25 * G.front - 0.45 * clamp(G.heel + G.lift), fy = ank[1] + 6;   // toes up at heel strike, foot pitched down when lifted
      L.sh.setAttribute('d', `M${F(ank[0] - 21)} ${F(fy - 4)} Q${F(ank[0])} ${F(fy - 12)} ${F(ank[0] + 21)} ${F(fy - 4)} Q${F(ank[0] + 22)} ${F(fy + 22 * fl)} ${F(ank[0])} ${F(fy + 26 * fl)} Q${F(ank[0] - 22)} ${F(fy + 22 * fl)} ${F(ank[0] - 21)} ${F(fy - 4)}Z`);
      L.hi.setAttribute('d', `M${F(ank[0] - 15)} ${F(fy + 4)} Q${F(ank[0] - 12)} ${F(fy + 18 * fl)} ${F(ank[0] - 2)} ${F(fy + 22 * fl)}`);
    });
    const tilt = (hipDrop(1) - hipDrop(-1)) * 0.12;                                     // shoulders counter the hip drop
    upper.setAttribute('transform', `translate(${F(sway)} ${F(bob)}) rotate(${F(-tilt)} 0 -470)`);
    headG.setAttribute('transform', `translate(${F((p.headTurn || 0) * 4)} -923) scale(0.24)`);
    head.set(teacherLow(p));
    // paper pose
    const swing = s => { const f = LG[-s].fw * (s < 0 ? 0.4 : 1), fp = Math.max(0, f), bp = Math.max(0, -f);
      return [-s * 14 * fp + s * 7 * bp, -10 * fp - 12 * bp]; };   // forward: in and up toward camera; back: out and up
    const sw0 = swing(-1);
    const pc = [mix(-96 + sw0[0], -10, pp), mix(-440 + sw0[1], -808, pp)], pr = mix(5, -3, pp), psx = mix(0.45, 1, pp);
    paper.setAttribute('transform', `translate(${F(pc[0])} ${F(pc[1])}) rotate(${F(pr)}) scale(${F(psx)} 1)`);
    const pt = (x, y) => { const c = Math.cos(pr * Math.PI / 180), sn = Math.sin(pr * Math.PI / 180); x *= psx; return [pc[0] + x * c - y * sn, pc[1] + x * sn + y * c]; };
    const H = [pt(-54, -30), null]; const sw1 = swing(1);
    H[1] = [mix(118 + sw1[0], pt(54, -30)[0], pp2), mix(-500 + sw1[1], pt(54, -30)[1], pp2)];
    arms.forEach((A, i) => {
      const s = A.s, S0 = [s * 96, -800], Hh = H[i], E = ik(S0, Hh, 162, 150, s);
      const wr = [mix(E[0], Hh[0], 0.86), mix(E[1], Hh[1], 0.86)];
      A.up.setAttribute('d', `M${P2(S0)} L${P2(E)}`); A.lo.setAttribute('d', `M${P2(E)} L${P2(wr)}`);
      const wc = [mix(E[0], Hh[0], 0.8), mix(E[1], Hh[1], 0.8)]; A.cuff.setAttribute('d', `M${P2(wc)} L${P2(wr)}`);
      const ang = Math.atan2(Hh[1] - E[1], Hh[0] - E[0]) * 180 / Math.PI - 90;
      const hs = 1 + 0.12 * Math.max(0, LG[-s].fw) * (1 - pp) * (s < 0 ? 0.4 : 1);
      hands[i].setAttribute('transform', `translate(${P2(Hh)}) rotate(${F(ang)}) scale(${hs.toFixed(3)})`);
    });
    rim.set(p.light ?? 1);
  }
  set({});
  return { g, head, set };
}

/* ================================= PUPILS ================================= */
function pupilDefs(defs, U, o) {
  const top = o.top || '#5a6b7a';
  lg(defs, U + 'top', -180, 0, 180, 0, [[0, hexMix(top, '#fff0d0', 0.22)], [0.4, top], [1, hexMix(top, '#0e1714', 0.55)]]);
  lg(defs, U + 'tov', -180, 0, 180, 0, [[0, SUN, 0.18], [0.5, '#fff', 0], [1, TEAL, 0.35]]);
  lg(defs, U + 'wood', -130, 0, 130, 0, [[0, '#cf9f70'], [0.4, '#B98A5E'], [1, '#5B4636']]);
  return top;
}
const TORSO = [[-34, -22], [-108, -6], [-150, 28], [-168, 120], [-172, 300]], TORSO_R = mirror(TORSO);
function pupilFront(parent, o = {}) {
  const U = uid('pf'); const g = svgEl(parent, 'g'); const defs = svgEl(g, 'defs'); blurs(defs, U, [2, 4, 8]);
  const rim = rimFilter(defs, U + 'rim', 3, 1, 0.8); pupilDefs(defs, U, o);
  const root = svgEl(g, 'g', { filter: `url(#${U}rim)` });
  const tor = join(TORSO, TORSO_R);
  svgEl(root, 'path', { d: tor, fill: `url(#${U}top)` }); svgEl(root, 'path', { d: tor, fill: `url(#${U}tov)` });
  svgEl(root, 'path', { d: 'M-50 -20 Q0 36 50 -20', fill: 'none', stroke: hexMix(o.top || '#5a6b7a', '#000', 0.4), 'stroke-width': 10 });
  svgEl(root, 'path', { d: 'M-120 40 Q-130 120 -100 200', stroke: '#000', 'stroke-width': 8, opacity: 0.12, fill: 'none', filter: `url(#${U}b4)` });
  const hair = o.hair || 'short', col = o.hairColor || HAIRCOL[hair];
  const hg = svgEl(root, 'g', { transform: 'translate(0 -158) scale(0.42)' });
  const head = buildHead(hg, U + 'h', { skin: o.skin || 'B', teen: true, hair, hairCol: col, rim: false, top: o.top, iris: o.skin === 'C' ? ['#5a3a22', '#3a2416', '#1a100a'] : ['#6b5a3c', '#4a3a26', '#231a12'] });
  if (o.chair === true) {
    svgEl(root, 'rect', { x: -176, y: 176, width: 352, height: 34, rx: 12, fill: `url(#${U}wood)` });
    svgEl(root, 'path', { d: 'M-160 168 L50 160', stroke: `url(#${U}top)`, 'stroke-width': 46, 'stroke-linecap': 'round' });
    svgEl(root, 'ellipse', { cx: 72, cy: 166, rx: 27, ry: 20, fill: SKINS[o.skin || 'B'].m });
  }
  return { g, head, set(p = {}) { head.set(pupilLow(p)); rim.set(p.light ?? 1); } };
}
function pupilBack(parent, o = {}) {
  const U = uid('pb'); const g = svgEl(parent, 'g'); const defs = svgEl(g, 'defs'); blurs(defs, U, [2, 4, 8]);
  const rim = rimFilter(defs, U + 'rim', 3, 1, 0.8); pupilDefs(defs, U, o);
  const S = SKINS[o.skin || 'B'], hair = o.hair || 'short', col = o.hairColor || HAIRCOL[hair];
  lg(defs, U + 'sk', -200, 0, 200, 0, [[0, S.l], [0.4, S.m], [1, S.s]]);
  const dark = hexMix(col, '#000000', 0.55), lit = hexMix(col, '#e8c9a0', 0.25);
  lg(defs, U + 'hg', -260, -80, 260, 80, [[0, lit], [0.33, col], [0.68, hexMix(col, dark, 0.6)], [1, dark]]);
  lg(defs, U + 'hov', -260, 0, 260, 0, [[0, SUN, 0.3], [0.42, '#ffffff', 0], [0.7, TEAL, 0.22], [1, TEAL, 0.45]]);
  rg(defs, U + 'curl', 0.36, 0.32, 0.75, [[0, '#ffffff', 0.14], [0.55, '#ffffff', 0], [1, '#000000', 0.22]], true);
  const root = svgEl(g, 'g', { filter: `url(#${U}rim)` });
  const tor = join(TORSO, TORSO_R);
  svgEl(root, 'path', { d: tor, fill: `url(#${U}top)` }); svgEl(root, 'path', { d: tor, fill: `url(#${U}tov)` });
  svgEl(root, 'path', { d: 'M-60 40 Q-40 110 -70 180 M60 40 Q40 110 70 180', stroke: '#000', 'stroke-width': 9, opacity: 0.12, fill: 'none', filter: `url(#${U}b4)` });
  const hg = svgEl(root, 'g', { transform: 'translate(0 -158) scale(0.42)' });
  const fill = `url(#${U}hg)`, ov = `url(#${U}hov)`;
  svgEl(hg, 'path', { d: smooth([[-70, 120], [-78, 300], [-92, 440], [92, 440], [78, 300], [70, 120]], true), fill: `url(#${U}sk)` });
  svgEl(hg, 'ellipse', { cx: 0, cy: 260, rx: 90, ry: 40, fill: S.d, opacity: 0.35, filter: `url(#${U}b8)` });
  const side = svgEl(hg, 'path', { fill: `url(#${U}sk)` });
  const lashP = svgEl(hg, 'path', { stroke: '#1f1411', 'stroke-width': 5, fill: 'none', 'stroke-linecap': 'round' });
  const ears = [-1, 1].map(s => svgEl(hg, 'ellipse', { cy: 30, rx: 22, ry: 48, fill: s < 0 ? S.m : S.s }));
  const hairG = svgEl(hg, 'g');
  const sh = (d, extra) => { svgEl(hairG, 'path', { d, fill }); if (extra) extra(); svgEl(hairG, 'path', { d, fill: ov }); };
  const curl = (cx, cy, r) => { svgEl(hairG, 'circle', { cx, cy, r, fill }); svgEl(hairG, 'circle', { cx, cy, r, fill: `url(#${U}curl)` }); };
  const capB = [[-188, 70], [-200, -120], [-150, -262], [0, -302], [150, -262], [200, -120], [188, 70], [150, 160], [80, 196], [0, 204], [-80, 196], [-150, 160]];
  const lines = (n, fn) => { for (let i = 0; i < n; i++) svgEl(hairG, 'path', Object.assign({ fill: 'none', stroke: i % 2 ? lit : dark, 'stroke-width': 2.4, opacity: 0.4 }, fn(i))); };
  if (hair === 'short') { sh(smooth(capB, true)); lines(12, i => ({ d: `M${20 + (i - 6) * 4} -200 Q${(i - 5.5) * 30} -60 ${(i - 5.5) * 30} 170` })); }
  else if (hair === 'ponytail' || hair === 'bun') {
    sh(smooth(capB, true)); const ty = hair === 'bun' ? -210 : -70;
    lines(14, i => { const a = Math.PI * (0.1 + 0.8 * i / 13); return { d: `M${F(-Math.cos(a) * 185)} ${F(-Math.sin(a) * 200 + 100)} Q${F(-Math.cos(a) * 80)} ${F(ty + 40)} 0 ${ty}` }; });
    if (hair === 'ponytail') {
      const tl = [[-20, -70], [-44, 40], [-42, 200], [-22, 360], [8, 430], [32, 350], [46, 190], [42, 30], [20, -70]];
      sh(smooth(tl, true), () => lines(6, i => ({ d: `M${-14 + i * 6} -60 Q${-30 + i * 12} 180 ${-6 + i * 4} 400` })));
      svgEl(hairG, 'ellipse', { cx: 0, cy: -70, rx: 26, ry: 16, fill: '#6b3448' });
    } else { curl(0, -220, 86); svgEl(hairG, 'ellipse', { cx: 0, cy: -150, rx: 40, ry: 12, fill: dark, opacity: 0.6 }); }
  } else if (hair === 'braids') {
    sh(smooth(capB, true)); svgEl(hairG, 'path', { d: 'M0 -300 L0 150', stroke: S.s, 'stroke-width': 5, opacity: 0.8 });
    lines(12, i => { const s = i < 6 ? -1 : 1, j = i % 6; return { d: `M${s * 4} ${-290 + j * 20} Q${s * (60 + j * 20)} -100 ${s * 70} 150` }; });
    for (const s of [-1, 1]) for (let i = 0; i < 9; i++) { const cx = s * 70, cy = 160 + i * 42; svgEl(hairG, 'ellipse', { cx, cy, rx: 30, ry: 29, fill, transform: `rotate(${i % 2 ? 22 : -22} ${cx} ${cy})` }); svgEl(hairG, 'ellipse', { cx, cy, rx: 30, ry: 29, fill: `url(#${U}curl)`, transform: `rotate(${i % 2 ? 22 : -22} ${cx} ${cy})` }); }
  } else if (hair === 'curly') {
    const r = rng(17); svgEl(hairG, 'path', { d: smooth([[-235, 120], [-250, -100], [-170, -290], [0, -335], [170, -290], [250, -100], [235, 120], [120, 200], [-120, 200]], true), fill });
    for (let i = 0; i < 30; i++) { const a = Math.PI * 2 * i / 30; curl(Math.cos(a) * 205 + (r() - .5) * 20, -70 + Math.sin(a) * 240 + (r() - .5) * 20, 46 + r() * 14); }
    for (let i = 0; i < 12; i++) curl((r() - .5) * 280, -70 + (r() - .5) * 340, 50 + r() * 10);
  } else if (hair === 'hood') {
    lg(defs, U + 'hoodg', -280, 0, 280, 0, [[0, hexMix(o.top || '#5a6b7a', '#fff2d8', 0.2)], [0.45, o.top || '#5a6b7a'], [1, hexMix(o.top || '#5a6b7a', '#000', 0.5)]]);
    const hd = smooth([[-250, 450], [-268, 120], [-250, -140], [-165, -320], [0, -374], [165, -320], [250, -140], [268, 120], [250, 450]], true);
    svgEl(hairG, 'path', { d: hd, fill: `url(#${U}hoodg)` }); svgEl(hairG, 'path', { d: hd, fill: ov });
    svgEl(hairG, 'path', { d: 'M0 -372 Q6 0 0 330', stroke: '#000', 'stroke-width': 6, opacity: 0.25, fill: 'none' });
    svgEl(hairG, 'path', { d: 'M-200 360 Q0 300 200 360', stroke: '#000', 'stroke-width': 26, opacity: 0.15, fill: 'none', filter: `url(#${U}b8)` });
  }
  let chairG = null;
  if (o.chair !== false) {
    chairG = svgEl(root, 'g');
    svgEl(chairG, 'rect', { x: -132, y: 112, width: 264, height: 188, rx: 26, fill: `url(#${U}wood)` });
    svgEl(chairG, 'rect', { x: -124, y: 118, width: 248, height: 20, rx: 10, fill: '#FFE9B0', opacity: 0.25, filter: `url(#${U}b2)` });
    svgEl(chairG, 'path', { d: 'M-110 290 L-110 300 M110 290 L110 300', stroke: '#30302e', 'stroke-width': 14 });
  }
  function set(p = {}) {
    const t = clamp(p.turn || 0, -1, 1), s = t < 0 ? -1 : 1, a = Math.abs(t), lk = clamp(p.look || 0);
    const k = a * (0.7 + 0.3 * lk);
    hairG.setAttribute('transform', `translate(${F(-t * 10)} 0)`);
    const X = v => s * v;
    const pts = [[X(140), -60], [X(176 + 18 * k + 8 * lk), 10], [X(184 + 22 * k + 14 * lk), 50]];
    if (lk > 0.05) pts.push([X(186 + 24 * k + 58 * lk), 92], [X(178 + 22 * k + 22 * lk), 118]);
    pts.push([X(182 + 20 * k + 26 * lk), 150], [X(170 + 18 * k + 20 * lk), 205], [X(115), 232], [X(90), 120]);
    side.setAttribute('d', smooth(pts, true)); side.setAttribute('opacity', F(clamp(a * 3)));
    lashP.setAttribute('d', `M${F(X(176 + 18 * k + 10 * lk))} 20 L${F(X(188 + 20 * k + 14 * lk))} 14`); lashP.setAttribute('opacity', F(clamp((lk - 0.3) * 3) * clamp(a * 3)));
    ears.forEach((e, i) => { const es = i ? 1 : -1; const away = es === s;
      e.setAttribute('cx', F(es * (186 - (away ? 70 * k : -14 * k))) ); e.setAttribute('rx', F(22 * (away ? 1 : 1 - 0.6 * k))); });
    rim.set(p.light ?? 1);
  }
  set({});
  return { g, set };
}

// teen hair front builders
for (const st of ['short', 'ponytail', 'bun', 'braids', 'curly', 'hood']) {
  const fns = {}; HAIR_FRONT[st] = function (hb, hf, hsh, U, defs, cfg, S) { return teenHairFront(st, cfg.hairCol || HAIRCOL[st])(hb, hf, hsh, U, defs, cfg, S); };
}

window.CAST = {
  teacher, teacherFace, pupilBack, pupilFront,
  _util: { smooth, join, hexMix, lg, rg, blurs, uid },
};
})();
