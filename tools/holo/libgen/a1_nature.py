from lib_helpers import *
import math
N='природа'; S='космос'
# ───────── окружение ─────────
A('sea','море','sea',['океан','вода','волны','ocean','water','waves'],N,[
  plane(7,3.4,[0,0,0],c='#3aa0ff',d=1.2,m=M('wave',.07,1.6,[0,1,0],[-3.5,0,0])),
  plane(7,3.4,[0,-.12,0],c='#1b5fd0',d=.5,plain=True,m=M('wave',.05,1.2,[0,1,0],[3.5,0,0]))],kind='env',env=True,anchor='center',size=2.0)
A('ground','земля','ground',['поле','луг','поляна','почва','field','meadow','land'],N,[
  disk(3,[0,0,0],c='#4fbf7a',d=.8), disk(3,[0,-.03,0],c='#2f7d52',d=.4,plain=True)],kind='env',env=True,anchor='center',size=1.9)
A('desert','пустыня','desert',['песок','дюны','sand','dunes'],N,[
  plane(7,3.4,[0,0,0],c='#e8c27a',d=1), loft([[-3,0,-.6],[-1.2,.25,-.6],[.5,.05,-.6],[3,.3,-.6]],[[.6,.1],[1.6,.5],[1,.2],[1.8,.6]],c='#d9a85a',d=.9)],kind='env',env=True,anchor='center',size=2.0)
A('snowfield','снежное поле','snowfield',['снег','зима','сугробы','snow','winter'],N,[
  plane(7,3.4,[0,0,0],c='#e8f4ff',d=1.1), sph(.9,[-1.6,-.35,-.5],sc=[1.6,.5,1],c='#ffffff',d=.6,plain=True), sph(.8,[1.7,-.4,-.3],sc=[1.8,.5,1],c='#ffffff',d=.6,plain=True)],kind='env',env=True,anchor='center',size=2.0)
A('stars','звёздное небо','starry sky',['звёзды','ночь','космос','небо','stars','night','space'],S,[
  plane(8,4.4,[0,0,0],rot=[90,0,0],c='#dfe6ff',d=1,plain=True), plane(8,4.4,[0,0,-.5],rot=[90,0,0],c='#aeb8ff',d=.7,plain=True),
  *[sph(.035,[x,y,.02],c='#ffffff',d=14,m=M('pulse',.5,2+i%3,phase=i)) for i,(x,y) in enumerate([(-3.2,1.4),(-2.1,.4),(-1.2,1.7),(-.2,1.1),(.9,1.8),(1.8,.7),(2.9,1.5),(3.4,.2),(-2.8,-.6),(-.9,-.2),(.6,.3),(2.3,-.5)])]],kind='env',env=True,anchor='center',size=2.3,pos=[0,.9,-1.5])
A('snowfall','снегопад','snowfall',['снег','зима','метель','snow','winter'],N,[
  cloud(2.2,[0,1,0],sc=[1.6,1,1],c='#ffffff',d=.6,m=M('bob',.5,.5,[0,1,0])), cloud(2.2,[0,1,0],sc=[1.6,1,1],c='#dbe9ff',d=.5,m=M('bob',.5,.7,[.3,1,0],phase=2))],kind='env',env=True,anchor='center',size=1.8,pos=[0,.9,0])
A('rain','дождь','rain',['ливень','гроза','капли','rain','storm'],N,[
  cloud(.8,[0,2.2,0],sc=[2.2,.6,1],c='#9fb0d0',d=1.6),
  tube([[-.02,1.9,0],[-.12,1.5,0]],.008,c='#8fd0ff',d=1.2,pos=[-1.4,0,0],m=M('bob',.5,3,[.25,-1,0])),
  *[tube([[x,1.95-.2*(i%3),z],[x-.1,1.55-.2*(i%3),z]],.008,c='#8fd0ff',d=.6,m=M('bob',.45,3,[.25,-1,0],phase=i*.9)) for i,(x,z) in enumerate([(-1.3,.2),(-.9,-.3),(-.5,.1),(-.1,-.2),(.3,.3),(.7,-.1),(1.1,.2),(1.4,-.3),(-.7,.4),(.5,-.4),(0,.45),(.95,.45)])]],kind='env',env=True,anchor='center',size=1.6,pos=[0,1,0])
A('fog','туман','fog',['дымка','mist','haze'],N,[cloud(1.6,[0,.3,0],sc=[2.2,.35,1.2],c='#c8d4e8',d=.8,m=M('bob',.25,.3,[1,0,0]))],kind='env',env=True,anchor='center',size=1.9,pos=[0,.3,0])
# ───────── небо ─────────
A('sun','солнце','sun',['светило','день','тепло','star','day'],S,[
  sph(.6,[0,0,0],c='#ffd24a',d=2.2,m=M('pulse',.04,2)), cloud(.85,[0,0,0],c='#ffb347',d=.8,m=M('pulse',.08,2)),
  tube([[.8,0,0],[1.25,0,0]],.03,r2=.005,c='#ffe08a',rep=rep(12,'z'),d=1.5,m=M('spin',speed=.25,axis=[0,0,1],pivot=[0,0,0]))],kind='space',anchor='center',size=.75,y=1.6,color='#ffd24a')
A('moon','луна','moon',['месяц','полумесяц','ночь','crescent','night'],S,[
  poly([[0,1],[-.55,.8],[-.92,.3],[-.95,-.3],[-.6,-.8],[0,-1],[-.3,-.55],[-.45,0],[-.3,.55]],.18,smooth=True,c='#ffeeb0',d=1.6,rot=[0,0,-20]),
  cloud(1.05,[-.4,0,0],c='#fff3c8',d=.25)],kind='space',anchor='center',size=.6,y=1.7,color='#ffeeb0')
A('fullmoon','полная луна','full moon',['луна','спутник','moon'],S,[
  sph(1,[0,0,0],c='#e9ecf5',d=1.2,m=M('spin',speed=.08,axis=[0,1,0])),
  *[tor(r,.02,[x,y,z],rot=[rx,0,rz],c='#aab2c8',d=2,m=M('spin',speed=.08,axis=[0,1,0],pivot=[0,0,0])) for r,x,y,z,rx,rz in [(.2,.55,.35,.74,60,0),(.14,-.3,-.2,.92,80,10),(.25,-.6,.4,.68,55,-30),(.12,.2,-.6,.76,120,0),(.16,.75,-.25,.6,70,60)]]],kind='space',anchor='center',size=.8,y=1.6)
A('star','звезда','star',['звёздочка','желание','star'],S,[
  poly([[math.cos(math.radians(90+i*36))*(1 if i%2==0 else .42),math.sin(math.radians(90+i*36))*(1 if i%2==0 else .42)] for i in range(10)],.25,c='#ffe36b',d=1.6,m=M('pulse',.08,3)),
  cloud(.5,[0,0,0],c='#fff7c8',d=.8,m=M('pulse',.2,3))],kind='space',anchor='center',size=.5,y=1.5,move={'type':'float'})
A('cloud','облако','cloud',['тучка','небо','sky'],N,[
  cloud(.6,[0,0,0],sc=[1.2,.8,.9],c='#f2f6ff',d=1.4), cloud(.45,[-.6,-.08,0],c='#f2f6ff'), cloud(.5,[.62,-.05,.05],c='#f2f6ff'), cloud(.38,[.2,.28,0],c='#ffffff'),
  disk(.9,[0,-.3,0],sc=[1.3,1,.6],c='#c9d6ee',d=.5)],kind='nature',anchor='center',size=.8,y=1.6,move={'type':'float'})
A('stormcloud','грозовая туча','storm cloud',['туча','гроза','молния','буря','storm','thunder'],N,[
  cloud(.65,[0,0,0],sc=[1.3,.8,.9],c='#7f8aa8',d=1.5), cloud(.5,[-.65,-.05,0],c='#6b7694'), cloud(.52,[.66,-.02,0],c='#6b7694'),
  poly([[.1,-.3],[-.18,-.85],[.02,-.85],[-.15,-1.5],[.3,-.7],[.1,-.7],[.32,-.3]],.05,c='#ffe36b',d=3,m=M('pulse',.05,14))],kind='nature',anchor='center',size=.9,y=1.6)
A('lightning','молния','lightning',['разряд','гроза','электричество','bolt','electricity'],N,[
  poly([[.25,1],[-.35,-.05],[.05,-.05],[-.25,-1],[.45,.2],[.05,.2],[.45,1]],.08,c='#ffe36b',d=2,m=M('pulse',.05,16)), cloud(.5,[0,0,0],sc=[.7,1.6,.5],c='#fff7c8',d=.5)],kind='nature',anchor='center',size=.8,y=1)
A('rainbow','радуга','rainbow',['дуга','цвета','rainbow'],N,[
  *[tor(1.5-i*.09,.035,[0,0,0],rot=[-90,0,0],arc=180,c=c,d=2) for i,c in enumerate(['#ff5a5a','#ff9d3c','#ffe14a','#5fe07a','#4ab8ff','#5a6cff','#b06aff'])]],kind='nature',size=1.6)
A('comet','комета','comet',['хвост','метеор','падающая звезда','meteor','shooting star'],S,[
  sph(.22,[1,.5,0],c='#ffffff',d=4), cloud(.3,[1,.5,0],c='#bfe4ff',d=1.5),
  loft([[.95,.48,0],[.2,.2,0],[-1.2,-.3,0]],[[.3,.3],[.4,.3],[.05,.05]],c='#8fd0ff',d=1.2,m=M('wave',.04,6,[0,1,0],[1,.5,0])),
  tube([[.9,.5,0],[-.2,.25,.1],[-1.6,-.05,.2]],.02,r2=.002,c='#ffffff',d=2)],kind='space',anchor='center',size=.9,y=1.5,move={'type':'travel','dir':[1,-.25,0],'speed':.5})
A('earth','планета Земля','planet Earth',['земля','планета','глобус','мир','earth','world','planet'],S,[
  sph(1,[0,0,0],c='#3d8bff',d=1.2,m=M('spin',speed=.25,axis=[.2,1,0])),
  *[sph(r,[x,y,z],sc=s,c='#4fd58a',d=1.6,plain=True,m=M('spin',speed=.25,axis=[.2,1,0],pivot=[0,0,0])) for r,x,y,z,s in [(.4,.5,.35,.72,[1,1.2,.35]),(.35,-.6,-.1,.75,[1.3,.9,.3]),(.3,.1,-.55,.82,[1,.7,.3]),(.38,-.3,.5,-.78,[1.2,1,.3]),(.3,.7,-.2,-.66,[1,1.3,.3])]],
  sph(1.07,[0,0,0],c='#cfe6ff',d=.25,plain=True)],kind='space',anchor='center',size=.9,y=1.2)
A('saturn','Сатурн','Saturn',['планета','кольца','planet','rings'],S,[
  sph(1,sc=[1,.92,1],c='#e8c48a',d=.9,m=M('spin',speed=.3,axis=[0,1,0])), disk(1.75,rin=1.3,rot=[18,0,12],c='#fff0d0',d=1.6), disk(2.3,rin=1.85,rot=[18,0,12],c='#c9a878',d=1.1)],kind='space',anchor='center',size=.9,y=1.3)
A('planet','планета','planet',['мир','шар','сфера','world','sphere'],S,[
  sph(1,[0,0,0],c='#ff8a5c',d=1.2,m=M('spin',speed=.3,axis=[.1,1,0])), tor(1,.05,[0,.3,0],sc=[.95,1,.95],c='#ffc27a',d=1.5), tor(1,.04,[0,-.25,0],sc=[.97,1,.97],c='#d95f3c',d=1.5),
  sph(.12,[1.6,0,0],c='#ffffff',d=5,m=M('spin',speed=.8,axis=[.2,1,0],pivot=[0,0,0]))],kind='space',anchor='center',size=.8,y=1.3)
A('galaxy','галактика','galaxy',['вселенная','звёзды','спираль','universe','spiral'],S,[
  cloud(.42,sc=[1,.6,1],c='#ffe9c4',d=2.5,m=M('spin',speed=.2,axis=[0,1,0],pivot=[0,0,0])),
  tube([[(.28+.2*i*.55)*math.cos(i*.55),0,(.28+.2*i*.55)*math.sin(i*.55)] for i in range(10)],.2,r2=.04,sc=[1,.18,1],rep=rep(2),c='#7aa2ff',d=3,m=M('spin',speed=.2,axis=[0,1,0],pivot=[0,0,0])),
  disk(1.6,c='#5a78d8',d=.25,m=M('spin',speed=.2,axis=[0,1,0],pivot=[0,0,0]))],kind='space',anchor='center',size=1.2,y=1.2,rot=[24,0,12])
A('blackhole','чёрная дыра','black hole',['гравитация','сингулярность','космос','gravity','singularity'],S,[
  tor(.42,.03,rot=[90,0,0],c='#ffffff',d=4), disk(1.5,rin=.5,rot=[12,0,0],c='#ffb347',d=1.8,m=M('spin',speed=.9,axis=[0,1,0],pivot=[0,0,0])),
  disk(2,rin=1.5,rot=[12,0,0],c='#d9543c',d=.8,m=M('spin',speed=.5,axis=[0,1,0],pivot=[0,0,0])), tor(.6,.05,rot=[100,0,0],c='#ffd27a',d=2)],kind='space',anchor='center',size=1.1,y=1.2)
A('atom','атом','atom',['ядро','электрон','физика','частица','nucleus','electron','physics'],'наука',[
  sph(.2,c='#ffd27a',d=4,m=M('pulse',.12,3)), tor(1,.01,rot=[90,0,0],d=3), tor(1,.01,rot=[30,0,60],d=3), tor(1,.01,rot=[30,0,-60],d=3),
  sph(.07,[1,0,0],c='#ffffff',d=5,m=M('spin',speed=2,axis=[0,0,1],pivot=[0,0,0])), sph(.07,[0,0,1],c='#ffffff',d=5,m=M('spin',speed=1.6,axis=[1,.5,0],pivot=[0,0,0]))],kind='symbol',anchor='center',size=.8,y=1.1,color='#5aa8ff')
# ───────── рельеф и растения ─────────
A('mountain','гора','mountain',['вершина','скала','пик','peak','rock'],N,[
  cone(1.5,2.2,[0,1.1,0],c='#8d9bb8',d=1.2), cone(.55,.75,[0,1.85,0],c='#ffffff',d=2), cone(1.1,1.5,[1.3,.75,-.3],c='#74819e'), cone(1,1.3,[-1.3,.65,.2],c='#74819e')],kind='nature',size=2.0)
A('volcano','вулкан','volcano',['лава','извержение','lava','eruption'],N,[
  lathe([[1.6,0],[1,.8],[.55,1.5],[.4,1.7],[.3,1.6]],c='#8a6f6a',d=1.2), cloud(.35,[0,1.75,0],c='#ff7a3c',d=3,m=M('pulse',.25,6)),
  cloud(.5,[0,2.3,0],sc=[.8,1.3,.8],c='#ffb347',d=1.5,m=M('pulse',.2,5,pivot=[0,1.7,0])), cloud(.7,[.2,3,0],c='#9a9aa8',d=.8,m=M('bob',.12,1,[0,1,0])),
  tube([[.35,1.65,.2],[.6,1.1,.5],[.9,.4,.8]],.05,r2=.02,c='#ff5a2c',d=2,m=M('pulse',.03,5))],kind='nature',size=1.9)
A('island','остров','island',['пальма','необитаемый','песок','palm','beach'],N,[
  sph(1.3,[0,-.35,0],sc=[1.3,.45,1],c='#e8c27a',d=1.2),
  tube([[.1,.2,0],[.25,.9,0],[.15,1.6,0]],.09,r2=.06,c='#b98654'),
  *[poly([[0,0],[.5,.22],[1,-.1],[.5,.02]],.02,[.15,1.6,0],rot=[0,a,0],smooth=True,c='#4fd58a',d=1.5,m=M('wave',.04,2,[0,1,0],[.15,1.6,0])) for a in (0,72,144,216,288)]],kind='nature',size=1.4)
A('tree','дерево','tree',['дуб','лес','крона','ствол','oak','forest'],N,[
  cyl(.2,1.6,[0,.8,0],r2=.12,c='#c9925a'), tube([[0,1.4,0],[.4,1.9,.1],[.9,2.2,.2]],.08,r2=.03,c='#c9925a'), tube([[0,1.3,0],[-.5,1.8,-.1],[-.9,2.3,0]],.08,r2=.03,c='#c9925a'),
  cloud(.9,[0,2.6,0],d=2,m=M('pulse',.02,1.2)), cloud(.65,[.9,2.3,.2]), cloud(.65,[-.9,2.4,0]), cloud(.55,[.1,3.2,-.2])],kind='nature',size=1.5,color='#4fe08a')
A('pine','ель','pine tree',['ёлка','сосна','хвойное','лес','fir','spruce','forest'],N,[
  cyl(.1,.5,[0,.25,0],c='#a0744a'), cone(.75,.9,[0,.85,0],d=1.3), cone(.6,.8,[0,1.4,0],d=1.3), cone(.45,.7,[0,1.9,0],d=1.3), cone(.28,.6,[0,2.4,0],d=1.3)],kind='nature',size=1.4,color='#2fbf7a')
A('palm','пальма','palm tree',['тропики','пляж','tropics','beach'],N,[
  tube([[0,0,0],[.2,.9,0],[.1,1.8,0],[-.1,2.5,0]],.12,r2=.08,c='#b98654',d=1.3),
  *[poly([[0,0],[.6,.3],[1.3,-.15],[.6,.05]],.02,[-.1,2.5,0],rot=[0,a,0],smooth=True,c='#4fd58a',d=1.6,m=M('wave',.05,2,[0,1,0],[-.1,2.5,0])) for a in (0,60,120,180,240,300)],
  sph(.1,[0,2.4,.1],c='#8a5a3a',d=3), sph(.1,[-.2,2.4,-.05],c='#8a5a3a',d=3)],kind='nature',size=1.5)
A('flower','цветок','flower',['ромашка','лепестки','растение','daisy','petals','plant'],N,[
  tube([[0,0,0],[.06,.6,0],[0,1.2,0]],.035,c='#4fd58a'), poly([[0,0],[.3,.12],[.5,-.05],[.25,-.1]],.02,[.03,.5,0],smooth=True,c='#4fd58a'),
  sph(.14,[0,1.25,.05],c='#ffd24a',d=4),
  *[sph(.18,[.34*math.cos(math.radians(a)),1.25+.34*math.sin(math.radians(a)),0],sc=[1.3 if a%180==0 else .7,.7 if a%180==0 else 1.3,.3],c='#ffffff',d=2,m=M('pulse',.04,2,pivot=[0,1.25,0])) for a in (0,90,180,270)],
  *[sph(.16,[.33*math.cos(math.radians(a)),1.25+.33*math.sin(math.radians(a)),0],sc=[1,1,.3],c='#fff0f5',d=2,m=M('pulse',.04,2,pivot=[0,1.25,0])) for a in (45,135,225,315)]],kind='nature',size=.6)
A('tulip','тюльпан','tulip',['цветок','весна','flower','spring'],N,[
  tube([[0,0,0],[.04,.6,0],[0,1.15,0]],.035,c='#4fd58a'), poly([[0,0],[.12,.5],[.02,.9],[-.08,.4]],.02,[.02,.05,0],smooth=True,c='#4fd58a',rot=[0,0,-25]),
  poly([[0,0],[-.12,.5],[-.02,.8],[.08,.4]],.02,[-.02,.05,0],smooth=True,c='#4fd58a',rot=[0,0,25]),
  lathe([[.02,1.1],[.2,1.2],[.24,1.45],[.16,1.65],[.1,1.7]],c='#ff5a7a',d=2.5)],kind='nature',size=.6)
A('rose','роза','rose',['цветок','любовь','flower','love'],N,[
  tube([[0,0,0],[-.05,.6,0],[0,1.15,0]],.035,c='#3fbf6a'), poly([[0,0],[.3,.15],[.45,0],[.25,-.1]],.02,[0,.6,0],smooth=True,c='#3fbf6a'),
  lathe([[.03,1.1],[.22,1.2],[.3,1.4],[.22,1.55]],c='#e8324f',d=2), lathe([[.02,1.2],[.14,1.3],[.2,1.5],[.12,1.62]],c='#ff5a7a',d=2), helix(.08,.2,2,.02,[0,1.5,0],c='#ffb0c0',d=3)],kind='nature',size=.6)
A('grass','трава','grass',['куст','зелень','луг','bush','meadow'],N,[
  *[tube([[x,0,z],[x+dx*.4,.35,z],[x+dx,.7+h,z]],.03,r2=.004,c=c,m=M('wave',.04,2,[1,0,0])) for x,z,dx,h,c in [(-.5,0,-.2,.1,'#4fd58a'),(-.3,.2,.05,.3,'#3fbf6a'),(-.1,-.1,-.1,.2,'#5fe08a'),(.1,.1,.15,.35,'#4fd58a'),(.3,-.2,.2,.1,'#3fbf6a'),(.5,.1,.3,.2,'#5fe08a'),(0,.3,0,.4,'#4fd58a'),(-.4,-.3,-.3,0,'#3fbf6a'),(.4,.3,.1,.25,'#5fe08a')]]],kind='nature',size=.5)
A('mushroom','гриб','mushroom',['мухомор','лес','шляпка','forest','toadstool'],N,[
  lathe([[.16,0],[.12,.35],[.1,.7]],c='#f3ead8',d=1.2), lathe([[0,1.15],[.35,1.08],[.62,.85],[.7,.62],[.3,.68],[.1,.7]],c='#e8423c',d=1.6),
  *[sph(.07,[.42*math.cos(a),.95+.1*math.sin(a*2),.42*math.sin(a)],c='#ffffff',d=5) for a in (0,1.2,2.4,3.6,4.8)], sph(.08,[0,1.14,0],c='#ffffff',d=5)],kind='nature',size=.6)
A('cactus','кактус','cactus',['пустыня','колючки','desert'],N,[
  lathe([[.22,0],[.24,.9],[.2,1.4],[.08,1.55]],d=1.4), tube([[.2,.6,0],[.55,.6,0],[.55,1.1,0]],.1,r2=.08), tube([[-.2,.8,0],[-.5,.8,0],[-.5,1.2,0]],.09,r2=.07),
  sph(.07,[0,1.6,0],c='#ff7ac8',d=5)],kind='nature',size=.8,color='#4fbf7a')
A('leaf','лист','leaf',['листок','осень','растение','autumn','plant'],N,[
  poly([[0,-1],[.5,-.5],[.62,.1],[.35,.7],[0,1.1],[-.35,.7],[-.62,.1],[-.5,-.5]],.04,smooth=True,d=1.4), tube([[0,-1.4,0],[0,0,.02],[0,1,.02]],.025,c='#fff0b0',d=2),
  *[tube([[0,y,.02],[s*.4,y+.3,.02]],.012,c='#fff0b0',d=2) for y in (-.5,-.1,.3) for s in (1,-1)]],kind='nature',anchor='center',size=.5,y=1,color='#ff9d3c',move={'type':'float'})
A('drop','капля','drop',['вода','слеза','дождь','water','tear'],N,[
  lathe([[0,1.2],[.12,.8],[.42,.2],[.5,-.15],[.35,-.45],[0,-.55]],c='#4ab8ff',d=1.5,m=M('pulse',.04,3)), sph(.1,[.18,-.05,.38],c='#ffffff',d=4)],kind='nature',anchor='center',size=.5,y=1)
A('fire','костёр','campfire',['огонь','пламя','тепло','fire','flame'],N,[
  tube([[-.5,.06,-.2],[.5,.1,.2]],.08,c='#8a5a3a'), tube([[-.5,.1,.2],[.5,.06,-.2]],.08,c='#8a5a3a'),
  cloud(.42,[0,.5,0],sc=[.9,1.6,.9],c='#ff7a2c',d=2.5,m=M('pulse',.18,9,pivot=[0,.1,0])), cloud(.28,[0,.4,0],sc=[.8,1.5,.8],c='#ffd24a',d=3,m=M('pulse',.22,12,pivot=[0,.1,0])),
  cloud(.2,[.05,1.15,0],sc=[.6,1.4,.6],c='#ff5a2c',d=1.5,m=M('wave',.08,7,[1,0,0],[0,.2,0]))],kind='nature',size=.7)
A('wave','волна','wave',['прибой','цунами','море','surf','tsunami'],N,[
  poly([[-1.6,0],[-.9,.25],[-.1,.85],[.55,1.2],[1.1,1.08],[1.32,.72],[1.02,.78],[.72,.6],[.6,.22],[1.6,0]],1.1,smooth=True,c='#3aa0ff',d=1.4,m=M('pulse',.04,2,pivot=[0,0,0])),
  cloud(.22,[1.2,.85,0],sc=[1,1,2.6],c='#ffffff',d=2.5), cloud(.18,[.75,1.2,0],sc=[1.6,.6,2.6],c='#e8f6ff',d=1.5)],kind='nature',size=1.2)
A('rock','камень','rock',['валун','скала','boulder','stone'],N,[
  sph(.8,[0,.45,0],sc=[1.2,.65,.9],c='#8d95a8',d=1.2), sph(.45,[.75,.25,.2],sc=[1,.6,.9],c='#767e92'), sph(.35,[-.7,.2,-.1],sc=[1,.6,1],c='#9aa2b5')],kind='nature',size=.7)
A('snowflake','снежинка','snowflake',['снег','зима','мороз','snow','winter','frost'],N,[
  *[tube([[0,0,0],[0,1,0]],.03,rep=rep(6,'z'),d=2)], *[tube([[0,.55,0],[.22,.8,0]],.02,rep=rep(6,'z'),d=2)], *[tube([[0,.55,0],[-.22,.8,0]],.02,rep=rep(6,'z'),d=2)],
  sph(.08,c='#ffffff',d=5)],kind='nature',anchor='center',size=.4,y=1.2,color='#bfe4ff',move={'type':'float'})
A('seed','росток','sprout',['семя','рост','побег','seed','growth','plant'],N,[
  sph(.3,[0,-.1,0],sc=[1.4,.5,1],c='#8a5a3a'), tube([[0,0,0],[.05,.4,0],[0,.8,0]],.035,c='#5fe08a',m=M('wave',.02,2,[1,0,0])),
  poly([[0,0],[.35,.25],[.45,.05],[.2,-.05]],.02,[0,.8,0],smooth=True,c='#5fe08a',d=2), poly([[0,0],[-.35,.25],[-.45,.05],[-.2,-.05]],.02,[0,.8,0],smooth=True,c='#5fe08a',d=2)],kind='nature',size=.5)
