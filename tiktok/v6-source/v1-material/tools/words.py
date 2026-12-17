import json, sys
import numpy as np
from PIL import Image
from scipy import ndimage
A='/tmp/claude-0/s/298263313523/scratchpad/vid/assets/'
out={}
for name in ('pageA','pageB'):
    g=np.asarray(Image.open(A+name+'.png').convert('L')).astype(float)
    ink=g<120
    ink[:, :8]=False; ink[:, -8:]=False
    rows=ink.sum(1)
    lab,n=ndimage.label(ink)
    objs=ndimage.find_objects(lab)
    # group components into words: dilate horizontally
    dil=ndimage.binary_dilation(ink, structure=np.ones((9,19)))
    wl,wn=ndimage.label(dil)
    words=[]
    for sl in ndimage.find_objects(wl):
        y0,y1=sl[0].start,sl[0].stop; x0,x1=sl[1].start,sl[1].stop
        if (x1-x0)<12 or (y1-y0)<12: continue
        words.append([x0,y0,x1,y1])
    # assign lines by baseline cluster (center y)
    words.sort(key=lambda b:(b[1]+b[3])/2)
    lines=[]
    for b in words:
        cy=(b[1]+b[3])/2
        if lines and abs(cy-lines[-1]['cy'])<30: lines[-1]['w'].append(b); lines[-1]['cy']=np.mean([(q[1]+q[3])/2 for q in lines[-1]['w']])
        else: lines.append({'cy':cy,'w':[b]})
    for L in lines: L['w'].sort(key=lambda b:b[0])
    out[name]={'size':[g.shape[1],g.shape[0]],'lines':[[list(map(int,b)) for b in L['w']] for L in lines]}
    print(name, [len(L['w']) for L in lines], [int(L['cy']) for L in lines])
json.dump(out,open(A+'words.json','w'))
