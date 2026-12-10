import json, numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS=None
W='/Users/josefbroz/Developer/senior_capstone/.claude/worktrees/batch/web/src/ui/art/watercolor/'
man={a['key']:a for a in json.load(open(W+'manifest.json'))['arts']}
A=np.asarray(Image.open('all.png').convert('RGB')).astype(int); Bm=np.asarray(Image.open('allbare.png').convert('RGB'))
R=json.load(open('allrects.json')); L=json.load(open('all.json'))
def lin(c):
    c=c/255.; return np.where(c<=.03928,c/12.92,((c+.055)/1.055)**2.4)
def Y(a): a=lin(a.astype(float)); return .2126*a[...,0]+.7152*a[...,1]+.0722*a[...,2]
def Ls(y): return np.where(y>216/24389,116*np.cbrt(y)-16,y*24389/27)
out=[]
for i,e in enumerate(R):
    ln=e['lines']; l=int(min(x[0] for x in ln)*2)-6; t=int(min(x[1] for x in ln)*2)-6; r=int(max(x[2] for x in ln)*2)+6; b=int(max(x[3] for x in ln)*2)+6
    a=A[t:b,l:r]; bb=Bm[t:b,l:r].astype(int)
    g=(np.abs(a-bb).sum(-1)>60)
    gm=Image.fromarray((g*255).astype('uint8'))
    halo=np.asarray(gm.filter(ImageFilter.MaxFilter(7)))>0   # ~3px at 2x (1.5 css px) around strokes
    ring=halo & ~g
    under=np.asarray(gm.filter(ImageFilter.MaxFilter(3)))>0 | halo  # glyph + halo = paint behind letters
    paint=bb[halo]
    ink=Y(np.array([[[int(man[L[i][0]]['coverInk'][k:k+2],16) for k in (1,3,5)]]]))[0,0]
    y=Y(paint.reshape(-1,1,3)).ravel(); cr=(np.maximum(y,ink)+.05)/(np.minimum(y,ink)+.05)
    Lv=Ls(y)
    out.append({f'h{c}':round(float((cr<c).mean()),4) for c in (2,2.5,3,3.5,4,4.5)} | {'hmed':round(float(np.median(cr)),2),'hsd':round(float(Lv.std()),2),'hp10':round(float(np.percentile(cr,10)),2)})
json.dump(out,open('glyph.json','w')); print(len(out), out[177], out[173])
