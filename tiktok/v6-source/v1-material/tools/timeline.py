"""Build vid/timeline.js. With voice/line_N.wav present, uses their real lengths (and word timings from
voice/line_N.words.json if present); otherwise estimates timings from text."""
import json, os, re, wave, sys
V='/tmp/claude-0/s/298263313523/scratchpad/vid'
LINES=[
 ('hook',   "Eine dieser Seiten hab ich mit der Hand geschrieben. Die andere hat eine KI gemacht."),
 ('zoom',   "Schreib in die Kommentare: A oder B? Auflösung kommt gleich."),
 ('upload', "Ich hab Claude einfach eine alte Seite aus meinem Heft gegeben."),
 ('cut',    "Der Skill schneidet meine echten Buchstaben aus, kein Font, und fragt, was ich schreiben will."),
 ('page',   "Am Ende kommt eine Seite raus: meine Schrift, mein Papier, meine Tintenfarbe."),
 ('reveal', "B war die KI. Hättet ihr's gewusst?"),
 ('learn',  "Und klar: Verstehen muss man den Text trotzdem selbst."),
 ('github', "Der Skill ist kostenlos auf GitHub. Wenn er euch gefällt, lasst mir einen Stern da!"),
]
# minimum scene lengths so the animations have room; extra time after the voice line
MIN={'hook':3.6,'zoom':3.8,'upload':3.9,'cut':5.9,'page':5.6,'reveal':3.9,'learn':3.6,'github':5.8}
TAIL={'reveal':0.55,'github':1.9,'learn':0.35}
GAP=0.12

def est_words(text, rate=15.5):
    out=[]; t=0.0
    for w in text.split():
        d=(len(re.sub(r'\W','',w))+1.2)/rate
        out.append([w,round(t,3),round(t+d,3)]); t+=d
        if w[-1] in ',:': t+=0.16
        elif w[-1] in '.?!': t+=0.30
    return out, t-0.30

def wav_len(p):
    with wave.open(p) as f: return f.getnframes()/f.getframerate()

scenes=[]; t=0.0
for i,(sid,text) in enumerate(LINES):
    wp=f'{V}/voice/line_{i}.wav'; jp=f'{V}/voice/line_{i}.words.json'
    if os.path.exists(wp):
        dur=wav_len(wp)
        if os.path.exists(jp): words=json.load(open(jp))
        else:
            words,ed=est_words(text); k=dur/max(ed,0.1)
            words=[[w,round(a*k,3),round(b*k,3)] for w,a,b in words]
    else:
        words,dur=est_words(text); wp=None
    pre=0.08 if i==0 else {'reveal':0.75,'zoom':0.15}.get(sid,0.22)
    vs=t+pre
    end=max(vs+dur+GAP+TAIL.get(sid,0), t+MIN[sid])
    scenes.append(dict(id=sid,start=round(t,3),end=round(end,3),vs=round(vs,3),ve=round(vs+dur,3),text=text,
                       wav=wp, words=[[w,round(vs+a,3),round(vs+b,3)] for w,a,b in words]))
    t=end
total=round(t,3)
json.dump(dict(total=total,scenes=scenes),open(V+'/timeline.json','w'),ensure_ascii=False,indent=1)
open(V+'/timeline.js','w').write('window.TL='+json.dumps(dict(total=total,scenes=scenes),ensure_ascii=False)+';')
print('total',total); [print(f"{s['id']:7s} {s['start']:6.2f}-{s['end']:6.2f} voice {s['vs']:.2f}-{s['ve']:.2f} {'wav' if s['wav'] else 'est'}") for s in scenes]
