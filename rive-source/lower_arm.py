"""Draws the lowered left arm from the other arm, and the body without the raised arm, and adds both to assets.js.
Run from the project folder: python rive-source/lower_arm.py (needs numpy and pillow)."""
import base64, json
from io import BytesIO
import numpy as np
from PIL import Image
t=open('rive-source/assets.js').read(); a=json.loads(t[t.index('{'):t.rindex('}')+1])
im=np.zeros((2048,2048,4),float); b=a['box']
src=Image.open(BytesIO(base64.b64decode(a['body'].split(',',1)[1]))).convert('RGBA')
im[b[1]:b[3],b[0]:b[2]]=np.asarray(src.resize((b[2]-b[0],b[3]-b[1])))
Y,X=np.mgrid[0:2048,0:2048].astype(float)
ez=lambda lo,hi,x:(lambda t:t*t*(3-2*t))(np.clip((x-lo)/(hi-lo),0,1))
C0=1026
C=1050-24*ez(640,900,Y)  # the middle of the body, a little to the right at the neck
# turn the letter on the palm round, so it reads correctly after mirroring
e=im.copy(); cx,cy,w,h=1474,1124,44,40
box=np.s_[cy-h:cy+h+1,cx-w:cx+w+1]; m=(1-ez(.78,1,np.abs(X-cx)/w))*(1-ez(.78,1,np.abs(Y-cy)/h))
e[box]=im[box]*(1-m[box][...,None])+im[box][:,::-1]*m[box][...,None]
xs=np.clip(2*C-X,0,2046); x0=np.floor(xs).astype(int); fr=(xs-x0)[...,None]; yi=Y.astype(int)
mir=e[yi,x0]*(1-fr)+e[yi,x0+1]*fr
# the left side is a little darker than the right side
L,R=[],[]
for y in range(1000,1300,10):
    for d in range(60,200,10): L.append(im[y,C0-d,:3]); R.append(im[y,C0+d,:3])
gain=np.mean(L,0)/np.mean(R,0); mir[...,:3]=np.clip(mir[...,:3]*(1+(gain-1)*.8),0,255)
# lowered arm: mirrored arm and shoulder, without the hip
arm=mir.copy(); mx=2*C-X
keep=(mx>1150)&(Y>560)&(Y<1300); hip=(Y>1062)&(mx<np.interp(Y,[1062,1100,1200],[1262,1292,1335]))
arm[...,3]*=keep*(~hip)
# body: near the raised arm use the mirrored chest, and cut along the mirrored armpit
body=im.copy(); k=((1-ez(880,1050,X))*ez(560,640,Y)*(1-ez(1000,1090,Y)))[...,None]
body[...,:3]=body[...,:3]*(1-k)+mir[...,:3]*k
# armpit edge (in mirrored-right coordinates): where the body ends and the arm begins
ys=[870,900,960,1010,1040,1075]; ex=[1294,1282,1260,1255,1256,1264]
left=2*C[:,:1]-np.interp(Y[:,0],ys,ex)[:,None]
orig=np.array([ (np.where(im[y,:,3]>128)[0][:1].tolist() or [0])[0] for y in range(2048)],float)[:,None]
f=ez(1000,1075,Y); left=left*(1-f)+orig*f
crisp=np.clip(X-left+.5,0,1)
soft=ez(2*C-1290,2*C-1190,X)               # shoulder melts into the arm behind it
s=1-ez(840,900,Y); edge=crisp*(1-s)+soft*s
use=(Y>560)&(Y<1080)&(X<1000)
shape=np.where(Y<680,im[...,3],np.maximum(im[...,3],mir[...,3]))
body[...,3]=np.where(use,np.minimum(edge*255,shape),im[...,3])
def out(x): return Image.fromarray(np.clip(x,0,255).astype(np.uint8),'RGBA')
def uri(picture):
    file=BytesIO(); picture.save(file,'WEBP',quality=92,method=6); return 'data:image/webp;base64,'+base64.b64encode(file.getvalue()).decode()
a['bodyDown']=uri(out(body).crop(tuple(b)))
a['armBox']=[384,560,960,1300]
a['armDown']=uri(out(arm).crop(tuple(a['armBox'])))
open('rive-source/assets.js','w').write(t[:t.index('{')]+json.dumps(a,indent=1)+t[t.rindex('}')+1:])
