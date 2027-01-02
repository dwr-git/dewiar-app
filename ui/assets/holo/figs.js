/* figs.js — фигуры «Лира показывает» ручной работы (1.5.10; владелец 02.01.2027: «Очень красиво!»): тело со светящейся кромкой,
   тонкие линии и пыль вместо сетки из примитивов. Всё считается здесь, картинок нет. Движение целиком — figAt / fig() в morph-core.js.
   Новая фигура — рядом с прежней на одном снимке и только с согласия владельца. Нет этого файла — показ берёт прежние из lib.js. */
(function(){
const TAU=Math.PI*2, R=Math.random, g=()=>(R()+R()+R()+R()-2)*.87, mix=(a,b,k)=>a+(b-a)*k, mc=(a,b,k)=>[0,1,2].map(i=>mix(a[i],b[i],Math.max(0,Math.min(1,k))));
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255), sm=(a,b,x)=>{x=Math.max(0,Math.min(1,(x-a)/(b-a)));return x*x*(3-2*x)};
const cr=(P,t)=>{const n=P.length-1,f=Math.min(n-1e-6,Math.max(0,t*n)),i=Math.floor(f),u=f-i,p=k=>P[Math.max(0,Math.min(n,k))];const a=p(i-1),b=p(i),c=p(i+1),d=p(i+2);
 const h=(a,b,c,d)=>.5*(2*b+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u*u*u);return Array.isArray(b)?b.map((_,k)=>h(a[k],b[k],c[k],d[k])):h(a,b,c,d)};
const tab=P=>{const T=new Float32Array(514);for(let i=0;i<514;i++)T[i]=cr(P,i/512);return t=>{const f=Math.max(0,Math.min(1,t))*512,i=f|0;return T[i]+(T[i+1]-T[i])*(f-i)}};   // профиль — таблицей: быстрее в разы
function bag(){const a=[];return{a,
 surf(p,n,c,base,rim){a.push({p,n,c,base,rim})}, pt(p,c){a.push({p,c})}}}
function pack(B,N,gain,size){ { const A=B.a,lo=[9,9,9],hi=[-9,-9,-9]; const Q=[0,1,2].map(j=>{const v=[];for(let i=0;i<A.length;i+=23)v.push(A[i].p[j]);v.sort((a,b)=>a-b);return[v[Math.floor(v.length*.004)],v[Math.floor(v.length*.996)]]}); const c=Q.map(q=>(q[0]+q[1])/2), e=Math.hypot(...Q.slice(0,2).map(q=>(q[1]-q[0])/2)), k=(size||1)*1.08/e; for(const q of A){ for(let j=0;j<3;j++) q.p[j]=(q.p[j]-c[j])*k; q.c=q.c.map(x=>x*(gain||2.2)); } } const to=new Float32Array(N*3),col=new Float32Array(N*3),piv=new Float32Array(N*3),axs=new Float32Array(N*3),mot=new Float32Array(N*4),grp=new Float32Array(N*4),gdir=new Float32Array(N*3);
 const A=B.a; for(let i=A.length-1;i>0;i--){const j=Math.floor(R()*(i+1));[A[i],A[j]]=[A[j],A[i]]} A.length=Math.min(A.length,N); A.sort((a,b)=>(a.p[0]*.8+a.p[1]*.5)-(b.p[0]*.8+b.p[1]*.5));
 for(let i=0;i<N;i++){const q=A[i%A.length], dup=i>=A.length; for(let j=0;j<3;j++){to[i*3+j]=q.p[j];col[i*3+j]=dup?0:q.c[j]; if(q.n)axs[i*3+j]=q.n[j]} if(q.n){mot[i*4]=12;mot[i*4+1]=q.base;mot[i*4+2]=q.rim} else axs[i*3+1]=1; }
 return {to,col,piv,axs,mot,grp,gdir,labels:[],fine:false}; }
const line=(B,P,n,c,j)=>{for(let i=0;i<n;i++){const t=R(),p=cr(P,t);B.pt([p[0]+g()*j,p[1]+g()*j,p[2]+g()*j],typeof c==='function'?c(t):c)}};
const mul=(c,k)=>c.map(x=>x*k);

function whale(N){ const B=bag(), K=N/80000, top=tab([.05,.2,.27,.31,.30,.245,.175,.115,.07,.045]), bot=tab([.07,.27,.37,.39,.34,.25,.165,.1,.06,.045]);
 const teal=hex('#4fd0e0'), deep=hex('#2f7fd6'), lil=hex('#b48cff'), pale=hex('#dff6ff');
 const cx=t=>.98-1.66*t, cy=t=>.02+.10*Math.sin(t*2.6)-.10*t+.20*Math.pow(t,3);
 const P=(t,f,o=0)=>{const a=top(t),b=bot(t),h=Math.sin(f)>0?a:b,w=(a+b)*.5*.92;return[cx(t),cy(t)+Math.sin(f)*(h+o),Math.cos(f)*(w+o)]};
 const nrm=(t,f)=>{const a=P(t,f),b=P(Math.min(1,t+.01),f),c=P(t,f+.02),u=[0,1,2].map(i=>b[i]-a[i]),v=[0,1,2].map(i=>c[i]-a[i]);let n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];const l=Math.hypot(...n)||1;n=n.map(x=>x/l);const o=[0,Math.sin(f),Math.cos(f)];return n[1]*o[1]+n[2]*o[2]<0?n.map(x=>-x):n};
 const colr=(t,f)=>{const s=Math.sin(f);let c=mc(deep,teal,.5+.5*s);c=mc(c,pale,sm(-.1,-.9,s)*.55*(1-t));return mc(c,lil,sm(.55,1,t))};
 for(let i=0;i<30000*K;i++){const t=Math.pow(R(),.9),f=R()*TAU;const sp=Math.sin(t*61+Math.sin(f*5)*2)*Math.sin(f*17+t*23);B.surf(P(t,f),nrm(t,f),mul(colr(t,f),.55+.5*Math.max(0,sp)),.34,1)}
 for(let q=0;q<15;q++){const f0=-.28-q*.166; for(const sd of[0,1])for(let i=0;i<330*K;i++){const t=.03+R()*(.5-.1*Math.abs(q-7)/7),f=sd?Math.PI-f0:f0;B.surf(P(t,f,.004),nrm(t,f),mul(mc(pale,teal,t*1.3),1.5),.75,.5)}}
 for(const sd of[0,1])for(let i=0;i<1500*K;i++){const u=R(),t=.0+u*.24,f0=.0-.62*Math.sin(u*1.9)+.12*u*u,f=sd?Math.PI-f0:f0;B.surf(P(t,f,.006),nrm(t,f),mul(pale,2),1.1,0)}
 for(let i=0;i<1500*K;i++){const t=.02+R()*.16,f=Math.PI/2+g()*.9;const q=Math.round(t*70)/70,h=Math.round(f*7)/7;B.surf(P(q,h,.006).map(x=>x+g()*.0035),nrm(q,h),mul(pale,1.7),1,.3)}
 for(const sd of[1,-1]){const t=.255,f=sd>0?-.30:Math.PI+.30,e=P(t,f,.008);for(let i=0;i<420*K;i++){const r=i%3?.022:.010*R(),a=R()*TAU;B.surf([e[0]+Math.cos(a)*r,e[1]+Math.sin(a)*r,e[2]],[0,0,sd],mul([1,1,1],1.9),1.2,0)}}
 const sheet=(n,pos,c,ribs)=>{const at=(u,v)=>pos(u,v);
  for(let i=0;i<n*K;i++){const k=R();let u=R(),v=R()*2-1,br=.42;if(k<.34){v=Math.round((v*.5+.5)*ribs)/ribs*2-1;br=1.05}else if(k<.5){v=v<0?-1:1;br=1.9}const p=at(u,v);B.pt([p[0]+g()*.0018,p[1]+g()*.0018,p[2]+g()*.0018],mul(c(u,v),br))}};
 for(const sd of[1,-1])sheet(6500,(u,v)=>{const w=.095*Math.sin(Math.PI*Math.pow(.12+u*.88,.62)),b=P(.36,sd>0?-.55:Math.PI+.55);return[b[0]-.42*u+v*w*1.05-.16*u*u,b[1]-.50*u+.12*u*u+v*w*.35,b[2]+sd*(.36*u-.10*u*u)]},(u)=>mc(teal,lil,u*.9),9);
 const E=P(1,Math.PI/2),e0=[E[0]+.03,E[1]-.02,0];
 for(const sd of[1,-1])sheet(5200,(u,v)=>{const w=.15*Math.sin(Math.PI*Math.pow(.1+.9*u,.55))+.015;const ww=.155*Math.sin(Math.PI*Math.pow(.16+.84*u,.7))+.01;return[e0[0]-.06-.02*u-.24*u*u-v*ww*.8,e0[1]+(sd>0?-.30*u+.10*u*u:.42*u-.08*u*u)+v*ww*.45,sd*.30*u]},(u)=>mc(hex('#8ea8ff'),lil,u+.25),11);
 sheet(1300,(u,v)=>{const t=.62+u*.1,b=P(t,Math.PI/2);return[b[0]-.05*(v*.5+.5)*2*u,b[1]+(v*.5+.5)*.085*Math.sin(Math.PI*u),0]},()=>teal,7);
 for(let i=0;i<4200*K;i++){const s=Math.pow(R(),1.4),t=R();const b=P(t,R()*TAU);B.pt([b[0]-s*.35*t+g()*.06,b[1]+g()*(.05+.16*s),b[2]+g()*.2],mul(mc(teal,lil,t),.5*(1-s*.6)))}
 const b0=P(.19,Math.PI/2);for(let i=0;i<1500*K;i++){const s=R(),w=.015+.15*s*s;B.pt([b0[0]-.05*s+g()*w,b0[1]+.02+.34*Math.sin(s*1.9),g()*w],mul(pale,1.1*(1-s*.75)))}
 return pack(B,N,2.5,.95)}

function jelly(N){const B=bag(),K=N/80000,vi=hex('#9a7bff'),cy=hex('#63d8ff'),pk=hex('#ff8fd0'),wh=hex('#f3ecff');
 const r=s=>.72*Math.pow(Math.sin(s*1.72),.8),y=s=>.95-.62*(1-Math.cos(s*1.45)), sc=(s,a)=>1+.035*sm(.7,1,s)*Math.cos(a*16);
 const P=(s,a)=>[Math.cos(a)*r(s)*sc(s,a),y(s)-.03*sm(.8,1,s)*Math.cos(a*16),Math.sin(a)*r(s)*sc(s,a)], n=(s,a)=>{const e=.01,d=Math.atan2(y(Math.max(0,s-e))-y(Math.min(1,s+e)),r(Math.min(1,s+e))-r(Math.max(0,s-e)));return[Math.cos(a)*Math.sin(d),Math.cos(d),Math.sin(a)*Math.sin(d)]};
 for(let i=0;i<24000*K;i++){const s=Math.sqrt(R()),a=R()*TAU;B.surf(P(s,a),n(s,a),mul(mc(cy,vi,s),.75),.22,1.15)}
 for(let q=0;q<32;q++){const a=q/32*TAU;for(let i=0;i<(q%2?150:300)*K;i++){const s=(q%2?.55:.16)+R()*(q%2?.45:.84);B.pt(P(s,a+g()*.004),mul(mc(cy,wh,s),.95))}}
 for(let i=0;i<3600*K;i++){const a=R()*TAU;B.pt(P(1,a).map(x=>x+g()*.003),mul(wh,1.3))} for(let i=0;i<1500*K;i++){const a=R()*TAU;B.pt(P(.9,a).map(x=>x+g()*.003),mul(vi,1.1))}
 for(let i=0;i<5200*K;i++){const a=R()*TAU,f=Math.acos(2*R()-1),w=1+.13*Math.cos(a*4),n=[Math.sin(f)*Math.cos(a),Math.cos(f),Math.sin(f)*Math.sin(a)];B.surf([n[0]*.3*w,.6+n[1]*.19,n[2]*.3*w],n,mul(mc(pk,wh,.3*R()),1.1),.35,1.2)}
 for(let q=0;q<5;q++){const a=q/5*TAU,ph=R()*6;for(let i=0;i<2600*K;i++){const t=Math.pow(R(),.8),e=R()<.45?(R()<.5?-1:1):R()*2-1,w=(.085*(1-t*.75))*(1+.35*Math.sin(t*46+ph+e*2)),c=.15+.07*Math.sin(t*5+ph),yy=.52-1.45*t,aa=a+.5*Math.sin(t*4+ph);
  B.pt([Math.cos(aa)*c+Math.cos(aa+1.57)*w*e,yy+.02*Math.sin(t*50+e*3),Math.sin(aa)*c+Math.sin(aa+1.57)*w*e],mul(mc(pk,vi,t),(Math.abs(e)>.98?1.5:.5)*(1-t*.55)))}}
 for(let q=0;q<26;q++){const a=q/26*TAU,ph=R()*6,l=1.1+R()*.65,PP=[];for(let k=0;k<9;k++){const s=k/8,rr=.7-.12*s+.05*Math.sin(ph+s*6);PP.push([Math.cos(a+.16*Math.sin(s*5+ph))*rr,.36-l*s,Math.sin(a+.16*Math.sin(s*5+ph))*rr])}line(B,PP,420*K,t=>mul(mc(cy,pk,t),1.15*(1-t*.8)),.0016)}
 for(let i=0;i<3500*K;i++){const a=R()*TAU,rr=.9*Math.sqrt(R());B.pt([Math.cos(a)*rr,.9-2*R(),Math.sin(a)*rr],mul(vi,.35))}
 for(const q of B.a){q.p=[q.p[0]*.92,q.p[1]*.92+.1,q.p[2]*.92]} return pack(B,N,2.2,.95)}

function butter(N){const B=bag(),K=N/80000,or=hex('#ff9a3c'),go=hex('#ffd27a'),mg=hex('#ff5f9e'),wh=hex('#fff4de'),bl=hex('#7cc8ff');
 const U=[[.03,.10],[.28,.52],[.62,.93],[1.0,1.08],[1.16,.98],[1.1,.68],[.96,.38],[.72,.12],[.4,.02],[.03,.02]], L=[[.03,.02],[.4,.0],[.74,-.04],[.9,-.24],[.86,-.52],[.68,-.78],[.48,-.86],[.3,-.68],[.14,-.36],[.03,-.06]];
 const wing=(O,root,nv,c1,c2,sd,lift)=>{const edge=t=>cr(O,t),at=(t,k)=>{const e=edge(t);const x=mix(root[0],e[0],k),y=mix(root[1],e[1],k);return[sd*x,y,lift*x*x+.03*Math.sin(x*5)]};const wob=t=>1+.018*Math.cos(t*70);
  for(let i=0;i<9800*K;i++){const t=R(),k=Math.sqrt(R()),cell=Math.abs(((t*nv)%1)-.5)*2,c=mc(c1,c2,sm(.25,1,k));B.pt(at(t,k*wob(t)),mul(c,(k>.86?.16:.3+.32*(1-cell*cell))))}
  for(let i=0;i<4300*K;i++)B.pt(at(R(),1).map((x,j)=>x+g()*.0025),mul(go,1.45));
  for(let q=1;q<nv;q++)for(let i=0;i<300*K;i++){const k=R(),t=q/nv;B.pt(at(t+.012*Math.sin(k*3),k).map(x=>x+g()*.0014),mul(mc(go,wh,k*.5),1.15))}
  for(let i=0;i<1300*K;i++){const t=R();B.pt(at(t,.86+.008*Math.cos(t*nv*TAU)).map(x=>x+g()*.002),mul(go,.95))}
  for(let q=0;q<nv*2;q++){const t=(q+.5)/(nv*2);if(t<.12||t>.9)continue;const p=at(t,.93);for(let i=0;i<55*K;i++){const a=R()*TAU,r=.013*Math.sqrt(R());B.pt([p[0]+Math.cos(a)*r,p[1]+Math.sin(a)*r,p[2]],mul(wh,1.5))}}};
 for(const sd of[1,-1]){wing(U,[.03,.06],9,or,mg,sd,.34);wing(L,[.03,0],8,mg,or,sd,.24);
  const c=[sd*.58,-.47,.09];for(let i=0;i<900*K;i++){const a=R()*TAU,r=[.05,.085,.02][i%3]*(i%3==2?Math.sqrt(R()):1);B.pt([c[0]+Math.cos(a)*r,c[1]+Math.sin(a)*r,c[2]],mul(i%3==2?wh:bl,1.5))}
  const P=[[sd*.015,.3,.02],[sd*.08,.5,.06],[sd*.19,.66,.1],[sd*.3,.74,.11]];line(B,P,420*K,mul(go,1.3),.0015);for(let i=0;i<120*K;i++)B.pt([sd*.3+g()*.014,.745+g()*.014,.11],mul(wh,1.4))}
 for(let i=0;i<5200*K;i++){const t=R(),f=R()*TAU,r=(t<.16?.05:t<.42?.058:.042*(1-.7*(t-.42)/.58))*(1+.08*Math.cos(t*90)),y=.31-.86*t;B.surf([Math.cos(f)*r,y,Math.sin(f)*r],[Math.cos(f),0,Math.sin(f)],mul(mc(go,or,t),1),.5,1)}
 for(let i=0;i<3600*K;i++){const a=R()*TAU,r=.5+.75*Math.sqrt(R());B.pt([Math.cos(a)*r,Math.sin(a)*r*.9,g()*.25],mul(mc(or,mg,R()),.3))}
 return pack(B,N,2.2,.88)}
window.HOLO_FIGS={whale:{make:N=>Object.assign(whale(N),{fig:1})},jellyfish:{make:N=>Object.assign(jelly(N),{fig:2})},butterfly:{make:N=>Object.assign(butter(N),{fig:3})}};
})();
