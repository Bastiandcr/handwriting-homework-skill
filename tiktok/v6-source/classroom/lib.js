'use strict';
// shared helpers for the classroom shots (easing, svg, camera). Taken from v5 intro.html, plus rng() and CAM.
const clamp = (x, a=0, b=1) => Math.min(b, Math.max(a, x));
const lin = (t, a, b) => clamp((t - a) / (b - a));
const eOut = x => 1 - Math.pow(1 - clamp(x), 3);
const eIn = x => Math.pow(clamp(x), 3);
const eIO = x => { x = clamp(x); return x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3) / 2; };
const eBack = x => { const c1 = 1.5, c3 = c1 + 1; return 1 + c3*Math.pow(x-1,3) + c1*Math.pow(x-1,2); };
const mix = (a, b, k) => a + (b - a) * k;
const $ = id => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';
const YEL = '#F7D94C', RED = '#E8413A', CHALK = '#EEF1EA', SIL = '#060a08';
let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
function svgEl(parent, tag, attrs = {}, html) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (html != null) e.innerHTML = html; parent.appendChild(e); return e; }
function setDraw(el, k) { const L = el.getTotalLength(); el.style.strokeDasharray = L; el.style.strokeDashoffset = L * (1 - k); el.style.visibility = k > 0 ? 'visible' : 'hidden'; }
function reveal(el, k) { el.style.clipPath = `inset(-30px ${(100 - k*100).toFixed(2)}% -30px -10px)`; el.style.visibility = k > 0 ? 'visible' : 'hidden'; }
function place(el, cx, cy, s, rot, op=1) { el.style.transform = `translate(${cx - el.offsetWidth/2}px, ${cy - el.offsetHeight/2}px) rotate(${rot}deg) scale(${s})`; el.style.opacity = op; }
function pop(el, t, t0, dur=0.28, t1=99, out=0.22) {
  const kin = eBack(lin(t, t0, t0 + dur)), kout = eIO(lin(t, t1, t1 + out));
  el.style.opacity = lin(t, t0, t0 + dur*0.6) * (1 - kout);
  el.style.transform = `translateY(${(1-kin)*26 - kout*30}px) scale(${0.92 + 0.08*kin})`;
}
function handEllipse(cx, cy, rx, ry, turns, a0) {
  const pts = []; const n = 90; const ph1 = rnd()*6, ph2 = rnd()*6;
  for (let i = 0; i <= n; i++) { const u = i / n, a = a0 + u * turns * Math.PI * 2;
    const j = 1 + 0.035*Math.sin(a*2 + ph1) + 0.02*Math.sin(a*3 + ph2) + 0.05*u; pts.push([cx + Math.cos(a)*rx*j, cy + Math.sin(a)*ry*j]); }
  return 'M' + pts.map(p => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' L');
}
function wobbleLine(x0, y0, x1, y1, amp) {
  const pts = []; const n = 24; const ph = rnd()*6;
  for (let i = 0; i <= n; i++) { const u = i/n; pts.push([mix(x0,x1,u), mix(y0,y1,u) + amp*Math.sin(u*5 + ph)]); }
  return 'M' + pts.map(p => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' L');
}
// decaying camera shake: [dx, dy, rot]
function shake(t, t0, amp, dur=0.45) {
  const d = t - t0; if (d < 0 || d > dur) return [0, 0, 0];
  const k = Math.pow(1 - d / dur, 2) * amp;
  return [k * Math.sin(d * 83), k * 0.8 * Math.sin(d * 71 + 1.3), k * 0.03 * Math.sin(d * 59 + 2)];
}
// slow hand-held drift
const drift = (t, a = 1) => [a * (5*Math.sin(t*0.9) + 2.5*Math.sin(t*2.1+1)), a * (4*Math.sin(t*0.7+2) + 2*Math.sin(t*1.7)), a * 0.25*Math.sin(t*0.5)];
function cam(el, x, y, s, r) { el.style.transform = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) rotate(${r.toFixed(3)}deg) scale(${s.toFixed(4)})`; }
function rng(s) { let x = s % 2147483647 || 1; return () => (x = (x * 16807) % 2147483647) / 2147483647; }

// ---- 2.5D camera. layers: [{el, z}] (z = depth relative to the focus plane, 0 = in focus, + = farther, - = nearer).
// cam: {x, y, zoom, rot, focus (z that is sharp, default 0), dof (blur px per unit of |z-focus|, default 6)}
// Parallax: nearer layers move and scale more. Each el should be a full-frame 1080x1920 box.
const CAM = {
  apply(layers, c) {
    const focus = c.focus ?? 0, dof = c.dof ?? 6, zoom = c.zoom ?? 1, rot = c.rot ?? 0;
    for (const L of layers) {
      const k = 1 / (1 + L.z * 0.35);             // depth factor: z=0 -> 1, far -> small, near (z<0) -> big
      const s = 1 + (zoom - 1) * k * (L.z < 0 ? 1.6 : 1);
      const x = (c.x ?? 0) * k, y = (c.y ?? 0) * k;
      L.el.style.transformOrigin = '540px 960px';
      L.el.style.transform = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) rotate(${(rot * k).toFixed(3)}deg) scale(${s.toFixed(4)})`;
      const b = Math.abs(L.z - focus) * dof + (L.extraBlur || 0);
      L.el.style.filter = b > 0.3 ? `blur(${b.toFixed(1)}px)` : 'none';
    }
  }
};
