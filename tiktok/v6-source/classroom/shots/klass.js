'use strict';
// klass shot (scene 9.00-10.10): the whole class has turned round in their seats and stares at you.
// Geography: identical to room.js (world from window.ClassroomKit). The camera is still you at your seat in the
// back row, looking toward the board; the same 8 pupils sit in the same seats, now twisted round to face you
// (CAST.pupilFront). Window wall on the LEFT, low sun falling right. Frau Brandt stands at your desk, out of frame. Row C (nearest) big and blurred, row B in focus.
// Motion: whip pan in from the right (9.00-9.15, horizontal motion blur), small shake on landing, slow push.
(function () {
  const W = 1080, H = 1920, F = v => (+v).toFixed(1);
  let L = [], wrap, whipBlur, shell, dust, kids = [];
  // [seat X, row] -> reaction: kind, onset (scene s); onsets staggered 9.05-9.35, not in seat order
  // onsets 9.05-9.39, gaps 40-90 ms, in an order that ripples out from the nearest/centre faces (not seat order)
  const REACT = { '2,-0.65': ['shocked', 9.05], '1,-0.65': ['shocked', 9.10], '2,0.75': ['smirk', 9.16], '1,0.75': ['smirk', 9.20],
    '0,0.75': ['shocked', 9.26], '1,-1.45': ['shocked', 9.30], '0,-1.45': ['curious', 9.35], '0,1.55': ['smirk', 9.39] };
  // outer seats pulled in a little so all eight fit the tighter frame (they lean out into the aisle)
  const KX = { '0,-1.45': -1.0, '0,1.55': 1.15, '1,-1.45': -1.1 };
  const BLINK = { '1,0.75': 9.66, '0,-1.45': 9.9 };
  SHOT('klass', {
    build(root) {
      const KIT = window.ClassroomKit;
      if (!KIT) { root.innerHTML = '<div class="placeholder">klass (room.js missing)</div>'; return; }
      const U = 'kl_', P = KIT.makeP({ f: 2100, y0: 980, cx: 0.05, yaw: 2 * Math.PI / 180 });   // longer lens than room.js: same seat, tighter
      // whip wrapper + horizontal blur filter
      const fs = document.createElementNS(NS, 'svg'); fs.setAttribute('width', 0); fs.setAttribute('height', 0); fs.style.position = 'absolute'; root.appendChild(fs);
      const fl = svgEl(fs, 'filter', { id: U + 'whip', x: '-10%', y: '0%', width: '120%', height: '100%' });
      whipBlur = svgEl(fl, 'feGaussianBlur', { stdDeviation: '0 0' });
      wrap = document.createElement('div'); wrap.style.cssText = 'position:absolute;inset:0;'; root.appendChild(wrap);
      const Lb = KIT.layer(wrap, L, KIT.zc(7.6), 0, 1); shell = KIT.buildShell(Lb, P, U);
      const Lf = KIT.layer(wrap, L, 0.8, 0, 2); KIT.buildFloor(Lf, P, U);
      KIT.ROWS.forEach((Z, ri) => {
        const Lr = KIT.layer(wrap, L, KIT.zc(Z), 0, 10 + ri * 10), g = Lr.svg, D = Lr.defs, sh = KIT.blurF(D, U + 'sh' + ri, 5);
        for (const [x0, x1] of [[-1.85, -0.25], [0.35, 1.95]]) { KIT.floorShadow(g, P, sh, (x0 + x1) / 2, Z + 0.5, 0.8); KIT.desk(g, D, P, U + ri, x0, x1, Z + 0.25, Z + 0.8); }
        for (const [r, X, o] of KIT.KIDS) if (r === ri) {
          const side = X < 0.05 ? 1 : -1, Xl = (KX[r + ',' + X] ?? X) + side * 0.2;   // leaning toward the aisle to see you
          const h = CAST.pupilFront(g, Object.assign({ chair: true }, o)), p = P(Xl, 1.0, Z);
          const key = r + ',' + X, re = REACT[key] || ['curious', 9.2];
          kids.push({ h, p, side, kind: re[0], t0: re[1], blink: BLINK[key] || 0, ph: X * 2.3 + r, row: r });
        }
      });
      const Lr = KIT.layer(wrap, L, 0.6, 4, 25); KIT.buildRays(Lr, P, U, 0.8);
      const Ld = KIT.layer(wrap, L, -0.2, 0, 40); dust = KIT.buildDust(Ld, P, U, 60, 19);
      // warm window spill from the left (the windows are just out of frame here)
      const Lw = KIT.layer(wrap, L, 0.4, 0, 45); Lw.el.style.mixBlendMode = 'screen';
      svgEl(Lw.svg, 'rect', { x: -200, y: -200, width: 1480, height: 2320, fill: KIT.lg(Lw.defs, U + 'spill', 0, 0, 1080, 300, [[0, '#FFD98A', 0.32], [0.45, '#FFE9B0', 0.08], [1, '#FFE9B0', 0]]) });
      const Lo = KIT.layer(wrap, L, -1.25, 10, 60); KIT.buildOwnDesk(Lo, P, U);
    },
    render(lt, t) {
      if (!wrap) return;
      shell.clock(t); dust(t);
      // ---- whip in from the right ----
      const k = eOut(lin(t, 9.0, 9.15));
      const wx = (1 - k) * 1000, bl = (1 - k) * 90;
      wrap.style.transform = `translateX(${wx.toFixed(1)}px)`;
      whipBlur.setAttribute('stdDeviation', `${bl.toFixed(1)} 0`);
      wrap.style.filter = bl > 0.5 ? `url(#kl_whip)` : 'none';
      // ---- the class ----
      for (const c of kids) {
        const e = eOut(lin(t, c.t0, c.t0 + 0.18)), base = 0.4 * (1 - e);
        const ex = { curious: base + (c.kind === 'curious' ? e : 0), shocked: c.kind === 'shocked' ? e : 0, smirk: c.kind === 'smirk' ? e : 0 };
        const blink = c.blink ? Math.pow(Math.sin(Math.PI * lin(t, c.blink, c.blink + 0.13)), 2) : 0;
        const toCam = (540 - c.p.x) / 540;             // heads and eyes find the camera
        // shocked ones pull back a touch on the onset; smirks tilt
        // every head reacts on its onset: a quick pull back (shocked) or a small head bob (others), then settles
        const pop = Math.sin(Math.PI * lin(t, c.t0, c.t0 + 0.3));
        const back = (c.kind === 'shocked' ? -8 * e : -5 * pop) * (c.p.k / 1500);
        c.h.set({ expr: ex, gaze: [toCam * 0.35, -0.1], blink, headTurn: toCam * 0.25, headTilt: c.side * 5 + (c.kind === 'smirk' ? 4 * e * c.side : 0) + (c.kind === 'curious' ? 6 * e : 0), light: 0.8 });
        const br = 1.5 * Math.sin(t * 2.1 + c.ph);     // breathing / settle
        c.h.g.setAttribute('transform', `translate(${F(c.p.x)} ${F(c.p.y + br + back)}) rotate(${F(-c.side * 2.5)}) scale(${(c.p.k / 700).toFixed(4)})`);
      }
      // ---- camera: landing shake, then slow push; focus on row B ----
      const [dx, dy, dr] = drift(t, 0.5), [sx, sy, sr] = shake(t, 9.13, 16, 0.45);
      const KZ = i => window.ClassroomKit.zc(window.ClassroomKit.ROWS[i]);
      const zoom = 1.07 + 0.07 * eIO(lin(t, 9.15, 10.1));
      CAM.apply(L, { x: dx + sx, y: dy + sy, zoom, rot: dr + sr, focus: mix(KZ(2), KZ(1), eIO(lin(t, 9.15, 9.8))), dof: 6 });   // focus pulls from row C (nearest "Ohhh") to row B
    }
  });
})();
