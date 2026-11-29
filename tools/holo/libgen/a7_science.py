# Наука и техника: нейрон, мозг, микросхема, чашка с нейронами, сигналы, муха. Выразительные элементы для «объясняющих» сцен.
import math, random
from lib_helpers import *

def _mix(a,b,t):
    a=[int(a[i:i+2],16) for i in (1,3,5)]; b=[int(b[i:i+2],16) for i in (1,3,5)]
    return '#%02x%02x%02x'%tuple(round(a[i]+(b[i]-a[i])*max(0,min(1,t))) for i in range(3))
def _norm(v):
    l=math.sqrt(sum(x*x for x in v)) or 1; return [x/l for x in v]
def _branch(P,rnd,start,d,length,r,depth,c1,c2,kids=2):
    """Ветка дерева отростков: изогнутая сужающаяся трубка и её ответвления."""
    bend=[rnd.uniform(-.3,.3) for _ in range(3)]
    mid=[start[i]+d[i]*length*.5+bend[i]*length*.22 for i in range(3)]
    end=[start[i]+d[i]*length+bend[i]*length*.08 for i in range(3)]
    col=_mix(c1,c2,end[0]*.45+.5)
    P.append(tube([[round(x,3) for x in start],[round(x,3) for x in mid],[round(x,3) for x in end]],round(r,4),r2=round(r*.5,4),c=col,d=2.2 if depth else 2.8))
    if depth>0:
        for k in range(kids):
            a=rnd.uniform(.45,.8)*(1 if k%2==0 else -1); axis=_norm([rnd.uniform(-1,1),rnd.uniform(-1,1),rnd.uniform(-.6,.6)])
            # новое направление: старое, отклонённое в сторону случайного перпендикуляра
            perp=_norm([d[1]*axis[2]-d[2]*axis[1],d[2]*axis[0]-d[0]*axis[2],d[0]*axis[1]-d[1]*axis[0]])
            nd=_norm([d[i]*math.cos(a)+perp[i]*math.sin(a) for i in range(3)])
            _branch(P,rnd,end,nd,length*rnd.uniform(.62,.78),r*.58,depth-1,c1,c2,2)

def neuron(seed=7,c1='#7dff8a',c2='#49c8ff',trunks=7,scale=1.0):
    rnd=random.Random(seed); P=[]
    P.append(sph(.36,[0,0,0],sc=[1.12,.95,.9],c=_mix(c1,c2,.55),d=1.3,m=M('pulse',amp=.03,speed=1.1)))
    P.append(sph(.15,[.02,0,.06],c='#eaffff',d=3.2,m=M('pulse',amp=.1,speed=1.1)))            # ядро
    P.append(tor(.17,.008,[.02,0,.06],c='#ffffff',d=3,rot=[90,0,0]))
    for k in range(trunks):
        a=math.radians(18+k*360/trunks+rnd.uniform(-12,12)); z=rnd.uniform(-.45,.45)
        d=_norm([math.cos(a),math.sin(a),z]); start=[d[0]*.3,d[1]*.26,d[2]*.25]
        _branch(P,rnd,start,d,.62*scale*rnd.uniform(.85,1.15),.075,2,c1,c2,2)
    return P

P=neuron()
A('neuron','нейрон','neuron','нервная клетка мозг клетка мозга дендрит аксон синапс нервы мысль разум интеллект биология','наука',P,color='#49c8ff',anchor='center',size=1.25,y=1.1,rot=[0,-15,0])

# мозг: два полушария с извилинами
def brain():
    P=[]; col='#ff9ec4'
    for s in (1,-1):
        P.append(sph(.5,[.0,.05,.3*s],sc=[1.25,.95,.62],c=col,d=1.0))
        rnd=random.Random(3 if s>0 else 5)
        for k in range(7):                                             # извилины: волнистые дуги по поверхности полушария
            x0=-.5+k*.165; path=[]
            for j in range(9):
                t=j/8*math.pi; wob=.05*math.sin(j*2.3+k)
                x=x0+wob; rr=math.sqrt(max(.02,1-(x/.64)**2))
                path.append([round(x,3),round(.05+.49*rr*math.sin(t),3),round(s*(.3+.31*rr*math.cos(t)*-1*0+ .33*rr*math.cos(t)),3)])
            P.append(tube(path,.022,c='#ffd0e4',d=2.6))
    P.append(sph(.2,[-.42,-.3,0],sc=[1,.75,1.5],c='#e889b4',d=1.5))    # мозжечок
    P.append(tube([[-.15,-.25,0],[-.2,-.5,0],[-.18,-.75,0]],.09,r2=.06,c='#e889b4',d=1.6))   # ствол
    return P
A('brain_gyri','мозг с извилинами','brain hemispheres','разум мышление ум голова нейроны сознание интеллект память мысль','наука',brain(),color='#ff9ec4',anchor='center',size=1.2,y=1.1,move='bob')

# микросхема: корпус, кристалл, дорожки и ножки (копии вокруг вертикальной оси)
def chip():
    P=[box(1.7,.1,1.7,[0,.05,0],c='#2a7892',d=.9), plane(1.6,1.6,[0,.105,0],c='#1f6f8c',d=.5)]
    P.append(box(.62,.06,.62,[0,.15,0],c='#59e0ff',d=2.6))                                   # кристалл
    P.append(tube([[-.31,.185,-.31],[.31,.185,-.31]],.01,c='#dffaff',d=4,rep=rep(4,'y')))
    P.append(sph(.09,[0,.2,0],c='#ffffff',d=4,m=M('pulse',amp=.25,speed=1.6)))
    for z in [-.6,-.36,-.12,.12,.36,.6]:                                                    # ножки: 6 на сторону × 4 стороны, прямые
        P.append(tube([[.85,.06,z],[1.03,.06,z]],.024,c='#c9d4ff',d=3.2,rep=rep(4,'y')))
    for z,l in [(-.5,.2),(-.3,.12),(-.1,.24),(.1,.1),(.3,.22),(.5,.16)]:                    # дорожки: прямой отрезок от кристалла и излом к краю
        P.append(tube([[.31,.115,z*.5],[.4+l,.115,z*.5]],.011,c='#ffa14a',d=3.6,rep=rep(4,'y')))
        P.append(tube([[.4+l,.115,z*.5],[.82,.115,z]],.011,c='#ffa14a',d=3.6,rep=rep(4,'y')))
    P.append(tube([[-.85,.105,-.85],[.85,.105,-.85]],.014,c='#7fe9ff',d=3.4,rep=rep(4,'y')))   # кромка корпуса
    return P
A('chip','микросхема','chip','чип процессор компьютер кремний электроника плата транзистор вычисления техника silicon microchip cpu','наука',chip(),color='#59e0ff',anchor='center',size=1.2,y=1.0,rot=[58,0,0])

# чашка с живыми нейронами: сеть клеток под стеклом
def dish():
    rnd=random.Random(11); P=[tor(1.0,.03,[0,.16,0],c='#9fd0ff',d=2.6), tor(1.0,.02,[0,0,0],c='#9fd0ff',d=1.6), cyl(1.0,.16,[0,.08,0],c='#6aa8ff',d=.35,caps=False), disk(.98,[0,.01,0],c='#3c6fd8',d=.25)]
    cells=[[0,.08,0]]+[[round(.62*math.cos(a),3),.08,round(.62*math.sin(a),3)] for a in [.4,1.5,2.7,3.9,5.1]]
    for i,c in enumerate(cells): P.append(sph(.075 if i else .11,c,c='#eaf6ff',d=4,m=M('pulse',amp=.2,speed=1.3,phase=i*.9)))
    for i in range(1,len(cells)):                                                           # связи: от центра к каждой и по кругу
        a,b=cells[0],cells[i]; n=cells[1+i%5]
        P.append(tube([a,[(a[0]+b[0])/2+rnd.uniform(-.1,.1),.1,(a[2]+b[2])/2+rnd.uniform(-.1,.1)],b],.014,c='#8fb8ff',d=3))
        P.append(tube([b,[(b[0]+n[0])*.6,.1,(b[2]+n[2])*.6],n],.01,c='#6f9cff',d=3))
        for k in range(2):
            ang=rnd.uniform(0,6.28); e=[round(b[0]+.26*math.cos(ang),3),.09,round(b[2]+.26*math.sin(ang),3)]
            if e[0]**2+e[2]**2<.9: P.append(tube([b,e],.008,c='#6f9cff',d=3))
    return P
A('neuron_dish','чашка с нейронами','living neurons dish','чашка петри живые нейроны культура клеток биокомпьютер лаборатория органоид сеть клеток','наука',dish(),color='#6aa8ff',anchor='center',size=1.2,y=1.0,rot=[62,0,0])

# сигнал: бегущая волна со стрелкой
pts=[[round(-1+i*.1,3),round(.28*math.sin(i*.1*math.pi*3)*(1 if i<17 else 0),3),0] for i in range(18)]
A('signal_wave','сигнал','signal','волна импульс электрический сигнал передача связь ток колебание стрелка','наука',
  [tube(pts,.022,c='#5fe6ff',d=3,m=M('wave',amp=.05,speed=3,axis=[0,1,0])), cone(.09,.22,[.86,0,0],rot=[0,0,-90],c='#5fe6ff',d=3)],color='#5fe6ff',anchor='center',size=.8,y=1.0)
A('data_stream','поток данных','data stream','данные биты цифры код нули единицы информация передача двоичный','наука',
  [txt('0110 1011',size=.34,pos=[0,.2,0],c='#ffb066'), txt('1011 0010',size=.34,pos=[.05,-.2,0],c='#7fd8ff'), tube([[-1,0,0],[.85,0,0]],.012,c='#ffb066',d=3), cone(.07,.18,[.9,0,0],rot=[0,0,-90],c='#ffb066',d=3)],color='#ffb066',anchor='center',size=.8,y=1.0)
A('arrow_right','стрелка','arrow','указатель направление связь переход дальше следующий','наука',
  [tube([[-1,0,0],[.75,0,0]],.03,c='#c9d4ff',d=2.5), cone(.13,.3,[.85,0,0],rot=[0,0,-90],c='#c9d4ff',d=2.5)],color='#c9d4ff',anchor='center',size=.6,y=1.0)

# муха: каркасное тело, большие красные глаза, шесть ног, два крыла
def fly():
    P=[sph(.3,[0,.62,0],sc=[1.25,1,1],c='#7fb4ff',d=1.2), sph(.34,[-.62,.6,0],sc=[1.5,.95,.95],c='#6a9cf0',d=1.1), sph(.2,[.45,.62,0],c='#9fc4ff',d=1.4)]
    for s in (1,-1):
        P.append(sph(.14,[.52,.66,.13*s],c='#ff5a6e',d=3))                                   # глаза
        P.append(tube([[.6,.72,.05*s],[.78,.8,.1*s],[.9,.74,.12*s]],.012,c='#c9d4ff',d=3))  # усики
        P.append(surface([[[-.05,.88,.08*s],[-.1,.9,.2*s]],[[-.6,1.0,.18*s],[-.62,1.02,.46*s]],[[-1.25,1.05,.3*s],[-1.2,1.05,.36*s]]],c='#dfe9ff',d=1.6,m=M('flap',amp=.12,speed=9,axis=[0,1,0],pivot=[0,.88,.08*s])))
        for k,x in enumerate([.22,0,-.22]):                                                  # ноги
            P.append(tube([[x,.5,.2*s],[x+.12-k*.12,.42,.5*s],[x+.2-k*.2,.02,.62*s]],.02,r2=.012,c='#b8c6ee',d=2.6))
    return P
A('fly','муха','fly','насекомое мушка дрозофила жужжит летает крылья','животные',fly(),color='#7fb4ff',size=.8,move='float',y=1.2)

# вирус: шар с шипами; сервер: стойка с огоньками — частые герои объяснений
def virus():
    P=[sph(.5,[0,0,0],c='#ff6f91',d=1.2,m=M('pulse',amp=.04,speed=1.4))]
    for tilt,n in ((0,8),(45,6),(-45,6)):
        P.append(tube([[.5,0,0],[.72,0,0]],.035,c='#ffb3c6',d=3,rot=[0,0,tilt],rep=rep(n,'y')))
        P.append(sph(.07,[.76,0,0],c='#ffe0ea',d=3.5,rot=[0,0,tilt],rep=rep(n,'y')))
    P.append(tube([[0,.5,0],[0,.72,0]],.035,c='#ffb3c6',d=3)); P.append(sph(.07,[0,.76,0],c='#ffe0ea',d=3.5))
    P.append(tube([[0,-.5,0],[0,-.72,0]],.035,c='#ffb3c6',d=3)); P.append(sph(.07,[0,-.76,0],c='#ffe0ea',d=3.5))
    return P
A('virus','вирус','virus','микроб болезнь инфекция зараза бактерия грипп коронавирус','наука',virus(),color='#ff6f91',anchor='center',size=.9,y=1.0,move='float')
def server():
    P=[box(1.0,1.9,.9,[0,.95,0],c='#3f6fb0',d=.9)]
    for i in range(5):
        y=.28+i*.34
        P.append(box(.86,.22,.06,[0,y,.46],c='#7fb4ff',d=1.6))
        P.append(sph(.035,[-.3,y,.5],c='#7dff9a',d=5,m=M('pulse',amp=.5,speed=2+i*.4,phase=i)))
        P.append(sph(.035,[-.18,y,.5],c='#ffd27d',d=5,m=M('pulse',amp=.5,speed=3-i*.3,phase=i*2)))
        P.append(tube([[.0,y,.5],[.34,y,.5]],.01,c='#dfeaff',d=4))
    return P
A('server','сервер','server','дата-центр хранилище сайт хостинг облако компьютер сеть интернет стойка','наука',server(),color='#7fb4ff',size=1.1,rot=[0,-25,0])
