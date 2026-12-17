import numpy as np
from PIL import Image
from scipy import ndimage
A='/tmp/claude-0/s/298263313523/scratchpad/vid/assets/'
for n in ('pageA','pageB'):
    g=np.asarray(Image.open(A+n+'.png').convert('L')).astype(float)
    ink=np.clip((185-g)/120,0,1)              # ink alpha
    inkmask=ndimage.binary_dilation(g<190, iterations=2)
    paper=g.copy()
    for y in range(g.shape[0]):
        row=g[y][~inkmask[y]]
        paper[y][inkmask[y]]=np.median(row) if row.size else 255
    Image.fromarray(paper.clip(0,255).astype(np.uint8)).convert('RGB').save(A+n+'_paper.png')
    rgba=np.zeros(g.shape+(4,),np.uint8); rgba[...,:3]=18; rgba[...,3]=(ink*255).astype(np.uint8)
    Image.fromarray(rgba).save(A+n+'_ink.png')
print('ok')
