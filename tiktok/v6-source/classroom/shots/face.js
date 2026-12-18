'use strict';
// face shot (scene 6.60-8.00): Frau Brandt from slightly below, suspicious -> stern, says "Das ist nicht ..." (SAY.a).
// Layers (CAM 2.5D): far = ceiling, window, clock, board top (z 3.6) / sun beams + dust (z 1.8) / her (z 0) / near bokeh (z -1.4).
(function () {
  let L = [], face, clockH, clockM, motes = [], faceWrap;
  const W = 1080, H = 1920;
  const layer = (root, z, extraBlur) => { const d = document.createElement('div'); d.className = 'layer'; root.appendChild(d);
    const s = document.createElementNS(NS, 'svg'); s.setAttribute('width', W); s.setAttribute('height', H); s.setAttribute('viewBox', `0 0 ${W} ${H}`); d.appendChild(s);
    L.push({ el: d, z, extraBlur }); return s; };
  const grad = (defs, id, x1, y1, x2, y2, stops) => { const g = svgEl(defs, 'linearGradient', { id, gradientUnits: 'userSpaceOnUse', x1, y1, x2, y2 });
    stops.forEach(([o, c, a]) => svgEl(g, 'stop', { offset: o, 'stop-color': c, 'stop-opacity': a ?? 1 })); };
  const bump = (t, a, b) => { const x = lin(t, a, b); return Math.pow(Math.sin(Math.PI * x), 2); };
  // viseme keys: [scene time, viseme, open multiplier]
  const VK = [[6.60, '', 0], [6.74, '', 0], [6.77, 'e', 0.8], [6.84, 'a', 0.95], [6.93, 'a', 0.7], [6.99, 'e', 0.8], [7.04, 'i', 1.4], [7.12, 'i', 0.9],
    [7.19, 'e', 0.6], [7.26, 'i', 1.0], [7.32, 'i', 1.6], [7.41, 'e', 1.2], [7.48, 'e', 0.6], [7.53, '', 0.2], [7.59, 'm', 1], [9, 'm', 1]];
  function vis(t) {
    let i = 0; while (i < VK.length - 2 && t >= VK[i + 1][0]) i++;
    const [t0, v0, o0] = VK[i], [t1, v1, o1] = VK[i + 1], u = eIO(lin(t, t0, t1));
    const w = {}; if (v0) w[v0] = (w[v0] || 0) + 1 - u; if (v1) w[v1] = (w[v1] || 0) + u;
    return { w, open: mix(o0, o1, u) };
  }
  SHOT('face', {
    build(root) {
      root.style.background = '#0E1714'; L = [];
      // ---------- far: ceiling, wall, window, clock, board
      const far = layer(root, 3.6); const fd = svgEl(far, 'defs');
      grad(fd, 'fCeil', -200, 0, 1280, -300, [[0, '#d8d1bf'], [0.5, '#a9ab9d'], [1, '#5f6c63']]);
      grad(fd, 'fWall', -200, 0, 1280, 0, [[0, '#e6dcc4'], [0.35, '#D9D2BF'], [1, '#6f7c71']]);
      grad(fd, 'fWin', 0, 500, 260, 1700, [[0, '#fffaf0'], [0.6, '#FFE9B0'], [1, '#f3d79a']]);
      grad(fd, 'fBoard', 560, 0, 1280, 0, [[0, '#3a5a4c'], [1, '#1b2c25']]);
      const fb = svgEl(fd, 'filter', { id: 'fGlow', x: '-50%', y: '-50%', width: '200%', height: '200%' }); svgEl(fb, 'feGaussianBlur', { stdDeviation: 26 });
      svgEl(far, 'rect', { x: -300, y: -300, width: 1680, height: 2520, fill: 'url(#fWall)' });
      svgEl(far, 'path', { d: 'M-300 -300 H1380 V610 L-300 760Z', fill: 'url(#fCeil)' });
      const tiles = svgEl(far, 'g', { stroke: '#4d5750', 'stroke-width': 3, opacity: 0.22 });
      for (let i = -8; i <= 12; i++) svgEl(tiles, 'path', { d: `M${540 + i * 40} -2600 L${540 + i * 210} ${700 - i * 9}` });
      [40, 230, 380, 500, 590].forEach(y => svgEl(tiles, 'path', { d: `M-300 ${y + 60} L1380 ${y - 30}` }));
      svgEl(far, 'path', { d: 'M-300 762 L1380 612', stroke: '#5f685f', 'stroke-width': 10, opacity: 0.5 });
      for (const [x0, y0, x1, y1] of [[250, 300, 640, 260], [690, 150, 1060, 112]]) {
        svgEl(far, 'path', { d: `M${x0} ${y0} L${x1} ${y1} L${x1} ${y1 + 44} L${x0} ${y0 + 50}Z`, fill: '#fff6e2', filter: 'url(#fGlow)', opacity: 0.9 });
        svgEl(far, 'path', { d: `M${x0} ${y0} L${x1} ${y1} L${x1} ${y1 + 40} L${x0} ${y0 + 46}Z`, fill: '#fffdf6' });
      }
      // window (left wall), warm, with mullions and soft trees outside
      svgEl(far, 'rect', { x: -320, y: 420, width: 640, height: 1400, fill: '#FFE9B0', filter: 'url(#fGlow)', opacity: 0.7 });
      svgEl(far, 'path', { d: 'M-300 520 L250 560 L250 1700 L-300 1760Z', fill: 'url(#fWin)' });
      for (const [cx, cy, r] of [[-120, 1300, 170], [80, 1420, 150], [-40, 1600, 200]]) svgEl(far, 'circle', { cx, cy, r, fill: '#9fb58a', opacity: 0.35, filter: 'url(#fGlow)' });
      const mul = svgEl(far, 'g', { fill: '#7f8577' });
      svgEl(mul, 'path', { d: 'M20 540 L52 542 L52 1715 L20 1718Z' }); svgEl(mul, 'path', { d: 'M-300 980 L250 990 L250 1012 L-300 1004Z' });
      svgEl(mul, 'path', { d: 'M236 556 L270 560 L270 1700 L236 1702Z', fill: '#9a9886' });
      // sun patch on the back wall
      svgEl(far, 'path', { d: 'M520 700 L760 690 L820 1120 L560 1150Z', fill: '#FFE9B0', opacity: 0.35, filter: 'url(#fGlow)' });
      // clock
      svgEl(far, 'circle', { cx: 880, cy: 840, r: 74, fill: '#2a2c28' }); svgEl(far, 'circle', { cx: 880, cy: 840, r: 64, fill: '#f1ede2' });
      clockH = svgEl(far, 'path', { d: 'M880 840 L880 802', stroke: '#1b1b19', 'stroke-width': 7, 'stroke-linecap': 'round' });
      clockM = svgEl(far, 'path', { d: 'M880 840 L880 786', stroke: '#1b1b19', 'stroke-width': 4, 'stroke-linecap': 'round' });
      // board top behind her shoulder
      svgEl(far, 'rect', { x: 600, y: 1150, width: 700, height: 30, fill: '#5B4636' });
      svgEl(far, 'rect', { x: 610, y: 1180, width: 690, height: 900, fill: 'url(#fBoard)' });
      svgEl(far, 'text', { x: 660, y: 1330, fill: '#EEF1EA', opacity: 0.75, 'font-family': 'Kalam, cursive', 'font-size': 110 }, 'heute!');
      // ---------- rays + dust
      const ray = layer(root, 1.8); const rd = svgEl(ray, 'defs');
      grad(rd, 'fRay', 0, 400, 900, 1300, [[0, '#FFE9B0', 0.42], [1, '#FFE9B0', 0]]);
      const rf = svgEl(rd, 'filter', { id: 'fRayB', x: '-20%', y: '-20%', width: '140%', height: '140%' }); svgEl(rf, 'feGaussianBlur', { stdDeviation: 18 });
      const rays = svgEl(ray, 'g', { filter: 'url(#fRayB)', style: 'mix-blend-mode:screen' });
      svgEl(rays, 'path', { d: 'M-100 480 L120 520 L1100 1250 L760 1420Z', fill: 'url(#fRay)', opacity: 0.6 });
      svgEl(rays, 'path', { d: 'M-100 1050 L200 1060 L1100 1700 L900 1900Z', fill: 'url(#fRay)', opacity: 0.35 });
      const r = rng(605);
      for (let i = 0; i < 46; i++) motes.push({ c: svgEl(ray, 'circle', { r: (1.2 + r() * 2.6).toFixed(1), fill: '#FFF3D2' }), x: r() * 1100, y: 350 + r() * 1300, s: 4 + r() * 10, p: r() * 6 });
      // ---------- her
      const mid = layer(root, 0);
      faceWrap = svgEl(mid, 'g');
      face = CAST.teacherFace(faceWrap);
      face.g.setAttribute('transform', 'translate(540 700) scale(1.75)');
      // ---------- near bokeh
      const near = layer(root, -1.4, 8);
      for (const [cx, cy, rr, o] of [[90, 380, 70, 0.14], [980, 520, 46, 0.1], [160, 1500, 90, 0.08], [1010, 1180, 60, 0.07]]) svgEl(near, 'circle', { cx, cy, r: rr, fill: '#FFE9B0', opacity: o });
      // screen-space grade: keep the caption band (y 1300-1460) and the bottom dark enough
      const grade = document.createElement('div'); grade.className = 'layer';
      grade.style.background = 'linear-gradient(180deg, rgba(14,23,20,0) 58%, rgba(14,23,20,.55) 68%, rgba(14,23,20,.72) 80%, rgba(14,23,20,.82) 100%), radial-gradient(ellipse 60% 40% at 18% 30%, rgba(255,233,176,.10), transparent 70%)';
      root.appendChild(grade);
    },
    render(lt, t) {
      const k = eIO(lt / 1.4), d = drift(t, 0.8);
      CAM.apply(L, { x: d[0] - 12 * k, y: d[1] + 30 * k, zoom: 1 + 0.085 * k, rot: -1.2 - 1.6 * k + d[2], focus: 0, dof: 5 });
      // dust (linear drift is allowed)
      for (const m of motes) {
        const x = (m.x + t * m.s) % 1150 - 30, y = m.y + 14 * Math.sin(t * 0.8 + m.p);
        const inBeam = clamp(1 - Math.abs((y - 480) - (x + 100) * 0.74) / 260);
        m.c.setAttribute('cx', x.toFixed(1)); m.c.setAttribute('cy', y.toFixed(1)); m.c.setAttribute('opacity', (0.1 + 0.7 * inBeam).toFixed(2));
      }
      clockM.setAttribute('transform', `rotate(${(72 + t * 0.1).toFixed(2)} 880 840)`); clockH.setAttribute('transform', `rotate(${(246 + t * 0.008).toFixed(3)} 880 840)`);
      // performance
      const st = eIO(lin(lt, 0.15, 0.9)), su = 1 - 0.75 * st;
      const v = vis(t);
      const nod = bump(t, 7.24, 7.50);
      faceWrap.setAttribute('transform', `translate(0 ${(nod * 7).toFixed(2)})`);
      face.set({
        expr: { suspicious: su, stern: st }, viseme: v.w, mouthOpen: v.open,
        blink: Math.pow(bump(t, 7.64, 7.96), 0.8),
        gaze: [mix(0.12, 0, eOut(lin(lt, 0, 0.5))), 0.32], headTurn: mix(0.14, 0.02, eIO(lin(lt, 0, 0.6))),
        headTilt: mix(3, -1.5, eIO(lin(lt, 0.05, 1.0))) - nod * 1.2, glint: bump(lt, 0.1, 0.4), pitch: 0.5, light: 1,
      });
    },
  });
})();
