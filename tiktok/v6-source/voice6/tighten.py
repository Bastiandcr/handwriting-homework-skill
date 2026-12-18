"""Build tightened narration lines (gaps between speech parts shortened) + word times.
Output: <name>_t.wav and timing.json {name:{dur, words:[{w,s,e}]}} (line-local seconds)."""
import json, numpy as np, soundfile as sf
from scipy.signal import resample_poly
import importlib.util, sys
spec=importlib.util.spec_from_file_location('c','cut_lines.py')
src=open('cut_lines.py').read().split('PAD=0.06')[0]   # reuse L and syl only
ns={}; exec(src, ns); L=ns['L']; syl=ns['syl']
x, sr = sf.read('clone_all.wav'); x = x.mean(1) if x.ndim > 1 else x
x = resample_poly(x, 2, 1); sr = 48000
GAP={'hook':0.12,'anders':0.14,'github':0.10}
PAD=0.05; out={}
for name, parts in L.items():
    g=GAP.get(name,0.0); pieces=[]; words=[]; t=PAD
    pieces.append(np.zeros(int(PAD*sr)))
    for i,(s,e,txt) in enumerate(parts):
        a=s-0.02; b=e+0.03
        seg=x[int(a*sr):int(b*sr)].copy(); f=int(0.01*sr)
        seg[:f]*=np.linspace(0,1,f); seg[-f:]*=np.linspace(1,0,f)
        ws=txt.split(); tot=sum(syl(w) for w in ws); cur=t+0.02
        for w in ws:
            d=(e-s)*syl(w)/tot; words.append({'w':w,'s':round(cur,3),'e':round(cur+d,3)}); cur+=d
        pieces.append(seg); t+=len(seg)/sr
        if i<len(parts)-1: pieces.append(np.zeros(int(g*sr))); t+=g
    pieces.append(np.zeros(int(PAD*sr))); y=np.concatenate(pieces)
    sf.write(f'{name}_t.wav', np.stack([y,y],1), sr, subtype='PCM_16')
    out[name]={'dur':round(len(y)/sr,3),'text':' '.join(p[2] for p in parts),'words':words}
    print(name, out[name]['dur'])
json.dump(out,open('timing.json','w'),ensure_ascii=False,indent=1)
