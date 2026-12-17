import json, pickle, sys, os
import numpy as np
from PIL import Image
W='/tmp/claude-0/s/298263313523/scratchpad/hw_work'
OUT='/tmp/claude-0/s/298263313523/scratchpad/vid/assets/letters'
os.makedirs(OUT, exist_ok=True)
C=pickle.load(open(W+'/clusters.pkl','rb')); J=json.load(open(W+'/clusters.json'))
im=np.asarray(Image.open('/tmp/claude-0/s/298263313523/scratchpad/vid/assets/pageA.png').convert('L')).astype(float)
pick={'e':[11,15],'n':[5],'h':[22,24],'i':[29],'s':[31],'u':[7],'t':[36],'r':[9]}
res={}
for tok,cls in pick.items():
    lst=[]
    for cn in cls:
        for li,i in J[str(cn)]:
            cl=[c for w in C[li] for c in w]; c=cl[i]
            x0,y0,x1,y1=[int(c[k]) for k in ('x0','y0','x1','y1')]
            pad=3; x0-=pad; y0-=pad; x1+=pad; y1+=pad
            g=im[y0:y1,x0:x1]
            a=np.clip((200-g)/150,0,1)
            rgba=np.zeros(g.shape+(4,),np.uint8); rgba[...,:3]=20; rgba[...,3]=(a*255).astype(np.uint8)
            fn=f'{tok}_{len(lst)}.png'; Image.fromarray(rgba).save(OUT+'/'+fn)
            lst.append(dict(f=fn,x=x0,y=y0,w=x1-x0,h=y1-y0))
    res[tok]=lst[:7]
json.dump(res,open(OUT+'/letters.json','w'))
print({k:len(v) for k,v in res.items()})
