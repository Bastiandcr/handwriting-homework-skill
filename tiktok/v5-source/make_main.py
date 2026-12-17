#!/usr/bin/env python3
"""Build main.html (v5 main part) from the v1 project's index.html.

v5 palette, used everywhere: chalkboard green, chalk white, paper white, ONE yellow, ONE red.
Also does at the source what v4's recut.py did to the pixels: no burned-in subtitles, no pointing
hand on the A/B pages, no stand-alone emoji, "Link im Profil" end card without Watch/Fork/Star.
Colour wipes between scenes become sponge wipes on the chalkboard.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'index.html'), encoding='utf-8').read()

YEL, RED, INK, CHALK = '#F7D94C', '#E8413A', '#1B1B18', '#EEF1EA'

R = [
    # ---------- CSS
    ('.head .hl{background:#FFE14D;color:#15121F;', f'.head .hl{{background:{YEL};color:{INK};'),
    ('box-shadow:0 8px 30px rgba(255,225,77,.35)}', 'box-shadow:0 8px 30px rgba(247,217,76,.28)}'),
    ('.head .pk{color:#FF5C8A}', f'.head .pk{{color:{RED}}}\n.head .yl{{color:{YEL}}}'),
    ('#cap{position:absolute;', '#cap{display:none;position:absolute;'),
    ('.chip{position:absolute;left:14px;top:22px;width:68px;height:68px;border-radius:18px;background:#FFE14D;color:#15121F;',
     f'.chip{{position:absolute;left:14px;top:22px;width:68px;height:68px;border-radius:18px;background:{YEL};color:{INK};'),
    ('.lbox{position:absolute;border:3px solid #22D3EE;border-radius:5px;box-shadow:0 0 12px rgba(34,211,238,.9)}',
     f'.lbox{{position:absolute;border:3px solid {YEL};border-radius:5px;box-shadow:0 0 12px rgba(247,217,76,.9)}}'),
    ('color:#FF3B5C;border:12px solid #FF3B5C;', f'color:{RED};border:12px solid {RED};'),
    ('.q .opt.sel{background:#FFE14D;color:#15121F;border-color:#FFE14D}', f'.q .opt.sel{{background:{YEL};color:{INK};border-color:{YEL}}}'),
    # Claude chat: neutral ink instead of a fourth accent colour
    ('.phone .logo{width:54px;height:54px;border-radius:14px;background:#D97757;', f'.phone .logo{{width:54px;height:54px;border-radius:14px;background:{INK};'),
    ('.send{position:absolute;right:16px;top:16px;width:72px;height:72px;border-radius:50%;background:#D97757;',
     f'.send{{position:absolute;right:16px;top:16px;width:72px;height:72px;border-radius:50%;background:{INK};'),
    # GitHub card: dark and neutral, chalk-white text, no blue
    ('.gh{position:absolute;left:50px;top:430px;width:980px;height:880px;background:#0D1117;border:2px solid #30363D;',
     '.gh{position:absolute;left:50px;top:430px;width:980px;height:880px;background:#111814;border:2px solid rgba(238,241,234,.16);'),
    ('.gh .top{position:absolute;left:0;top:0;width:100%;height:92px;background:#010409;border-bottom:2px solid #30363D;',
     '.gh .top{position:absolute;left:0;top:0;width:100%;height:92px;background:#0B100D;border-bottom:2px solid rgba(238,241,234,.12);'),
    ('.gh .repo{position:absolute;left:40px;top:130px;font-size:40px;font-family:IDS;color:#4493F8}',
     f'.gh .repo{{position:absolute;left:40px;top:130px;font-size:40px;font-family:IDS;color:{CHALK}}}'),
    ('.gh .topic{display:inline-block;margin:0 10px 12px 0;padding:6px 20px;border-radius:30px;background:#121D2F;color:#4493F8;',
     f'.gh .topic{{display:inline-block;margin:0 10px 12px 0;padding:4px 18px;border-radius:30px;background:transparent;border:2px solid rgba(238,241,234,.35);color:{CHALK};'),
    # ---------- background: the chalkboard instead of colour blobs and grain
    ('<div id="bg"><div class="blob" id="b1"></div><div class="blob" id="b2"></div><div class="blob" id="b3"></div></div>',
     '<div id="bg"><img src="board.png" style="position:absolute;left:0;top:0;width:1080px;height:1920px"></div>'),
    ('<div id="wipe"></div><div id="wipe2"></div>',
     '<div id="wipe"></div><img id="wipe2" src="smear.png">'),
    ('<canvas id="grain" width="580" height="1000"></canvas>', '<canvas id="grain" width="580" height="1000" style="display:none"></canvas>'),
    ('#wipe,#wipe2{position:absolute;left:-300px;top:-400px;width:1500px;height:2800px}',
     '#wipe{position:absolute;inset:0;background:url(board.png);background-size:1080px 1920px}\n#wipe2{position:absolute;left:-160px;top:560px;width:1400px;opacity:0}'),
    ('function bgAt(t){', 'function bgAt(t){return;'),
    # ---------- headline token for yellow text
    ("else if(tok[0]==='+'){cls+=' mint';tok=tok.slice(1);}",
     "else if(tok[0]==='+'){cls+=' mint';tok=tok.slice(1);} else if(tok[0]==='='){cls+=' yl';tok=tok.slice(1);}"),
    # ---------- A/B
    ("AB.bA.style.cssText+='left:-30px;top:-36px;background:#7DD3FC';", f"AB.bA.style.cssText+='left:-30px;top:-36px;background:{INK};color:#fff';"),
    ("AB.bB.style.cssText+='left:-30px;top:-36px;background:#FDBA74';", f"AB.bB.style.cssText+='left:-30px;top:-36px;background:{INK};color:#fff';"),
    ("p.setAttribute('stroke','#FF3B5C')", f"p.setAttribute('stroke','{RED}')"),
    ("AB.stB=mk('div','sticker',L,'KI 🤖'); AB.stB.style.background='#FF3B5C';", f"AB.stB=mk('div','sticker',L,'KI'); AB.stB.style.background='{RED}';"),
    ("AB.stA=mk('div','sticker',L,'ICH ✍️'); AB.stA.style.background='#22C55E';", f"AB.stA=mk('div','sticker',L,'ICH'); AB.stA.style.background='{YEL}'; AB.stA.style.color='{INK}';"),
    ("const cols=['#FFE14D','#FF5C8A','#3DF5B0','#7DD3FC','#FFFFFF','#A78BFA'];", f"const cols=['{YEL}','#FFFFFF','{YEL}','{CHALK}','{RED}'];"),
    ("AB.pA=mk('div','pill',AB.poll,'A 🙋'); AB.pB=mk('div','pill',AB.poll,'B 🙋');", "AB.pA=mk('div','pill',AB.poll,'A'); AB.pB=mk('div','pill',AB.poll,'B');"),
    ("AB.pA.style.background='#7DD3FC';AB.pA.style.color='#15121F';AB.pB.style.background='#FDBA74';AB.pB.style.color='#15121F';",
     f"AB.pA.style.background='#fff';AB.pA.style.color='{INK}';AB.pB.style.background='#fff';AB.pB.style.color='{INK}';AB.pA.style.padding=AB.pB.style.padding='14px 46px';"),
    # hook: no pointing hand, no tap ripples (the cards still bump)
    ("show(AB.hand,lt>0.45);", "show(AB.hand,false);"),
    ("const ring=i%2===0?AB.ringA:AB.ringB; show(ring,true);", "const ring=i%2===0?AB.ringA:AB.ringB; show(ring,false);"),
    # zoom: no loupe, no speech-bubble emoji; pills centred
    ("show(AB.loupe,lt<1.4);", "show(AB.loupe,false);"),
    ("show(AB.poll,true); show(AB.cmt,true);", "show(AB.poll,true); show(AB.cmt,false);"),
    ("tf(AB.pA,{x:150,y:1290,", "tf(AB.pA,{x:330,y:1290,"),
    ("tf(AB.pB,{x:610,y:1290,", "tf(AB.pB,{x:600,y:1290,"),
    # ---------- headlines without emoji
    ("'Eine davon hab *ICH geschrieben. ~ ^Welche? 🤔'", "'Eine davon hab *ICH geschrieben. ~ =Welche?'"),
    ("'Kommentar: ~ *A oder *B 👇'", "'Kommentar: ~ *A oder *B'"),
    ("'*Schritt_1: ~ alte Notizen hochladen 📓'", "'*Schritt_1: ~ alte Notizen hochladen'"),
    ("'Er schneidet *MEINE ~ echten Buchstaben aus ✂️'", "'Er schneidet *MEINE ~ echten Buchstaben aus'"),
    ("'…und fragt, was ~ ich schreiben will 👇'", "'…und fragt, was ~ ich schreiben will'"),
    ("'Auf meinem ~ *eigenen Papier 📝'", "'Auf meinem ~ *eigenen Papier'"),
    ("'Auflösung … 🥁'", "'Auflösung …'"),
    ("'^B war die KI 🤯'", "'^B war die KI'"),
    ("'Hättet ihr’s gewusst? 👀'", "'Hättet ihr’s gewusst?'"),
    ("'Kostenlos auf ~ *GitHub ⭐'", "'Kostenlos auf ~ *GitHub'"),
    # ---------- upload
    ("'Hier, eine alte Seite aus meinem Heft 📓'", "'Hier, eine alte Seite aus meinem Heft'"),
    ("'Hab sie! Ich schneide jetzt deine echten Buchstaben aus ✂️'", "'Hab sie! Ich schneide jetzt deine echten Buchstaben aus.'"),
    ("background:#D97757';\n  this.ub", f"background:{INK}';\n  this.ub"),
    ("this.ring=mk('div','ring',e); this.ring.style.borderColor='#D97757';", f"this.ring=mk('div','ring',e); this.ring.style.borderColor='{YEL}';"),
    # ---------- cut
    ("this.beam.style.cssText='position:absolute;left:0;top:0;width:932px;height:8px;background:#22D3EE;box-shadow:0 0 30px 10px rgba(34,211,238,.8)';",
     f"this.beam.style.cssText='position:absolute;left:0;top:0;width:932px;height:8px;background:{YEL};box-shadow:0 0 30px 10px rgba(247,217,76,.75)';"),
    ("[['📚 Fach?',['Deutsch','Englisch','Bio'],0],['🎓 Klasse?',['8','9','10'],2],['🗣️ Stil?',['locker','sachlich'],1],['📏 Länge?',['½ Seite','1 Seite'],0]]",
     "[['Fach?',['Deutsch','Englisch','Bio'],0],['Klasse?',['8','9','10'],2],['Stil?',['locker','sachlich'],1],['Länge?',['½ Seite','1 Seite'],0]]"),
    # ---------- page
    ("'<span style=\"color:#888\">‹</span><span>Deutsch · Hausaufgabe</span><span style=\"margin-left:auto\">✏️ 🖍️ ⬚</span>'",
     "'<span style=\"color:#888\">‹</span><span>Deutsch · Hausaufgabe</span><span style=\"margin-left:auto;color:#999;letter-spacing:10px\">✎ ⌫</span>'"),
    ("this.speed=mk('div','pill',e,'⏩ Zeitraffer'); this.speed.style.cssText+='background:#FF5C8A;color:#fff;font-size:34px';",
     f"this.speed=mk('div','pill',e,'» Zeitraffer'); this.speed.style.cssText+='background:{INK};color:#fff;font-size:34px;border:3px solid rgba(255,255,255,.35)';"),
    ("this.imp=mk('div','pill',e,'✓ in Goodnotes importiert'); this.imp.style.cssText+='background:#22C55E;color:#fff;font-size:38px';",
     f"this.imp=mk('div','pill',e,'✓ in Goodnotes importiert'); this.imp.style.cssText+='background:#fff;color:{INK};font-size:38px';"),
    ("this.cols=['#141414','#1F44D0','#14824E','#7B3FE4'];", "this.cols=['#141414','#1F44D0','#C62828'];"),
    ("this.inkLab=mk('div','pill',e,'🎨 meine Tintenfarbe');", "this.inkLab=mk('div','pill',e,'meine Tintenfarbe');"),
    ("s.style.borderColor=sel?'#FFE14D':'rgba(255,255,255,.9)';", f"s.style.borderColor=sel?'{YEL}':'rgba(255,255,255,.9)';"),
    ("tf(s,{x:300+i*120,y:1110,", "tf(s,{x:378+i*120,y:1110,"),
    ("tf(this.inkLab,{x:300,y:1220,", "tf(this.inkLab,{x:355,y:1220,"),
    ("const fx=lerp(1150,300+120+42,kk)", "const fx=lerp(1150,378+120+42,kk)"),
    # ---------- github: end card straight away, no buttons, no finger, no star burst
    ("mk('div','top',g,'<span style=\"font-size:40px\">🐙</span><span>github.com</span>');",
     "mk('div','top',g,'<span style=\"display:inline-block;width:34px;height:34px;border-radius:50%;border:4px solid #9AA39D\"></span><span>github.com</span>');"),
    ("this.bw=mk('div','ghbtn',g,'👁️ Watch <span class=\"cnt\">0</span>');", "this.bw=mk('div','ghbtn',g,''); this.bw.style.display='none';"),
    ("this.bf=mk('div','ghbtn',g,'⑂ Fork <span class=\"cnt\">0</span>');", "this.bf=mk('div','ghbtn',g,''); this.bf.style.display='none';"),
    ("this.bs=mk('div','ghbtn',g,'');", "this.bs=mk('div','ghbtn',g,''); this.bs.style.visibility='hidden';"),
    ("im.style.cssText='position:absolute;left:40px;top:680px;width:900px;border-radius:14px;opacity:.95';",
     "im.style.cssText='position:absolute;left:40px;top:560px;width:900px;border-radius:14px;opacity:.97';"),
    ("this.link=mk('div','pill',e,'🔗 Link im Profil'); this.link.style.cssText+='background:#FFE14D;color:#15121F;font-size:58px;padding:20px 44px';",
     f"this.link=mk('div','pill',e,'Link im Profil'); this.link.style.cssText+='background:{YEL};color:{INK};font-size:58px;padding:20px 54px';"),
    ("show(this.finger,lt>ts-1.0&&lt<ts+0.8);", "show(this.finger,false);"),
    ("show(this.burst,d>0&&d<1.3);", "show(this.burst,false);"),
    ("const tl=Math.max(ts+0.7,S.ve-S.start+0.05); show(this.link,lt>tl); tf(this.link,{x:250,y:1330,",
     "const tl=0.25; show(this.link,lt>tl); tf(this.link,{x:315,y:1330,"),
    ("show(this.ty,lt>tl+0.3);", "show(this.ty,false);"),
    # ---------- sponge wipe instead of colour wipes
    ("""function updWipe(t){
  const w1=$('#wipe'),w2=$('#wipe2'); show(w1,false);show(w2,false);
  for(const w of WIPES){const d=t-w.t; if(d>-0.2&&d<0.2){const k=(d+0.2)/0.4; show(w1,true);show(w2,true); w1.style.background=w.c; w2.style.background='#15121F';
    tf(w1,{x:lerp(-1900,1900,eio(k)),r:14}); tf(w2,{x:lerp(-1900,1900,eio(clamp(k-0.12))),r:14,sx:0.25});}}
}""",
     """function updWipe(t){ // a sponge goes over the board: a band of clean board with a wet smear sweeps left to right
  const w1=$('#wipe'),w2=$('#wipe2'); show(w1,false);show(w2,false);
  for(const w of WIPES){const d=t-w.t; if(d>-0.24&&d<0.24){const k=(d+0.24)/0.48; show(w1,true);show(w2,true);
    const e=lerp(-60,160,eio(k)); // band: [e-60%, e]
    w1.style.webkitMaskImage=`linear-gradient(98deg, transparent ${e-78}%, black ${e-58}%, black ${e-8}%, transparent ${e+6}%)`;
    w2.style.opacity=(0.42*Math.sin(Math.PI*k)).toFixed(3);
    w2.style.webkitMaskImage=`linear-gradient(98deg, transparent ${e-70}%, black ${e-50}%, black ${e-4}%, transparent ${e+6}%)`;}}
}"""),
]

out = src
for a, b in R:
    n = out.count(a)
    if n != 1:
        sys.exit(f'expected exactly one match ({n} found): {a[:90]!r}')
    out = out.replace(a, b)

# file paths: render from this folder
out = out.replace("src:url('file:///home/user/handwriting-homework-skill/assets/Kalam-Regular.ttf')",
                  "src:url('file:///home/user/handwriting-homework-skill/assets/Kalam-Regular.ttf')")
open(os.path.join(HERE, 'main.html'), 'w', encoding='utf-8').write(out)
print('main.html written,', len(R), 'replacements')
