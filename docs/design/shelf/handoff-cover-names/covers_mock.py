import json,sys,os
W='/Users/josefbroz/Developer/senior_capstone/.claude/worktrees/batch/web/src/ui'
m={a['key']:a for a in json.load(open(W+'/art/watercolor/manifest.json'))['arts']}
B=[('thread','Expecting my dreams to come true','Elizabeth Clayborne'),('umbrellas','Your health data should pay you','Mark Gorski'),
('sea-cliffs','Deciding not to invest at all','Halle Tecco'),('lakefront','Where a market will be','Peter Tippett'),
('sunflowers','Improving hardware that already exists','Pavan Kota'),('flock','Headfirst from a garage','Amr Salah'),
('koi','The quiet founder','Omar Haddad'),('city','Night shift medicine','Priya Raman'),('ink','Small bets','Elena Ortiz'),
('rain','Learning to listen','Sam Okafor'),('bloom','A second lab','Marcus Cole'),('stars','Building in public schools','Dana Whitfield')]
G=json.load(open('ground.json')) if os.path.exists('ground.json') else {}
T=json.load(open('treat.json')) if os.path.exists('treat.json') else {}
mode=sys.argv[1]; out=sys.argv[2]
ff=''.join(f"@font-face{{font-family:BC;font-weight:{w};src:url(file://{W}/fonts/barlowcondensed-{w}-latin.woff2)}}" for w in (700,800))
css=ff+'''body{margin:0;background:#fafaf7;padding:24px;display:flex;flex-wrap:wrap;gap:28px;width:1240px}
.book{position:relative;width:176px;height:257px}
.cv{position:absolute;inset:0;border:2px solid #111;border-radius:3px;overflow:hidden;display:flex;flex-direction:column;padding:20px 13px 14px 18px;box-sizing:border-box}
.cv img{position:absolute;left:-2px;top:-2px;width:calc(100% + 4px);height:calc(100% + 4px);object-fit:cover}
.cv::before{content:"";position:absolute;z-index:1;left:8px;top:0;bottom:0;width:1.5px;background:#111}
.t{position:relative;z-index:2;margin:0;font:800 29px/.92 BC;letter-spacing:.01em;text-transform:uppercase;text-wrap:balance;color:var(--ink)}
.n{position:relative;z-index:2;align-self:flex-start;margin:8px 0 0 -3px;padding:2px 3px 1px;font:700 13px/1.15 BC;letter-spacing:.16em;text-transform:uppercase;color:var(--ink)}
.bare .n{color:transparent}.bare .t{color:transparent}
/* A: a flat wash of the cover's own ground, soft-edged by a mask */
/* B: a dot screen in the ground colour */
.B .on.n::after{content:"";position:absolute;z-index:-1;inset:-1px -3px;background:var(--g);opacity:.0}
.A .on.n::before{content:"";position:absolute;z-index:-1;inset:-12px -26px -12px -22px;background:var(--g);-webkit-mask:radial-gradient(closest-side,#000 58%,transparent);mask:radial-gradient(closest-side,#000 58%,transparent)}
.B .on.n::before{content:"";position:absolute;z-index:-1;inset:-12px -26px -12px -22px;background:radial-gradient(circle,var(--g) 1.45px,transparent 1.7px) 0 0/3px 3px;-webkit-mask:radial-gradient(closest-side,#000 58%,transparent);mask:radial-gradient(closest-side,#000 58%,transparent)}
.L .on.n{background:var(--g)}
/* C: a crisp label in the ground colour, square like the book */
.C .on.n{-webkit-text-stroke:3.5px var(--g);paint-order:stroke fill}
'''
JS='''<script>document.fonts.ready.then(()=>{document.querySelectorAll('.L .on.n').forEach(n=>{const r=document.createRange();r.selectNodeContents(n);const w=Math.max(...[...r.getClientRects()].map(x=>x.width));n.style.width=Math.ceil(w+6)+'px';n.style.boxSizing='border-box';n.style.textWrap='nowrap'.replace('nowrap','wrap')})})</script>'''
h=[f'<!doctype html><meta charset=utf-8><style>{css}</style><body class="{mode}">']
for k,t,n in B:
    a=m[k]; on=' on' if T.get(k) else ''
    h.append(f'<div class="book" id="{k}" style="--ink:{a["coverInk"]};--g:{G.get(k,"#fff")}"><div class="cv"><img src="file://{W}/art/watercolor/{a["cover"]}"><p class="t">{t}</p><p class="n{on}">{n}</p></div></div>')
open(out,'w').write(''.join(h)+JS)
