# Rebuild rest/quiz_assets/pageA.png and pageB.png (quiz pages A/B, texts unchanged from v5).
# The v5 page PNGs are not in the repo (*.png ignored: handwriting). Source: page A top = ../heft_crop.png (real page),
# rest of A and all of B = deskewed card crops from ../../handwriting-homework-tiktok-v2.mp4 (hook at 10.3 s, B title
# corner from 41.4 s where no badge covers it). Then: ink thresholded, old rules/shadows removed, uniform rules redrawn.
# usage (from rest/): python3 make_quiz_pages.py   needs opencv-python-headless, ffmpeg
import cv2, numpy as np, json, subprocess, os, tempfile
SRC=os.path.abspath('..')+'/'; OUT=os.path.abspath('quiz_assets')+'/'; os.makedirs(OUT,exist_ok=True)
TMP=tempfile.mkdtemp()+'/'; V=SRC+'../handwriting-homework-tiktok-v2.mp4'
for t in ('10.3','41.4'): subprocess.run(['ffmpeg','-v','error','-y','-ss',t,'-i',V,'-frames:v','1',TMP+f'f_{t}.png'],check=True)
def warp(f, rect, S=2.0):
    im=cv2.imread(TMP+f); (cx,cy),(w,h),ang=rect
    if w<h: w,h=h,w; ang+=90
    M=cv2.getRotationMatrix2D((cx,cy),ang,1.0)
    rot=cv2.warpAffine(im,M,(im.shape[1],im.shape[0]),flags=cv2.INTER_CUBIC,borderValue=(255,255,255))
    x0,y0=int(round(cx-w/2)),int(round(cy-h/2))
    return cv2.resize(rot[y0:y0+int(h),x0:x0+int(w)],None,fx=S,fy=S,interpolation=cv2.INTER_CUBIC)
def topage(card, ox, oy, s, H):
    M=np.float32([[1/s,0,-ox/s],[0,1/s,-oy/s]])
    return cv2.warpAffine(card,M,(1666,H),flags=cv2.INTER_AREA,borderValue=(253,253,251))
A=warp('f_10.3.png',((523.94,698.98),(989.48,348.13),-2.161)); B=warp('f_10.3.png',((525.42,1080.40),(333.14,989.16),-88.19)); L=warp('f_41.4.png',((539.50,758.54),(959.57,297.76),-1.0086))
pa=topage(A,95,110,1.108,510)
heft=cv2.imread(SRC+'heft_crop.png')
hh=heft[:, :1666]
# blend heft over top region with feather at bottom
top=360
mask=np.zeros((510,1666),np.float32); mask[:top-20]=1
for i in range(20): mask[top-20+i]=1-i/20
base=pa.astype(np.float32); hp=np.full_like(base,0); hp[:336]=hh[:336]
# heft only 336 tall: below 336 keep base
mask[336:]=0
pa2=(base*(1-mask[...,None])+hp*mask[...,None])

pb=topage(B,95,108,1.109,482)

# align learn crop to pageB via ORB affine
g1=cv2.cvtColor(L,cv2.COLOR_BGR2GRAY); g2=cv2.cvtColor(pb,cv2.COLOR_BGR2GRAY)
orb=cv2.ORB_create(5000); k1,d1=orb.detectAndCompute(g1,None); k2,d2=orb.detectAndCompute(g2,None)
m=sorted(cv2.BFMatcher(cv2.NORM_HAMMING,crossCheck=True).match(d1,d2),key=lambda x:x.distance)[:800]
p1=np.float32([k1[x.queryIdx].pt for x in m]); p2=np.float32([k2[x.trainIdx].pt for x in m])
M,inl=cv2.estimateAffinePartial2D(p1,p2,ransacReprojThreshold=3)

lw=cv2.warpAffine(L,M,(1666,482),flags=cv2.INTER_AREA,borderValue=(253,253,251))

pb2=pb.copy(); pb2[0:110,0:260]=lw[0:110,0:260]


W=json.load(open(SRC+'assets/words.json'))
def clean(img, key, out, M=40):
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY).astype(np.float32)
    ink=np.clip((175-g)/(175-70),0,1)   # 1 = full ink
    ink[ink<0.06]=0
    h,w=g.shape
    H,Wd=h+2*M,w+2*M
    paper=np.full((H,Wd),253.0,np.float32)
    # rules under each text line (median word bottom + 7), plus fill gaps at pitch
    bots=[]
    for ln in W[key]['lines']:
        bs=sorted(b[3] for b in ln); bots.append(bs[len(bs)//2]+5)
    rules=[]
    for i,b in enumerate(bots):
        rules.append(b)
        if i+1<len(bots):
            gap=bots[i+1]-b; n=round(gap/64)
            for k in range(1,n): rules.append(b+gap*k/n)
    for r in rules:
        y=int(round(r))+M; paper[y:y+2,:]=np.minimum(paper[y:y+2,:],222)
    ink2=np.zeros((H,Wd),np.float32); ink2[M:M+h,M:M+w]=ink
    col=np.array([28,24,22],np.float32)  # BGR near-black ink
    outimg=paper[...,None]*(1-ink2[...,None])+col*ink2[...,None]
    cv2.imwrite(OUT+out,outimg.astype(np.uint8)); print(out,outimg.shape, rules)
clean(pa2.astype(np.uint8),'pageA','pageA.png')
clean(pb2,'pageB','pageB.png')
