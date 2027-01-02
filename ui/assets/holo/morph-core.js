/* Движок Morph владельца (dewiar.pro/morph, версия 6.5, 02.01.2027) — для «Лира показывает» (ui/assets/holo.js) и «Образов». Добавлено у нас:
   поле field (sceneviz), движение eq под музыку (setBands), готовые фигуры holo/figs.js (figAt / fig(), тип точки 12), «жилки» — только крыльям,
   плавникам и листьям. «Тонкая прорисовка» — opts.hq. Убрано: файлы «Витрины» (.art) — их фигуры не наши. */
/* ════════════════════════════════════════════════════════════════════════
   morph-core.js — движок «образы из частиц». Без зависимостей.

   Подключение на любой странице:
     <script src="/morph/assets/morph-core.js"></script>
     const stage = new Morph.Stage(document.querySelector('canvas'));
     stage.show(spec);        // spec — описание формы (JSON от api.php или свой)
     stage.thinking(true);    // «модель думает»
     stage.idle(list, 9);     // режим ожидания: формы по кругу
   ════════════════════════════════════════════════════════════════════════ */
(function(root){
'use strict';
/* ============ ЯДРО: описание формы (JSON) -> облако точек ============ */
const TAU = Math.PI*2, D2R = Math.PI/180;
function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const num = (v,d,lo=-1e3,hi=1e3)=>{ v=+v; return Number.isFinite(v) ? Math.min(hi,Math.max(lo,v)) : d; };
const vec3 = (v,d)=> Array.isArray(v)&&v.length>=3 ? [num(v[0],d[0]),num(v[1],d[1]),num(v[2],d[2])] : d.slice();
function hexCol(c,d){
  if (typeof c==='string'){ let m=/^#?([0-9a-f]{6})$/i.exec(c.trim());
    if(m){const n=parseInt(m[1],16);return[(n>>16&255)/255,(n>>8&255)/255,(n&255)/255];}
    m=/^#?([0-9a-f])([0-9a-f])([0-9a-f])$/i.exec(c.trim());
    if(m) return [1,2,3].map(i=>parseInt(m[i]+m[i],16)/255); }
  return d;
}
function rotE(p,r){ // поворот Эйлера в градусах: X, затем Y, затем Z
  let x=p[0],y=p[1],z=p[2],c,s,t;
  c=Math.cos(r[0]*D2R); s=Math.sin(r[0]*D2R); t=y*c-z*s; z=y*s+z*c; y=t;
  c=Math.cos(r[1]*D2R); s=Math.sin(r[1]*D2R); t=x*c+z*s; z=-x*s+z*c; x=t;
  c=Math.cos(r[2]*D2R); s=Math.sin(r[2]*D2R); t=x*c-y*s; y=x*s+y*c; x=t;
  return [x,y,z];
}
function rotAxisName(p,axis,deg){ const r=[0,0,0]; r[axis==='x'?0:axis==='z'?2:1]=deg; return rotE(p,r); }
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const norm=a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return[a[0]/l,a[1]/l,a[2]/l];};
function spline(pts){ // Catmull-Rom с равномерным шагом по длине
  const n=pts.length, P=i=>pts[Math.max(0,Math.min(n-1,i))];
  const raw=t=>{ const f=Math.min(Math.max(t,0),1)*(n-1), i=Math.min(n-2,Math.floor(f)), u=f-i;
    const a=P(i-1),b=P(i),c=P(i+1),d=P(i+2);
    return b.map((_,k)=>0.5*(2*b[k]+(-a[k]+c[k])*u+(2*a[k]-5*b[k]+4*c[k]-d[k])*u*u+(-a[k]+3*b[k]-3*c[k]+d[k])*u*u*u)); };
  const M=Math.max(24,n*10), tab=[0]; let prev=raw(0), L=0;
  for(let i=1;i<=M;i++){ const q=raw(i/M); L+=Math.hypot(q[0]-prev[0],q[1]-prev[1],(q[2]||0)-(prev[2]||0)); tab.push(L); prev=q; }
  const toT=s=>{ const g=s*L; let lo=0,hi=M; while(hi-lo>1){const m=(lo+hi)>>1; if(tab[m]<g) lo=m; else hi=m;}
    const span=tab[hi]-tab[lo]||1; return (lo+(g-tab[lo])/span)/M; };
  return { L, raw, at:s=>raw(toT(s)), tan:s=>{ const t=toT(s), a=raw(t-.004), b=raw(t+.004); return norm([b[0]-a[0],b[1]-a[1],(b[2]||0)-(a[2]||0)]); } };
}
function cleanPath(v,dim){ if(!Array.isArray(v)) return null;
  const out=v.filter(p=>Array.isArray(p)&&p.length>=dim).slice(0,64).map(p=>p.slice(0,dim).map(x=>num(x,0)));
  return out.length>=2?out:null; }
function tubeFrom(path,r,r2){ const sp=spline(path);
  return { area: TAU*Math.max((r+r2)/2,.012)*sp.L + .02, gu:8, gv:Math.max(6,Math.round(sp.L*6)),
    f(u,v){ const c=sp.at(v), T=sp.tan(v); let N=cross(T,[0,1,0]); if(Math.hypot(...N)<1e-3) N=cross(T,[1,0,0]); N=norm(N);
      const B=cross(T,N), rr=r+(r2-r)*v, a=u*TAU, ca=Math.cos(a)*rr, sa=Math.sin(a)*rr;
      return [c[0]+N[0]*ca+B[0]*sa, c[1]+N[1]*ca+B[1]*sa, c[2]+N[2]*ca+B[2]*sa]; } };
}
const PRIMS = {
  sphere(p){ const r=num(p.r,.5,0);
    return { area:4*Math.PI*r*r, gu:16, gv:12, f(u,v){ const y=1-2*v, s=Math.sqrt(Math.max(0,1-y*y)), a=u*TAU; return [r*s*Math.cos(a), r*y, r*s*Math.sin(a)]; } }; },
  cloud(p){ const r=num(p.r,.5,0);
    return { area:4*Math.PI*r*r*.7, gu:0, gv:0, f(u,v,w){ const y=1-2*v, s=Math.sqrt(Math.max(0,1-y*y)), a=u*TAU, k=r*Math.pow(w,.55); return [k*s*Math.cos(a), k*y, k*s*Math.sin(a)]; } }; },
  box(p){ const [w,h,d]=vec3(p.size,[1,1,1]).map(Math.abs), A=[h*d,h*d,w*d,w*d,w*h,w*h], S=A.reduce((a,b)=>a+b,0)||1;
    return { area:S, gu:6, gv:6, f(u,v,q){ let k=0,acc=A[0]/S; while(q>acc&&k<5){k++;acc+=A[k]/S;}
      const a=u-.5,b=v-.5,s=k%2?-.5:.5;
      return k<2?[s*w,a*h,b*d]:k<4?[a*w,s*h,b*d]:[a*w,b*h,s*d]; } }; },
  cylinder(p){ const r=num(p.r,.5,0), r2=p.r2===undefined?r:num(p.r2,r,0), h=num(p.h,1,0);
    const side=Math.PI*(r+r2)*Math.hypot(h,r-r2), caps=p.caps===false?0:Math.PI*(r*r+r2*r2)*.5, S=side+caps||1;
    return { area:S, gu:14, gv:Math.max(3,Math.round(h*5)), f(u,v,q){ const a=u*TAU;
      if(q<side/S){ const rr=r+(r2-r)*v; return [rr*Math.cos(a),(v-.5)*h,rr*Math.sin(a)]; }
      const top=q>side/S+(caps/S)*(r*r/((r*r+r2*r2)||1)), rr=(top?r2:r)*Math.sqrt(v);
      return [rr*Math.cos(a),top?h/2:-h/2,rr*Math.sin(a)]; } }; },
  cone(p){ return PRIMS.cylinder({r:p.r,r2:0,h:p.h,caps:p.caps}); },
  torus(p){ const R=num(p.R,.5,0), r=num(p.r,.12,0), arc=num(p.arc,360,1,360)*D2R;
    return { area:arc*R*TAU*Math.max(r,.012)+.02, gu:Math.max(8,Math.round(arc*R*5)), gv:8, f(u,v){ const a=u*arc, b=v*TAU, k=R+r*Math.cos(b); return [k*Math.cos(a), r*Math.sin(b), k*Math.sin(a)]; } }; },
  disk(p){ const r=num(p.r,1,0), ri=num(p.r_in,0,0,r);
    return { area:Math.PI*(r*r-ri*ri), gu:18, gv:Math.max(3,Math.round((r-ri)*6)), f(u,v){ const a=u*TAU, k=Math.sqrt(ri*ri+(r*r-ri*ri)*v); return [k*Math.cos(a),0,k*Math.sin(a)]; } }; },
  plane(p){ const s=Array.isArray(p.size)?p.size:[1,1], w=num(s[0],1,0), d=num(s[1],1,0);
    return { area:w*d, gu:Math.max(3,Math.round(w*5)), gv:Math.max(3,Math.round(d*5)), f(u,v){ return [(u-.5)*w,0,(v-.5)*d]; } }; },
  tube(p){ const path=cleanPath(p.path,3); if(!path) return null;
    const r=num(p.r,.05,0), r2=p.r2===undefined?r:num(p.r2,r,0); return tubeFrom(path,r,r2); },
  helix(p){ const R=num(p.R,.5,0), h=num(p.h,2,0), turns=num(p.turns,3,.1,30), r=num(p.r,.04,0), path=[], n=Math.min(63,Math.ceil(turns*10)+1);
    for(let i=0;i<=n;i++){ const t=i/n, a=t*turns*TAU; path.push([R*Math.cos(a),(t-.5)*h,R*Math.sin(a)]); }
    return tubeFrom(path,r,r); },
  lathe(p){ const prof=cleanPath(p.profile,2); if(!prof) return null; const sp=spline(prof); let rm=0; prof.forEach(q=>rm+=Math.abs(q[0])); rm/=prof.length;
    return { area:TAU*Math.max(rm,.02)*sp.L, gu:18, gv:Math.max(5,Math.round(sp.L*6)), f(u,v){ const q=sp.at(v), a=u*TAU, k=Math.abs(q[0]); return [k*Math.cos(a),q[1],k*Math.sin(a)]; } }; },
  polygon(p){ let pts=cleanPath(p.points,2); if(!pts||pts.length<3) return null;
    if(p.smooth){ const m=pts.length, sm=[], P=i=>pts[((i%m)+m)%m]; // замкнутая сглаженная кривая через те же точки
      for(let i=0;i<m;i++) for(let j=0;j<6;j++){ const u=j/6, a=P(i-1),b=P(i),c=P(i+1),d=P(i+2);
        sm.push([0,1].map(k=>0.5*(2*b[k]+(-a[k]+c[k])*u+(2*a[k]-5*b[k]+4*c[k]-d[k])*u*u+(-a[k]+3*b[k]-3*c[k]+d[k])*u*u*u))); }
      pts=sm; } const depth=num(p.depth,.05,0), n=pts.length;
    let A=0,per=0,x0=1e9,x1=-1e9,y0=1e9,y1=-1e9; const seg=[];
    for(let i=0;i<n;i++){ const a=pts[i],b=pts[(i+1)%n]; A+=a[0]*b[1]-b[0]*a[1]; const l=Math.hypot(b[0]-a[0],b[1]-a[1]); per+=l; seg.push(per);
      x0=Math.min(x0,a[0]);x1=Math.max(x1,a[0]);y0=Math.min(y0,a[1]);y1=Math.max(y1,a[1]); }
    A=Math.abs(A)/2; const inside=(x,y)=>{ let c=false; for(let i=0,j=n-1;i<n;j=i++){ const a=pts[i],b=pts[j];
      if((a[1]>y)!==(b[1]>y) && x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]) c=!c; } return c; };
    return { area:A*2+per*(depth+.06), gu:0, gv:0, outline:.3, f(u,v,q,rnd){ const z=(q-.5)*depth;
      if(u<.3){ const g=v*per; let i=0; while(seg[i]<g&&i<n-1) i++; const a=pts[i],b=pts[(i+1)%n], l0=i?seg[i-1]:0, t=(g-l0)/((seg[i]-l0)||1);
        return [a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, z]; }
      for(let k=0;k<40;k++){ const x=x0+rnd()*(x1-x0), y=y0+rnd()*(y1-y0); if(inside(x,y)) return [x,y,z]; }
      return [pts[0][0],pts[0][1],z]; } }; },
};
PRIMS.ellipsoid=PRIMS.sphere; PRIMS.ring=PRIMS.torus;

/* Движение детали. Типы: spin — вращение, pulse — дыхание, beat — сердцебиение, wave — волна от точки опоры,
   flap — взмах (чем дальше от оси, тем сильнее), bob — покачивание целиком, swing — маятник. */
/* field — точки, которые выдаёт функция gen(i,n,rnd) -> [x,y,z, r,g,b] (цвета 0…1): природные формы «Космоса» (ui/assets/sceneviz.js) */
PRIMS.field=function(p){ const g=typeof p.gen==='function'?p.gen:null; if(!g) return null; return { area:num(p.area,4,.01,100), gu:0, gv:0, at:(i,n,rnd)=>g(i,n,rnd) }; };

/* Движение детали. Типы: spin — вращение, pulse — дыхание, beat — сердцебиение, wave — волна от точки опоры,
   flap — взмах (чем дальше от оси, тем сильнее), bob — покачивание целиком, swing — маятник. */
/* eq — под музыку (Stage.setBands, 8 полос): speed — номер полосы (дробный — между соседними), phase 0 — деталь тянется
   вдоль оси от опоры (столбик эквалайзера), 1 — сдвигается вдоль оси (волна, точки); amp — сила. */
const MOT={spin:1,pulse:2,beat:3,wave:4,flap:5,bob:6,swing:7,eq:8}, MOT_AMP={2:.08,3:.12,4:.1,5:.25,6:.1,7:25};
function parseMotion(p,home){
  let m=p.motion; if((!m||typeof m!=='object')&&p.spin&&typeof p.spin==='object') m=Object.assign({},p.spin,{type:'spin'});
  if(!m||typeof m!=='object'||!MOT[m.type]) return null;
  const t=MOT[m.type]; let amp=num(m.amp,t===8?1:MOT_AMP[t]||0,-100,100); if(t===7) amp*=D2R;
  return { t, ax:norm(vec3(m.axis,[0,1,0])), amp, speed:t===8?num(m.band,0,0,7):num(m.speed,t===1?.5:2,-12,12), phase:t===8?(m.push?1:0):num(m.phase,0),
           pivot:Array.isArray(m.pivot)?vec3(m.pivot,home):home, world:t===4||t===6||t===8 };
}
/* То же движение, что в шейдере, — чтобы знать, где частица сейчас. Пишет результат в out[o..o+2]. */
function motionAt(out,o,x,y,z,px,py,pz,ax,ay,az,ty,amp,speed,phase,time){
  if(ty<.5||ty>8.5){ out[o]=x; out[o+1]=y; out[o+2]=z; return; }
  const rx=x-px, ry=y-py, rz=z-pz, ph=time*speed+phase;
  const rot=a=>{ const c=Math.cos(a), n=Math.sin(a), d=(ax*rx+ay*ry+az*rz)*(1-c);
    out[o]=px+rx*c+(ay*rz-az*ry)*n+ax*d; out[o+1]=py+ry*c+(az*rx-ax*rz)*n+ay*d; out[o+2]=pz+rz*c+(ax*ry-ay*rx)*n+az*d; };
  const scale=k=>{ out[o]=px+rx*k; out[o+1]=py+ry*k; out[o+2]=pz+rz*k; };
  const push=k=>{ out[o]=x+ax*k; out[o+1]=y+ay*k; out[o+2]=z+az*k; };
  if(ty<1.5) rot(ph);
  else if(ty<2.5) scale(1+amp*Math.sin(ph));
  else if(ty<3.5) scale(1+amp*(Math.pow(Math.max(Math.sin(ph),0),6)+.5*Math.pow(Math.max(Math.sin(ph-.9),0),6)));
  else if(ty<4.5){ const d=Math.hypot(rx,ry,rz); push(amp*Math.sin(ph-d*5)*Math.min(1,d*2.5)); }
  else if(ty<5.5){ const dp=ax*rx+ay*ry+az*rz; push(amp*Math.hypot(rx-ax*dp,ry-ay*dp,rz-az*dp)*Math.sin(ph)); }
  else if(ty<6.5) push(amp*Math.sin(ph));
  else if(ty<7.5) rot(amp*Math.sin(ph));
  else { const i=Math.min(6,Math.floor(speed)), f=Math.min(1,speed-i), b=BANDS[i]+(BANDS[i+1]-BANDS[i])*f;
    if(phase>.5) push(amp*b); else { const dp=ax*rx+ay*ry+az*rz, k=dp*(.08+amp*b-1); out[o]=x+ax*k; out[o+1]=y+ay*k; out[o+2]=z+az*k; } }
}

/* Собирает N точек по описанию формы. Возвращает массивы для шейдера. */
/* Точки одного образа в его собственных координатах. share — доля от N частиц. */
const BANDS=new Float32Array(8);     // текущие полосы (сглаженные), общие для шейдера и для motionAt
/* «Тонкая прорисовка»: что нарисовать на поверхности, если автор образа узора не задал. Решает название: рыбы и змеи — в чешуе, звери — в шерсти, птицы — в пере */
const COAT=[['scales',/рыб|карп|змея|дракон|ящер|крокодил|черепах|динозавр|русал|хамелеон|игуан|fish|snake|dragon|turtle|lizard/i],
  ['plume',/птиц|ор[её]л|чайк|лебед|утк|сов[аы]|пингвин|попуга|ворон|голуб|ласточк|гус[ья]|колибри|куриц|петух|цыпл|индюк|фламинго|страус|цапл|павлин|bird|eagle|owl/i],
  ['fur',/кошк|кот[её]?н?о?к?$|^кот|собак|щен|лошад|конь|коров|свинь|овц|лев$|львица|медвед|заяц|зайч|мыш|лис[аы]|олень|волк|обезьян|единорог|тигр|зебр|леопард|верблюд|ос[её]л|коз[аё]|бык|панд|белк|[её]ж$|енот|кенгуру|хомяк|cat|dog|horse|wolf|bear|lion|fox/i]];
function coatOf(t){ t=String(t||'').trim(); if(!t||t.length>60||/клетк|летучая/i.test(t)) return null; for(const [k,re] of COAT) if(re.test(t)) return k; return null; }
/* Цвет, плавно меняющийся по детали: низ глубже и теплее, верх светлее и холоднее. 17 ступеней. */
function ramp(c){ const mx=Math.max(c[0],c[1],c[2]), mn=Math.min(c[0],c[1],c[2]), d=mx-mn, l=(mx+mn)/2; let h=0, sat=0; if(d>1e-4){ sat=l>.5?d/(2-mx-mn):d/(mx+mn); h=mx===c[0]?((c[1]-c[2])/d+6)%6:mx===c[1]?(c[2]-c[0])/d+2:(c[0]-c[1])/d+4; h/=6; }
  const warm=h<.18||h>.9, out=[]; for(let i=0;i<=16;i++){ const k=i/16-.5, H=((h+k*(warm?.075:-.11))%1+1)%1, L=Math.min(.94,l*(.86+.3*(k+.5))+.02), S=Math.min(1,sat*(1.18-.3*(k+.5))), q=L<.5?L*(1+S):L+S-L*S, p=2*L-q, f=t=>{ t=(t+1)%1; return t<1/6?p+(q-p)*6*t:t<.5?q:t<2/3?p+(q-p)*(2/3-t)*6:p; }; out.push([f(H+1/3),f(H),f(H-1/3)]); } return out; }
/* Жилки плоской детали (крыло, лист, плавник): лучи от основания к краю и контуры, повторяющие край */
function polyRibs(p,f,rnd){ const O=p.prim.outline, R=[]; for(let i=0;i<160;i++){ const q=f(O*.5,(i+.5)/160,.5,HALF); if(q) R.push([q[0],q[1],q[2]||0]); } if(R.length<20) return null;
  const pv=p.src&&p.src.motion&&Array.isArray(p.src.motion.pivot)?p.src.motion.pivot:null; let cx=0,cy=0; R.forEach(q=>{ cx+=q[0]/R.length; cy+=q[1]/R.length; });
  const inside=(x,y)=>{ let c=false; for(let i=0,j=R.length-1;i<R.length;j=i++){ if((R[i][1]>y)!==(R[j][1]>y)&&x<(R[j][0]-R[i][0])*(y-R[i][1])/(R[j][1]-R[i][1]+1e-12)+R[i][0]) c=!c; } return c; };
  let ax=cx, ay=cy, root=false; if(pv&&p.src.motion.type==='flap'){ let b=1e9; for(const q of R){ const d=Math.hypot(q[0]-pv[0],q[1]-pv[1]); if(d<b){ b=d; ax=q[0]; ay=q[1]; } } root=true; }      // крыло: жилки расходятся от места крепления
  if(!root&&!inside(cx,cy)) return null; const K=root?15:20;
  return rnd=>{ const t=rnd(), ray=rnd()<.6; let q, s, k; if(ray){ const j=Math.floor(rnd()*K); q=R[Math.floor((j+.5)/K*R.length)]; s=root?t:.12+.88*t; k=.95-.45*t; } else { q=R[Math.floor(t*R.length)]; s=[.38,.62,.8,.91][Math.floor(rnd()*4)]; k=.6; }
    const x=ax+(q[0]-ax)*s, y=ay+(q[1]-ay)*s; return inside(x,y)?[[x,y,q[2]*0],k]:null; }; }
const VEIN=/роза|тюльпан|цвет|подсолн|ромашк|дерев|растен|клевер|клён|папорот|бабочк|стрекоз|п?чел|рыб|дельфин|кит|акул|птиц|ор[её]л|дракон|веер|парус|rose|flower|butterfl|fish/i;
const ROUND={sphere:1,loft:1,tube:1,cylinder:1,cone:1,lathe:1};
function sampleLocal(spec, N, share, rnd, tint, hq){
  const coat=hq?coatOf(spec&&spec.title):null;
  const sceneRot=vec3(spec&&spec.rot,[0,0,0]), sceneCol=tint||hexCol(spec&&spec.color,[.53,.62,1]);
  const parts=[]; let total=0;
  for(const p of (Array.isArray(spec&&spec.parts)?spec.parts:[]).slice(0,96)){
    if(!p||typeof p!=='object'||!PRIMS[p.type]) continue;
    let prim=null; try{ prim=PRIMS[p.type](p); }catch(e){} if(!prim) continue;
    const sc=Array.isArray(p.scale)?vec3(p.scale,[1,1,1]):(s=>[s,s,s])(num(p.scale,1));
    const rep=p.repeat&&typeof p.repeat==='object'?{n:Math.round(num(p.repeat.count,1,1,64)),axis:['x','y','z'].includes(p.repeat.axis)?p.repeat.axis:'y',ang:num(p.repeat.angle,360)}:{n:1,axis:'y',ang:360};
    const sm=(Math.abs(sc[0]*sc[1])+Math.abs(sc[1]*sc[2])+Math.abs(sc[0]*sc[2]))/3;
    const pos=vec3(p.pos,[0,0,0]);
    const prot=vec3(p.rot,[0,0,0]);
    // точка опоры движения по умолчанию: центр детали, а у кривых (tube, loft) — их начало
    let home=pos; const p0=Array.isArray(p.path)&&Array.isArray(p.path[0])?vec3(p.path[0],[0,0,0]):null;
    if(p0){ const h=rotE([p0[0]*sc[0],p0[1]*sc[1],p0[2]*sc[2]],prot); home=[h[0]+pos[0],h[1]+pos[1],h[2]+pos[2]]; }
    const mot=parseMotion(p,home);
    const wgt=Math.max(prim.area*sm,1e-4)*rep.n*num(p.density,1,.05,20);
    if(p.plain){ prim.gu=0; prim.gv=0; }                // plain — без «линий сетки», ровная россыпь
    if(['polygon','plane','disk','ring','text','image','cloud','points','mesh','helix'].includes(p.type)) prim.shade=false;      // плоским деталям и облакам свет по краю не нужен
    let pat=parsePattern(p); const area=Math.max(prim.area*sm,1e-4)*rep.n;
    if(hq&&!pat&&coat&&!p.plain&&(p.type==='sphere'||p.type==='loft'||p.type==='lathe'||(p.type==='tube'&&coat!=='plume'&&num(p.r,.03)>.07))){ const big=Math.sqrt(Math.max(prim.area*sm,1e-4)); if(big>.3) pat=parsePattern(Object.assign({},p,{pattern:coat,patternRows:Math.round((coat==='fur'?34:coat==='plume'?13:16)*Math.max(.6,Math.min(1.7,big/1.4))),patternCols:Math.round((coat==='fur'?46:coat==='plume'?13:15)*Math.max(.6,Math.min(1.5,big/1.4)))})); }
    parts.push({prim,sc,rot:prot,pos,rep,mot,col:hexCol(p.color,sceneCol),wgt,pat,type:p.type,src:p,area,half:p.type==='box'?vec3(p.size,[1,1,1]).map(x=>Math.abs(x)/2||.5):null}); total+=wgt;
  }
  if(!parts.length){ parts.push({prim:PRIMS.cloud({r:1}),sc:[1,1,1],rot:[0,0,0],pos:[0,0,0],rep:{n:1,axis:'y',ang:360},mot:null,col:sceneCol,wgt:1}); total=1; }
  // мелким деталям — гарантированный минимум частиц, чтобы они были видны
  const floor=total*.006; let t2=0; parts.forEach(p=>{p.wgt=Math.max(p.wgt,floor*p.rep.n*.5); t2+=p.wgt;});
  const areaAll=parts.reduce((a,p)=>a+(p.area||1),0);
  const fine=parts.some(p=>p.prim.fine);              // фото: почти все частицы идут в изображение, без дымки вокруг
  if(fine) hq=false;
  const NS=Math.floor(N*(fine?.975:hq?.96:.9)*share), tmp=[];
  const lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9];
  for(const p of parts){
    const n=Math.max(8,Math.round(NS*p.wgt/t2)), {gu,gv,f,at}=p.prim;
    const rmp=hq?ramp(p.col):null, even=hq?Math.max(.3,Math.min(1.5,Math.pow((NS/areaAll)/(n/(p.area||areaAll)),.55))):1, gv2=hq&&gv?Math.min(90,Math.round(gv*1.9)):0, ribs=hq&&p.type==='polygon'&&p.prim.outline&&((p.src&&p.src.motion&&p.src.motion.type==='flap')||VEIN.test(String(spec&&spec.title||'')))?polyRibs(p,f,rnd):null;      // even — мелкие детали, где точек много, не выгорают в белое
    for(let i=0;i<n;i++){
      let u=rnd(),v=rnd(); const w=rnd(), m=rnd();
      let line=false, bk=1; if(p.pat&&!at){ if(m<p.pat.share){ const r=patternUV(p.pat,rnd); u=r[0]; v=r[1]; bk=r[2]; line=true; } }     // узор вместо сетки: чешуя, бородки пера, лучи плавника
      else if(hq&&p.type==='tube'&&gu&&m<.5){ const nt=Math.max(5,Math.min(16,Math.round(4+70*num(p.src&&p.src.r,.03)))), r=Math.floor(u*nt); u=(r+.12*v)/nt; line=true; bk=.6+.5*frac(Math.sin(r*7.1+n)*437.58); }      // тонкие трубки — продольными нитями
      else if(hq&&p.type!=='tube'&&gv2&&m<.58){ const r=Math.round(v*gv2); v=r/gv2; line=true; bk=.55+.75*frac(Math.sin(r*12.99+n)*437.58); }      // тонкая прорисовка: частые параллели, как штрихи гравюры, и редкие меридианы
      else if(hq&&gu&&m<.70){ u=Math.round(u*gu)/gu; line=true; bk=.7; }
      else if(hq){}
      else if(gu&&m<.24){ u=Math.round(u*gu)/gu; line=true; } else if(gv&&m<.48){ v=Math.round(v*gv)/gv; line=true; }
      else if(p.prim.outline&&u<p.prim.outline) line=true;
      if(p.type==='surface'&&w<.14) line=true;
      let raw=at?at(i,n,rnd):f(u,v,w,rnd); if(ribs&&!line&&rnd()<.66){ const r=ribs(rnd); if(r){ raw=r[0]; bk=r[1]; line=true; } } let q=[raw[0]*p.sc[0],raw[1]*p.sc[1],(raw[2]||0)*p.sc[2]];
      q=rotE(q,p.rot); q=[q[0]+p.pos[0],q[1]+p.pos[1],q[2]+p.pos[2]];
      const M=p.mot; let pv=M?M.pivot:[0,0,0], ax=M?M.ax:[0,1,0], ph=M?M.phase:0;
      if(p.rep.n>1){ const ci=i%p.rep.n, d=ci*p.rep.ang/p.rep.n; q=rotAxisName(q,p.rep.axis,d);
        if(M){ pv=rotAxisName(pv,p.rep.axis,d); ax=rotAxisName(ax,p.rep.axis,d); if(M.t===4||M.t===6) ph+=ci*.9; } }   // копии волнуются вразнобой
      q=rotE(q,sceneRot); if(M){ pv=rotE(pv,sceneRot); ax=rotE(ax,sceneRot); }
      if(!(Number.isFinite(q[0])&&Number.isFinite(q[1])&&Number.isFinite(q[2]))) continue;
      for(let k=0;k<3;k++){ if(q[k]<lo[k])lo[k]=q[k]; if(q[k]>hi[k])hi[k]=q[k]; }
      const N=raw.length>=9?rotE(rotE([raw[6],raw[7],raw[8]],p.rot),sceneRot):null;       // направление поверхности (у моделей и фигур с объёмом)
      // куда «смотрит» поверхность в этой точке: по двум соседним точкам. Нужно для света по краю силуэта — форма читается как тело, а не как сетка
      let Nr=N; if(hq&&p.half){ let b=0, bv=-1; for(let k=0;k<3;k++){ const t=Math.abs(raw[k])/p.half[k]; if(t>bv){ bv=t; b=k; } } let n=[0,0,0]; n[b]=raw[b]<0?-.9:.9; n=rotE(n,p.rot); if(p.rep.n>1) n=rotAxisName(n,p.rep.axis,(i%p.rep.n)*p.rep.ang/p.rep.n); Nr=rotE(n,sceneRot); }
      else if(!Nr&&!at&&hq&&p.prim.shade!==false){ const e=.012, du=u>.5?-e:e, dv=v>.5?-e:e, A=f.length<=2?raw:f(u,v,.5,HALF), B=f(u+du,v,.5,HALF), C=f(u,v+dv,.5,HALF);      // считаем у каждой второй точки — этого хватает, а образ строится почти так же быстро
        if(A&&B&&C){ const a=[(B[0]-A[0])*p.sc[0],(B[1]-A[1])*p.sc[1],((B[2]||0)-(A[2]||0))*p.sc[2]], b=[(C[0]-A[0])*p.sc[0],(C[1]-A[1])*p.sc[1],((C[2]||0)-(A[2]||0))*p.sc[2]];
          let n=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]; const l=Math.hypot(n[0],n[1],n[2]), la=Math.hypot(a[0],a[1],a[2]), lb=Math.hypot(b[0],b[1],b[2]);
          if(l>1e-9&&l>la*lb*.05){ let g=1/l; if(hq){ g=.3/l; if(ROUND[p.type]){ const D=f((u+.5)%1,v,.5,HALF), o=[(A[0]-D[0])*p.sc[0],(A[1]-D[1])*p.sc[1],((A[2]||0)-(D[2]||0))*p.sc[2]]; g=(n[0]*o[0]+n[1]*o[1]+n[2]*o[2]<0?-.92:.92)/l; } }      // у замкнутых тел знаем, где «наружу»: их обратная сторона уходит в тень
            n=rotE([n[0]*g,n[1]*g,n[2]*g],p.rot); if(p.rep.n>1) n=rotAxisName(n,p.rep.axis,(i%p.rep.n)*p.rep.ang/p.rep.n); Nr=rotE(n,sceneRot); } } }
      tmp.push({q,pv,ax,ph,M,N,Nr,bk:bk*even,G:null,ak:1,line,own:raw.length>=6,c:raw.length>=6?[raw[3],raw[4],raw[5]]:p.col,rmp,pat:!!p.pat,key:0});
    }
  }
  return {tmp,lo,hi,fine,flat:parts.some(p=>p.prim.flat),sceneCol};
}
/* Движение элемента сцены целиком: bob — покачивание, orbit — облёт центра сцены, float — парение, travel — проход через сцену */
const GMOVE={bob:1,orbit:2,float:3,travel:4}, GDIR={left:[-1,0,0],right:[1,0,0],up:[0,1,0],down:[0,-1,0],forward:[0,0,1],back:[0,0,-1]};
function parseMove(m){
  if(typeof m==='string') m={type:m}; if(!m||typeof m!=='object'||!GMOVE[m.type]) return null;
  const t=GMOVE[m.type], d=typeof m.dir==='string'?GDIR[m.dir]:null;
  return { t, dir:norm(d||vec3(m.dir,t===1?[0,1,0]:t===2?[0,1,0]:[1,0,0])), amp:num(m.amp,{1:.12,3:.1,4:2.8}[t]||0,-20,20),
           speed:num(m.speed,{1:1.5,2:.4,3:.7,4:.45}[t],-8,8), phase:num(m.phase,0) };
}
function gmoveAt(out,o,ty,amp,speed,phase,dx,dy,dz,time){
  if(ty<.5) return; const x=out[o], y=out[o+1], z=out[o+2], ph=time*speed+phase;
  if(ty<1.5){ const k=amp*Math.sin(ph); out[o]=x+dx*k; out[o+1]=y+dy*k; out[o+2]=z+dz*k; }
  else if(ty<2.5){ const c=Math.cos(ph), n=Math.sin(ph), d=(dx*x+dy*y+dz*z)*(1-c);
    out[o]=x*c+(dy*z-dz*y)*n+dx*d; out[o+1]=y*c+(dz*x-dx*z)*n+dy*d; out[o+2]=z*c+(dx*y-dy*x)*n+dz*d; }
  else if(ty<3.5){ out[o]=x+Math.sin(ph)*amp; out[o+1]=y+Math.sin(ph*1.31+1.7)*.6*amp; out[o+2]=z+Math.cos(ph*.77)*amp; }
  else { let f=ph/TAU; f-=Math.floor(f); const k=amp*(f*2-1); out[o]=x+dx*k; out[o+1]=y+dy*k; out[o+2]=z+dz*k; }
}

/* Собирает N точек по описанию. Описание — либо один образ {parts…}, либо сцена {groups:[…]}:
   группа = {shape, pos:[x,y,z], size, rot, color, anchor:'bottom'|'center', env, move, weight}.
   Каждый образ группы приводится к единичному размеру, умножается на size и ставится в pos;
   затем вся сцена вписывается в кадр. env — окружение (море, небо): не влияет на кадрирование. */
// Готовая фигура (holo/figs.js): точки считает сама; движется целиком — figAt здесь и fig() в шейдере одинаковы
function figAt(out,o,fig,t){ let x=out[o], y=out[o+1], z=out[o+2]; const ss=(a,b,v)=>{ v=Math.max(0,Math.min(1,(v-a)/(b-a))); return v*v*(3-2*v); };
  if(fig===1){ const k=ss(.55,-1,x); y+=.1*k*k*Math.sin(t*1.5-x*2.2)+.02*Math.sin(t*.75); }
  else if(fig===2){ const q=Math.sin(t*1.7), k=1+.075*q*ss(.95,.3,y), d=Math.max(0,.35-y); x*=k; z*=k; x+=.07*d*Math.sin(t*1.6+y*3+z*2); z+=.07*d*Math.sin(t*1.3+y*2.6+out[o]*2); y+=.035*Math.sin(t*1.7-.9); }
  else if(fig===3){ const a=.42*Math.sin(t*4.2)+.12, w=Math.abs(x); x*=Math.cos(a); z+=w*Math.sin(a); y+=.02*Math.sin(t*4.2+2.6); }
  out[o]=x; out[o+1]=y; out[o+2]=z; }
function buildShape(spec, N, seed, hq){
  if(spec&&typeof spec.make==='function') return spec.make(N);
  const rnd=mulberry(seed||1);
  const groups=(spec&&Array.isArray(spec.groups)&&spec.groups.length)?spec.groups.filter(g=>g&&g.shape&&Array.isArray(g.shape.parts)).slice(0,14):null;
  let tmp=[], fine=false, sceneCol=hexCol(spec&&spec.color,[.53,.62,1]), labelsOut=[];
  if(!groups||!groups.length){
    const r=sampleLocal(spec,N,1,rnd,null,hq); tmp=r.tmp; fine=r.fine; sceneCol=r.sceneCol;
    // центрирование и масштаб: любая форма вписывается в сферу радиуса ~1
    const c=[(r.lo[0]+r.hi[0])/2,(r.lo[1]+r.hi[1])/2,(r.lo[2]+r.hi[2])/2];
    const ext=r.flat?Math.max(r.hi[0]-r.lo[0],r.hi[1]-r.lo[1],1e-3)/2*1.3:Math.max(Math.hypot(r.hi[0]-r.lo[0],r.hi[1]-r.lo[1],r.hi[2]-r.lo[2])/2,1e-3), k=1.05/ext;
    for(const t of tmp){ for(let j=0;j<3;j++) t.q[j]=(t.q[j]-c[j])*k; if(t.M) t.pv=[(t.pv[0]-c[0])*k,(t.pv[1]-c[1])*k,(t.pv[2]-c[2])*k]; t.ak=k; }
  } else {
    const info=groups.map(g=>({g, size:num(g.size,1,.05,8), w:num(g.weight,1,.05,10)*Math.pow(num(g.size,1,.05,8),1.3)*(g.env?.3:1)}));
    const wsum=info.reduce((a,x)=>a+x.w,0)||1, lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9], sets=[], marks=[];
    for(const it of info){ const g=it.g, r=sampleLocal(g.shape,N,it.w/wsum,rnd,g.color?hexCol(g.color,null):null,hq);
      const c1=[(r.lo[0]+r.hi[0])/2,(r.lo[1]+r.hi[1])/2,(r.lo[2]+r.hi[2])/2], k1=1/Math.max(Math.hypot(r.hi[0]-r.lo[0],r.hi[1]-r.lo[1],r.hi[2]-r.lo[2])/2,1e-3);
      const lift=g.anchor==='center'?0:(c1[1]-r.lo[1])*k1, pos=vec3(g.pos,[0,0,0]), rot=vec3(g.rot,[0,0,0]), s=it.size, G=parseMove(g.move);
      const place=v=>{ let q=[(v[0]-c1[0])*k1*s,((v[1]-c1[1])*k1+lift)*s,(v[2]-c1[2])*k1*s]; q=rotE(q,rot); return [q[0]+pos[0],q[1]+pos[1],q[2]+pos[2]]; };
      const local=v=>{ let q=[(v[0]-c1[0])*k1*s,((v[1]-c1[1])*k1+lift)*s,(v[2]-c1[2])*k1*s]; return rotE(q,rot); };
      for(const t of r.tmp){ t.lq=local(t.q); t.q=place(t.q); if(t.M){ t.lpv=local(t.pv); t.pv=place(t.pv); t.ax=rotE(t.ax,rot); } if(t.N) t.N=rotE(t.N,rot); if(t.Nr&&t.Nr!==t.N) t.Nr=rotE(t.Nr,rot); t.ak=k1*s; t.G=G; t.env=!!g.env; t.gpos=pos;
        if(!g.env) for(let j=0;j<3;j++){ if(t.q[j]<lo[j])lo[j]=t.q[j]; if(t.q[j]>hi[j])hi[j]=t.q[j]; } }
      if(g.label&&r.tmp.length){ let bx0=1e9,bx1=-1e9,by=1e9,bz=0; for(const t of r.tmp){ if(t.q[0]<bx0)bx0=t.q[0]; if(t.q[0]>bx1)bx1=t.q[0]; if(t.q[1]<by)by=t.q[1]; bz+=t.q[2]; }
        marks.push({text:String(g.label).slice(0,60),p:[(bx0+bx1)/2,by,bz/r.tmp.length]}); }                       // подпись — под объектом, по центру
      sets.push(r.tmp); fine=fine||r.fine; }
    if(lo[0]>hi[0]){ lo[0]=lo[1]=lo[2]=-1; hi[0]=hi[1]=hi[2]=1; }
    const c=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,(lo[2]+hi[2])/2], k=1.05/Math.max(Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2])/2,1e-3);
    for(const set of sets) for(const t of set){
      if(t.env){ const o=[(t.gpos[0]-c[0])*k,(t.gpos[1]-c[1])*k,(t.gpos[2]-c[2])*k];       // окружение: место — по сцене, размер — свой
        t.q=[t.lq[0]+o[0],t.lq[1]+o[1],t.lq[2]+o[2]]; if(t.M) t.pv=[t.lpv[0]+o[0],t.lpv[1]+o[1],t.lpv[2]+o[2]]; t.gk=1; }
      else { for(let j=0;j<3;j++) t.q[j]=(t.q[j]-c[j])*k; if(t.M) t.pv=[(t.pv[0]-c[0])*k,(t.pv[1]-c[1])*k,(t.pv[2]-c[2])*k]; t.ak*=k; t.gk=k; }
      tmp.push(t); }
    labelsOut=marks.map(m=>({text:m.text,x:(m.p[0]-c[0])*k,y:(m.p[1]-c[1])*k,z:(m.p[2]-c[2])*k}));
  }
  if(!tmp.length) return buildShape({parts:[{type:'cloud',r:1}]},N,seed); if(fine) hq=false;
  for(const t of tmp) t.key=t.q[0]*.8+t.q[1]*.5+t.q[2]*.3+(rnd()-.5)*.12;
  // сортировка: соседние частицы летят в соседние места — получаются «ленты», а не каша
  if(!(spec&&spec.ordered)) tmp.sort((a,b)=>a.key-b.key);      // ordered — порядок точек задан снаружи: одна и та же частица остаётся на своей линии от кадра к кадру (карандашный режим)
  const NS=Math.floor(N*(fine?.975:hq?.96:.9)), asz=hq?new Float32Array(N):null, kN=170000/N; let y0=1e9, y1=-1e9; if(hq) for(let i=0;i<tmp.length;i+=17){ const y=tmp[i].q[1]; if(y<y0) y0=y; if(y>y1) y1=y; }
  const to=new Float32Array(N*3), col=new Float32Array(N*3), piv=new Float32Array(N*3), axs=new Float32Array(N*3), nrm=new Float32Array(N*3), mot=new Float32Array(N*4), grp=new Float32Array(N*4), gdir=new Float32Array(N*3);
  const gauss=()=>(rnd()+rnd()+rnd()+rnd()-2)*.87;
  for(let i=0;i<N;i++){
    let q,cc,dim=1,src=null,own=false;
    if(i<NS){ const t=tmp[Math.min(tmp.length-1,Math.floor(i*tmp.length/NS))]; const j=t.own?.0009:t.line?.0011:(rnd()<.08?.018:.003);
      q=[t.q[0]+gauss()*j,t.q[1]+gauss()*j,t.q[2]+gauss()*j]; cc=t.c; src=t; own=t.own; if(!own) dim=(t.line?1.9:.8)*(t.bk||1); if(t.Nr){ nrm[i*3]=t.Nr[0]; nrm[i*3+1]=t.Nr[1]; nrm[i*3+2]=t.Nr[2]; } }
    else { // пыль вокруг формы: почти вся — рядом с образом, редкие искры — дальше
      const t=tmp[Math.floor(rnd()*tmp.length)];
      if(!fine&&rnd()<.78){ const u=rnd(), j=.03+.3*u*u; q=[t.q[0]+gauss()*j,t.q[1]+gauss()*j,t.q[2]+gauss()*j]; }
      else { const y=1-2*rnd(), s=Math.sqrt(1-y*y), a=rnd()*TAU, r=1.7*Math.cbrt(rnd()); q=[r*s*Math.cos(a),r*y*.8,r*s*Math.sin(a)]; }
      cc=fine?sceneCol:t.c; dim=fine?.3:.6; }
    if(hq&&!own){ // тонкая прорисовка: размер и яркость каждой точки заданы точно, цвет плавно меняется по высоте
      const near=i<NS, r=rnd(), sp=near&&rnd()<.0025, t=src, yk=(q[1]-y0)/Math.max(1e-3,y1-y0); let c=cc; if(t&&t.rmp) c=t.rmp[Math.max(0,Math.min(16,Math.round(yk*12+r*4)))];
      if(near){ q[0]=t.q[0]+gauss()*.0005; q[1]=t.q[1]+gauss()*.0005; q[2]=t.q[2]+gauss()*.0005; }
      asz[i]=sp?.006+.003*r:near?(t.line?.0027+.0011*r:.0028+.0012*r):.0022+.004*r*r*r; const br=kN*(sp?1.5:near?(t.line?.62:.17)*(t.bk||1)*(.75+.5*rnd()):.16);
      to[i*3]=q[0]; to[i*3+1]=q[1]; to[i*3+2]=q[2]; for(let j=0;j<3;j++) col[i*3+j]=(c[j]+(1-c[j])*(sp?.5:0))*br*HQ_GAIN; }
    else {
    const b=own?dim*(.9+.3*rnd()):dim*(.75+.5*rnd()), isLine=!own&&src&&src.line, white=isLine?.12:0;
    to[i*3]=q[0]; to[i*3+1]=q[1]; to[i*3+2]=q[2];
    // заливка — гуще по цвету, линии — светлее: рисунок образа читается, а цвет не выцветает
    const lum=own?0:(cc[0]*.3+cc[1]*.5+cc[2]*.2), sat=own?1:isLine?1.1:1.45;
    for(let j=0;j<3;j++){ const v=own?cc[j]:Math.max(0,lum+(cc[j]-lum)*sat); col[i*3+j]=(v+(1-v)*white)*b; }
    }
    if(src&&src.M){ const M=src.M; for(let j=0;j<3;j++){ piv[i*3+j]=src.pv[j]; axs[i*3+j]=src.ax[j]; }
      mot[i*4]=M.t; mot[i*4+1]=M.world?M.amp*src.ak:M.amp; mot[i*4+2]=M.speed; mot[i*4+3]=src.ph; }
    else if(src&&src.N){ for(let j=0;j<3;j++) axs[i*3+j]=src.N[j]; mot[i*4]=9; }       // 9 — «поверхность с направлением»: обратная сторона гаснет
    if(src&&src.G){ const G=src.G; grp[i*4]=G.t; grp[i*4+1]=G.t===2?0:G.amp*(src.gk||1); grp[i*4+2]=G.speed; grp[i*4+3]=G.phase; for(let j=0;j<3;j++) gdir[i*3+j]=G.dir[j]; }
  }
  const ys=[]; for(let i=0;i<NS;i+=23) if(col[i*3]+col[i*3+1]+col[i*3+2]>.02) ys.push(to[i*3+1]); ys.sort((a,b)=>a-b); const floorY=ys.length?ys[Math.floor(ys.length*.006)]:-1;      // низ образа (без одиночных выбросов): здесь проходит вода
  return {to,col,piv,axs,nrm,mot,grp,gdir,asz,fine,labels:labelsOut,floor:floorY};
}

/* ============ ВСТРОЕННЫЕ ОБРАЗЫ (на том же языке, что получает модель) ============ */
const PRESETS = (()=>{
  const dna=[{type:'helix',R:.5,h:3.2,turns:2.5,r:.06},{type:'helix',R:.5,h:3.2,turns:2.5,r:.06,rot:[0,180,0]}];
  for(let i=0;i<16;i++){ const t=(i+.5)/16, a=t*2.5*TAU, x=.5*Math.cos(a), z=.5*Math.sin(a), y=(t-.5)*3.2;
    dna.push({type:'tube',path:[[x,y,z],[-x,y,-z]],r:.022,color:i%2?'#7ef0ff':'#6a8cff'}); }
  const arm=[]; for(let i=0;i<=9;i++){ const th=i*.55, r=.28+.2*th; arm.push([r*Math.cos(th),0,r*Math.sin(th)]); }
  const tent=[[.55,0,0],[.6,-.5,.08],[.5,-1,-.06],[.56,-1.5,.07],[.48,-2.1,0]];
  return [
  { title:'Медуза', keys:['медуза','море','океан','jellyfish'], caption:'Купол и щупальца, которые несёт течение.', color:'#c58cff',
    parts:[
      {type:'lathe',profile:[[0,1.05],[.5,.95],[.9,.6],[1.05,.15],[.95,-.05],[.7,.05]],density:1.5,motion:{type:'pulse',amp:.07,speed:1.8,pivot:[0,1,0]}},
      {type:'lathe',profile:[[0,.75],[.35,.65],[.6,.35],[.6,.05]],color:'#ff9fe0',density:.8,motion:{type:'pulse',amp:.07,speed:1.8,pivot:[0,1,0]}},
      {type:'tube',path:tent.map(p=>[p[0]*1.7,p[1],p[2]]),r:.02,r2:.004,repeat:{count:14,axis:'y'},density:3,motion:{type:'wave',axis:[1,0,0],amp:.09,speed:2.2}},
      {type:'tube',path:tent.map(p=>[p[0]*.45,p[1]*1.25,p[2]*2]),r:.07,r2:.01,repeat:{count:5,axis:'y'},color:'#ff9fe0',density:2,motion:{type:'wave',axis:[1,0,0],amp:.07,speed:1.7}},
    ]},
  { title:'Скат', keys:['скат','манта','рыба','manta','ray'], caption:'Манта скользит в толще воды.', color:'#3f74ff', rot:[-18,28,-6],
    parts:(()=>{ const F={type:'flap',axis:[0,1,0],amp:.2,speed:1.5,pivot:[0,0,0]}, P=[];
      for(const k of [1,-1]){
        // крыло: ряды от корня к кончику, в каждом — передняя кромка, горб, задняя кромка
        P.push({type:'surface',density:1.5,motion:F,rows:[
          [[.2*k,.02,1.0],[.25*k,.2,.1],[.2*k,.02,-1.0]],
          [[.8*k,.1,.92],[.85*k,.26,.15],[.8*k,.06,-.72]],
          [[1.45*k,.2,.62],[1.5*k,.3,.12],[1.45*k,.14,-.42]],
          [[2.05*k,.34,.24],[2.05*k,.38,.02],[2.0*k,.3,-.2]],
          [[2.5*k,.5,-.08],[2.52*k,.5,-.12],[2.5*k,.5,-.16]]]});
        P.push({type:'tube',path:[[.2*k,.03,1.0],[.8*k,.11,.92],[1.45*k,.21,.62],[2.05*k,.35,.24],[2.5*k,.5,-.08]],r:.03,r2:.008,color:'#bfe0ff',density:2.5,motion:F});
        P.push({type:'tube',path:[[.24*k,.02,1.0],[.4*k,-.04,1.3],[.3*k,-.1,1.55],[.14*k,-.06,1.5]],r:.07,r2:.02,color:'#9fc4ff',density:1.6});   // головной плавник
        for(let i=0;i<5;i++) P.push({type:'tube',path:[[.12*k,-.19,.55-i*.17],[.3*k,-.2,.5-i*.17],[.44*k,-.13,.52-i*.17]],r:.012,color:'#d8ecff',density:3}); // жабры
        P.push({type:'sphere',r:.05,pos:[.4*k,.1,.98],color:'#ffffff',density:4});
      }
      P.push({type:'sphere',r:1,scale:[.5,.24,1.08],pos:[0,.05,0],density:1.1});
      P.push({type:'tube',path:[[0,.29,.8],[0,.31,0],[0,.2,-.9]],r:.012,color:'#d8ecff',density:3});                                      // хребет
      P.push({type:'tube',path:[[0,.05,-1],[.05,.06,-1.7],[-.12,.1,-2.5],[.16,.04,-3.3]],r:.045,r2:.004,density:2.2,color:'#bfe0ff',motion:{type:'wave',axis:[1,0,0],amp:.2,speed:1.5}});
      return P; })() },
  { title:'Турбина', keys:['турбина','диафрагма','колесо','вентилятор','turbine','iris'], caption:'Лопатки закручивают поток к центру.', rot:[78,0,12],
    parts:[
      {type:'torus',R:1.55,r:.07,spin:{axis:[0,1,0],speed:.25,pivot:[0,0,0]},density:1.4},
      {type:'torus',R:.42,r:.04,spin:{axis:[0,1,0],speed:.25,pivot:[0,0,0]},density:2},
      {type:'tube',path:[[.42,0,0],[.75,0,.42],[1.15,0,.62],[1.55,0,.5]],r:.028,repeat:{count:9,axis:'y'},spin:{axis:[0,1,0],speed:.25,pivot:[0,0,0]},density:4,color:'#a9d8ff'},
      {type:'polygon',points:[[.42,0],[.75,.42],[1.15,.62],[1.55,.5],[1.5,.2],[1.0,.25]],depth:.02,rot:[90,0,0],repeat:{count:9,axis:'y'},spin:{axis:[0,1,0],speed:.25,pivot:[0,0,0]},density:.35},
      {type:'sphere',r:.075,pos:[1.55,0,0],repeat:{count:9,axis:'y'},spin:{axis:[0,1,0],speed:.25,pivot:[0,0,0]},color:'#4f8dff',density:3},
      {type:'torus',R:1.85,r:.004,density:1.5,spin:{axis:[0,1,0],speed:-.12,pivot:[0,0,0]}},
    ]},
  { title:'Галактика', keys:['галактика','космос','вселенная','звёзды','звезды','galaxy'], caption:'Сотни миллиардов звёзд на двух рукавах.', color:'#7aa2ff', rot:[24,0,12],
    parts:[
      {type:'cloud',r:.42,scale:[1,.6,1],color:'#ffe9c4',density:2.5,spin:{axis:[0,1,0],speed:.2,pivot:[0,0,0]}},
      {type:'tube',path:arm,r:.2,r2:.04,scale:[1,.18,1],repeat:{count:2,axis:'y'},density:3,spin:{axis:[0,1,0],speed:.2,pivot:[0,0,0]}},
      {type:'tube',path:arm,r:.5,r2:.2,scale:[1,.06,1],repeat:{count:2,axis:'y'},density:.9,color:'#b48cff',spin:{axis:[0,1,0],speed:.2,pivot:[0,0,0]}},
      {type:'disk',r:1.6,density:.25,color:'#5a78d8',spin:{axis:[0,1,0],speed:.2,pivot:[0,0,0]}},
    ]},
  { title:'ДНК', keys:['днк','ген','спираль','жизнь','dna'], caption:'Две нити и перекладины между ними.', rot:[0,0,24],
    parts:dna.map(p=>Object.assign({spin:{axis:[0,1,0],speed:.5,pivot:[0,0,0]}},p)) },
  { title:'Сатурн', keys:['сатурн','планета','кольца','saturn','planet'], caption:'Газовый гигант, кольца и два спутника.', color:'#e8c48a',
    parts:[
      {type:'sphere',r:1,scale:[1,.92,1],spin:{axis:[0,1,0],speed:.3},density:.8},
      {type:'disk',r:1.75,r_in:1.3,rot:[18,0,12],color:'#fff0d0',density:1.6},
      {type:'disk',r:2.3,r_in:1.85,rot:[18,0,12],color:'#c9a878',density:1.1},
      {type:'sphere',r:.09,pos:[2.9,0,0],rot:[0,0,0],spin:{axis:[-.2,1,.3],speed:.6,pivot:[0,0,0]},color:'#ffffff',density:5},
      {type:'sphere',r:.06,pos:[0,.4,-2.6],spin:{axis:[.3,1,0],speed:-.9,pivot:[0,0,0]},color:'#9fd4ff',density:5},
    ]},
  { title:'Нейрон', keys:['нейрон','клетка','мозг','neuron'], caption:'Клетка мозга: тело, ядро и ветви, по которым бегут сигналы.', color:'#49c8ff', rot:[0,-15,0],
    parts:[{"type":"sphere","r":0.36,"pos":[0,0,0],"scale":[1.12,0.95,0.9],"color":"#60e1ca","density":1.3,"motion":{"type":"pulse","amp":0.03,"speed":1.1}},{"type":"sphere","r":0.15,"pos":[0.02,0,0.06],"color":"#eaffff","density":3.2,"motion":{"type":"pulse","amp":0.1,"speed":1.1}},{"type":"torus","R":0.17,"r":0.008,"pos":[0.02,0,0.06],"color":"#ffffff","density":3,"rot":[90,0,0]},{"type":"tube","path":[[0.278,0.059,-0.075],[0.542,0.136,-0.184],[0.865,0.207,-0.273]],"r":0.075,"r2":0.0375,"color":"#4fcef2","density":2.2},{"type":"tube","path":[[0.865,0.207,-0.273],[0.982,0.252,-0.398],[1.135,0.303,-0.551]],"r":0.0435,"r2":0.0217,"color":"#49c8ff","density":2.2},{"type":"tube","path":[[1.135,0.303,-0.551],[1.267,0.355,-0.609],[1.405,0.376,-0.638]],"r":0.0252,"r2":0.0126,"color":"#49c8ff","density":2.8},{"type":"tube","path":[[1.135,0.303,-0.551],[1.275,0.255,-0.579],[1.395,0.225,-0.613]],"r":0.0252,"r2":0.0126,"color":"#49c8ff","density":2.8},{"type":"tube","path":[[0.865,0.207,-0.273],[1.017,0.132,-0.357],[1.194,0.04,-0.434]],"r":0.0435,"r2":0.0217,"color":"#49c8ff","density":2.2},{"type":"tube","path":[[1.194,0.04,-0.434],[1.344,0.048,-0.484],[1.48,0.073,-0.539]],"r":0.0252,"r2":0.0126,"color":"#49c8ff","density":2.8},{"type":"tube","path":[[1.194,0.04,-0.434],[1.247,-0.007,-0.559],[1.326,-0.047,-0.702]],"r":0.0252,"r2":0.0126,"color":"#49c8ff","density":2.8},{"type":"tube","path":[[0.145,0.228,-0.002],[0.286,0.48,0.0],[0.408,0.702,-0.006]],"r":0.075,"r2":0.0375,"color":"#59d9da","density":2.2},{"type":"tube","path":[[0.408,0.702,-0.006],[0.498,0.828,0.143],[0.592,0.925,0.255]],"r":0.0435,"r2":0.0217,"color":"#55d5e4","density":2.2},{"type":"tube","path":[[0.592,0.925,0.255],[0.725,1.009,0.27],[0.828,1.075,0.298]],"r":0.0252,"r2":0.0126,"color":"#50cff0","density":2.8},{"type":"tube","path":[[0.592,0.925,0.255],[0.585,0.951,0.379],[0.598,1.001,0.49]],"r":0.0252,"r2":0.0126,"color":"#55d5e4","density":2.8},{"type":"tube","path":[[0.408,0.702,-0.006],[0.421,0.865,-0.039],[0.439,1.024,-0.1]],"r":0.0435,"r2":0.0217,"color":"#59d9dc","density":2.2},{"type":"tube","path":[[0.439,1.024,-0.1],[0.436,1.099,-0.207],[0.414,1.15,-0.296]],"r":0.0252,"r2":0.0126,"color":"#59d9da","density":2.8},{"type":"tube","path":[[0.439,1.024,-0.1],[0.461,1.09,-0.186],[0.495,1.182,-0.269]],"r":0.0252,"r2":0.0126,"color":"#57d7df","density":2.8},{"type":"tube","path":[[-0.139,0.23,0.015],[-0.285,0.542,0.047],[-0.46,0.853,0.061]],"r":0.075,"r2":0.0375,"color":"#6eefac","density":2.2},{"type":"tube","path":[[-0.46,0.853,0.061],[-0.45,1.063,0.209],[-0.474,1.286,0.368]],"r":0.0435,"r2":0.0217,"color":"#6eefac","density":2.2},{"type":"tube","path":[[-0.474,1.286,0.368],[-0.468,1.45,0.375],[-0.436,1.626,0.416]],"r":0.0252,"r2":0.0126,"color":"#6deeae","density":2.8},{"type":"tube","path":[[-0.474,1.286,0.368],[-0.494,1.451,0.385],[-0.54,1.607,0.427]],"r":0.0252,"r2":0.0126,"color":"#70f1a8","density":2.8},{"type":"tube","path":[[-0.46,0.853,0.061],[-0.444,1.104,-0.017],[-0.484,1.36,-0.093]],"r":0.0435,"r2":0.0217,"color":"#6eefab","density":2.2},{"type":"tube","path":[[-0.484,1.36,-0.093],[-0.552,1.526,-0.039],[-0.59,1.734,-0.024]],"r":0.0252,"r2":0.0126,"color":"#71f2a5","density":2.8},{"type":"tube","path":[[-0.484,1.36,-0.093],[-0.404,1.501,-0.214],[-0.363,1.612,-0.35]],"r":0.0252,"r2":0.0126,"color":"#6becb1","density":2.8},{"type":"tube","path":[[-0.29,0.06,-0.03],[-0.539,0.127,-0.042],[-0.821,0.19,-0.089]],"r":0.075,"r2":0.0375,"color":"#76f899","density":2.2},{"type":"tube","path":[[-0.821,0.19,-0.089],[-0.947,0.336,-0.162],[-1.101,0.453,-0.258]],"r":0.0435,"r2":0.0217,"color":"#7dff8b","density":2.2},{"type":"tube","path":[[-1.101,0.453,-0.258],[-1.235,0.472,-0.28],[-1.356,0.505,-0.313]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-1.101,0.453,-0.258],[-1.269,0.46,-0.256],[-1.426,0.487,-0.235]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-0.821,0.19,-0.089],[-1.025,0.141,-0.075],[-1.227,0.079,-0.088]],"r":0.0435,"r2":0.0217,"color":"#7dff8a","density":2.2},{"type":"tube","path":[[-1.227,0.079,-0.088],[-1.368,0.058,-0.143],[-1.508,0.059,-0.217]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-1.227,0.079,-0.088],[-1.332,0.067,-0.026],[-1.464,0.042,0.057]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-0.235,-0.141,-0.075],[-0.479,-0.363,-0.149],[-0.77,-0.531,-0.272]],"r":0.075,"r2":0.0375,"color":"#75f79c","density":2.2},{"type":"tube","path":[[-0.77,-0.531,-0.272],[-0.966,-0.607,-0.159],[-1.116,-0.728,-0.06]],"r":0.0435,"r2":0.0217,"color":"#7dff8a","density":2.2},{"type":"tube","path":[[-1.116,-0.728,-0.06],[-1.246,-0.72,0.048],[-1.355,-0.694,0.172]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-1.116,-0.728,-0.06],[-1.231,-0.791,-0.067],[-1.371,-0.846,-0.07]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-0.77,-0.531,-0.272],[-0.848,-0.669,-0.487],[-0.93,-0.808,-0.65]],"r":0.0435,"r2":0.0217,"color":"#79fb94","density":2.2},{"type":"tube","path":[[-0.93,-0.808,-0.65],[-1.049,-0.825,-0.748],[-1.167,-0.858,-0.85]],"r":0.0252,"r2":0.0126,"color":"#7dff8a","density":2.8},{"type":"tube","path":[[-0.93,-0.808,-0.65],[-0.905,-0.943,-0.749],[-0.884,-1.061,-0.832]],"r":0.0252,"r2":0.0126,"color":"#78f996","density":2.8},{"type":"tube","path":[[0.061,-0.255,0.002],[0.146,-0.529,-0.001],[0.196,-0.861,0.004]],"r":0.075,"r2":0.0375,"color":"#5edfcf","density":2.2},{"type":"tube","path":[[0.196,-0.861,0.004],[0.101,-1.057,0.04],[0.003,-1.252,0.034]],"r":0.0435,"r2":0.0217,"color":"#63e3c5","density":2.2},{"type":"tube","path":[[0.003,-1.252,0.034],[0.027,-1.37,0.102],[0.021,-1.51,0.193]],"r":0.0252,"r2":0.0126,"color":"#63e3c6","density":2.8},{"type":"tube","path":[[0.003,-1.252,0.034],[-0.091,-1.33,0.014],[-0.196,-1.424,-0.03]],"r":0.0252,"r2":0.0126,"color":"#68e8ba","density":2.8},{"type":"tube","path":[[0.196,-0.861,0.004],[0.194,-1.1,-0.053],[0.143,-1.311,-0.157]],"r":0.0435,"r2":0.0217,"color":"#60e0cc","density":2.2},{"type":"tube","path":[[0.143,-1.311,-0.157],[0.113,-1.398,-0.289],[0.088,-1.485,-0.411]],"r":0.0252,"r2":0.0126,"color":"#61e1c9","density":2.8},{"type":"tube","path":[[0.143,-1.311,-0.157],[0.047,-1.475,-0.176],[-0.044,-1.604,-0.182]],"r":0.0252,"r2":0.0126,"color":"#64e5c2","density":2.8},{"type":"tube","path":[[0.259,-0.132,0.003],[0.525,-0.248,0.039],[0.736,-0.397,0.021]],"r":0.075,"r2":0.0375,"color":"#52d1eb","density":2.2},{"type":"tube","path":[[0.736,-0.397,0.021],[0.842,-0.504,-0.037],[0.977,-0.604,-0.128]],"r":0.0435,"r2":0.0217,"color":"#4ccbf8","density":2.2},{"type":"tube","path":[[0.977,-0.604,-0.128],[0.997,-0.684,-0.25],[1.006,-0.742,-0.348]],"r":0.0252,"r2":0.0126,"color":"#4bcbf9","density":2.8},{"type":"tube","path":[[0.977,-0.604,-0.128],[1.112,-0.651,-0.103],[1.229,-0.675,-0.098]],"r":0.0252,"r2":0.0126,"color":"#49c8ff","density":2.8},{"type":"tube","path":[[0.736,-0.397,0.021],[0.879,-0.539,-0.067],[0.987,-0.66,-0.125]],"r":0.0435,"r2":0.0217,"color":"#4ccbf8","density":2.2},{"type":"tube","path":[[0.987,-0.66,-0.125],[1.039,-0.699,-0.229],[1.106,-0.727,-0.323]],"r":0.0252,"r2":0.0126,"color":"#49c8ff","density":2.8},{"type":"tube","path":[[0.987,-0.66,-0.125],[0.993,-0.796,-0.134],[1.026,-0.917,-0.115]],"r":0.0252,"r2":0.0126,"color":"#4bcafb","density":2.8}] },
  { title:'Бабочка', keys:['бабочка','мотылёк','butterfly'], caption:'Четыре крыла и один взмах.', color:'#ffb86b', rot:[-25,0,0],
    parts:[
      {type:'polygon',smooth:true,depth:.03,points:[[.08,.1],[.5,1],[1.25,1.15],[1.4,.6],[.9,.05]],density:1.4,motion:{type:'flap',axis:[0,0,1],amp:.55,speed:5,pivot:[0,0,0]}},
      {type:'polygon',smooth:true,depth:.03,points:[[-.08,.1],[-.5,1],[-1.25,1.15],[-1.4,.6],[-.9,.05]],density:1.4,motion:{type:'flap',axis:[0,0,1],amp:.55,speed:5,pivot:[0,0,0]}},
      {type:'polygon',smooth:true,depth:.03,points:[[.08,0],[.85,-.05],[1.05,-.6],[.6,-1],[.2,-.6]],color:'#ff7ac8',density:1.3,motion:{type:'flap',axis:[0,0,1],amp:.55,speed:5,pivot:[0,0,0]}},
      {type:'polygon',smooth:true,depth:.03,points:[[-.08,0],[-.85,-.05],[-1.05,-.6],[-.6,-1],[-.2,-.6]],color:'#ff7ac8',density:1.3,motion:{type:'flap',axis:[0,0,1],amp:.55,speed:5,pivot:[0,0,0]}},
      {type:'loft',path:[[0,-.75,0],[0,0,0],[0,.55,0]],sections:[[.06,.06],[.17,.17],[.12,.12]],color:'#fff3df',density:2},
      {type:'tube',path:[[.03,.55,0],[.18,.95,.05],[.38,1.15,.1]],r:.012,color:'#fff3df',density:2},
      {type:'tube',path:[[-.03,.55,0],[-.18,.95,.05],[-.38,1.15,.1]],r:.012,color:'#fff3df',density:2},
    ]},
  { title:'Рыба', keys:['рыба','рыбка','карп','fish'], caption:'Чешуйка к чешуйке — и каждая блестит по-своему.', color:'#ffb45e', rot:[-6,-32,0],
    parts:[
      {type:'loft',path:[[-1,0,0],[-.6,.02,0],[-.05,.04,0],[.5,.02,0],[.88,-.01,0],[1.02,-.03,0]],sections:[[.05,.12],[.22,.44],[.32,.66],[.28,.54],[.15,.28],[.03,.05]],pattern:'scales',patternRows:26,patternCols:16,density:1.5,motion:{type:'wave',axis:[0,0,1],amp:.035,speed:2.2,pivot:[.9,0,0]}},
      {type:'surface',rows:[[[-.98,.07,0],[-.98,-.07,0]],[[-1.3,.42,.04],[-1.24,0,0],[-1.3,-.42,-.04]],[[-1.62,.66,.07],[-1.42,0,0],[-1.62,-.66,-.07]]],pattern:'rays',color:'#ff7a4a',density:1.3,motion:{type:'swing',axis:[0,1,0],amp:16,speed:2.2,pivot:[-1,0,0]}},
      {type:'surface',rows:[[[-.45,.3,0],[.32,.3,0]],[[-.62,.52,0],[.12,.6,0]],[[-.7,.66,0],[-.12,.74,0]]],pattern:'rays',color:'#ff7a4a',density:1.1,motion:{type:'wave',axis:[0,0,1],amp:.03,speed:2.2,pivot:[.3,.3,0]}},
      {type:'surface',rows:[[[.42,-.12,.15],[.3,-.16,.14]],[[.3,-.34,.36],[.08,-.3,.3]],[[.16,-.5,.5],[-.1,-.4,.42]]],pattern:'rays',color:'#ff7a4a',motion:{type:'flap',axis:[1,0,0],amp:.3,speed:2.6,pivot:[.36,-.14,.15]}},
      {type:'surface',rows:[[[.42,-.12,-.15],[.3,-.16,-.14]],[[.3,-.34,-.36],[.08,-.3,-.3]],[[.16,-.5,-.5],[-.1,-.4,-.42]]],pattern:'rays',color:'#ff7a4a',motion:{type:'flap',axis:[1,0,0],amp:.3,speed:2.6,pivot:[.36,-.14,-.15]}},
      {type:'surface',rows:[[[-.52,-.22,0],[-.24,-.29,0]],[[-.66,-.4,0],[-.44,-.47,0]],[[-.74,-.52,0],[-.62,-.56,0]]],pattern:'rays',color:'#ff7a4a',density:.8},
      {type:'sphere',r:.03,pos:[.8,.07,.12],color:'#ffffff',density:2.2,plain:true},{type:'sphere',r:.03,pos:[.8,.07,-.12],color:'#ffffff',density:2.2,plain:true},
      {type:'tube',path:[[.98,-.06,.05],[1.12,-.16,.12],[1.16,-.3,.16]],r:.004,color:'#fff0d8',density:.8},{type:'tube',path:[[.98,-.06,-.05],[1.12,-.16,-.12],[1.16,-.3,-.16]],r:.004,color:'#fff0d8',density:.8},
    ]},
  { title:'Перо', keys:['перо','пёрышко','feather'], caption:'Стержень, сотня бородок — и ни одной одинаковой.', color:'#8fe0ff', rot:[8,-24,-14],
    parts:[
      {type:'surface',rows:[[[0,-1,0],[-.26,-.55,.05],[-.36,.1,.08],[-.25,.72,.05],[0,1.15,0]],[[0,-1,0],[.015,-.5,-.03],[.03,.1,-.04],[.02,.72,-.03],[0,1.15,0]],[[0,-1,0],[.3,-.5,.05],[.4,.15,.08],[.28,.74,.05],[0,1.15,0]]],pattern:'feather',patternRows:64,slant:.07,density:1.6,motion:{type:'wave',axis:[0,0,1],amp:.03,speed:1.1,pivot:[0,-1.1,0]}},
      {type:'tube',path:[[-.02,-1.62,0],[0,-1.25,0],[0,-1,0]],r:.014,color:'#f4fbff',density:2.5},
      {type:'surface',rows:[[[-.02,-1.05,0],[-.02,-.8,0]],[[-.2,-1.12,.05],[-.24,-.82,.06]]],pattern:'rays',patternRows:9,color:'#d8f4ff',density:.5},
      {type:'surface',rows:[[[.02,-1.05,0],[.02,-.8,0]],[[.2,-1.14,.05],[.26,-.84,.06]]],pattern:'rays',patternRows:9,color:'#d8f4ff',density:.5},
    ]},
  { title:'Ракета', keys:['ракета','космос','полёт','rocket'], caption:'Три, два, один — и только пламя внизу.', color:'#bcd0ff', rot:[0,0,-16],
    parts:[
      {type:'lathe',profile:[[0,2.2],[.24,1.9],[.42,1.3],[.45,-.2],[.4,-.7],[.3,-.8]],density:1.4},
      {type:'polygon',points:[[.42,-.05],[1,-.95],[.42,-.72]],depth:.04,repeat:{count:3,axis:'y'},color:'#ff8a8a',density:1.4},
      {type:'torus',R:.17,r:.022,rot:[90,0,0],pos:[0,1.15,.44],color:'#ffffff',density:4},
      {type:'cloud',r:.5,scale:[.6,1.7,.6],pos:[0,-1.45,0],color:'#ffb347',density:1.6,motion:{type:'pulse',amp:.2,speed:11,pivot:[0,-.8,0]}},
      {type:'cloud',r:.26,scale:[.7,1.5,.7],pos:[0,-1.1,0],color:'#fff2c0',density:2.5,motion:{type:'pulse',amp:.25,speed:14,pivot:[0,-.8,0]}},
    ]},
  ];
})();

/* ---------- дополнительные детали: loft (тело переменного сечения) и text (надпись) ---------- */
PRIMS.loft = function(p){
  const path=cleanPath(p.path,3), sec=cleanPath(p.sections,2); if(!path||!sec) return null;
  const sp=spline(path), ss=spline(sec.map(s=>[Math.abs(s[0])/2,Math.abs(s[1])/2]));
  let rm=0; sec.forEach(s=>rm+=(Math.abs(s[0])+Math.abs(s[1]))/4); rm/=sec.length;
  return { area:TAU*Math.max(rm,.02)*sp.L, gu:12, gv:Math.max(6,Math.round(sp.L*6)),
    f(u,v){ const c=sp.raw(v), a0=sp.raw(v-.004), b0=sp.raw(v+.004), T=norm([b0[0]-a0[0],b0[1]-a0[1],b0[2]-a0[2]]);
      let N=cross(T,[0,1,0]); if(Math.hypot(N[0],N[1],N[2])<1e-3) N=cross(T,[1,0,0]); N=norm(N);
      const B=cross(T,N), r=ss.raw(v), a=u*TAU, ca=Math.cos(a)*Math.max(0,r[0]), sa=Math.sin(a)*Math.max(0,r[1]);
      return [c[0]+N[0]*ca+B[0]*sa, c[1]+N[1]*ca+B[1]*sa, c[2]+N[2]*ca+B[2]*sa]; } };
};
/* surface: поверхность, натянутая на ряды точек. rows — от 2 до 12 рядов, в каждом от 2 точек [x,y,z].
   Ряды идут поперёк (например, от корня крыла к кончику), точки ряда — вдоль (от передней кромки к задней). */
PRIMS.surface = function(p){
  if(!Array.isArray(p.rows)) return null;
  const rows=p.rows.slice(0,12).map(r=>cleanPath(r,3)).filter(Boolean).map(r=>spline(r)); const R=rows.length; if(R<2) return null;
  const cr=(a,b,c,d,t)=>[0,1,2].map(k=>0.5*(2*b[k]+(-a[k]+c[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(-a[k]+3*b[k]-3*c[k]+d[k])*t*t*t));
  const at=(u,v)=>{ const f=Math.min(Math.max(u,0),1)*(R-1), i=Math.min(R-2,Math.floor(f)), t=f-i, P=k=>rows[Math.max(0,Math.min(R-1,k))].at(v);
    return cr(P(i-1),P(i),P(i+1),P(i+2),t); };
  let Lu=0, Lv=0; const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]);
  for(let j=0;j<=4;j++){ for(let i=0;i<8;i++){ Lu+=dist(at(i/8,j/4),at((i+1)/8,j/4))/5; Lv+=dist(at(j/4,i/8),at(j/4,(i+1)/8))/5; } }
  // кромка: часть частиц ложится на край поверхности — он светится, как контур
  return { area:Math.max(Lu*Lv,.01)*1.6, gu:Math.max(4,Math.round(Lu*4.5)), gv:Math.max(3,Math.round(Lv*3.5)),
    f(u,v,w){ if(w<.14){ const e=w/.14*4; if(e<1) u=0; else if(e<2) u=1; else if(e<3) v=0; else v=1; } return at(u,v); } };
};
PRIMS.text = function(p){
  if(typeof document==='undefined') return null;
  const s=String(p.text==null?'':p.text).slice(0,40); if(!s.trim()) return null;
  const size=num(p.size,1,.05,50), depth=num(p.depth,.05,0,5), H=96, font='700 '+H+'px Arial, Helvetica, sans-serif';
  const c=document.createElement('canvas'); let g=c.getContext('2d'); g.font=font;
  const W=Math.min(4000,Math.ceil(g.measureText(s).width)+8), CH=Math.round(H*1.4); c.width=W; c.height=CH;
  g=c.getContext('2d'); g.font=font; g.textBaseline='middle'; g.fillStyle='#fff'; g.fillText(s,4,CH/2);
  const d=g.getImageData(0,0,W,CH).data, pts=[];
  for(let y=0;y<CH;y++) for(let x=0;x<W;x++) if(d[(y*W+x)*4+3]>128) pts.push(x,y);
  if(!pts.length) return null; const k=size/H, n=pts.length/2;
  return { area:n*k*k*2.5, gu:0, gv:0, f(u,v,w,rnd){ const i=Math.min(n-1,Math.floor(u*n))*2;
    return [(pts[i]+v-.5-W/2)*k, -(pts[i+1]+w-.5-CH/2)*k, (rnd()-.5)*depth]; } };
};

/* Снимок как облако: точка на каждый пиксель в его цвете.
   data: {w,h,px, depth?, cut?} — depth: готовая карта глубины (Float32Array, в долях большей стороны);
   без неё рельеф берётся из яркости: светлое ближе, тёмное дальше. */
PRIMS.image = function(p){
  const im=p.data; if(!im||!im.w||!im.h||!im.px) return null;
  const W=im.w, H=im.h, n=W*H, px=im.px, size=num(p.size,2,.1,50), depth=num(p.depth,.22,0,5), cum=new Float32Array(n), lum=new Float32Array(n);
  for(let i=0;i<n;i++) lum[i]=(px[i*4]*.299+px[i*4+1]*.587+px[i*4+2]*.114)/255;
  let soft=im.depth||null;
  if(!soft){ // рельеф из размытой яркости: иначе каждая точка прыгает по глубине и лицо «шумит» при повороте
    const R=Math.max(2,Math.round(Math.max(W,H)/60)), tmp=new Float32Array(n); soft=new Float32Array(n);
    for(let y=0;y<H;y++){ let acc=0; for(let x=-R;x<W;x++){ if(x+R<W) acc+=lum[y*W+x+R]; if(x-R-1>=0) acc-=lum[y*W+x-R-1]; if(x>=0) tmp[y*W+x]=acc/(Math.min(W-1,x+R)-Math.max(0,x-R)+1); } }
    for(let x=0;x<W;x++){ let acc=0; for(let y=-R;y<H;y++){ if(y+R<H) acc+=tmp[(y+R)*W+x]; if(y-R-1>=0) acc-=tmp[(y-R-1)*W+x]; if(y>=0) soft[y*W+x]=(acc/(Math.min(H-1,y+R)-Math.max(0,y-R)+1)-.5)*depth; } }
  }
  const vol0=!!(im.depth&&im.cut), M0=Math.max(W,H), cumB=vol0&&im.backCol?new Float32Array(n):null; let sB=0;
  // частиц больше там, где светло и где проходит контур: границы деталей получаются чёткими
  let s=0; for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=y*W+x, l=lum[i];
    const gx=lum[y*W+Math.min(W-1,x+1)]-lum[y*W+Math.max(0,x-1)], gy=lum[Math.min(H-1,y+1)*W+x]-lum[Math.max(0,y-1)*W+x];
    let wgt=(.02+l)*(1+Math.min(1.2,Math.hypot(gx,gy)*2.2))*(px[i*4+3]/255);
    let wall=1;
    if(vol0){ const hx=(soft[y*W+Math.min(W-1,x+1)]-soft[y*W+Math.max(0,x-1)])*M0*.5, hy=(soft[Math.min(H-1,y+1)*W+x]-soft[Math.max(0,y-1)*W+x])*M0*.5; wall=Math.min(im.thick?2.2:3.5,Math.sqrt(1+hx*hx+hy*hy)); if(im.edge&&im.edge[i]) wall*=3; }   // крутые бока и кромка фигуры — тоже поверхность, им нужны частицы
    s+=wgt*wall; cum[i]=s;
    // у обратной стороны своя раскладка частиц — по её собственным (сглаженным) цветам, иначе рисунок лицевой проступал бы сзади густотой точек
    if(cumB){ const B=im.backCol, here=im.relief?Math.max(0,Math.min(1,(im.relief[i]/.04+.5-.035)/.06)):1;   // here: тёмные просветы внутри фигуры (между рукой и телом) остаются пустыми и сзади
      sB+=(.02+B[i*3]*.299+B[i*3+1]*.587+B[i*3+2]*.114)*here*wall*(px[i*4+3]/255); cumB[i]=sB; } }
  if(!(s>0)) return null;
  const k=size/Math.max(W,H), zk=im.depth?size:1, M=Math.max(W,H), vol=!!(im.depth&&im.cut), back=im.back||null;
  // яркость выравниваем по «заполненности» кадра: фигура на чёрном фоне собирает все частицы на себе и без поправки выгорает
  const gain=Math.max(.5,Math.min(1.4,(s/n)/.27));
  const find=(arr,g)=>{ let lo=0, hi=n-1; while(lo<hi){ const m=(lo+hi)>>1; if(arr[m]<g) lo=m+1; else hi=m; } return lo; };
  const pick=(u,side)=>(cumB&&sB>0&&side>=.66)?find(cumB,u*sB):find(cum,u*s);
  const point=(i,jx,jy,side)=>{ const x=i%W, y=(i/W)|0, X=(x+jx-W/2)*k, Y=-(y+jy-H/2)*k;
    if(!vol) return [X,Y,soft[i]*zk, px[i*4]/255*gain, px[i*4+1]/255*gain, px[i*4+2]/255*gain];
    // фигура с объёмом: лицевая сторона — сам снимок, обратная — гладкая «тень» того же силуэта
    const gx=(soft[y*W+Math.min(W-1,x+1)]-soft[y*W+Math.max(0,x-1)])*M*.5, gy=-(soft[Math.min(H-1,y+1)*W+x]-soft[Math.max(0,y-1)*W+x])*M*.5;
    const isBack=side>=.66, st=isBack?1:.5+.5*Math.min(1,Math.hypot(gx,gy)*.7); jx=.5+(jx-.5)*st; jy=.5+(jy-.5)*st; const X2=(x+jx-W/2)*k, Y2=-(y+jy-H/2)*k;
    const dz=(gx*(jx-.5)+gy*(jy-.5))/M;                           // точка сдвинута внутри пикселя — глубина сдвигается вместе с ней, бока получаются сплошными
    const TH=im.thick||null;                                      // своя толщина обратной стороны (когда лицевая построена по настоящей глубине)
    if(im.edge&&im.edge[i]){ // кромка: частицы заполняют всю толщину между сторонами — сбоку не остаётся щели
      const u=(side*7.31)%1, cc=.8, gl=Math.hypot(gx,gy)||1, B=(im.backCol&&u<.45)?im.backCol:null, g2=gain*.94, zb=TH?TH[i]:soft[i]*cc;
      const z=(soft[i]*u-zb*(1-u))*zk; return B?[X2,Y2,z,B[i*3]*g2,B[i*3+1]*g2,B[i*3+2]*g2,-gx/gl,-gy/gl,0]:[X2,Y2,z,px[i*4]/255*gain,px[i*4+1]/255*gain,px[i*4+2]/255*gain,-gx/gl,-gy/gl,0]; }
    if(!isBack){ const l=Math.hypot(gx,gy,1); return [X2,Y2,(soft[i]+dz+im.relief[i])*zk, px[i*4]/255*gain, px[i*4+1]/255*gain, px[i*4+2]/255*gain, -gx/l,-gy/l,1/l]; }
    let bx=gx*.8, by=gy*.8, Z=-(soft[i]+dz)*.8*zk; const B=im.backCol;
    if(TH){ bx=(TH[y*W+Math.min(W-1,x+1)]-TH[y*W+Math.max(0,x-1)])*M*.5; by=-(TH[Math.min(H-1,y+1)*W+x]-TH[Math.max(0,y-1)*W+x])*M*.5; Z=-(TH[i]+(bx*(jx-.5)+by*(jy-.5))/M)*zk; }
    const l=Math.hypot(bx,by,1);
    // обратная сторона продолжает цвета лицевой: предмет выглядит цельным, откуда ни посмотри
    if(B){ const g2=gain*.94; return [X2,Y2,Z, B[i*3]*g2,B[i*3+1]*g2,B[i*3+2]*g2, -bx/l,-by/l,-1/l]; }
    const b=(.25+(back?back[i]:.5))*gain*.8; return [X2,Y2,Z, b*.5,b*.74,b, -bx/l,-by/l,-1/l]; };
  return { area:W*H*k*k*3, gu:0, gv:0, fine:true, flat:true,
    f(u,v,w,rnd){ const side=rnd(); return point(pick(u,side),v,w,side); },
    // i-я из n частиц: равномерный обход по накопленной яркости — частицы ложатся ровно, без сгустков и дыр
    at(i,cnt,rnd){ const j=vol?1:.5, side=rnd(); return point(pick((i+rnd())/cnt,side),.5+(rnd()-.5)*j,.5+(rnd()-.5)*j,side); } };   // почти по сетке: меньше «зерна», чем при случайной россыпи
};
/* Фон картинки: если края кадра одного цвета (или прозрачные), всё, что связано с краем и похоже на него, — фон.
   Возвращает маску (1 — предмет) или null, если фон неоднородный (обычная фотография). */
function cutMask(px,W,H){
  const n=W*H, edge=[]; for(let x=0;x<W;x++){ edge.push(x,(H-1)*W+x); } for(let y=1;y<H-1;y++){ edge.push(y*W,y*W+W-1); }
  let clear=0; for(const i of edge) if(px[i*4+3]<40) clear++;
  const alpha=clear>edge.length*.5; let bg=[0,0,0], thr=0;
  if(!alpha){ const med=c=>{ const a=edge.map(i=>px[i*4+c]).sort((x,y)=>x-y); return a[a.length>>1]; }; bg=[med(0),med(1),med(2)];
    let near=0, dev=0; for(const i of edge){ const d=Math.abs(px[i*4]-bg[0])+Math.abs(px[i*4+1]-bg[1])+Math.abs(px[i*4+2]-bg[2]); if(d<54){ near++; dev+=d; } }
    if(near<edge.length*.72) return null; thr=38+dev/near*1.5; }
  const isBg=i=>alpha?px[i*4+3]<40:(Math.abs(px[i*4]-bg[0])+Math.abs(px[i*4+1]-bg[1])+Math.abs(px[i*4+2]-bg[2])<thr);
  // заливка от краёв: тёмные места ВНУТРИ фигуры фоном не считаются
  const mask=new Uint8Array(n).fill(1), st=[]; for(const i of edge) if(mask[i]&&isBg(i)){ mask[i]=0; st.push(i); }
  while(st.length){ const i=st.pop(), x=i%W, y=(i/W)|0;
    if(x>0&&mask[i-1]&&isBg(i-1)){ mask[i-1]=0; st.push(i-1); } if(x<W-1&&mask[i+1]&&isBg(i+1)){ mask[i+1]=0; st.push(i+1); }
    if(y>0&&mask[i-W]&&isBg(i-W)){ mask[i-W]=0; st.push(i-W); } if(y<H-1&&mask[i+W]&&isBg(i+W)){ mask[i+W]=0; st.push(i+W); } }
  if(alpha) for(let i=0;i<n;i++) if(mask[i]&&px[i*4+3]<40) mask[i]=0;      // у картинки с прозрачностью просветы внутри фигуры известны точно
  let cnt=0, x0=W, x1=-1, y0=H, y1=-1; for(let i=0;i<n;i++) if(mask[i]){ cnt++; const x=i%W, y=(i/W)|0; if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
  if(cnt<n*.03||cnt>n*.93) return null;                // предмета почти нет или он занимает весь кадр — не вырезаем
  return {mask,box:[x0,y0,x1,y1],alpha,bg,thr};
}
/* Объём силуэта: чем дальше точка от края фигуры, тем ближе она к зрителю — как у надутой формы.
   Туловище выходит толще руки, рука — толще пальца. Сверху — мелкий рельеф по яркости. */
function inflate(mask,lum,W,H){
  const n=W*H, d=new Float32Array(n), BIG=1e6;
  for(let i=0;i<n;i++) d[i]=mask[i]?BIG:0;
  for(let y=0;y<H;y++) for(let x=0;x<W;x++){ const i=y*W+x; if(!d[i]) continue; let v=d[i];
    if(x>0) v=Math.min(v,d[i-1]+1); else v=Math.min(v,1); if(y>0){ v=Math.min(v,d[i-W]+1); if(x>0) v=Math.min(v,d[i-W-1]+1.414); if(x<W-1) v=Math.min(v,d[i-W+1]+1.414); } d[i]=v; }
  for(let y=H-1;y>=0;y--) for(let x=W-1;x>=0;x--){ const i=y*W+x; if(!d[i]) continue; let v=d[i];
    if(x<W-1) v=Math.min(v,d[i+1]+1); else v=Math.min(v,1); if(y<H-1){ v=Math.min(v,d[i+W]+1); if(x<W-1) v=Math.min(v,d[i+W+1]+1.414); if(x>0) v=Math.min(v,d[i+W-1]+1.414); } d[i]=v; }
  let dm=0; for(let i=0;i<n;i++) if(d[i]<BIG&&d[i]>dm) dm=d[i];
  // Толщина растёт от края внутрь, но не бесконечно: широкая плоская картинка становится «подушкой» с закруглённым краем,
  // а не шаром. Полная («шаровая») толщина считается тоже — она нужна настоящим объёмным предметам (голова, туловище).
  const M=Math.max(W,H), Rf=Math.max(3,dm*.8), R=Math.min(Rf,Math.max(3,M*.085)), out=new Float32Array(n), outF=new Float32Array(n);
  for(let i=0;i<n;i++){ const t=Math.min(1,d[i]/R), tf=Math.min(1,d[i]/Rf); out[i]=R*Math.sqrt(Math.max(0,1-(1-t)*(1-t)))*.85/M; outF[i]=Rf*Math.sqrt(Math.max(0,1-(1-tf)*(1-tf)))*.85/M; }
  // сглаживаем, чтобы объём был плавным, и добавляем рельеф по яркости
  const r=Math.max(1,Math.round(M/90)), tmp=new Float32Array(n), sm=new Float32Array(n), sl=new Float32Array(n);
  const blur=(src,dst)=>{ for(let y=0;y<H;y++){ let acc=0; for(let x=-r;x<W;x++){ if(x+r<W) acc+=src[y*W+x+r]; if(x-r-1>=0) acc-=src[y*W+x-r-1]; if(x>=0) tmp[y*W+x]=acc/(Math.min(W-1,x+r)-Math.max(0,x-r)+1); } }
    for(let x=0;x<W;x++){ let acc=0; for(let y=-r;y<H;y++){ if(y+r<H) acc+=tmp[(y+r)*W+x]; if(y-r-1>=0) acc-=tmp[(y-r-1)*W+x]; if(y>=0) dst[y*W+x]=acc/(Math.min(H-1,y+r)-Math.max(0,y-r)+1); } } };
  const full=new Float32Array(n); blur(outF,full);
  blur(out,sm); blur(lum,sl); const relief=new Float32Array(n), r2=Math.max(3,Math.round(M/22)), wide=new Float32Array(n);
  for(let i=0;i<n;i++) relief[i]=(sl[i]-.5)*.04;
  // обратная сторона берёт сильно размытую яркость: без лица и деталей
  const blurR=(src,dst,rr)=>{ for(let y=0;y<H;y++){ let acc=0; for(let x=-rr;x<W;x++){ if(x+rr<W) acc+=src[y*W+x+rr]; if(x-rr-1>=0) acc-=src[y*W+x-rr-1]; if(x>=0) tmp[y*W+x]=acc/(Math.min(W-1,x+rr)-Math.max(0,x-rr)+1); } }
    for(let x=0;x<W;x++){ let acc=0; for(let y=-rr;y<H;y++){ if(y+rr<H) acc+=tmp[(y+rr)*W+x]; if(y-rr-1>=0) acc-=tmp[(y-rr-1)*W+x]; if(y>=0) dst[y*W+x]=acc/(Math.min(H-1,y+rr)-Math.max(0,y-rr)+1); } } };
  blurR(lum,wide,r2);
  const edge=new Uint8Array(n); for(let i=0;i<n;i++) if(mask[i]&&d[i]<=1.5) edge[i]=1;     // точки на самой границе силуэта
  return {depth:sm,full,relief,back:wide,edge,dist:d,far:dm};
}
/* Насколько картинка подробная: 0 — значок с ровными заливками, 1 — фотография или подробный рисунок */
function detailOf(mask,lum,W,H){ let g=0, c=0;
  for(let y=1;y<H-1;y++) for(let x=1;x<W-1;x++){ const i=y*W+x; if(!mask[i]||!mask[i-1]||!mask[i+1]||!mask[i-W]||!mask[i+W]) continue; g+=(Math.abs(lum[i+1]-lum[i-1])+Math.abs(lum[i+W]-lum[i-W]))*.5; c++; }
  return Math.max(0,Math.min(1,((c?g/c:0)-.018)/.012)); }
/* Настоящая глубина (от нейросети) → поверхность фигуры. d — карта «ближе/дальше» 0…1 на весь снимок.
   Лицевая сторона повторяет глубину: у лица появляются нос, глазницы, шея. К краю силуэта она плавно сходит на нет,
   обратная сторона — спокойная выпуклость. У значков (t≈0) остаётся прежняя «надутая» форма: она им идёт. */
/* Сглаживание квадратом радиуса r с учётом маски (точки вне маски не подмешиваются) */
function maskedBlur(src,mask,W,H,r,passes){
  const n=W*H, tmp=new Float32Array(n), box=a=>{ const dst=new Float32Array(n);
    for(let y=0;y<H;y++){ let acc=0; for(let x=-r;x<W;x++){ if(x+r<W) acc+=a[y*W+x+r]; if(x-r-1>=0) acc-=a[y*W+x-r-1]; if(x>=0) tmp[y*W+x]=acc; } }
    for(let x=0;x<W;x++){ let acc=0; for(let y=-r;y<H;y++){ if(y+r<H) acc+=tmp[(y+r)*W+x]; if(y-r-1>=0) acc-=tmp[(y-r-1)*W+x]; if(y>=0) dst[y*W+x]=acc; } } return dst; };
  let v=new Float32Array(n), w=new Float32Array(n); for(let i=0;i<n;i++){ const m=mask?(mask[i]?1:0):1; v[i]=src[i]*m; w[i]=m; }
  for(let p=0;p<(passes||1);p++){ v=box(v); w=box(w); }
  for(let i=0;i<n;i++) v[i]=w[i]>1e-6?v[i]/w[i]:0;
  return v;
}
/* Насколько предмет на самом деле объёмный: 0 — плоский (рисунок, карточка, значок: глубина почти одна и та же),
   1 — настоящий объём (лицо, фигура). Берётся из исходных чисел нейросети, пока их не растянули до 0…1. */
function reliefOf(d,lo,hi){
  if(d.rawMin==null||d.rawMax==null||!(d.rawMax>d.rawMin)) return 1;
  const a=d.rawMin+lo*(d.rawMax-d.rawMin), b=d.rawMin+hi*(d.rawMax-d.rawMin), rel=(b-a)/Math.max(1e-6,(a+b)/2);
  return Math.max(0,Math.min(1,(rel-.06)/.26));
}
function sculpt(d,mask,vol,W,H,t){
  const n=W*H, M=Math.max(W,H), smp=[]; for(let i=0;i<n;i+=7) if(mask[i]) smp.push(d[i]); if(smp.length<50) return null; smp.sort((a,b)=>a-b);
  const lo=smp[Math.floor(smp.length*.03)], hi=smp[Math.floor(smp.length*.97)], k=hi>lo?1/(hi-lo):0, vk=reliefOf(d,lo,hi);
  // основа — толщина по силуэту: у плоского предмета тонкая «подушка», у объёмного — полная
  const base=new Float32Array(n); let top=0; for(let i=0;i<n;i++){ base[i]=vol.depth[i]+(vol.full[i]-vol.depth[i])*vk; if(vol.full[i]>top) top=vol.full[i]; }
  // 1) общая форма: ближнее растягиваем сильнее дальнего (лицо важнее плеч);
  // 2) местный рельеф: всё, что выступает над своей окрестностью (нос, губы, брови, складки, пряди), усиливается —
  //    иначе на фоне большой общей глубины лицо выглядит плоским
  const dn=new Float32Array(n); for(let i=0;i<n;i++) dn[i]=mask[i]?Math.pow(Math.max(0,Math.min(1.08,(d[i]-lo)*k)),1.15):0;
  const near=maskedBlur(dn,mask,W,H,Math.max(3,Math.round(M/18)),2), wide=maskedBlur(dn,mask,W,H,Math.max(4,Math.round(M/7)),1);
  const A=top*1.1*vk, Rr=Math.max(3,vol.far*.12), front=new Float32Array(n), thick=new Float32Array(n);
  for(let i=0;i<n;i++){ if(!mask[i]){ front[i]=0; thick[i]=vol.depth[i]*.5; continue; }
    const rel=Math.max(-.05,Math.min(1.3,dn[i]+.75*(dn[i]-near[i])+.3*(near[i]-wide[i])));
    const e=Math.min(1,vol.dist[i]/Rr), round=Math.sqrt(Math.max(0,1-(1-e)*(1-e)));
    const real=(A*rel*.85+base[i]*(.2+.5*(1-vk)))*round;                 // плоский предмет: только тонкая подушка, без «вырывания» вперёд
    front[i]=vol.depth[i]*(1-t)+real*t; }
  // обратная сторона идёт следом за лицевой (сглаженной) на расстоянии толщины: наклонённый предмет остаётся пластиной
  // нужной толщины, а не клином; у значков — прежняя выпуклость назад
  const fs=maskedBlur(front,mask,W,H,Math.max(2,Math.round(M/28)),1);
  for(let i=0;i<n;i++){ const follow=Math.min(front[i],fs[i]-base[i]*(.9+.5*vk));
    thick[i]=mask[i]?-(follow*t+(-vol.depth[i]*.8)*(1-t)):vol.depth[i]*.5; }
  return {front,thick,volume:vk};
}
/* Цвета обратной стороны фигуры: те же, что спереди, но сглаженные. У значка с ровными заливками сглаживание почти
   незаметно — цвета сзади совпадают с лицевыми; у подробной картинки (лицо, фото) оно сильное: сзади остаются общие
   цвета без черт лица. Соседние прозрачные точки в сглаживание не подмешиваются — края не темнеют. */
function backColors(px,mask,lum,W,H,t){
  const n=W*H, M=Math.max(W,H), r=Math.max(1,Math.round(M*(.005+.085*t)));
  const tmp=new Float32Array(n), box=(src)=>{ const dst=new Float32Array(n);
    for(let y=0;y<H;y++){ let acc=0; for(let x=-r;x<W;x++){ if(x+r<W) acc+=src[y*W+x+r]; if(x-r-1>=0) acc-=src[y*W+x-r-1]; if(x>=0) tmp[y*W+x]=acc; } }
    for(let x=0;x<W;x++){ let acc=0; for(let y=-r;y<H;y++){ if(y+r<H) acc+=tmp[(y+r)*W+x]; if(y-r-1>=0) acc-=tmp[(y-r-1)*W+x]; if(y>=0) dst[y*W+x]=acc; } } return dst; };
  const m=new Float32Array(n); for(let i=0;i<n;i++) m[i]=mask[i]?1:0; const wsum=box(box(m)), out=new Float32Array(n*3), ch=new Float32Array(n);
  for(let k=0;k<3;k++){ for(let i=0;i<n;i++) ch[i]=mask[i]?px[i*4+k]/255:0; const b=box(box(ch)); for(let i=0;i<n;i++) out[i*3+k]=wsum[i]>1e-6?b[i]/wsum[i]:px[i*4+k]/255; }
  return out;
}
/* Картинка (File, Blob, адрес или <img>) → описание формы. Возвращает Promise.
   opts: max — сторона в точках; cutout — false, чтобы не отделять предмет от фона (по умолчанию отделяет, если фон ровный);
   holo — true/false: голограмма (кольцо-проектор, бегущие строки); по умолчанию — если предмет удалось отделить от фона;
   back:'shadow' — обратная сторона фигуры синей «тенью» (по умолчанию она повторяет цвета лицевой);
   estimate — функция настоящей глубины (обычно Morph.Depth.estimate): у людей и предметов на фото появляется верный рельеф. */
function fromImage(source, opts){
  opts=opts||{};
  return new Promise((resolve,reject)=>{
    const img=source instanceof HTMLImageElement?source:new Image(); let url=null; if(typeof source==='string'&&!/^data:/.test(source)) img.crossOrigin='anonymous';
    const done=async()=>{ try{ const max=opts.max||460, iw=img.naturalWidth, ih=img.naturalHeight;
        const grab=(sx,sy,sw,sh,m)=>{ const sc=Math.min(1,m/Math.max(sw,sh)), w=Math.max(1,Math.round(sw*sc)), h=Math.max(1,Math.round(sh*sc));
          const c=document.createElement('canvas'); c.width=w; c.height=h; const g=c.getContext('2d'); g.imageSmoothingQuality='high'; g.drawImage(img,sx,sy,sw,sh,0,0,w,h); return {w,h,px:g.getImageData(0,0,w,h).data}; };
        let box=[0,0,iw,ih], cut=null;
        if(opts.cutout!==false){ const sm=grab(0,0,iw,ih,160), c0=cutMask(sm.px,sm.w,sm.h);      // сначала грубо: есть ли ровный фон и где предмет
          if(c0){ const kx=iw/sm.w, ky=ih/sm.h, pad=3; box=[Math.max(0,(c0.box[0]-pad)*kx),Math.max(0,(c0.box[1]-pad)*ky),0,0];
            box[2]=Math.min(iw,(c0.box[2]+1+pad)*kx)-box[0]; box[3]=Math.min(ih,(c0.box[3]+1+pad)*ky)-box[1]; cut=true;
            if(opts.crop===false) box=[0,0,iw,ih]; } }                       // crop:false — картинка уже обрезана по предмету (так хранится избранное)
        const {w,h,px}=grab(box[0],box[1],box[2],box[3],max); if(url) URL.revokeObjectURL(url);
        let depth=null, part=null, vol=null, mask=null, lum0=null, backCol=null, thick=null, detail=1, real=false, cm=null;
        const raw=new Uint8ClampedArray(px); let dKeep=null;      // снимок как есть, с фоном: для оценки глубины и для «избранного"
        if(cut){ const c1=cutMask(px,w,h); if(c1){ const lum=new Float32Array(w*h);
            for(let i=0;i<w*h;i++){ lum[i]=(px[i*4]*.299+px[i*4+1]*.587+px[i*4+2]*.114)/255; if(!c1.mask[i]) px[i*4+3]=0; else if(px[i*4+3]<255&&!c1.alpha) px[i*4+3]=255; }
            vol=inflate(c1.mask,lum,w,h); depth=vol.depth; mask=c1.mask; lum0=lum; cm=c1; detail=detailOf(mask,lum,w,h); } else cut=null; }
        // настоящая глубина: opts.estimate(px,w,h) → карта 0…1 (её считает Morph.Depth). Значкам она не нужна; без неё всё работает по-прежнему
        let depthError='';
        if(typeof opts.estimate==='function'&&(!cut||detail>.05)){ let d=null; try{ d=await opts.estimate(raw,w,h); }catch(e){ d=null; depthError=String(e&&e.message||e); }
          if(d&&d.length===w*h){ dKeep=d;
            if(cut&&!cm.alpha){ // просветы внутри фигуры (между рукой и телом): цвет как у фона И глубина как у фона — значит, это фон
              let far=[], nb=0; for(let i=0;i<w*h;i+=5) if(!mask[i]) far.push(d[i]); far.sort((a,b)=>a-b); const dbg=far.length?far[Math.floor(far.length*.8)]:0;
              let top=0; for(let i=0;i<w*h;i+=5) if(mask[i]&&d[i]>top) top=d[i]; const lim=dbg+(top-dbg)*.12, T2=cm.thr*1.6;
              for(let i=0;i<w*h;i++) if(mask[i]&&d[i]<=lim&&Math.abs(raw[i*4]-cm.bg[0])+Math.abs(raw[i*4+1]-cm.bg[1])+Math.abs(raw[i*4+2]-cm.bg[2])<T2){ mask[i]=0; px[i*4+3]=0; nb++; }
              if(nb>w*h*.002){ vol=inflate(mask,lum0,w,h); depth=vol.depth; } }
            if(cut){ const sc=sculpt(d,mask,vol,w,h,detail); if(sc){ depth=sc.front; thick=sc.thick; real=true; for(let i=0;i<w*h;i++) vol.relief[i]*=.5; } }
            else { const smp=[]; for(let i=0;i<w*h;i+=11) smp.push(d[i]); smp.sort((a,b)=>a-b); const lo=smp[Math.floor(smp.length*.02)], hi=smp[Math.floor(smp.length*.98)], k=hi>lo?1/(hi-lo):0, amp=(opts.depth==null?.17:opts.depth)*(.25+.75*reliefOf(d,lo,hi));   // плоский кадр остаётся почти плоским
              const dn=new Float32Array(w*h); for(let i=0;i<w*h;i++) dn[i]=Math.max(0,Math.min(1,(d[i]-lo)*k));
              const near=maskedBlur(dn,null,w,h,Math.max(3,Math.round(Math.max(w,h)/18)),2);                     // местный рельеф чуть усиливаем и здесь
              depth=new Float32Array(w*h); for(let i=0;i<w*h;i++) depth[i]=(Math.max(-.1,Math.min(1.1,dn[i]+.6*(dn[i]-near[i])))-.5)*amp; real=true; } } }
        const sat=opts.saturation==null?1.35:opts.saturation, con=opts.contrast==null?1.1:opts.contrast;
        // резкость: подчёркиваем мелкие детали (разница между точкой и её окрестностью)
        const src=new Uint8ClampedArray(px), amt=opts.sharpen==null?.6:opts.sharpen;
        for(let y=0;y<h;y++) for(let x=0;x<w;x++){ const i=(y*w+x)*4, xa=x>0?4:0, xb=x<w-1?4:0, ya=y>0?w*4:0, yb=y<h-1?w*4:0;
          for(let c=0;c<3;c++){ const blur=(src[i+c-xa]+src[i+c+xb]+src[i+c-ya]+src[i+c+yb])*.25; px[i+c]=src[i+c]+(src[i+c]-blur)*amt; } }
        for(let i=0;i<px.length;i+=4){ const l=px[i]*.299+px[i+1]*.587+px[i+2]*.114;
          for(let c=0;c<3;c++){ let v=l+(px[i+c]-l)*sat; v=(v-128)*con+128; px[i+c]=v<0?0:v>255?255:v; } }
        if(mask&&opts.back!=='shadow') backCol=backColors(px,mask,lum0,w,h,detail);          // opts.back:'shadow' — прежняя синяя «тень» вместо цветов
        part={type:'image',data:{w,h,px,depth,thick,cut:!!cut,relief:vol&&vol.relief,back:vol&&vol.back,edge:vol&&vol.edge,backCol},depth:opts.depth==null?.22:opts.depth};
        const holo=opts.holo==null?!!cut:!!opts.holo, parts=[part];
        if(holo){ const hh=2*h/Math.max(w,h), ww=2*w/Math.max(w,h), y=-hh/2-.05, R=Math.max(.45,ww*.5), col=opts.holoColor||'#7fd8ff';   // «проектор» под фигурой
          parts.push({type:'torus',R:R,r:.004,pos:[0,y,0],color:col,density:1.2,plain:true},{type:'torus',R:R*.72,r:.003,pos:[0,y,0],color:col,density:.9,plain:true,motion:{type:'spin',axis:[0,1,0],speed:.3,pivot:[0,y,0]}},
            {type:'disk',r:R*.7,pos:[0,y,0],color:col,density:.18,plain:true}); }
        resolve({title:opts.title||'Фото', caption:opts.caption||'', parts, holo:holo?1:0, cut:!!cut, detail, real, depthError, source:{w,h,px:raw,depth:dKeep}});   // real — объём по настоящей глубине
      }catch(e){ reject(new Error('Не удалось прочитать картинку')); } };
    if(source instanceof HTMLImageElement&&img.complete){ done(); return; }
    img.onload=done; img.onerror=()=>reject(new Error('Картинка не открылась'));
    if(!(source instanceof HTMLImageElement)){ if(typeof source==='string') img.src=source; else { url=URL.createObjectURL(source); img.src=url; } }
  });
}

/* ============ ТРЁХМЕРНЫЕ МОДЕЛИ: .glb (glTF), .obj, .ply → облако частиц ============
   Настоящий объём со всех сторон: модель можно вертеть как угодно. Источник — любой редактор, сканер в телефоне
   или нейросеть «картинка → 3D-модель». Частицы ложатся на поверхность модели и берут цвет её текстуры. */
PRIMS.mesh = function(p){
  const d=p.data; if(!d||!Array.isArray(d.chunks)) return null;
  const tris=d.chunks.filter(c=>c.pos&&(c.idx?c.idx.length>=3:c.tri)), solid=p.solid!==false, sat=num(p.saturation,1.25,0,3); let gain=1;
  const tone=(r,g,b)=>{ const l=r*.3+g*.5+b*.2; return [Math.max(0,l+(r-l)*sat)*gain,Math.max(0,l+(g-l)*sat)*gain,Math.max(0,l+(b-l)*sat)*gain]; };
  // тёмная модель (чёрный металл, ночная текстура) без поправки почти не светится: подтягиваем яркость к привычной
  const expose=one=>{ const r=mulberry(5); let m=0; for(let i=0;i<1500;i++){ const q=one(r); m+=Math.max(q[3],q[4],q[5]); } m/=1500; gain=num(p.gain,1,.1,4)*Math.max(.8,Math.min(3.2,.62/Math.max(m,.02))); };
  if(tris.length){
    let total=0; const cums=[], ends=[];
    for(const c of tris){ const P=c.pos, I=c.idx, n=I?Math.floor(I.length/3):Math.floor(P.length/9), cum=new Float64Array(n);
      for(let t=0;t<n;t++){ const a=(I?I[t*3]:t*3)*3, b=(I?I[t*3+1]:t*3+1)*3, e=(I?I[t*3+2]:t*3+2)*3;
        const ux=P[b]-P[a],uy=P[b+1]-P[a+1],uz=P[b+2]-P[a+2], vx=P[e]-P[a],vy=P[e+1]-P[a+1],vz=P[e+2]-P[a+2];
        const ar=Math.hypot(uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx)*.5; total+=Number.isFinite(ar)?ar:0; cum[t]=total; }
      cums.push(cum); ends.push(total); }
    if(!(total>0)) return null;
    const sample=(g,rnd)=>{ let ci=0; while(ci<ends.length-1&&ends[ci]<g) ci++; const c=tris[ci], cum=cums[ci], P=c.pos, I=c.idx;
      let lo=0, hi=cum.length-1; while(lo<hi){ const m=(lo+hi)>>1; if(cum[m]<g) lo=m+1; else hi=m; }
      const ia=I?I[lo*3]:lo*3, ib=I?I[lo*3+1]:lo*3+1, ic=I?I[lo*3+2]:lo*3+2, a=ia*3, b=ib*3, e=ic*3;
      let u=rnd(), v=rnd(); if(u+v>1){ u=1-u; v=1-v; } const w=1-u-v;
      const x=P[a]*w+P[b]*u+P[e]*v, y=P[a+1]*w+P[b+1]*u+P[e+1]*v, z=P[a+2]*w+P[b+2]*u+P[e+2]*v;
      let r=c.base[0], gg=c.base[1], bl=c.base[2];
      if(c.col){ r*=c.col[a]*w+c.col[b]*u+c.col[e]*v; gg*=c.col[a+1]*w+c.col[b+1]*u+c.col[e+1]*v; bl*=c.col[a+2]*w+c.col[b+2]*u+c.col[e+2]*v; }
      if(c.tex&&c.uv){ let tu=c.uv[ia*2]*w+c.uv[ib*2]*u+c.uv[ic*2]*v, tv=c.uv[ia*2+1]*w+c.uv[ib*2+1]*u+c.uv[ic*2+1]*v; tu-=Math.floor(tu); tv-=Math.floor(tv);
        const T=c.tex, o=(Math.min(T.h-1,Math.floor(tv*T.h))*T.w+Math.min(T.w-1,Math.floor(tu*T.w)))*4; r*=T.px[o]/255; gg*=T.px[o+1]/255; bl*=T.px[o+2]/255; }
      const col=tone(r,gg,bl);
      if(!solid) return [x,y,z,col[0],col[1],col[2]];
      const ux=P[b]-P[a],uy=P[b+1]-P[a+1],uz=P[b+2]-P[a+2], vx=P[e]-P[a],vy=P[e+1]-P[a+1],vz=P[e+2]-P[a+2];
      let nx=uy*vz-uz*vy, ny=uz*vx-ux*vz, nz=ux*vy-uy*vx; const l=Math.hypot(nx,ny,nz)||1;
      return [x,y,z,col[0],col[1],col[2],nx/l,ny/l,nz/l]; };
    expose(r=>sample(r()*total,r));
    // крупная «пухлая» модель растягивает те же частицы по большей площади — добавляем света, чтобы она не выглядела бледнее тонкой
    { const lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9]; for(const c of tris) for(let i=0;i<c.pos.length;i+=3) for(let k=0;k<3;k++){ const v=c.pos[i+k]; if(v<lo[k])lo[k]=v; if(v>hi[k])hi[k]=v; }
      const dg=(hi[0]-lo[0])**2+(hi[1]-lo[1])**2+(hi[2]-lo[2])**2; if(dg>0) gain*=Math.max(.9,Math.min(2.2,Math.pow(total/dg/.3,.6))); }
    return { area:12, gu:0, gv:0, fine:true, f(u,v,w,rnd){ return sample(u*total,rnd); }, at(i,cnt,rnd){ return sample((i+rnd())/cnt*total,rnd); } };
  }
  // облако точек (сканы, «гауссовы сплэты»): частицы — случайные точки облака; далёкие выбросы отбрасываем
  const c=d.chunks.find(c=>c.pos&&c.pos.length>=3); if(!c) return null; const P=c.pos, n=Math.floor(P.length/3), lo=[0,0,0], hi=[0,0,0];
  for(let k=0;k<3;k++){ const smp=[]; for(let i=0;i<4000;i++) smp.push(P[Math.floor(Math.random()*n)*3+k]); smp.sort((a,b)=>a-b); const a=smp[80], b=smp[3919], m=(b-a)*.35; lo[k]=a-m; hi[k]=b+m; }
  const one=rnd=>{ let i=0; for(let t=0;t<12;t++){ i=Math.floor(rnd()*n)*3; if(P[i]>=lo[0]&&P[i]<=hi[0]&&P[i+1]>=lo[1]&&P[i+1]<=hi[1]&&P[i+2]>=lo[2]&&P[i+2]<=hi[2]) break; }
    const col=c.col?tone(c.col[i],c.col[i+1],c.col[i+2]):tone(c.base[0],c.base[1],c.base[2]); return [Math.min(hi[0],Math.max(lo[0],P[i])),Math.min(hi[1],Math.max(lo[1],P[i+1])),Math.min(hi[2],Math.max(lo[2],P[i+2])),col[0],col[1],col[2]]; };
  expose(one);
  return { area:12, gu:0, gv:0, fine:true, f(u,v,w,rnd){ return one(rnd); }, at(i,cnt,rnd){ return one(rnd); } };
};
const Model={
  mat(n){ if(n.matrix) return n.matrix.slice(); const t=n.translation||[0,0,0], q=n.rotation||[0,0,0,1], s=n.scale||[1,1,1], x=q[0],y=q[1],z=q[2],w=q[3];
    return [(1-2*(y*y+z*z))*s[0],(2*(x*y+z*w))*s[0],(2*(x*z-y*w))*s[0],0, (2*(x*y-z*w))*s[1],(1-2*(x*x+z*z))*s[1],(2*(y*z+x*w))*s[1],0, (2*(x*z+y*w))*s[2],(2*(y*z-x*w))*s[2],(1-2*(x*x+y*y))*s[2],0, t[0],t[1],t[2],1]; },
  mul(a,b){ const o=new Array(16); for(let c=0;c<4;c++) for(let r=0;r<4;r++) o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3]; return o; },
  async picture(blob,max){ const bmp=await createImageBitmap(blob), k=Math.min(1,(max||1024)/Math.max(bmp.width,bmp.height)), w=Math.max(1,Math.round(bmp.width*k)), h=Math.max(1,Math.round(bmp.height*k));
    const c=document.createElement('canvas'); c.width=w; c.height=h; const g=c.getContext('2d'); g.drawImage(bmp,0,0,w,h); return {w,h,px:g.getImageData(0,0,w,h).data}; },
  async glb(buf){
    const dv=new DataView(buf); let off=12, json=null, bin=null;
    while(off+8<=dv.byteLength){ const len=dv.getUint32(off,true), type=dv.getUint32(off+4,true), data=new Uint8Array(buf,off+8,len);
      if(type===0x4E4F534A) json=JSON.parse(new TextDecoder().decode(data)); else if(type===0x004E4942&&!bin) bin=data; off+=8+len; }
    if(!json||!bin) throw new Error('Файл .glb повреждён');
    if((json.extensionsRequired||[]).some(e=>/draco|meshopt/i.test(e))) throw new Error('Модель сжата (Draco или meshopt). Сохраните её без сжатия.');
    const TYPES={5120:[Int8Array,'getInt8',127],5121:[Uint8Array,'getUint8',255],5122:[Int16Array,'getInt16',32767],5123:[Uint16Array,'getUint16',65535],5125:[Uint32Array,'getUint32',1],5126:[Float32Array,'getFloat32',1]};
    const view=new DataView(bin.buffer,bin.byteOffset,bin.byteLength);
    const acc=(i,asIndex)=>{ const a=json.accessors[i]; if(!a||a.bufferView==null) return null; const bv=json.bufferViews[a.bufferView], comp={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}[a.type]||1, T=TYPES[a.componentType]; if(!T) return null;
      const size=T[0].BYTES_PER_ELEMENT, stride=bv.byteStride||size*comp, base=(bv.byteOffset||0)+(a.byteOffset||0), out=asIndex?new Uint32Array(a.count*comp):new Float32Array(a.count*comp), k=(a.normalized&&T[2]>1)?1/T[2]:1;
      for(let e=0;e<a.count;e++) for(let c=0;c<comp;c++) out[e*comp+c]=view[T[1]](base+e*stride+c*size,true)*k;
      return {data:out,comp}; };
    const texCache={}, tex=async ti=>{ if(ti==null) return null; if(ti in texCache) return texCache[ti]; let r=null;
      try{ const t=json.textures[ti], src=t.source!=null?t.source:(t.extensions&&Object.values(t.extensions)[0]&&Object.values(t.extensions)[0].source), im=json.images[src]; let blob=null;
        if(im.bufferView!=null){ const bv=json.bufferViews[im.bufferView]; blob=new Blob([bin.subarray(bv.byteOffset||0,(bv.byteOffset||0)+bv.byteLength)],{type:im.mimeType||'image/png'}); }
        else if(im.uri&&/^data:/.test(im.uri)) blob=await (await fetch(im.uri)).blob();
        if(blob) r=await Model.picture(blob,1024); }catch(e){}
      return texCache[ti]=r; };
    const lin=v=>Math.pow(Math.max(0,v),1/2.2), chunks=[];
    const visit=async (ni,parent)=>{ const n=json.nodes[ni]; if(!n) return; const M=Model.mul(parent,Model.mat(n));
      if(n.mesh!=null) for(const pr of (json.meshes[n.mesh].primitives||[])){ if(pr.mode!=null&&pr.mode!==4) continue; const A=pr.attributes||{}, pa=A.POSITION!=null?acc(A.POSITION):null; if(!pa) continue;
        const src=pa.data, pos=new Float32Array(src.length); for(let i=0;i<src.length;i+=3){ const x=src[i],y=src[i+1],z=src[i+2]; pos[i]=M[0]*x+M[4]*y+M[8]*z+M[12]; pos[i+1]=M[1]*x+M[5]*y+M[9]*z+M[13]; pos[i+2]=M[2]*x+M[6]*y+M[10]*z+M[14]; }
        const mt=(json.materials||[])[pr.material]||{}, pbr=mt.pbrMetallicRoughness||{}, f=pbr.baseColorFactor||[1,1,1,1]; let col=null;
        if(A.COLOR_0!=null){ const ca=acc(A.COLOR_0); if(ca){ col=new Float32Array(ca.data.length/ca.comp*3); for(let i=0,j=0;i<ca.data.length;i+=ca.comp,j+=3){ col[j]=lin(ca.data[i]); col[j+1]=lin(ca.data[i+1]); col[j+2]=lin(ca.data[i+2]); } } }
        const ua=A.TEXCOORD_0!=null?acc(A.TEXCOORD_0):null, T=pbr.baseColorTexture?await tex(pbr.baseColorTexture.index):null;
        chunks.push({pos, idx:pr.indices!=null?acc(pr.indices,true).data:null, tri:true, col, uv:ua&&T?ua.data:null, tex:T, base:[lin(f[0]),lin(f[1]),lin(f[2])]}); }
      for(const ch of (n.children||[])) await visit(ch,M); };
    const I=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1], sc=(json.scenes||[])[json.scene||0], roots=sc&&sc.nodes?sc.nodes:(json.nodes||[]).map((_,i)=>i).filter(i=>!(json.nodes||[]).some(n=>(n.children||[]).includes(i)));
    for(const r of roots) await visit(r,I);
    return {chunks};
  },
  obj(text){ const pos=[], col=[], idx=[]; let hasCol=false;
    for(const line of text.split('\n')){ const c=line.charCodeAt(0);
      if(c===118&&line.charCodeAt(1)===32){ const t=line.trim().split(/\s+/); pos.push(+t[1],+t[2],+t[3]); if(t.length>=7){ hasCol=true; col.push(+t[4],+t[5],+t[6]); } else col.push(1,1,1); }
      else if(c===102&&line.charCodeAt(1)===32){ const t=line.trim().split(/\s+/), n=pos.length/3, v=[]; for(let i=1;i<t.length;i++){ let k=parseInt(t[i],10); if(k<0) k=n+k; else k--; if(k>=0&&k<n) v.push(k); }
        for(let i=1;i+1<v.length;i++) idx.push(v[0],v[i],v[i+1]); } }
    return {chunks:[{pos:new Float32Array(pos), idx:idx.length?new Uint32Array(idx):null, tri:idx.length>0, col:hasCol?new Float32Array(col):null, base:hasCol?[1,1,1]:[.62,.74,1]}]}; },
  ply(buf){ const bytes=new Uint8Array(buf); let end=-1; const mark=[101,110,100,95,104,101,97,100,101,114];   // «end_header»
    for(let i=0;i<Math.min(bytes.length-10,65536);i++){ let ok=true; for(let j=0;j<10;j++) if(bytes[i+j]!==mark[j]){ ok=false; break; } if(ok){ end=i+10; break; } }
    if(end<0) throw new Error('Файл .ply повреждён'); while(end<bytes.length&&bytes[end]!==10) end++; end++;
    const head=new TextDecoder().decode(bytes.subarray(0,end)).split(/\r?\n/), els=[]; let fmt='ascii';
    for(const l of head){ const t=l.trim().split(/\s+/); if(t[0]==='format') fmt=t[1]; else if(t[0]==='element') els.push({name:t[1],count:+t[2],props:[]});
      else if(t[0]==='property'&&els.length) els[els.length-1].props.push(t[1]==='list'?{list:true,ct:t[2],it:t[3],name:t[4]}:{type:t[1],name:t[2]}); }
    const SZ={char:1,int8:1,uchar:1,uint8:1,short:2,int16:2,ushort:2,uint16:2,int:4,int32:4,uint:4,uint32:4,float:4,float32:4,double:8,float64:8};
    const GET={char:'getInt8',int8:'getInt8',uchar:'getUint8',uint8:'getUint8',short:'getInt16',int16:'getInt16',ushort:'getUint16',uint16:'getUint16',int:'getInt32',int32:'getInt32',uint:'getUint32',uint32:'getUint32',float:'getFloat32',float32:'getFloat32',double:'getFloat64',float64:'getFloat64'};
    if(fmt==='binary_big_endian') throw new Error('Такой .ply не поддерживается (big endian)');
    let pos=null, col=null; const idx=[]; let splat=false;
    const colOf=(names)=>{ const r=names.indexOf('red')>=0?['red','green','blue']:names.indexOf('diffuse_red')>=0?['diffuse_red','diffuse_green','diffuse_blue']:names.indexOf('f_dc_0')>=0?['f_dc_0','f_dc_1','f_dc_2']:null; return r; };
    if(fmt==='ascii'){ const lines=new TextDecoder().decode(bytes.subarray(end)).split(/\r?\n/); let li=0;
      for(const el of els){ const names=el.props.map(p=>p.name), cn=colOf(names);
        if(el.name==='vertex'){ pos=new Float32Array(el.count*3); if(cn) col=new Float32Array(el.count*3); const ix=names.indexOf('x'), iy=names.indexOf('y'), iz=names.indexOf('z'), ic=cn?cn.map(n=>names.indexOf(n)):null, byte=cn&&/char|int8/.test(el.props[ic[0]].type); splat=!!cn&&cn[0]==='f_dc_0';
          for(let v=0;v<el.count;v++){ const t=lines[li++].trim().split(/\s+/); pos[v*3]=+t[ix]; pos[v*3+1]=+t[iy]; pos[v*3+2]=+t[iz]; if(cn) for(let k=0;k<3;k++){ const x=+t[ic[k]]; col[v*3+k]=splat?.5+.2820948*x:byte?x/255:x; } } }
        else if(el.name==='face'){ for(let f=0;f<el.count;f++){ const t=lines[li++].trim().split(/\s+/).map(Number), n=t[0]; for(let i=2;i<n;i++) idx.push(t[1],t[i],t[i+1]); } }
        else li+=el.count; } }
    else { const dv=new DataView(buf); let o=end;
      for(const el of els){ const names=el.props.map(p=>p.name), cn=colOf(names);
        if(el.props.some(p=>p.list)){ const isFace=el.name==='face';
          for(let f=0;f<el.count;f++) for(const p of el.props){ if(!p.list){ o+=SZ[p.type]; continue; } const n=dv[GET[p.ct]](o,true); o+=SZ[p.ct]; const v=[]; for(let i=0;i<n;i++){ v.push(dv[GET[p.it]](o,true)); o+=SZ[p.it]; }
            if(isFace&&/vert/.test(p.name)) for(let i=1;i+1<n;i++) idx.push(v[0],v[i],v[i+1]); } continue; }
        const offs={}; let row=0; for(const p of el.props){ offs[p.name]=[row,p.type]; row+=SZ[p.type]||0; }
        if(el.name==='vertex'){ pos=new Float32Array(el.count*3); if(cn) col=new Float32Array(el.count*3); splat=!!cn&&cn[0]==='f_dc_0'; const X=offs.x,Y=offs.y,Z=offs.z, C=cn?cn.map(n=>offs[n]):null, byte=cn&&/char|int8/.test(C[0][1]);
          for(let v=0;v<el.count;v++){ const b=o+v*row; pos[v*3]=dv[GET[X[1]]](b+X[0],true); pos[v*3+1]=dv[GET[Y[1]]](b+Y[0],true); pos[v*3+2]=dv[GET[Z[1]]](b+Z[0],true);
            if(cn) for(let k=0;k<3;k++){ const x=dv[GET[C[k][1]]](b+C[k][0],true); col[v*3+k]=splat?Math.min(1,Math.max(0,.5+.2820948*x)):byte?x/255:x; } } }
        o+=el.count*row; } }
    if(!pos) throw new Error('В файле .ply нет точек');
    return {chunks:[{pos, idx:idx.length?new Uint32Array(idx):null, tri:idx.length>0, col, base:col?[1,1,1]:[.62,.74,1]}], flip:splat}; },
};
/* Модель (File, Blob, ArrayBuffer или адрес файла .glb / .obj / .ply) → описание формы. Возвращает Promise.
   opts: name — имя файла, если источник не File (по нему определяется формат); up:'z' — если у модели вверх смотрит ось Z;
   solid:false — не гасить обратную сторону (для моделей с перепутанными гранями); holo — вид голограммы; gain — яркость. */
async function fromModel(source, opts){
  opts=opts||{}; let buf, name=opts.name||'';
  if(source instanceof ArrayBuffer) buf=source;
  else if(typeof source==='string'){ name=name||source.split('?')[0]; const r=await fetch(source); if(!r.ok) throw new Error('Модель не открылась'); buf=await r.arrayBuffer(); }
  else { name=name||source.name||''; buf=await source.arrayBuffer(); }
  const head=new Uint8Array(buf,0,Math.min(4,buf.byteLength)), magic=String.fromCharCode(...head); let data;
  if(magic==='glTF') data=await Model.glb(buf);
  else if(magic.slice(0,3)==='ply') data=Model.ply(buf);
  else if(/\.obj$/i.test(name)||/^(#|v |o |mtllib|g )/m.test(new TextDecoder().decode(new Uint8Array(buf,0,Math.min(400,buf.byteLength))))) data=Model.obj(new TextDecoder().decode(buf));
  else throw new Error('Не узнаю формат. Подходят .glb, .obj и .ply');
  if(!data.chunks.length||!data.chunks.some(c=>c.pos&&c.pos.length>=9)) throw new Error('В модели нет поверхности');
  const rot=opts.up==='z'?[-90,0,0]:(data.flip&&opts.up!=='y')?[180,0,0]:[0,0,0];
  const part={type:'mesh',data,rot,solid:opts.solid!==false,gain:opts.gain==null?1:opts.gain};
  return {title:opts.title||'Модель', caption:opts.caption||'', parts:[part], holo:opts.holo?1:0, model:true};
}

/* Готовое облако точек: data:{pos:Float32Array [x,y,z…], col:Float32Array [r,g,b…]} — частицы встают ровно на эти точки.
   share — доля частиц среди других деталей; flat:true — картинка плоская (вписывается по большей стороне). */
PRIMS.points = function(p){
  const d=p.data; if(!d||!d.pos||d.pos.length<3) return null; const n=Math.floor(d.pos.length/3), P=d.pos, C=d.col&&d.col.length>=n*3?d.col:null;
  const one=k=>{ const i=Math.min(n-1,Math.max(0,k))*3; return C?[P[i],P[i+1],P[i+2],C[i],C[i+1],C[i+2]]:[P[i],P[i+1],P[i+2]]; };
  return { area:num(p.share,1,.0001,1000), gu:0, gv:0, fine:true, flat:!!p.flat, f(u,v,w,rnd){ return one(Math.floor(u*n)); }, at(i,cnt,rnd){ return one(Math.floor((i+rnd())/cnt*n)); } };
};

/* Узор на поверхности детали (поле pattern): частицы ложатся не сеткой, а рисунком.
     'scales'  — чешуя: ряды дужек, сдвинутые через один (рыба, змея, дракон, шишка, черепица);
     'feather' — стержень и бородки (перо, лист, крыло);   'rays' — лучи от основания к краю (плавник, веер, ракушка);
     'spots'   — кольца-пятна (бабочка, божья коровка).    patternRows, patternCols — густота узора; patternSwap:true — повернуть узор на четверть. */
const HALF=()=>.5, HQ_GAIN=3, frac=x=>x-Math.floor(x);
function parsePattern(p){ const k=String(p.pattern||''); if(!['scales','feather','rays','spots','fur','plume'].includes(k)) return null;
  const rows=Math.round(num(p.patternRows,k==='scales'?18:k==='feather'?40:k==='rays'?16:7,2,120)), cols=Math.round(num(p.patternCols,k==='scales'?12:6,1,80)), g=mulberry(rows*131+cols*17+k.length);
  const spots=k==='spots'?Array.from({length:rows},()=>[.12+.76*g(),.12+.76*g(),.03+.07*g()]):null;
  return {kind:k,rows,cols,swap:!!p.patternSwap,slant:num(p.slant,.06,-.5,.5),share:num(p.patternShare,k==='spots'?.4:.62,.1,.95),spots}; }
function patternUV(pt,rnd){ let a,b,k=1; const h=(x,y)=>{ const t=Math.sin(x*127.1+y*311.7)*43758.5453; return t-Math.floor(t); };
  if(pt.kind==='scales'){ const r=Math.floor(rnd()*pt.rows), c=Math.floor(rnd()*pt.cols), ph=-1.8+3.6*rnd();
    a=(c+.5+(r&1)*.5+.5*Math.sin(ph))/pt.cols; a-=Math.floor(a); b=(r+.45+.6*Math.cos(ph))/pt.rows; k=(.5+.55*Math.cos(ph))*(.55+.9*Math.pow(h(r,c),2)); }     // у каждой чешуйки свой блеск
  else if(pt.kind==='fur'){ const r=Math.floor(rnd()*pt.rows), c=Math.floor(rnd()*pt.cols), t=rnd(), q=h(r,c), d=h(c+7,r); a=(c+q+(d-.5)*.9*t*t)/pt.cols; b=(r+q*.8+t*1.5)/pt.rows; k=(1.15-.75*t)*(.45+1.1*h(c,r+3)*h(c,r+3)); a-=Math.floor(a); if(b>1) b=1-(b-1); }                  // короткие волоски, каждый чуть в свою сторону
  else if(pt.kind==='plume'){ const r=Math.floor(rnd()*pt.rows), c=Math.floor(rnd()*pt.cols), t=rnd(), x0=c+.5+(r&1)*.5, g=.5+.7*h(r,c); if(rnd()<.24){ a=x0/pt.cols; b=(r+.1+1.15*t)/pt.rows; k=g*.9; } else { const ph=-1+2*t, wd=.5*Math.sqrt(Math.max(0,1-ph*ph*ph*ph)); a=(x0+(rnd()<.5?-1:1)*wd*Math.pow(1-Math.abs(ph),.45))/pt.cols; b=(r+.1+1.25*(.5+.5*ph))/pt.rows; k=g*(.7+.5*(.5+.5*ph)); } a-=Math.floor(a); if(b>1) b=1-(b-1); }      // пёрышки внахлёст: контур и стержень
  else if(pt.kind==='feather'){ if(rnd()<.13){ a=.5+(rnd()-.5)*.012; b=rnd(); k=1.5; }
    else { const j=Math.floor(rnd()*pt.rows), side=rnd()<.5?-1:1, t=Math.pow(rnd(),.85); a=.5+side*.5*t; b=(j+.5+(side>0?.5:0))/pt.rows+pt.slant*t; k=(1.15-.65*t)*(.7+.5*h(j,side)); } }
  else if(pt.kind==='rays'){ const j=Math.floor(rnd()*pt.rows), t=rnd(); a=t; b=(j+.5)/pt.rows+(rnd()-.5)*.004; k=(1.2-.6*t)*(.75+.4*h(j,3)); }
  else { const sp=pt.spots[Math.floor(rnd()*pt.spots.length)], an=rnd()*TAU, rr=sp[2]*(rnd()<.75?1:Math.sqrt(rnd())); a=sp[0]+Math.cos(an)*rr; b=sp[1]+Math.sin(an)*rr; k=1.15; }
  a=Math.min(1,Math.max(0,a)); b=Math.min(1,Math.max(0,b)); return pt.swap?[b,a,k]:[a,b,k]; }

/* Громкость звука → пульс облака. mic — микрофон, play — проиграть аудио (например, озвучку ответа). */
const Voice={
  _ctx:null,
  ctx(){ if(!this._ctx){ const AC=window.AudioContext||window.webkitAudioContext; if(!AC) throw new Error('Браузер не умеет работать со звуком'); this._ctx=new AC(); }
    if(this._ctx.state==='suspended') this._ctx.resume(); return this._ctx; },
  _meter(stage,node){ const an=this.ctx().createAnalyser(); an.fftSize=512; node.connect(an); const buf=new Uint8Array(an.fftSize); let on=true;
    const tick=()=>{ if(!on) return; an.getByteTimeDomainData(buf); let s=0; for(let i=0;i<buf.length;i++){ const v=(buf[i]-128)/128; s+=v*v; }
      stage.setLevel(Math.min(1,Math.sqrt(s/buf.length)*4.5)); requestAnimationFrame(tick); }; tick();
    return { node:an, stop(){ on=false; try{ node.disconnect(an); }catch(e){} stage.setLevel(0); } }; },
  async mic(stage){ if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia) throw new Error('Микрофон недоступен (нужен https или localhost)');
    const stream=await navigator.mediaDevices.getUserMedia({audio:true}), m=this._meter(stage,this.ctx().createMediaStreamSource(stream));
    return { stop(){ m.stop(); stream.getTracks().forEach(t=>t.stop()); } }; },
  /* data — ArrayBuffer со звуком. Возвращает {done: Promise, stop()} */
  async play(stage,data){ const ctx=this.ctx(), buf=await ctx.decodeAudioData(data.slice(0)), src=ctx.createBufferSource(); src.buffer=buf;
    const m=this._meter(stage,src); m.node.connect(ctx.destination); let end; const done=new Promise(r=>end=r);
    const fin=()=>{ m.stop(); try{ m.node.disconnect(); }catch(e){} end(); }; src.onended=fin; src.start();
    return { done, stop(){ try{ src.onended=null; src.stop(); }catch(e){} fin(); } }; },
};

/* ================= СЦЕНА: чистый WebGL, без библиотек ================= */
const VS=`
attribute vec3 aFrom,aTo,aFromCol,aToCol,aPivot,aAxis,aNrm; attribute vec4 aMot,aRnd; attribute float aSzF,aSzT;
#ifdef GROUPS
attribute vec4 aGrp; attribute vec3 aGdir;
#endif
uniform float uBand[8];
uniform float uT,uTime,uAgit,uYaw,uPitch,uDist,uAspect,uPx,uZoom,uSwirl,uLevel,uTouch,uFine,uTrans,uHolo,uBoil,uFx,uLift;
uniform vec2 uMouse; uniform vec3 uTint;
varying vec3 vCol; varying float vA; varying float vBk;
// «Мысль»: пока модель думает, часть частиц покидает образ и течёт по фигурам, которые сменяют друг друга —
// волновое кольцо, вращающаяся сфера, двойная спираль. Образ при этом остаётся угадываться.
vec3 thought(float t){
  float a=aRnd.x*6.2832, zz=aRnd.z*2.-1.;
  float ar=a+t*(.5+.5*aRnd.y), rr=.62+.42*aRnd.z;
  vec3 ring=vec3(rr*cos(ar), .3*sin(ar*3.+t*1.4)*(.35+aRnd.y), rr*sin(ar));
  float as=a+t*.45, sr=sqrt(max(0.,1.-zz*zz)), pr=.92+.07*sin(t*2.2+zz*7.);
  vec3 ball=vec3(sr*cos(as), zz, sr*sin(as))*pr;
  float ah=aRnd.x*15.+t*1.3+step(.5,aRnd.z)*3.1416, hr=.42+.05*aRnd.y;
  vec3 helix=vec3(hr*cos(ah), (aRnd.x*2.-1.)*1.15, hr*sin(ah));
  float ph=mod(t*.2,3.), f=smoothstep(.55,1.,fract(ph));
  if(ph<1.) return mix(ring,ball,f);
  if(ph<2.) return mix(ball,helix,f);
  return mix(helix,ring,f);
}
vec3 rotAx(vec3 p,vec3 k,float a){ float c=cos(a),n=sin(a); return p*c+cross(k,p)*n+k*dot(k,p)*(1.-c); }
vec3 flow(vec3 p,float t){ return vec3(sin(p.y*2.3+t)+cos(p.z*1.7-t*.7), sin(p.z*2.1+t*1.1)+cos(p.x*1.9+t*.5), sin(p.x*2.5-t*.8)+cos(p.y*1.5+t)); }
vec3 motion(vec3 p){
  float ty=aMot.x; if(ty<.5||ty>8.5) return p;
  vec3 r=p-aPivot; float amp=aMot.y, ph=uTime*aMot.z+aMot.w;
  if(ty<1.5) return aPivot+rotAx(r,aAxis,ph);
  if(ty<2.5) return aPivot+r*(1.+amp*sin(ph));
  if(ty<3.5) return aPivot+r*(1.+amp*(pow(max(sin(ph),0.),6.)+.5*pow(max(sin(ph-.9),0.),6.)));
  if(ty<4.5){ float d=length(r); return p+aAxis*(amp*sin(ph-d*5.)*min(1.,d*2.5)); }
  if(ty<5.5){ vec3 perp=r-aAxis*dot(r,aAxis); return p+aAxis*(amp*length(perp)*sin(ph)); }
  if(ty<6.5) return p+aAxis*(amp*sin(ph));
  if(ty<7.5) return aPivot+rotAx(r,aAxis,amp*sin(ph));
  int i=int(min(6.,floor(aMot.z))); float f=min(1.,aMot.z-float(i)), b=mix(uBand[i],uBand[i+1],f);
  if(aMot.w>.5) return p+aAxis*(amp*b);
  return p+aAxis*(dot(r,aAxis)*(.08+amp*b-1.));
}
uniform float uFig;                                             // готовая фигура: 1 — кит, 2 — медуза, 3 — бабочка (то же — figAt)
vec3 fig(vec3 p,float t){
  if(uFig<.5) return p; vec3 o=p;
  if(uFig<1.5){ float k=1.-smoothstep(-1.,.55,p.x); p.y+=.1*k*k*sin(t*1.5-p.x*2.2)+.02*sin(t*.75); }
  else if(uFig<2.5){ float k=1.+.075*sin(t*1.7)*(1.-smoothstep(.3,.95,p.y)), d=max(0.,.35-p.y); p.xz*=k; p.x+=.07*d*sin(t*1.6+o.y*3.+p.z*2.); p.z+=.07*d*sin(t*1.3+o.y*2.6+o.x*2.); p.y+=.035*sin(t*1.7-.9); }
  else { float a=.42*sin(t*4.2)+.12; p.x*=cos(a); p.z+=abs(o.x)*sin(a); p.y+=.02*sin(t*4.2+2.6); }
  return p; }
#ifdef GROUPS
vec3 gmove(vec3 p,out float fade){   // элемент сцены движется целиком: покачивание, облёт, парение, проход
  fade=1.; float ty=aGrp.x; if(ty<.5) return p; float amp=aGrp.y, ph=uTime*aGrp.z+aGrp.w;
  if(ty<1.5) return p+aGdir*(amp*sin(ph));
  if(ty<2.5) return rotAx(p,aGdir,ph);
  if(ty<3.5) return p+vec3(sin(ph),sin(ph*1.31+1.7)*.6,cos(ph*.77))*amp;
  float f=fract(ph/6.2832)*2.-1.; fade=1.-smoothstep(.78,1.,abs(f)); return p+aGdir*(amp*f);
}
#endif
void main(){
  vec3 to=fig(motion(aTo),uTime); float gfade=1.;
#ifdef GROUPS
  to=gmove(to,gfade);
#endif
  float e, mid=0., scan=0., arrived=1.; vec3 p;
  if(uTrans>4.5&&uTrans<5.5){
    // scan: частицы стекают в «проектор» у основания, затем луч развёртки поднимается снизу вверх и ставит каждую на место
    float yn=clamp(to.y*.46+.5,0.,1.), g=smoothstep(0.,.2,uT), a=.2+.66*yn+aRnd.w*.025;
    vec3 base=vec3(to.x*.1+(aRnd.x-.5)*.5*aRnd.z, -1.06+aRnd.y*.03, to.z*.1+(aRnd.w-.5)*.5*aRnd.z);
    arrived=smoothstep(a,a+.06,uT); e=arrived;
    p=mix(mix(aFrom,base,g),to,arrived*arrived*(3.-2.*arrived));
    scan=smoothstep(a-.015,a+.02,uT)*(1.-smoothstep(a+.04,a+.16,uT));
  } else {
  float delay=clamp(aRnd.x*.45+(aFrom.y*.5+.5)*.55,0.,1.);
  if(uTrans>2.5&&uTrans<3.5) delay=clamp(aRnd.x*.25+(to.y*.45+.5)*.75,0.,1.);   // rise: образ вырастает снизу вверх
  if(uTrans>3.5&&uTrans<4.5) delay=clamp(aRnd.x*.2+(to.x*.4+.5)*.8,0.,1.);       // sweep: проявляется слева направо
  if(uTrans>5.5&&uTrans<6.5) delay=clamp(aRnd.x*.1+(to.z*2.6+.5)*.9,0.,1.);       // layers: слой за слоем, от дальнего к ближнему
  if(uTrans>6.5) delay=clamp(to.z*50.+.5,0.,1.);                                  // draw: по ходу линии, как под пером; pose: все разом
  float t=clamp(uT*1.7-delay*.7,0.,1.);
  if(uTrans>6.5) t=clamp((uT*1.04-delay*.9)/.1,0.,1.);
  if(uTrans>7.5) t=clamp(uT*1.03,0.,1.);                                          // pose: фигура плавно переходит из позы в позу, без завихрений
  e=t*t*t*(t*(6.*t-15.)+10.);
  p=mix(aFrom,to,e);
  mid=sin(3.14159*e)*uSwirl;
  float ang=mid*(1.1+aRnd.y*.5)*(1.35-clamp(length(p.xz),0.,1.4)*.6);
  float c=cos(ang),s=sin(ang); p.xz=mat2(c,-s,s,c)*p.xz;
  p+=flow(p*1.25+aRnd.z*.35,uTime*.7)*mid*.2;
  p.y+=mid*.12*sin(aRnd.z*6.283);
  float m2=sin(3.14159*e);
  if(uTrans>1.5&&uTrans<2.5) p+=normalize(p+vec3(.001))*m2*(.3+.9*aRnd.y);       // burst: разлёт и сбор
  if(uTrans>2.5&&uTrans<3.5) p.y-=m2*.28*(.4+aRnd.z);
  if(uTrans>3.5&&uTrans<4.5) p.z+=m2*.45*sin(aRnd.z*6.283);
  if(uTrans>5.5&&uTrans<6.5) p.z-=m2*.5*(.5+aRnd.y);                                          // частицы подлетают к своему слою из глубины
  }
  // голограмма: бегущие строки, редкая яркая полоса снизу вверх, лёгкое мерцание
  float band=exp(-pow((p.y-(fract(uTime*.16)*3.2-1.6))*11.,2.));
  float holo=1.+uHolo*(.2*sin(p.y*150.-uTime*3.)+.9*band-.06*step(.9,fract(sin(floor(uTime*20.))*43758.5)));
  p+=flow(p*16.,floor(uTime*6.)*2.1)*(uBoil*.0009);                         // «живая линия»: рисунок чуть подрагивает целыми штрихами, 6 раз в секунду, как в рисованном мультфильме
  float crisp=1.-.85*min(uBoil*8.,1.);                                      // рисунок линиями: без размытия, штрих должен быть тонким
  p+=flow(p*3.+aRnd.w*.5,uTime*.45)*(.008*(1.-.8*uFine)*crisp+uAgit*.03);  // образ «дышит» целыми участками: линии остаются линиями
  p+=flow(p*3.+aRnd.w*6.283,uTime*.45)*(.0015*(1.-.8*uFine)*crisp);
  float kThink=uAgit*step(aRnd.w,.6)*(.72+.28*sin(uTime*.8+aRnd.x*6.2832));   // 60% частиц уходят «думать», волнами
  p=mix(p,thought(uTime),kThink);
  p*=1.+uLevel*(.05+.16*aRnd.x*aRnd.z);                       // голос: облако «дышит» наружу
  float c=cos(uYaw), s=sin(uYaw); p.xz=mat2(c,-s,s,c)*p.xz; vec3 nr=aAxis; nr.xz=mat2(c,-s,s,c)*nr.xz; vec3 n2=aNrm; { float an0=uTime*aMot.z+aMot.w; if(aMot.x>.5&&aMot.x<1.5) n2=rotAx(n2,aAxis,an0*e); else if(aMot.x>6.5&&aMot.x<7.5) n2=rotAx(n2,aAxis,aMot.y*sin(an0)*e); }      // деталь крутится — её «лицо» крутится вместе с ней
#ifdef GROUPS
  if(aGrp.x>1.5&&aGrp.x<2.5) n2=rotAx(n2,aGdir,(uTime*aGrp.z+aGrp.w)*e);
#endif
  n2.xz=mat2(c,-s,s,c)*n2.xz;
  c=cos(uPitch); s=sin(uPitch); p.yz=mat2(c,-s,s,c)*p.yz; nr.yz=mat2(c,-s,s,c)*nr.yz; n2.yz=mat2(c,-s,s,c)*n2.yz;
  // у моделей и фигур с объёмом видна только сторона, обращённая к зрителю: образ выглядит плотным телом, а не прозрачной оболочкой
  float face=aMot.x>11.5?mix(1.,smoothstep(-.12,.12,nr.z)*(aMot.y+2.6*pow(1.-abs(nr.z),2.2)*aMot.z),e):aMot.x>8.5?mix(1.,smoothstep(-.1,.4,nr.z),e):1.;
  float w=uDist-p.z;
  vec2 m=(uMouse-vec2(0.,uLift))*w*vec2(uAspect,1.)/(2.75*uZoom), dd=p.xy-m;
  float rr=dot(dd,dd)*uZoom*uZoom;
  // указатель: рядом с ним часть частиц (примерно каждая третья) чуть расходится в случайные стороны; образ при этом цел
  float pick=step(.66,fract(aRnd.y*13.7+aRnd.x*5.1));
  float blow=uTouch*exp(-rr/.011)*pick;
  vec3 rdir=normalize(vec3(aRnd.x-.5,aRnd.z-.5,aRnd.w-.5)+1e-4);
  p+=rdir*(.012+.06*aRnd.y*aRnd.y)*blow/uZoom;
  gl_Position=vec4(p.x*2.75*uZoom/uAspect,p.y*2.75*uZoom+uLift*w,0.,w);
  // Яркость частиц неравная: большинство — тихая «ткань» образа, каждая пятая — заметная точка, редкие — белые искры.
  // Именно эта разница (а не размытие) даёт ощущение детальности.
  float h=fract(aRnd.x*7.13+aRnd.z*3.71+aRnd.w*5.37), hot=h*h*h*h*h*h*(1.-uFine);
  float spark=step(.988,aRnd.w)*(1.-uFine);
  float size=uPx*sqrt(uZoom)*(mix(.25+.28*aRnd.y*aRnd.y+.3*hot,.36+.14*aRnd.y,uFine)+spark*.75)*(1.+uLevel*.35)/w;
  // атмосфера: редкие крупные тусклые частицы дают образу «дымку» и объём, а точки вне плоскости резкости расплываются в мягкие диски — как в объективе
  float atm=uFx*(1.-uFine)*(1.-min(uBoil*8.,1.));
  float hz=step(.93,fract(aRnd.y*11.3+aRnd.w*7.7))*(1.-spark)*atm;
  size*=1.+2.4*hz;
  float coc=atm*4.*uPx*uZoom*max(0.,abs(1./uDist-1./w)-.035);
  float pc=min(sqrt(size*size+coc*coc),28.);
  vBk=smoothstep(1.2,3.5,coc/max(size,.75));
  gl_PointSize=max(pc,1.5);
  float tw=mix(.8+.2*sin(uTime*(1.5+aRnd.x*3.)+aRnd.z*40.),1.,uFine*.75);
  tw*=1.+spark*(.6+.9*sin(uTime*(2.+aRnd.x*4.)+aRnd.z*50.));
  float depth=smoothstep(uDist+1.5,uDist-1.3,w);
  vec3 col=mix(aFromCol,aToCol,e); float cl=max(col.r,max(col.g,col.b));
  col=mix(col,vec3(cl)*vec3(.92,.97,1.08),min(.7,hot*.3+spark*.6));
  col=mix(col,vec3(cl)*vec3(.6,.88,1.12),uHolo*.16)+vec3(.35,.75,1.)*scan*1.2;
  vCol=mix(col,vec3(.62,.68,1.),kThink*.45)*(1.+mid*.5+uLevel*.7+kThink*.35)*uTint*holo*mix(.3,1.,arrived);
  vA=tw*mix(.3,1.,depth)*min(1.,size*size/2.25)*mix(.36+5.*hot+spark*4.,1.,uFine)*mix(1.,gfade,e)*face*(size*size/(pc*pc))*mix(1.,.13,hz)
     *mix(1.,.3+2.6*pow(1.-min(1.,abs(n2.z)),2.),step(.25,dot(aNrm,aNrm))*atm*e);      // свет по краю: там, где поверхность уходит от зрителя, она ярче — виден объём
  // ── фигуры «Витрины»: размер и яркость у каждой точки свои; сторона, отвёрнутая от зрителя, уходит в тень, край светится
  float aF=step(1e-6,aSzF), aT=step(1e-6,aSzT);
  if(aF+aT>.5){
    float k=uPx*110.*uZoom/w, sA=max(mix(aSzF,aSzT,e),1e-5)*k; if(aF<.5) sA=aSzT*k; if(aT<.5) sA=aSzF*k;
    float pA=max(sA,1.35), an=length(aNrm), nz=an>.02?dot(n2/an,normalize(vec3(-p.xy,w))):1., g=aT*an*e;
    float solid=step(.35,an), shade=mix(1.,mix(1.-.96*an*solid,1.,smoothstep(-.3,.25,nz))+mix(3.2,1.1,solid)*an*pow(1.-abs(nz),3.),step(.02,an)*aT*e);
    float twA=.84+.16*sin(uTime*(1.7+4.*aRnd.x)+aRnd.y*47.), vF=aF*twA*min(sA*sA/(pA*pA),1.), vT=aT*twA*shade*min(sA*sA/(pA*pA),1.);
    float lit=mix(aF>.5?vF:vA,aT>.5?vT:vA,e), isA=mix(aF,aT,e);
    vA=lit*mix(1.,mix(.62,1.,depth),isA); gl_PointSize=mix(max(pc,1.5),pA*1.35,isA); vBk*=1.-isA;
    vCol=mix(vCol,mix(aFromCol,aToCol,e)*(1.+mid*.5+uLevel*.7)*uTint,isA);
  }
}`;
const FS=`precision mediump float; varying vec3 vCol; varying float vA; varying float vBk; uniform float uAcc;
void main(){ vec2 d=gl_PointCoord-.5; float r=dot(d,d)*4.; float k=max(0.,1.-r);
  float disc=smoothstep(1.,.74,r)*.37*(1.+.3*smoothstep(.45,.95,r));      // точка не в фокусе — ровный диск с чуть более светлым краем; света в нём столько же
  float a=mix(k*k,disc,vBk)*vA; gl_FragColor=vec4(vCol*a*uAcc,1.); }`;
/* Обработка кадра: свет копится в отдельном буфере, размывается в мягкое свечение и сводится к экрану так,
   чтобы плотные места не выгорали в белое, а оставались цветными. */
const VSQ=`attribute vec2 aP; varying vec2 vUv; void main(){ vUv=aP*.5+.5; gl_Position=vec4(aP,0.,1.); }`;
const FSBLUR=`precision mediump float; varying vec2 vUv; uniform sampler2D uTex; uniform vec2 uDir;
void main(){ vec3 c=texture2D(uTex,vUv).rgb*.227;
  c+=(texture2D(uTex,vUv+uDir*1.385).rgb+texture2D(uTex,vUv-uDir*1.385).rgb)*.316;
  c+=(texture2D(uTex,vUv+uDir*3.231).rgb+texture2D(uTex,vUv-uDir*3.231).rgb)*.07; gl_FragColor=vec4(c,1.); }`;
const FSMIX=`
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
 varying vec2 vUv; uniform sampler2D uScene,uBloom,uHaze; uniform float uGain,uBloomK,uExpo,uHazeK,uFx,uFlash,uTime,uAspect,uWater,uHor;
float hash(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
void main(){ vec2 cc=vUv-.5; float r2=dot(cc,cc)*2.; vec2 off=cc*r2*.004*uFx;
  vec3 sc=vec3(texture2D(uScene,vUv+off).r,texture2D(uScene,vUv).g,texture2D(uScene,vUv-off).b);                     // у краёв кадра цвета чуть расходятся, как в настоящей оптике
  vec3 c=(sc+texture2D(uBloom,vUv).rgb*uBloomK+texture2D(uHaze,vUv).rgb*uHazeK)*uGain*uExpo;                          // uHaze — очень широкий ореол: свет образа ложится на фон вокруг
  // вода: всё, что выше линии воды, отражается под ней — вытянуто, с рябью, тем бледнее, чем ближе к зрителю
  if(uWater>.003&&vUv.y<uHor+.002){ float d=max(uHor-vUv.y,0.), z=1./(d*3.2+.05), x=(vUv.x-.5)*uAspect*z, T=uTime;
    float n1=sin(z*9.+T*1.1+x*1.3)+.7*sin(z*17.-T*1.7-x*2.9)+.5*sin(z*31.+T*2.3+x*5.1), n2=sin(x*3.1+z*5.-T*.9)+.6*sin(x*7.3-z*11.+T*1.4);
    float am=.0016+.016*smoothstep(0.,.34,d); vec2 q=vec2(vUv.x+n1*am*.55,uHor+d*.92+n2*am*.9); vec3 r=vec3(0.);
    for(int i=0;i<4;i++){ float f=float(i)-1.5; vec2 u=q+vec2(f*am*.35,f*am*.9); if(u.y<1.) r+=texture2D(uScene,u).rgb*.2+texture2D(uBloom,u).rgb*(.16+uBloomK*.25); }
    vec3 hz=texture2D(uHaze,vec2(vUv.x,min(.96,uHor+d*.92))).rgb;                                     // общий свет образа на воде
    float gl=pow(max(0.,.5+.27*(n1*.6+n2*.5)),5.), edge=exp(-d*d*9000.);
    r=r*(.72*exp(-d*2.6))*(.72+.5*gl)+hz*(.9*gl+.5*edge)*exp(-d*2.);
    c=c*(1.-.55*uWater*smoothstep(0.,.012,d))+r*uWater*uGain*uExpo+vec3(.035,.055,.095)*uWater*(.45*gl+.5*edge)*exp(-d*3.); }
  vec2 fd=cc*vec2(uAspect,1.); c+=vec3(.75,.85,1.)*uFlash*(.004+.42*exp(-dot(fd,fd)*42.));                            // короткая вспышка в середине превращения
  c*=1.-.34*uFx*pow(r2,1.25);                                                                                          // края кадра чуть темнее — взгляд держится в центре
  float l=max(c.r,max(c.g,c.b)); vec3 t=1.-exp(-c);                      // плавное насыщение вместо обрезки
  if(l>1e-4){ vec3 hue=c/l; t=mix(t,hue*(1.-exp(-l)),.8); }            // держим цвет: яркое остаётся цветным, а не белым
  float n=hash(gl_FragCoord.xy+fract(uTime)*61.); t+=(n-.5)*(1.6/255.+.03*uFx*min(1.,l*3.)*(1.-.6*min(1.,l)));       // зерно убирает «ступеньки» в плавном свечении
  gl_FragColor=vec4(max(t,0.),1.); }`;
const ATTRS=[['aFrom',3],['aTo',3],['aFromCol',3],['aToCol',3],['aPivot',3],['aAxis',3],['aMot',4],['aRnd',4],['aGrp',4],['aGdir',3],['aNrm',3],['aSzF',1],['aSzT',1]];

function autoCount(){
  if(typeof matchMedia==='undefined') return 100000;
  if(matchMedia('(max-width:700px)').matches || (navigator.hardwareConcurrency||8)<=4) return 70000;
  return (navigator.hardwareConcurrency||8)>=12 ? 220000 : 160000;   // сильная машина — больше частиц, образ плотнее
}

/* Сцена на одном <canvas>. opts: count, fps (ограничить частоту кадров, например 30), morphSec, autoRotate (скорость, 0 — стоять), interactive, zoom (false — не масштабировать колесом), touch (false — частицы не реагируют на указатель), glow (сила свечения, 1 — обычная, 0 — без него), onShow(spec) */
class Stage {
  constructor(canvas, opts){
    opts=opts||{};
    this.canvas=canvas; this.count=Math.max(2000,Math.min(400000,opts.count|0||autoCount()));
    this.morphSec=opts.morphSec||2.8; this.autoRotate=opts.autoRotate==null?1:+opts.autoRotate;
    this.bg=opts.bg||[0,0,0]; this.onShow=opts.onShow||null; this.post=opts.post||'auto'; this.hq=!!opts.hq; if(this.hq){ this.baseCount=this.count; this.count=Math.min(320000,Math.round(this.count*1.5)); } this.glow=opts.glow==null?1:+opts.glow; this.fx=opts.fx==null?0:Math.max(0,Math.min(1,+opts.fx)); this.fxNow=this.fx; this.reflect=opts.reflect?1:0; this.water=this.reflect; this.floor=-1; this.floorTarget=-1; this.fps=+opts.fps||0; this.paused=false; this._seen=true;
    this.yaw=.5; this.pitch=.3; this.cur=null; this.current=null; this.queued=null; this.morphStart=-1e9;
    this.zoom=1; this.zoomTarget=1; this.level=0; this.levelTarget=0; this.touch=0; this.touchTarget=0; this.mouse=[0,0]; this.curSec=this.morphSec; this.swirl=1; this.fine=0; this.fineTarget=0; this.holo=0; this.holoTarget=0; this.boil=0; this.boilTarget=0; this.tintNow=[1,1,1]; this.tintTarget=[1,1,1]; this.agit=0; this.agitTarget=0; this.seed=1; this.keep={}; this.dead=false; this._idle=null; this._drag=false;
    this.t0=performance.now();
    this.gl=canvas.getContext('webgl',{antialias:false,alpha:false,powerPreference:'high-performance'});
    if(!this.gl) throw new Error('Браузер не поддерживает WebGL');
    this._init();
    canvas.addEventListener('webglcontextlost',e=>{ e.preventDefault(); this.lost=true; });
    canvas.addEventListener('webglcontextrestored',()=>{ this.lost=false; this._init(); for(const n in this.keep) this._put(n,this.keep[n]); });
    if(opts.interactive!==false){
      const pts=new Map(); let pinch=0; const zoomOn=opts.zoom!==false;
      if(opts.touch!==false){
        // Разлёт только от ДВИЖЕНИЯ указателя: остановился — частицы вернулись; пока образ вертят, разлёта нет
        const at=e=>{ const r=canvas.getBoundingClientRect(), m=[(e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2];
          const sp=Math.hypot(m[0]-this.mouse[0],m[1]-this.mouse[1]); this.mouse=m;
          if(!this._drag&&e.pointerType==='mouse') this.touchTarget=Math.min(1,this.touchTarget+sp*10); };
        canvas.addEventListener('pointermove',at);
        canvas.addEventListener('pointerleave',()=>{ this.touchTarget=0; });
      }
      const span=()=>{ const v=[...pts.values()]; return Math.hypot(v[0].x-v[1].x,v[0].y-v[1].y); };
      canvas.addEventListener('pointerdown',e=>{ pts.set(e.pointerId,{x:e.clientX,y:e.clientY}); this._drag=true; this._pitchGoal=null; if(pts.size===2) pinch=span(); try{canvas.setPointerCapture(e.pointerId);}catch(_){} });
      canvas.addEventListener('pointermove',e=>{ const p=pts.get(e.pointerId); if(!p) return; const dx=e.clientX-p.x, dy=e.clientY-p.y; p.x=e.clientX; p.y=e.clientY;
        if(pts.size>=2){ if(zoomOn&&pinch>0){ const d=span(); this.setZoom(this.zoomTarget*d/pinch); pinch=d; } return; }   // два пальца — масштаб
        this.yaw+=dx*.006; this.pitch=Math.max(-1.2,Math.min(1.2,this.pitch+dy*.005)); });
      const up=e=>{ pts.delete(e.pointerId); pinch=0; this._drag=pts.size>0; }; canvas.addEventListener('pointerup',up); canvas.addEventListener('pointercancel',up);
      if(zoomOn){
        canvas.addEventListener('wheel',e=>{ e.preventDefault(); this.setZoom(this.zoomTarget*Math.exp(-e.deltaY*(e.deltaMode===1?.05:.0015))); },{passive:false});
        canvas.addEventListener('dblclick',()=>this.setZoom(1));
      }
    }
    // Экономия: сцена, ушедшая с экрана (прокрутили, свернули), не рисуется вовсе
    if(typeof IntersectionObserver!=='undefined'){ this._io=new IntersectionObserver(es=>{ this._seen=es[es.length-1].isIntersecting; }); this._io.observe(canvas); }
    this._loop=()=>this._frame(); this._raf=requestAnimationFrame(this._loop);
  }
  now(){ return (performance.now()-this.t0)/1000; }
  _init(){
    const gl=this.gl, sh=(type,src)=>{ const s=gl.createShader(type); gl.shaderSource(s,src); gl.compileShader(s);
      if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const nA=gl.getParameter(gl.MAX_VERTEX_ATTRIBS); this.groupsOn=nA>=13; this.hqCan=nA>=11;      // всего атрибутов 13, без движения групп — 11; почти везде их 16. Меньше 11 — без прорисовки
    if(!this.hqCan) this.hq=false;
    const prog=gl.createProgram(); gl.attachShader(prog,sh(gl.VERTEX_SHADER,(this.groupsOn?'#define GROUPS\n':'')+(this.hqCan?VS:VS.replace(',aNrm;',';').replace(' attribute float aSzF,aSzT;','\nconst vec3 aNrm=vec3(0.); const float aSzF=0.,aSzT=0.;')))); gl.attachShader(prog,sh(gl.FRAGMENT_SHADER,FS)); gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog); this.prog=prog; this.loc={}; this.buf={};
    for(const n of ['uT','uTime','uAgit','uYaw','uPitch','uDist','uAspect','uPx','uZoom','uSwirl','uLevel','uTouch','uFine','uTrans','uHolo','uBoil','uFx','uLift','uMouse','uTint','uAcc','uFig']) this.loc[n]=gl.getUniformLocation(prog,n);
    this.loc.uBand=gl.getUniformLocation(prog,'uBand'); this.bandT=new Float32Array(8);
    for(const [n,size] of ATTRS){ const l=gl.getAttribLocation(prog,n); this.buf[n]={b:gl.createBuffer(),l,size};
      gl.bindBuffer(gl.ARRAY_BUFFER,this.buf[n].b); if(l>=0){ gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l,size,gl.FLOAT,false,0,0); } }
    const r=new Float32Array(this.count*4), g=mulberry(7); for(let i=0;i<r.length;i++) r[i]=g(); this._put('aRnd',r);
    gl.disable(gl.DEPTH_TEST); gl.blendFunc(gl.ONE,gl.ONE); gl.clearColor(0,0,0,1);
    // программы обработки кадра
    const mk=(fs)=>{ const p=gl.createProgram(); gl.attachShader(p,sh(gl.VERTEX_SHADER,VSQ)); gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs)); gl.bindAttribLocation(p,0,'aP'); gl.linkProgram(p);
      if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); return p; };
    this.pBlur=mk(FSBLUR); this.pMix=mk(FSMIX); this.quad=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,this.quad); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
    this.uB={tex:gl.getUniformLocation(this.pBlur,'uTex'),dir:gl.getUniformLocation(this.pBlur,'uDir')};
    this.uM={}; for(const n of ['uScene','uBloom','uHaze','uGain','uBloomK','uExpo','uHazeK','uFx','uFlash','uTime','uAspect','uWater','uHor']) this.uM[n]=gl.getUniformLocation(this.pMix,n);
    // свет копим в «широком» буфере (half-float), если видеокарта умеет; иначе — в обычном, с запасом по яркости
    const hf=gl.getExtension('OES_texture_half_float'), hfl=gl.getExtension('OES_texture_half_float_linear'); gl.getExtension('EXT_color_buffer_half_float');
    this.texType=(hf&&hfl&&this.post!=='rgba8')?hf.HALF_FLOAT_OES:gl.UNSIGNED_BYTE; this.rt=null;
    if(this.texType!==gl.UNSIGNED_BYTE){ const t=this._target(4,4); if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) this.texType=gl.UNSIGNED_BYTE; gl.deleteTexture(t.tex); gl.deleteFramebuffer(t.fb); }
    this.acc=this.texType===gl.UNSIGNED_BYTE?.3:1; gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    this.canvas.width=0; // заставит пересчитать размер и viewport в ближайшем кадре
  }
  _target(w,h){ const gl=this.gl, tex=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,tex);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,w,h,0,gl.RGBA,this.texType,null);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    const fb=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,fb); gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0); return {tex,fb,w,h}; }
  _targets(W,H){ const gl=this.gl; if(this.rt&&this.rt.W===W&&this.rt.H===H) return this.rt;
    if(this.rt) for(const k of ['scene','a','b','c','d']){ gl.deleteTexture(this.rt[k].tex); gl.deleteFramebuffer(this.rt[k].fb); }
    const w2=Math.max(2,W>>1), h2=Math.max(2,H>>1), w8=Math.max(2,W>>3), h8=Math.max(2,H>>3); return this.rt={W,H,scene:this._target(W,H),a:this._target(w2,h2),b:this._target(w2,h2),c:this._target(w8,h8),d:this._target(w8,h8)}; }
  _put(n,arr){ const gl=this.gl; this.keep[n]=arr; if(this.buf[n].l<0) return; gl.bindBuffer(gl.ARRAY_BUFFER,this.buf[n].b); gl.bufferData(gl.ARRAY_BUFFER,arr,gl.DYNAMIC_DRAW); }
  _leaving(shape){ // цвета уходящего образа: обратная сторона уже приглушена — иначе в первый миг ухода тело вспыхивает
    if(!shape.fig&&!shape.asz) return shape.col; const out=new Float32Array(shape.col), {axs,mot,nrm,asz}=shape, cy=Math.cos(this.yaw), sy=Math.sin(this.yaw), cp=Math.cos(this.pitch), sp=Math.sin(this.pitch);
    const ss=(a,b,v)=>{ v=Math.max(0,Math.min(1,(v-a)/(b-a))); return v*v*(3-2*v); }, mixf=(a,b,k)=>a+(b-a)*k;
    for(let i=0,j=0;i<out.length;i+=3,j+=4){ let k=1;
      if(mot[j]>11.5){ const nz=-sp*axs[i+1]+cp*(-sy*axs[i]+cy*axs[i+2]); k=ss(-.12,.12,nz)*(mot[j+1]+2.6*Math.pow(Math.max(0,1-Math.abs(nz)),2.2)*mot[j+2]); }
      else if(asz&&asz[i/3]>1e-6){ const an=Math.hypot(nrm[i],nrm[i+1],nrm[i+2]); if(an<.02) continue;      // «прорисовка»: тот же свет по краю, что в шейдере (shade)
        const nz=(-sp*nrm[i+1]+cp*(-sy*nrm[i]+cy*nrm[i+2]))/an, solid=an>=.35?1:0; k=mixf(1-.96*an*solid,1,ss(-.3,.25,nz))+mixf(3.2,1.1,solid)*an*Math.pow(Math.max(0,1-Math.abs(nz)),3); }
      else continue;
      out[i]*=k; out[i+1]*=k; out[i+2]*=k; }
    return out; }
  _settled(shape,time){ // где частицы сейчас (с учётом движения деталей) — отсюда начнётся следующее перетекание
    const out=new Float32Array(shape.to), {to,piv,axs,mot,grp,gdir}=shape, g=this.groupsOn;
    for(let i=0,j=0;i<out.length;i+=3,j+=4){
      if(mot[j]>=.5) motionAt(out,i,to[i],to[i+1],to[i+2],piv[i],piv[i+1],piv[i+2],axs[i],axs[i+1],axs[i+2],mot[j],mot[j+1],mot[j+2],mot[j+3],time);
      if(shape.fig) figAt(out,i,shape.fig,time);
      if(g&&grp[j]>=.5) gmoveAt(out,i,grp[j],grp[j+1],grp[j+2],grp[j+3],gdir[i],gdir[i+1],gdir[i+2],time); }
    return out;
  }
  /* Подписи текущей сцены в точках экрана: [{text, x, y, show}] (x, y — относительно холста; show — 0…1, проявляется после сборки сцены) */
  labelPoints(){
    if(!this.labels||!this.labels.length) return [];
    const W=this.canvas.clientWidth||1, H=this.canvas.clientHeight||1, aspect=W/H, dist=3.35*Math.max(1,.8/aspect), cy=Math.cos(this.yaw), sy=Math.sin(this.yaw), cp=Math.cos(this.pitch), sp=Math.sin(this.pitch);
    const show=Math.max(0,Math.min(1,(this.now()-this.labelsAt-this.curSec*.75)/.8));
    return this.labels.map(l=>{ let x=cy*l.x+sy*l.z, z=-sy*l.x+cy*l.z, y=cp*l.y+sp*z; z=-sp*l.y+cp*z; const w=dist-z;
      return {text:l.text, x:(x*2.75*this.zoom*(1-.2*this.water)/aspect/w*.5+.5)*W, y:(1-(y*2.75*this.zoom*(1-.2*this.water)/w*.5+.5+.15*this.water))*H, show:w>.3?show:0}; });
  }
  /* Атмосфера (отражение, глубина резкости, дымка, ореол, виньетка, зерно): 1 — включена, 0 — выключена, можно промежуточное. */
  setFx(v){ this.fx=Math.max(0,Math.min(1,+v||0)); }
  /* Тонкая прорисовка: true — образы собираются мельче и чётче (линии по форме, шерсть, перо, чешуя, тень с обратной стороны), но строятся дольше. */
  setQuality(on){ on=!!on; if(this.hq===on) return; this.hq=on; const base=this.baseCount||(this.baseCount=this.count), n=on?Math.min(320000,Math.round(base*1.5)):base, sp=this.current;
    if(n!==this.count){ this.count=n; const r=new Float32Array(n*4), g=mulberry(7); for(let i=0;i<r.length;i++) r[i]=g(); this._put('aRnd',r); this.cur=null; }
    this.queued=null; if(sp){ this.morphStart=-1e9; this.show(sp,{silent:true,transition:'soft'}); this.morphStart=this.now()-this.curSec; } }
  /* Вода под образом: он отражается в ней с рябью. Работает с любым образом — фигурой, фото, карандашом. true — включить. */
  setReflect(on){ this.reflect=on?1:0; }
  /* Показать форму: частицы перетекут из текущего образа в новый.
     opts.soft — короткий спокойный переход без вихря (для образа, который достраивается по деталям);
     opts.transition — 'swirl' (вихрь, по умолчанию) | 'soft' | 'burst' (разлёт) | 'rise' (снизу вверх) | 'sweep' (слева направо) |
     'scan' (луч развёртки собирает образ снизу вверх, как голограмму). Поле spec.holo: 1 — вид голограммы (бегущие строки, мерцание). */
  show(spec,opts){
    if(this.dead||!spec) return;
    const TR={swirl:0,soft:1,burst:2,rise:3,sweep:4,scan:5,layers:6,draw:7,pose:8};
    const t=this.now(), tr=(opts&&TR[opts.transition])||0, soft=!!(opts&&opts.soft)||tr===1;
    if(this.cur && t-this.morphStart<this.curSec*.9){ this.queued=[spec,opts]; return; }
    if(this.slow) this.hq=false;
    const next=buildShape(spec,this.count,this.seed++,this.hq);
    if(this.cur){ this._put('aFrom',this._settled(this.cur,t)); this._put('aFromCol',this._leaving(this.cur)); this._put('aSzF',this.cur.asz||new Float32Array(this.count)); }
    else { const st=buildShape({parts:[{type:'cloud',r:1.4}],color:'#3b3a78'},this.count,99); this._put('aFrom',st.to); this._put('aFromCol',st.col); this._put('aSzF',new Float32Array(this.count)); }
    this._put('aSzT',next.asz||new Float32Array(this.count)); this._put('aTo',next.to); this._put('aToCol',next.col); this._put('aPivot',next.piv); this._put('aAxis',next.axs); this._put('aNrm',next.nrm||new Float32Array(this.count*3)); this._put('aMot',next.mot); this._put('aGrp',next.grp); this._put('aGdir',next.gdir);
    this.cur=next; this.current=spec; this.morphStart=t; this.trans=tr>1?tr:0;
    this.curSec=(opts&&opts.sec)||(soft?1.3:tr===5?4.2:tr===6?3.8:tr===7?6:tr===8?.6:tr===3||tr===4?this.morphSec*1.15:this.morphSec); this.swirl=soft?.18:tr>=7?0:tr>1?.12:1; this.fineTarget=next.fine?1:0;
    this.holoTarget=Math.max(0,Math.min(1,+spec.holo||0)); this.boilTarget=Math.max(0,Math.min(3,+spec.boil||0));
    { const z=Math.max(.35,Math.min(3,+spec.zoom||1)); if(z!==(this.specZoom||1)||z!==1) this.zoomTarget=z; this.specZoom=z; }     // zoom — образ сам просит показать себя крупнее (карандашные кадры)   // boil — «живая линия» рисунка от руки
    this.labels=next.labels||[]; this.labelsAt=this.now();          // подписи под объектами сцены (их рисует страница, см. Morph.Labels)
    this.sway=!!spec.flat||(Array.isArray(spec.parts)&&spec.parts.some(p=>p&&(p.type==='text'||p.type==='image'))); // надпись, фото и векторную картинку не крутим, а покачиваем
    this.swayAmp=+spec.swayAmp||(spec.cut?.8:next.fine?.24:.4);
    this.floorTarget=Number.isFinite(next.floor)?Math.max(-1.25,Math.min(.2,next.floor)):-1;
    this._yawGoal=Number.isFinite(spec.yaw)?spec.yaw:null; this._pitchGoal=this.sway&&next.fine?.08:null;                // снимок и фигуру ставим прямо перед зрителем (пока человек сам не повернёт)                    // фигуру с объёмом можно поворачивать сильнее, плоский снимок — чуть-чуть
    if(this.onShow&&!(opts&&opts.silent)) try{ this.onShow(spec); }catch(e){}
  }
  /* Камера для фильма: {yaw, pitch, zoom, spin (рад/с), push (доля зума в секунду)}. null — вернуть обычное вращение. */
  camera(c){ if(!c){ this.camT=null; this.zoomTarget=this.specZoom||1; return; }
    this.yaw=((this.yaw+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI;       // чтобы не «разматывать» накопленные обороты
    this.camT={yaw:num(c.yaw,.3,-3.2,3.2),pitch:num(c.pitch,.22,-1.2,1.2),zoom:num(c.zoom,1,.4,4),spin:num(c.spin,0,-1,1),push:num(c.push,0,-.2,.2)}; }
  /* Настроение сцены: общий оттенок света [r,g,b] (1,1,1 — без оттенка). Меняется плавно. */
  tint(c){ this.tintTarget=Array.isArray(c)&&c.length>=3?[+c[0]||0,+c[1]||0,+c[2]||0]:[1,1,1]; }
  /* Громкость 0…1: облако пульсирует в такт голосу */
  setLevel(v){ this.levelTarget=Math.max(0,Math.min(1,+v||0)); }
  /* полосы спектра 0…1 (8 шт., от баса к верхам) — для деталей с motion eq; null — всё в ноль */
  setBands(a){ for(let k=0;k<8;k++) this.bandT[k]=Math.max(0,Math.min(1.2,+(a&&a[k])||0)); }
  /* Снимок образа с привычного ракурса: data-URL JPEG. Нужен, чтобы показать образ модели. */
  snapshot(maxPx){
    const keep=[this.yaw,this.pitch,this.zoom,this.level,this.touch,this.agit];
    this.yaw=.45; this.pitch=.28; this.zoom=1; this.level=0; this.touch=0; this.agit=0; this._draw(true);
    const c=this.canvas, k=Math.min(1,(maxPx||512)/Math.max(c.width,c.height)), o=document.createElement('canvas');
    o.width=Math.max(1,Math.round(c.width*k)); o.height=Math.max(1,Math.round(c.height*k));
    const g=o.getContext('2d'); g.fillStyle='#000'; g.fillRect(0,0,o.width,o.height); g.drawImage(c,0,0,o.width,o.height);
    [this.yaw,this.pitch,this.zoom,this.level,this.touch,this.agit]=keep; this._draw(true);
    return o.toDataURL('image/jpeg',.85);
  }
  /* Масштаб: 1 — образ целиком; колесо мыши, два пальца, двойной щелчок — сброс */
  setZoom(z){ this.zoomTarget=Math.max(.35,Math.min(6,+z||1)); }
  /* «Модель думает»: часть частиц уходит из образа в текучие фигуры и возвращается, когда ответ готов */
  thinking(on){ this.agitTarget=on?1:0; }
  /* Короткий толчок (например, на каждую порцию текста от модели): облако вздрагивает и успокаивается */
  kick(v){ this.level=Math.max(this.level,Math.min(1,v==null?.4:+v)); }
  /* Режим ожидания: по кругу показывает список форм */
  idle(list,sec){ this.stopIdle(); if(!list||!list.length) return; let i=0;
    const step=()=>{ this.show(list[i%list.length]); i++; }; step(); this._idle=setInterval(step,Math.max(4,sec||9)*1000); }
  stopIdle(){ if(this._idle){ clearInterval(this._idle); this._idle=null; } }
  /* Пауза и продолжение: на паузе сцена не тратит ни процессор, ни видеокарту (картинка замирает) */
  pause(){ this.paused=true; }
  resume(){ this.paused=false; }
  /* Сколько памяти занято, МБ: {arrays — данные частиц (в памяти и на видеокарте), buffers — буферы кадра} */
  memory(){ const per=ATTRS.reduce((a,x)=>a+x[1],0)*4, rt=this.rt, px=rt?(rt.W*rt.H+2*rt.a.w*rt.a.h):0, bpp=this.texType===this.gl.UNSIGNED_BYTE?4:8;
    return { particles:this.count, arrays:+(this.count*per*2/1048576).toFixed(1), buffers:+(px*bpp/1048576).toFixed(1) }; }
  destroy(){ this.dead=true; this.stopIdle(); cancelAnimationFrame(this._raf); if(this._io) this._io.disconnect();
    const e=this.gl.getExtension('WEBGL_lose_context'); if(e) e.loseContext(); }
  _frame(){
    if(this.dead) return; this._raf=requestAnimationFrame(this._loop); if(this.lost||this.paused||!this._seen) return;
    const t=this.now();
    if(this.hq&&!this.slow){ const r=performance.now(), q=r-(this._pr||r); this._pr=r; if(q>0&&q<400){ (this._ft=this._ft||[]).push(q); if(this._ft.length>=40){ const m=this._ft.sort((x,y)=>x-y)[20]; this._ft=[];      // видеокарта не тянет — дальше без прорисовки
      if(m>42){ this.slow=true; if(this.onSlow) try{ this.onSlow(); }catch(e){} } } } }
    if(this.fps>0){ if(t-(this._ld||0)<1/this.fps-.004) return; this._ld=t; }      // ограничение частоты кадров: меньше нагрев и расход батареи
    if(this.queued && t-this.morphStart>=this.curSec*.9){ const q=this.queued; this.queued=null; this.show(q[0],q[1]); }
    this.agit+=(this.agitTarget-this.agit)*(this.agitTarget>this.agit?.025:.06);   // «мысль» нарастает плавно, отпускает быстрее
    this.level+=(this.levelTarget-this.level)*(this.levelTarget>this.level?.5:.12);   // быстро вверх, плавно вниз
    if(this._drag) this.touchTarget=0; else this.touchTarget*=.95;                 // разлёт сам гаснет меньше чем за секунду
    for(let k=0;k<8;k++){ const d=this.bandT[k]-BANDS[k]; BANDS[k]+=d*(d>0?.55:.14); }   // полосы: удар — сразу, спад — плавно
    this.touch+=(this.touchTarget-this.touch)*(this.touchTarget>this.touch?.3:.07);  // разлетаются быстро, собираются плавно
    this.zoom+=(this.zoomTarget-this.zoom)*.18; this.fine+=(this.fineTarget-this.fine)*.04; this.holo+=(this.holoTarget-this.holo)*.05; this.boil+=(this.boilTarget-this.boil)*.05; this.fxNow+=(this.fx-this.fxNow)*.08; this.water+=(this.reflect-this.water)*.06; this.floor+=(this.floorTarget-this.floor)*.06; for(let k=0;k<3;k++) this.tintNow[k]+=(this.tintTarget[k]-this.tintNow[k])*.03;
    const dt=Math.min(.1,Math.max(0,t-(this._lt||t))); this._lt=t;
    if(this.camT&&!this._drag){ const c=this.camT; c.yaw+=c.spin*dt; c.zoom=Math.max(.4,Math.min(4,c.zoom*(1+c.push*dt)));
      this.yaw+=(c.yaw-this.yaw)*.03; this.pitch+=(c.pitch-this.pitch)*.03; this.zoomTarget=c.zoom; }
    else if(this.camT){ this.camT.yaw=this.yaw; this.camT.pitch=this.pitch; }      // человек вертит сам — камера запоминает, где он остановился
    if(this._yawGoal!=null){ if(this._drag||this.camT) this._yawGoal=null; else { const tau=2*Math.PI; let d=(this._yawGoal-this.yaw)%tau; if(d>Math.PI) d-=tau; if(d<-Math.PI) d+=tau; this.yaw+=d*.05; this.pitch+=(.1-this.pitch)*.05; if(Math.abs(d)<.02) this._yawGoal=null; } }      // фигура сама просит, с какой стороны на неё сначала посмотреть
    if(this._pitchGoal!=null&&!this._drag&&!this.camT) this.pitch+=(this._pitchGoal-this.pitch)*.04;
    if(this.camT){} else if(!this._drag){ if(this.sway&&this.autoRotate){ const y=((this.yaw+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI; this.yaw=y+(Math.sin(t*.45)*(this.swayAmp||.4)-y)*.03; } else this.yaw+=.0022*this.autoRotate; }
    this._draw(false);
  }
  _draw(still){
    const gl=this.gl, c=this.canvas, d0=window.devicePixelRatio||1, dpr=d0<1.5?1.5:Math.min(d0,2);   // на обычных экранах рисуем с запасом в полтора раза — точки мельче и чётче
    const W=Math.max(1,Math.round(c.clientWidth*dpr)), H=Math.max(1,Math.round(c.clientHeight*dpr));
    if(c.width!==W||c.height!==H){ c.width=W; c.height=H; }
    const t=this.now(), aspect=W/H, L=this.loc, rt=this._targets(W,H);
    gl.bindFramebuffer(gl.FRAMEBUFFER,rt.scene.fb); gl.viewport(0,0,W,H); gl.useProgram(this.prog); gl.enable(gl.BLEND);
    for(const [n] of ATTRS){ const b=this.buf[n]; if(b.l<0) continue; gl.bindBuffer(gl.ARRAY_BUFFER,b.b); gl.vertexAttribPointer(b.l,b.size,gl.FLOAT,false,0,0); }
    gl.uniform1f(L.uAcc,this.acc*Math.pow(150000/this.count,.75));     // больше частиц — каждая чуть тусклее: яркость образа не зависит от их числа
    gl.uniform1f(L.uT,still?1:Math.min(1,(t-this.morphStart)/this.curSec)); gl.uniform1f(L.uTime,t); gl.uniform1f(L.uAgit,this.agit);
    gl.uniform1f(L.uYaw,this.yaw); gl.uniform1f(L.uPitch,this.pitch); gl.uniform1f(L.uDist,3.35*Math.max(1,.8/aspect));
    gl.uniform1f(L.uFig,this.cur&&this.cur.fig||0); if(L.uBand) gl.uniform1fv(L.uBand,BANDS);
    gl.uniform1f(L.uAspect,aspect); gl.uniform1f(L.uPx,H*.0125); gl.uniform1f(L.uZoom,this.zoom*(1-.2*this.water));
    gl.uniform1f(L.uSwirl,this.swirl); gl.uniform1f(L.uLevel,this.level); gl.uniform1f(L.uTouch,this.touch); gl.uniform1f(L.uFine,this.fine); gl.uniform1f(L.uTrans,this.trans||0); gl.uniform1f(L.uHolo,this.holo); gl.uniform1f(L.uBoil,this.boil); gl.uniform3f(L.uTint,this.tintNow[0],this.tintNow[1],this.tintNow[2]); gl.uniform2f(L.uMouse,this.mouse[0],this.mouse[1]);
    const Z=this.zoom*(1-.2*this.water), lift=.3*this.water; gl.uniform1f(L.uFx,this.fxNow); gl.uniform1f(L.uLift,lift);       // с водой образ чуть меньше и выше: отражению нужно место над кнопками
    gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.POINTS,0,this.count);
    // свечение: уменьшаем кадр и размываем в два захода (узко и широко)
    gl.disable(gl.BLEND); gl.bindBuffer(gl.ARRAY_BUFFER,this.quad); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
    gl.useProgram(this.pBlur); gl.uniform1i(this.uB.tex,0); gl.activeTexture(gl.TEXTURE0); gl.viewport(0,0,rt.a.w,rt.a.h);
    const pass=(src,dst,dx,dy)=>{ gl.bindFramebuffer(gl.FRAMEBUFFER,dst.fb); gl.bindTexture(gl.TEXTURE_2D,src.tex); gl.uniform2f(this.uB.dir,dx,dy); gl.drawArrays(gl.TRIANGLE_STRIP,0,4); };
    pass(rt.scene,rt.a,1/rt.a.w,0); pass(rt.a,rt.b,0,1/rt.a.h); pass(rt.b,rt.a,2.6/rt.a.w,0); pass(rt.a,rt.b,0,2.6/rt.a.h);
    if(this.fxNow>.003||this.water>.003){ gl.viewport(0,0,rt.c.w,rt.c.h); pass(rt.b,rt.c,1.2/rt.c.w,0); pass(rt.c,rt.d,0,1.2/rt.c.h); pass(rt.d,rt.c,3/rt.c.w,0); pass(rt.c,rt.d,0,3/rt.c.h); }      // широкий ореол: тот же свет, размытый на пол-экрана
    // сведение на экран
    gl.bindFramebuffer(gl.FRAMEBUFFER,null); gl.viewport(0,0,W,H); gl.useProgram(this.pMix);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D,rt.d.tex); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,rt.b.tex); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D,rt.scene.tex);
    { const u=Math.max(0,Math.min(1,(t-this.morphStart)/this.curSec)), tr=this.trans||0;
      gl.uniform1f(this.uM.uFlash,still||this.fine>.3||(tr!==0&&tr!==2)?0:Math.pow(Math.sin(Math.PI*u),6)*.2*this.fxNow); }
    { const dist=3.35*Math.max(1,.8/aspect), y=this.floor-.035; gl.uniform1f(this.uM.uWater,this.water); gl.uniform1f(this.uM.uHor,.5+.5*(y*Math.cos(this.pitch)*2.75*Z/dist+lift)); }
    gl.uniform1i(this.uM.uHaze,2); gl.uniform1f(this.uM.uHazeK,this.glow*.3*this.fxNow*(1-.75*this.fine)); gl.uniform1f(this.uM.uFx,this.fxNow); gl.uniform1f(this.uM.uTime,t); gl.uniform1f(this.uM.uAspect,aspect);
    gl.uniform1i(this.uM.uScene,0); gl.uniform1i(this.uM.uBloom,1); gl.uniform1f(this.uM.uGain,1/this.acc);
    gl.uniform1f(this.uM.uBloomK,this.glow*(.26-.12*this.fine)); gl.uniform1f(this.uM.uExpo,.95*(1+2.3*this.fine));       // фото состоит из мелких редких точек — ему нужно больше света
    gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
  }
}

const api={ Stage, buildShape, fromImage, fromModel, Voice, PRESETS, PRIMS, figs:2, version:'6.5' };
if(typeof module!=='undefined'&&module.exports) module.exports=api; else root.Morph=api;
})(typeof window!=='undefined'?window:globalThis);
