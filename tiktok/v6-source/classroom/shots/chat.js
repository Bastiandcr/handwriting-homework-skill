'use strict';
// chat (0.00-2.05): motion-graphics opener on the chalkboard. Prompt is typed, answer streams,
// the printout drops in with weight, everything leaves with a push up + motion blur.
(() => {
  // strong curves (Emil): ease-out for entrances, ease-in-out for moves, ease-in only for the exit push
  function bez(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx, cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const X = u => ((ax * u + bx) * u + cx) * u, Y = u => ((ay * u + by) * u + cy) * u;
    return x => { x = clamp(x); let lo = 0, hi = 1, u = x; for (let i = 0; i < 22; i++) { u = (lo + hi) / 2; if (X(u) < x) lo = u; else hi = u; } return Y(u); };
  }
  const eo = bez(.23, 1, .32, 1), eio = bez(.77, 0, .175, 1), ein = bez(.7, 0, .84, 0);

  const PROMPT = 'Schreib mir eine Erörterung über Richter Adam. Eine Seite, bitte.';
  const ANSWER = 'Gerne! Hier ist deine Erörterung: „Ist Richter Adam eine komische Figur?“ Eine Seite, fertig zum Ausdrucken.';
  const T = { type: [0.10, 0.75], send: 0.76, ans: [0.80, 1.15], drop: 1.10, land: 1.30, settle: 1.55, out: [1.80, 2.05] };

  // indieflower.woff2 is only the latin-ext subset (no a-z): add the latin subset under the same family
  const css = `
@font-face{font-family:Indie;src:url(indieflower-latin.woff2) format('woff2')}
.ch-h1{position:absolute;left:30px;right:30px;top:150px;text-align:center;font-family:IDB;font-size:86px;line-height:1.08;color:#fff;letter-spacing:-2px;text-shadow:0 6px 26px rgba(0,0,0,.5)}
.ch-h1 .w{display:inline-block;margin:0 .09em;will-change:transform}
.ch-box{display:inline-block;background:#F7D94C;color:#1B1B18;padding:0 18px;border-radius:14px;text-shadow:none;line-height:1.04;box-shadow:0 12px 36px rgba(247,217,76,.32)}
.ch-card{position:absolute;left:70px;top:446px;width:940px;height:640px;background:#fff;border-radius:38px;transform-origin:50% 30%;
  box-shadow:0 46px 90px rgba(0,0,0,.5),0 6px 14px rgba(0,0,0,.25);font-family:IDS;color:#1d1d1f;overflow:hidden}
.ch-bar{height:96px;display:flex;align-items:center;gap:18px;padding:0 36px;border-bottom:1px solid #ececec;font-size:31px;color:#3a3a3a}
.ch-av{width:46px;height:46px;border-radius:50%;background:#1d1d1f;position:relative;flex:none}
.ch-av::after{content:'';position:absolute;inset:13px;border-radius:50%;border:3px solid #fff}
.ch-me{position:absolute;right:34px;top:126px;max-width:720px;background:#f1f1f1;border-radius:32px;padding:22px 30px;font-size:36px;line-height:1.3;transform-origin:100% 100%}
.ch-ai{position:absolute;left:34px;right:56px;top:330px;font-size:32px;line-height:1.45;color:#2a2a2a;display:flex;gap:20px}
.ch-ai .ch-av{width:40px;height:40px;margin-top:4px}.ch-ai .ch-av::after{inset:11px}
.ch-ai .w{opacity:0;display:inline-block;white-space:pre}
.ch-in{position:absolute;left:30px;right:30px;bottom:26px;min-height:84px;border-radius:42px;background:#f4f4f4;padding:20px 104px 20px 34px;font-size:34px;line-height:1.3;color:#1d1d1f}
.ch-in .ph{color:#9a9a9a}
.ch-send{position:absolute;right:13px;bottom:13px;width:58px;height:58px;border-radius:50%;background:#1d1d1f}
.ch-send svg{left:15px;top:15px}
.ch-caret{display:inline-block;width:3px;height:1.05em;background:#1d1d1f;vertical-align:-.16em;margin-left:2px}
.ch-dim{position:absolute;inset:0;background:#0E1714;opacity:0;pointer-events:none}
.ch-sheet{position:absolute;left:0;top:0;width:760px;height:1075px;background:#FDFDFB;padding:64px 70px;font-family:Indie;color:#1E2A55;transform-origin:50% 50%}
.ch-sheet .m{display:flex;justify-content:space-between;font-size:19px;opacity:.8;margin-bottom:28px}
.ch-sheet h1{font-family:Indie;font-weight:400;font-size:31px;line-height:1.25;margin-bottom:18px}
.ch-sheet p{font-size:21.5px;line-height:1.5;margin-bottom:12px}
.ch-sheet .f{position:absolute;bottom:34px;left:0;right:0;text-align:center;font-size:17px;opacity:.6}
.ch-bg{position:absolute;inset:-60px;}
.ch-bg canvas,.ch-bg img{position:absolute;left:0;top:0;width:1200px;height:2040px;object-fit:cover}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  ['20px Indie', '600 40px Caveat', '700 30px Kalam', '40px IDS', '40px IDB'].forEach(f => document.fonts.load(f));   // shots start hidden: request fonts before window.ready

  // fallback chalkboard (used under ../board.png; shows if the png is missing)
  function boardCanvas() {
    const c = document.createElement('canvas'); c.width = 1200; c.height = 2040; const g = c.getContext('2d'); const r = rng(42);
    const grd = g.createLinearGradient(0, 0, 1200, 2040); grd.addColorStop(0, '#34544A'); grd.addColorStop(1, '#22392F');
    g.fillStyle = grd; g.fillRect(0, 0, 1200, 2040);
    for (let i = 0; i < 26; i++) {           // wiped chalk smears
      const x = r() * 1200, y = r() * 2040, w = 300 + r() * 600, h = 60 + r() * 160;
      const rg = g.createRadialGradient(x, y, 0, x, y, w / 2); rg.addColorStop(0, `rgba(230,236,226,${0.04 + r() * 0.05})`); rg.addColorStop(1, 'rgba(230,236,226,0)');
      g.save(); g.translate(x, y); g.scale(1, h / w); g.translate(-x, -y); g.fillStyle = rg; g.beginPath(); g.arc(x, y, w / 2, 0, 7); g.fill(); g.restore();
    }
    g.strokeStyle = 'rgba(235,240,230,.05)'; g.lineCap = 'round';
    for (let i = 0; i < 40; i++) { g.lineWidth = 2 + r() * 5; g.beginPath(); let x = r() * 1200, y = r() * 2040; g.moveTo(x, y);
      for (let k = 0; k < 5; k++) { x += 20 + r() * 60; y += (r() - .5) * 40; g.lineTo(x, y); } g.stroke(); }
    const im = g.getImageData(0, 0, 1200, 2040), d = im.data;
    for (let i = 0; i < d.length; i += 4) { const n = (r() - .5) * 18; d[i] += n; d[i + 1] += n; d[i + 2] += n; }
    g.putImageData(im, 0, 0); return c;
  }

  const R = {};
  SHOT('chat', {
    build(root) {
      const bgL = document.createElement('div'); bgL.className = 'layer'; root.appendChild(bgL);
      const bg = document.createElement('div'); bg.className = 'ch-bg'; bgL.appendChild(bg);
      bg.appendChild(boardCanvas());
      const img = document.createElement('img'); img.src = '../board.png'; img.onerror = () => img.remove(); bg.appendChild(img);
      const shade = document.createElement('div'); shade.style.cssText = 'position:absolute;inset:0;background:radial-gradient(ellipse 90% 70% at 30% 35%, rgba(255,233,176,.10), rgba(8,14,12,.45) 70%, rgba(6,10,9,.7) 100%)';
      bg.appendChild(shade);
      const uiL = document.createElement('div'); uiL.className = 'layer'; root.appendChild(uiL);
      const ui = document.createElement('div'); ui.className = 'layer'; uiL.appendChild(ui);
      ui.innerHTML = `
<svg width="0" height="0" style="position:absolute"><filter id="ch-mb" x="-10%" y="-40%" width="120%" height="180%"><feGaussianBlur id="ch-mbg" stdDeviation="0 0"/></filter>
<filter id="ch-mb2" x="-10%" y="-40%" width="120%" height="180%"><feGaussianBlur id="ch-mbg2" stdDeviation="0 0"/></filter></svg>
<div class="ch-h1"><span class="w">Die</span><span class="w">Hausaufgabe</span><br><span class="w">macht</span><span class="w ch-box">ChatGPT</span></div>
<div class="ch-card"><div class="ch-bar"><div class="ch-av"></div>Neuer Chat</div>
  <div class="ch-me"></div>
  <div class="ch-ai"><div class="ch-av"></div><div class="tx"></div></div>
  <div class="ch-in"><span class="tx"></span><span class="ch-caret"></span><span class="ph">Nachricht schreiben</span>
    <div class="ch-send"><svg width="28" height="28" viewBox="0 0 28 28"><path d="M14 23V6M6.5 13 14 5.5 21.5 13" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/></svg></div></div>
  <div class="ch-dim"></div></div>
<div class="ch-sheet"><div class="m"><span>${SHEET_TEXT.meta[0]}</span><span>${SHEET_TEXT.meta[1]}</span></div><h1>${SHEET_TEXT.title}</h1>${SHEET_TEXT.paras.map(p => `<p>${p}</p>`).join('')}<div class="f">1</div></div>`;
      const q = s => ui.querySelector(s);
      Object.assign(R, { bgL, uiL, ui, bg, words: [...ui.querySelectorAll('.ch-h1 .w')], card: q('.ch-card'), me: q('.ch-me'), ai: q('.ch-ai .tx'),
        inTx: q('.ch-in .tx'), caret: q('.ch-caret'), ph: q('.ch-in .ph'), send: q('.ch-send'), dim: q('.ch-dim'), sheet: q('.ch-sheet'),
        mbg: q('#ch-mbg'), mbg2: q('#ch-mbg2'), aiAv: q('.ch-ai .ch-av') });
      R.me.textContent = PROMPT;
      R.ai.innerHTML = ANSWER.split(' ').map(w => `<span class="w">${w} </span>`).join('');
      R.aw = [...R.ai.querySelectorAll('.w')];
      // human typing rhythm: jittered per-char times, pauses after spaces/punctuation, normalised into T.type
      const r = rng(5); let acc = 0; R.ct = [...PROMPT].map(ch => (acc += (0.6 + r() * 0.8) * (/[ .,]/.test(ch) ? 1.6 : 1)));
      R.ct = R.ct.map(v => mix(T.type[0], T.type[1], v / acc));
    },
    render(lt, t) {
      // --- headline: words pop with a non-uniform stagger, the yellow box is the lead and gets the overshoot
      const hd = [0.00, 0.04, 0.10, 0.17];
      R.words.forEach((w, i) => {
        const k = lin(t, hd[i], hd[i] + (i === 3 ? 0.30 : 0.22)); const kb = i === 3 ? eBack(k) : eo(k);
        w.style.opacity = clamp(k * 2.2);
        w.style.transform = i === 3 ? `translateY(${(1 - kb) * 30}px) scale(${0.86 + 0.14 * kb}) rotate(${-6 * (1 - kb) - 1.5}deg)`
          : `translateY(${(1 - kb) * 36}px) scale(${0.94 + 0.06 * kb})`;
      });
      // --- chat card enters (one entrance for the container, content is already there)
      const kc = eo(lin(t, 0.0, 0.26));
      // --- typing into the input field
      const n = R.ct.filter(v => t >= v).length, typing = t < T.send;
      R.inTx.textContent = typing ? PROMPT.slice(0, n) : '';
      R.ph.style.display = n === 0 && typing ? 'inline' : 'none';
      R.caret.style.opacity = typing ? (n === 0 ? (Math.floor(t * 8) % 2 ? 0 : 1) : 1) : (Math.floor(t * 6) % 2 ? 0 : 1);
      const kp = lin(t, T.send - 0.02, T.send + 0.08); R.send.style.transform = `scale(${1 - 0.14 * Math.sin(Math.PI * kp)})`;
      // --- the message flies up into the thread
      const km = eo(lin(t, T.send, T.send + 0.14));
      R.me.style.opacity = t >= T.send ? clamp(km * 3) : 0;
      R.me.style.transform = `translateY(${(1 - km) * 330}px) scale(${0.94 + 0.06 * km})`;
      // --- the answer streams in, word by word
      R.aiAv.style.opacity = eo(lin(t, T.ans[0] - 0.03, T.ans[0] + 0.05));
      R.aw.forEach((w, i) => { const t0 = mix(T.ans[0], T.ans[1] - 0.05, Math.pow(i / R.aw.length, 0.9)); const k = eo(lin(t, t0, t0 + 0.07));
        w.style.opacity = k; w.style.transform = `translateY(${(1 - k) * 8}px)`; w.style.filter = k < 1 ? `blur(${((1 - k) * 4).toFixed(1)}px)` : 'none'; });
      // --- printout drops in with weight: accelerating fall, impact squash, one overshoot, settle
      const kf = lin(t, T.drop, T.land), fall = kf * kf;
      const d = t - T.land;
      let cy = mix(-760, 1108, fall), sc = mix(0.86, 0.72, fall), rot = mix(14, 4, fall), sx = 1, sy = 1, blurY = 0;
      if (t < T.land) blurY = t > T.drop ? 4 + 46 * kf : 0;
      else {
        const b = Math.exp(-d * 11) * Math.sin(d * 26);           // one damped bounce
        cy = 1108 - 26 * Math.max(0, b); rot = 4 - 3.2 * Math.exp(-d * 9) * Math.sin(d * 22 + 0.4);
        const sq = Math.pow(clamp(1 - d / 0.12), 2); sx = 1 + 0.035 * sq; sy = 1 - 0.045 * sq;
      }
      const cx = mix(640, 600, fall);
      const hgt = t < T.land ? 1 - fall : 0;
      R.sheet.style.display = t >= T.drop ? 'block' : 'none';
      R.sheet.style.transform = `translate(${cx - 380}px, ${cy - 537.5}px) rotate(${rot}deg) scale(${sc * sx}, ${sc * sy})`;
      R.sheet.style.boxShadow = `${18 + 60 * hgt}px ${26 + 80 * hgt}px ${40 + 70 * hgt}px rgba(4,8,6,${0.55 - 0.25 * hgt}), 2px 3px 6px rgba(0,0,0,${0.25 * (1 - hgt)})`;
      R.mbg2.setAttribute('stdDeviation', `0 ${blurY.toFixed(1)}`); R.sheet.style.filter = blurY > 0.3 ? 'url(#ch-mb2)' : 'none';
      // the card steps back when the sheet lands (depth: sheet is the new focus)
      const kd = eo(lin(t, T.land - 0.04, T.land + 0.25));
      R.card.style.opacity = clamp(kc * 1.6);
      R.card.style.transform = `translateY(${(1 - kc) * 90 - 18 * kd}px) scale(${(0.95 + 0.05 * kc) * (1 - 0.035 * kd)})`;
      R.dim.style.opacity = 0.28 * kd; R.card.style.filter = kd > 0.02 ? `blur(${(1.6 * kd).toFixed(1)}px)` : 'none';
      // --- camera: slow drift, tiny impact shake, then the push out (fast ease-in, vertical motion blur)
      const ko = Math.pow(lin(t, T.out[0], T.out[1]), 2.2);
      const sh = shake(t, T.land, 10, 0.3), dr = drift(t, 0.4);
      const cz = 1.0 + 0.025 * eio(lin(t, 0, 1.8));
      CAM.apply([{ el: R.bgL, z: 1.2, extraBlur: 2 }], { x: dr[0] + sh[0], y: dr[1] + sh[1] - 380 * ko, zoom: cz, rot: dr[2] + sh[2], dof: 0 });
      CAM.apply([{ el: R.uiL, z: 0 }], { x: dr[0] + sh[0], y: dr[1] + sh[1] - 1700 * ko, zoom: cz, rot: dr[2] + sh[2], dof: 0 });
      R.mbg.setAttribute('stdDeviation', `0 ${(60 * ko).toFixed(1)}`); R.ui.style.filter = ko > 0.01 ? 'url(#ch-mb)' : 'none';
    }
  });
})();
