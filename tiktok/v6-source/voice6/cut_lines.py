"""Cut the cloned narration (clone_all.wav, one seed_audio job) into lines.
Segment bounds from ffmpeg silencedetect; word times are syllable-proportional estimates."""
import json, numpy as np, soundfile as sf
from scipy.signal import resample_poly
x, sr = sf.read('clone_all.wav'); x = x.mean(1) if x.ndim > 1 else x
x = resample_poly(x, 2, 1); sr = 48000  # 24k -> 48k
# line -> list of (start,end,text) speech parts (seconds in clone_all.wav)
L = {
 'hook':   [(0.48,1.83,'Eine davon hab ich geschrieben,'),(2.63,3.97,'die andere eine KI.'),(4.90,5.33,'Welche?'),(6.23,7.43,"Schreib's in die Kommentare.")],
 'anders': [(8.52,8.89,'Das geht'),(9.43,10.27,'auch anders:'),(10.94,13.10,'Ich hab Claude meine echte Schrift beigebracht.')],
 'und':    [(14.25,14.53,'Und?')],
 'ab':     [(15.44,16.39,'A oder B?')],
 'bwar':   [(17.47,18.80,'B war die KI.')],
 'github': [(19.87,21.60,'Der Skill ist kostenlos'),(21.89,22.81,'auf GitHub.')],
 'profil': [(23.47,24.49,'Link im Profil.')],
 'stern':  [(25.86,27.38,'Lasst mir einen Stern da!')],
}
def syl(w):
    v='aeiouäöüyAEIOUÄÖÜY'; n=0; prev=False
    for c in w:
        isv=c in v
        if isv and not prev: n+=1
        prev=isv
    return max(n,1)
PAD=0.06
for name, parts in L.items():
    a=parts[0][0]-PAD; b=parts[-1][1]+PAD
    seg=x[int(a*sr):int(b*sr)].copy()
    f=int(0.015*sr); seg[:f]*=np.linspace(0,1,f); seg[-f:]*=np.linspace(1,0,f)
    sf.write(f'{name}.wav', np.stack([seg,seg],1), sr, subtype='PCM_16')
    words=[]
    for s,e,t in parts:
        ws=t.split(); tot=sum(syl(w) for w in ws); cur=s
        for w in ws:
            d=(e-s)*syl(w)/tot; words.append({'w':w,'s':round(cur-a,3),'e':round(cur+d-a,3)}); cur+=d
    json.dump({'text':' '.join(p[2] for p in parts),'dur':round(b-a,3),'words':words},open(f'{name}.words.json','w'),ensure_ascii=False,indent=1)
    print(name, round(b-a,2))
