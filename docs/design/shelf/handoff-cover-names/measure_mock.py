import json
from PIL import Image
W='/Users/josefbroz/Developer/senior_capstone/.claude/worktrees/batch/web/src/ui'
m={a['key']:a for a in json.load(open(W+'/art/watercolor/manifest.json'))['arts']}
im=Image.open('bare.png').convert('RGB'); R=json.load(open('rects.json'))
def lum(c):
    def f(v):
        v/=255; return v/12.92 if v<=.03928 else ((v+.055)/1.055)**2.4
    r,g,b=c; return .2126*f(r)+.7152*f(g)+.0722*f(b)
def cr(a,b):
    la,lb=lum(a),lum(b); return (max(la,lb)+.05)/(min(la,lb)+.05)
G={};T={};rep={}
for e in R:
    k=e['k']; ink=tuple(int(m[k]['coverInk'][i:i+2],16) for i in (1,3,5))
    x0,y0,x1,y1=[int(v*2) for v in e['n']]
    px=list(im.crop((x0,y0,x1,y1)).getdata()); cs=sorted(cr(ink,c) for c in px)
    p10=cs[len(cs)//50]; fr=sum(1 for v in cs if v<3)/len(cs)
    t=e['t']; tp=list(im.crop((int(t[0]*2),int(t[1]*2),int(t[2]*2),int(t[3]*2))).getdata())
    # ground: pixels under the title that read best against the ink, their median
    tp.sort(key=lambda c:-cr(ink,c)); top=tp[:len(tp)//8]
    g=tuple(sorted(c[i] for c in top)[len(top)//2] for i in range(3))
    G[k]='#%02x%02x%02x'%g; T[k]=fr>0.02; rep[k]=(round(p10,2),round(fr,3),round(cr(ink,g),1))
json.dump(G,open('ground.json','w')); json.dump(T,open('treat.json','w')); json.dump(rep,open('rep.json','w'))
for k,v in rep.items(): print(k,v,'ON' if T[k] else '')
