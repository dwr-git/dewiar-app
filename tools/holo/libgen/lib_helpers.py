# Помощники для описания элементов коллекции. Координаты: Y вверх, земля y=0, «лицом» вправо (+X).
import json, math, copy
ASSETS=[]
KEYMAP={'c':'color','d':'density','m':'motion','sc':'scale','rep':'repeat','rin':'r_in'}
def part(t,**kw):
    d={'type':t}
    for k,v in kw.items():
        if v is None: continue
        d[KEYMAP.get(k,k)]=v
    return d
def sph(r,pos=None,**k): return part('sphere',r=r,pos=pos,**k)
def cloud(r,pos=None,**k): return part('cloud',r=r,pos=pos,**k)
def box(w,h,dp,pos=None,**k): return part('box',size=[w,h,dp],pos=pos,**k)
def cyl(r,h,pos=None,**k): return part('cylinder',r=r,h=h,pos=pos,**k)
def cone(r,h,pos=None,**k): return part('cylinder',r=r,r2=0,h=h,pos=pos,**k)
def tor(R,r,pos=None,**k): return part('torus',R=R,r=r,pos=pos,**k)
def disk(r,pos=None,**k): return part('disk',r=r,pos=pos,**k)
def plane(w,dp,pos=None,**k): return part('plane',size=[w,dp],pos=pos,**k)
def tube(path,r,**k): return part('tube',path=path,r=r,**k)
def loft(path,sections,**k): return part('loft',path=path,sections=sections,**k)
def surface(rows,**k): return part('surface',rows=rows,**k)
def lathe(profile,pos=None,**k): return part('lathe',profile=profile,pos=pos,**k)
def poly(points,depth=.04,pos=None,**k): return part('polygon',points=points,depth=depth,pos=pos,**k)
def helix(R,h,turns,r,pos=None,**k): return part('helix',R=R,h=h,turns=turns,r=r,pos=pos,**k)
def txt(text,size=1,pos=None,**k): return part('text',text=text,size=size,pos=pos,**k)
def M(type,amp=None,speed=None,axis=None,pivot=None,phase=None):
    d={'type':type}
    for k,v in (('amp',amp),('speed',speed),('axis',axis),('pivot',pivot),('phase',phase)):
        if v is not None: d[k]=v
    return d
def rep(n,axis='y'): return {'count':n,'axis':axis}
def mx(p):
    """Зеркальная копия детали относительно плоскости x=0."""
    q=copy.deepcopy(p)
    if 'pos' in q: q['pos']=[-q['pos'][0],q['pos'][1],q['pos'][2]]
    if 'path' in q: q['path']=[[-a[0],a[1],a[2]] for a in q['path']]
    if 'points' in q: q['points']=[[-a[0],a[1]] for a in q['points']]
    if 'rot' in q: q['rot']=[q['rot'][0],-q['rot'][1],-q['rot'][2]]
    if 'motion' in q:
        m=q['motion']
        if 'pivot' in m: m['pivot']=[-m['pivot'][0],m['pivot'][1],m['pivot'][2]]
        if m['type'] in ('swing','spin') and 'amp' in m and m['type']=='swing': m['amp']=-m['amp']
    return q
def mz(p):
    """Зеркальная копия относительно плоскости z=0 (левая/правая сторона у того, кто смотрит вправо)."""
    q=copy.deepcopy(p)
    if 'pos' in q: q['pos']=[q['pos'][0],q['pos'][1],-q['pos'][2]]
    if 'path' in q: q['path']=[[a[0],a[1],-a[2]] for a in q['path']]
    if 'rot' in q: q['rot']=[-q['rot'][0],-q['rot'][1],q['rot'][2]]
    if 'motion' in q and 'pivot' in q['motion']:
        pv=q['motion']['pivot']; q['motion']['pivot']=[pv[0],pv[1],-pv[2]]
    return q
def both(p): return [p,mz(p)]
def A(id,name,en,tags,cat,parts,kind='object',color=None,rot=None,anchor='bottom',size=1.0,env=False,move=None,y=None,pos=None):
    flat=[]
    for p in parts:
        if isinstance(p,list): flat.extend(p)
        else: flat.append(p)
    shape={'title':name[:1].upper()+name[1:],'parts':flat}
    if color: shape['color']=color
    if rot: shape['rot']=rot
    a={'id':id,'name':name,'en':en,'tags':tags,'cat':cat,'kind':kind,'anchor':anchor,'size':size,'shape':shape}
    if env: a['env']=True
    if move: a['move']=move
    if y is not None: a['y']=y
    if pos is not None: a['pos']=pos
    assert all(x['id']!=id for x in ASSETS), id
    ASSETS.append(a)

# ───────── параметрические существа ─────────
def quadruped(L=1.4,H=.75,bw=.38,bh=.42,leg=.07,neck=(.35,.35),head=.2,snout=.16,tail=(.5,.03,'swing'),ears='tri',col=None,legc=None,extra=None):
    """Четвероногое в профиль, голова справа. neck=(вперёд, вверх) от плеч до головы."""
    P=[loft([[-L/2,H,0],[-L*.15,H+.02,0],[L*.2,H,0],[L/2,H+.03,0]],[[bw*.75,bh*.8],[bw,bh],[bw*.95,bh*.95],[bw*.8,bh*.85]],d=1.4)]
    hx,hy=L/2+neck[0],H+neck[1]
    P.append(loft([[L/2-.08,H+.02,0],[(L/2+hx)/2,(H+hy)/2+.03,0],[hx-.05,hy-.03,0]],[[bw*.7,bh*.75],[bw*.5,bh*.5],[bw*.45,bh*.42]]))
    P.append(sph(head,[hx,hy,0],sc=[1.15,.95,.9],d=1.3))
    if snout: P.append(sph(snout*.6,[hx+head*.95,hy-head*.25,0],sc=[1.3,.8,.85]))
    P.append(both(sph(.028,[hx+head*.45,hy+head*.2,head*.62],c='#ffffff',d=6)))
    for x in (-L*.36,L*.36):
        for z in (bw*.3,-bw*.3):
            P.append(tube([[x,H-bh*.25,z],[x+.02,H*.45,z],[x,0,z]],leg,r2=leg*.8,c=legc))
    if tail:
        tl,tr,tm=tail
        if tm=='swing': P.append(tube([[-L/2,H+.05,0],[-L/2-tl*.5,H+.15,0],[-L/2-tl,H-.05,0]],tr,r2=tr*.5,m=M('swing',16,3,[0,1,0],[-L/2,H,0])))
        else: P.append(tube([[-L/2,H+.05,0],[-L/2-tl*.5,H+.2,0],[-L/2-tl,H+.35,0]],tr,r2=tr*.4,m=M('wave',.06,2.5,[0,0,1])))
    if ears=='tri': P.append(both(poly([[0,0],[.04,.16],[.11,0]],.03,[hx-.06,hy+head*.75,head*.5],rot=[0,0,0])))
    elif ears=='round': P.append(both(sph(head*.38,[hx-.05,hy+head*.8,head*.65],sc=[1,1,.4])))
    elif ears=='long': P.append(both(loft([[hx-.08,hy+head*.6,head*.35],[hx-.14,hy+head*1.6,head*.4],[hx-.2,hy+head*2.5,head*.35]],[[.06,.03],[.09,.04],[.03,.02]])))
    elif ears=='flop': P.append(both(poly([[0,0],[-.05,-.22],[.1,-.2],[.12,0]],.03,[hx-.1,hy+head*.5,head*.85],smooth=True)))
    if extra: P.extend(extra(L,H,hx,hy,head))
    return P
def bird(span=1.6,body=.5,col=None,wing=None,beak='#ffb347',amp=.35,speed=4,tail=.35,neck=0):
    """Птица в полёте, летит вправо. Крылья — в горизонтальной плоскости, машут вверх-вниз."""
    b=body; w=span/2
    P=[loft([[-b,0,0],[-b*.3,.02,0],[b*.35,.03,0],[b*.8+neck,.1+neck*.5,0]],[[.05,.05],[b*.42,b*.38],[b*.4,b*.36],[b*.2,b*.2]],d=1.5),
       sph(b*.24,[b*.85+neck,.14+neck*.5,0],d=1.4), cone(b*.09,b*.3,[b*1.18+neck,.12+neck*.5,0],rot=[0,0,-90],c=beak,d=2),
       both(sph(.02,[b*.95+neck,.19+neck*.5,b*.17],c='#ffffff',d=6)),
       poly([[-b,-.02],[-b-tail,.12],[-b-tail*.9,-.12]],.03,rot=[90,0,0],c=wing)]
    wp=[[b*.35,.12],[b*.1,w*.75],[-b*.25,w],[-b*.55,w*.55],[-b*.45,.12]]
    for s in (1,-1):
        P.append(poly([[x,y*s] for x,y in wp],.03,rot=[90,0,0],smooth=True,c=wing,d=1.4,m=M('flap',amp,speed,[0,1,0],[0,0,0])))
    return P
def fish(L=1.6,H=.6,W=.3,col=None,fin=None,tail=.5,dorsal=.3,pect=True,wag=18):
    """Рыба в профиль, плывёт вправо."""
    P=[loft([[L/2,0,0],[L*.3,.02,0],[0,.02,0],[-L*.35,0,0],[-L/2,0,0]],[[.04,.05],[W*.8,H*.75],[W,H],[W*.45,H*.4],[.05,.12]],d=1.5),
       poly([[-L/2+.05,0],[-L/2-tail,tail*.75],[-L/2-tail*.7,0],[-L/2-tail,-tail*.75]],.04,smooth=True,c=fin,m=M('swing',wag,4,[0,1,0],[-L/2,0,0])),
       both(sph(.035,[L*.33,H*.14,W*.33],c='#ffffff',d=6))]
    if dorsal: P.append(poly([[L*.15,H*.42],[-L*.05,H*.5+dorsal],[-L*.25,H*.3]],.04,smooth=True,c=fin))
    if pect: P.append(both(poly([[0,0],[-.28,-.18],[-.1,.05]],.03,[L*.12,-H*.2,W*.5],rot=[20,0,0],c=fin)))
    return P
def human(col='#aeb8ff',skin='#ffd9c0',arms='down',legs='stand',h=1.0,extra=None,hair=None,dress=None):
    """Человек анфас. arms: down|up|wave|out|forward; legs: stand|walk."""
    P=[sph(.15,[0,1.62,0],c=skin,d=1.6),
       loft([[0,.86,0],[0,1.2,0],[0,1.44,0]],[[.34,.2],[.4,.22],[.3,.18]],c=col,d=1.4)]
    P.append(cyl(.05,.08,[0,1.48,0],c=skin))
    sh=[(.21,1.4)]
    ends={'down':[(.3,1.1),(.3,.82)],'up':[(.42,1.62),(.36,1.95)],'out':[(.5,1.38),(.78,1.36)],'forward':[(.3,1.25),(.34,1.05)]}
    for s,mode in ((1,arms if arms!='wave' else 'up'),(-1,'down' if arms=='wave' else arms)):
        e=ends[mode]; z=.32 if mode=='forward' else 0
        mo=M('swing',18,5,[0,0,1],[s*.21,1.4,0]) if (arms=='wave' and s==1) else None
        P.append(tube([[s*.21,1.4,0],[s*e[0][0],e[0][1],z*.5],[s*e[1][0],e[1][1],z]],.055,r2=.045,c=col,m=mo))
        P.append(sph(.055,[s*e[1][0],e[1][1],z],c=skin,m=mo))
    if dress: P.append(lathe([[.17,.9],[.3,.5],[.42,.12]],c=dress))
    for s in (1,-1):
        mo=M('swing',22,4,[1,0,0],[s*.1,.86,0],phase=0 if s==1 else 3.14) if legs=='walk' else None
        P.append(tube([[s*.1,.86,0],[s*.11,.45,0],[s*.12,.03,0]],.07,r2=.055,c=None if not dress else skin,m=mo))
        P.append(sph(.07,[s*.12,.04,.05],sc=[1,.6,1.6],m=mo))
    if hair: P.append(sph(.165,[0,1.66,-.02],sc=[1,.9,1],c=hair,d=.8))
    if extra: P.extend(extra)
    return P
def save(path):
    json.dump(ASSETS,open(path,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
    print(len(ASSETS),'assets ->',path)
