/* «Образы» → «Музыка»: эквалайзер, плазма и «Космос» (владелец 01.12, 22:17: «эквалайзер-столбики вращаются и очень
   размыты… может быть разный и, чтобы не надоедал, должен меняться на разные свои виды»; «плазма — бесформенный
   перетекающий образ, светящийся разными цветами под разные треки»; «космос — разнообразные созвездия, плавные, рандомные,
   не повторяющиеся… красивые, похожие на природные частицы, мерцания»).

   SceneViz.create(host) -> { view(v), data(vis), next(), style, styleName, art(url, key), pal(), destroy() }
     view: null | "eq" | "plasma". Эквалайзер — чёткий 2D-холст (тонкие столбики со скруглением, пики, отражение, искры
     на сильной доле), шестнадцать видов сменяют друг друга сами раз в ~25 с; плазма — WebGL: светящееся облако без формы,
     переливается цветами трека (обложка или свой набор по названию), бас его раздувает, середина — гонит течение.
   SceneViz.cosmos(pal) -> {spec, cam, name} — природная форма из частиц, каждый раз новая (галактика, туманность,
     странный аттрактор, шёлк Клиффорда, кольцевая туманность, вспышка, подсолнух); spec — для
     Morph.Stage.show (деталь type "field" — точки с цветами, ui/assets/holo/morph-core.js). */
(function (root) {
  "use strict";
  const TAU = Math.PI * 2;
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

  /* ---------- палитры: 4 цвета, от глубокого к светлому ---------- */
  const PALS = [
    [[124, 58, 237], [219, 39, 160], [56, 140, 255], [255, 196, 235]],     // аметист и фуксия
    [[0, 150, 200], [40, 92, 240], [0, 210, 170], [200, 250, 255]],        // лагуна
    [[255, 110, 40], [230, 40, 90], [255, 190, 60], [255, 236, 200]],      // закат
    [[40, 200, 120], [20, 120, 220], [150, 90, 255], [210, 255, 230]],     // северное сияние
    [[190, 50, 220], [80, 60, 240], [255, 80, 170], [240, 210, 255]],      // неон
    [[255, 70, 90], [130, 40, 200], [255, 160, 80], [255, 220, 230]],      // гранат
    [[60, 110, 255], [140, 200, 255], [120, 60, 220], [235, 245, 255]],    // лёд
    [[245, 170, 40], [240, 90, 50], [150, 50, 160], [255, 240, 190]]];     // янтарь
  const hash = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; };
  const lift = (c) => { const m = Math.max(c[0], c[1], c[2], 1), k = Math.max(1, 200 / m); return c.map(v => Math.min(255, Math.round(v * k))); };
  const toHsv = (r, g, b) => { const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    const h = !d ? 0 : mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; return [h * 60, mx ? d / mx : 0, mx / 255]; };

  function Palette() {
    let now = PALS[0].map(c => c.slice()), goal = PALS[0], key = "", busy = "", cover = null, art = null, artOld = null, artAt = 0;
    function set(p) { goal = p.map(c => c.slice()); }
    /* для «Обложки» (владелец 03.12, 13:54): квадрат обложки 512 (середина, без растяжения) и крошечная копия 8×8 —
       растянутая на весь экран, она даёт мягкое свечение цветами обложки без дорогого размытия */
    function prep(im) {
      try {
        const w = im.naturalWidth, h = im.naturalHeight, s = Math.min(w, h), c = document.createElement("canvas"); c.width = c.height = 512;
        c.getContext("2d").drawImage(im, (w - s) / 2, (h - s) / 2, s, s, 0, 0, 512, 512);
        const b = document.createElement("canvas"); b.width = b.height = 8; b.getContext("2d").drawImage(c, 0, 0, 8, 8);
        // широкая обложка — кадр видео (YouTube в браузере, владелец 04.12: «круглая обрезает края»): ещё и целиком, без обрезки
        const wide = w / h >= 1.3 ? Math.min(2.4, w / h) : 0;
        if (wide) { const v = document.createElement("canvas"); v.width = 640; v.height = Math.round(640 / wide); v.getContext("2d").drawImage(im, 0, 0, v.width, v.height); return { im: c, amb: b, wide, wim: v }; }
        return { im: c, amb: b };
      } catch (e) { return null; }
    }
    function swap(a) { artOld = art; art = a; artAt = performance.now(); }
    // три-четыре цвета обложки: насыщенные, разные по оттенку; тёмные поднимаем, чтобы светилось
    function fromArt(src, k) {
      if (busy === src) return; busy = src;
      const im = new Image(); im.crossOrigin = "anonymous";
      im.onload = () => {
        if (busy !== src) return;                           // пока грузилась — трек сменился
        cover = im; swap(prep(im));                         // «кольцо» кладёт обложку в середину, «Обложка» — в рамку
        try {
          const c = document.createElement("canvas"); c.width = c.height = 20; const g = c.getContext("2d"); g.drawImage(im, 0, 0, 20, 20);
          const d = g.getImageData(0, 0, 20, 20).data, px = [];
          for (let i = 0; i < d.length; i += 4) { const [h, s, v] = toHsv(d[i], d[i + 1], d[i + 2]); px.push({ c: [d[i], d[i + 1], d[i + 2]], h, w: s * s * v + 0.02 }); }
          px.sort((a, b) => b.w - a.w);
          const out = [];
          for (const p of px) if (out.length < 3 && out.every(o => Math.min(Math.abs(o.h - p.h), 360 - Math.abs(o.h - p.h)) > 30)) out.push(p);
          if (!out.length || out[0].w < 0.08) return set(PALS[hash(k || src) % PALS.length]);     // серая обложка — свой набор
          while (out.length < 3) { const b = PALS[hash(k || src) % PALS.length]; out.push({ c: b[out.length] }); }
          const P = out.map(o => lift(o.c)); P.push(P[0].map((v, i) => Math.round(v + (255 - v) * 0.65 + 0 * i)));
          set(P);
        } catch (e) { set(PALS[hash(k || src) % PALS.length]); }
      };
      im.onerror = () => { if (busy !== src) return; cover = null; if (art) swap(null); set(PALS[hash(k || src) % PALS.length]); };
      im.src = src;
    }
    return {
      // трек сменился: обложка — её цвета, нет обложки — свой набор по названию (у каждого трека свой). Прошлая обложка
      // держится, пока не загрузилась новая, — и сменяется плавно, без пустого кадра
      track(a, title) {
        const k = (a || "") + "|" + (title || ""); if (k === key) return; key = k;
        if (a) fromArt(a, title);
        else { busy = ""; cover = null; if (art) swap(null); set(PALS[hash(title || String(Date.now())) % PALS.length]); }
      },
      get cover() { return cover; },
      get art() { return art; }, get artOld() { return artOld; }, get artAt() { return artAt; },
      shuffle() { set(PALS[Math.floor(Math.random() * PALS.length)]); },
      tick(k) { for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) now[i][j] += (goal[i][j] - now[i][j]) * (k || 0.03); },
      get now() { return now; },
      rgb(i, a, white) { const c = now[i % 4], w = white || 0; return `rgba(${c.map(v => Math.round(v + (255 - v) * w)).join(",")},${a == null ? 1 : a})`; }
    };
  }

  /* ---------- плазма (WebGL) ---------- */
  const VSQ = "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}";
  /* 02.12 (владелец, Ubuntu: «плазма — чёрный экран»): smoothstep с перевёрнутыми краями по стандарту GLSL не определён
     (у Mesa — NaN, весь кадр чёрный), а хэш в mediump переполнялся (fp16 до 65504 → inf → NaN). Края — по порядку,
     хэш — малыми числами, точность — highp, где есть */
  // Фон плазмы, 02.12, 15:05 (владелец: «не на полностью чёрном фоне, а на приятных градиентах, как у нас фигурки»):
  // мягкий градиент цветов трека с затемнением к краям.
  // Плазма, 02.12 (владелец: «уступает Яндексу… мигание звёзд раздражает… у Яндекса и смена яркости, и размера, и
  // плавание»): не шумовая текстура, а пять мягких светящихся капель цветов трека — сливаются, плавают по орбитам, каждая
  // дышит своей полосой звука; всё облако чуть плывёт и меняет яркость с громкостью. Звёзд нет.
  const FSP = `#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform vec2 uR;uniform float uT,uB,uM,uH,uE,uK;uniform vec3 uC0,uC1,uC2,uC3;
float h3(vec3 p){p=mod(p,97.);return fract(sin(dot(p,vec3(12.9898,78.233,37.719)))*4375.85);}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
 return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*n3(p);p=p*2.03+vec3(1.7,9.2,3.1);a*=.5;}return s;}
float blob(vec2 p,vec2 c,float r){vec2 d=p-c;return exp(-dot(d,d)/(r*r));}
void main(){
 vec2 uv=(gl_FragCoord.xy-.5*uR)/min(uR.x,uR.y);uv.y-=.03;
 float t=uT;
 vec2 w=vec2(n3(vec3(uv*1.6,t*.09)),n3(vec3(uv*1.6+7.3,t*.08)))-.5;
 vec2 p=uv+w*(.10+.06*uM+.07*uK);
 vec2 o=.055*vec2(sin(t*.21),cos(t*.17));
 float S=(.84+.16*uE+.04*sin(t*.6))*(.92+.16*uB)*(1.+.14*uK);
 float F=0.;vec3 C=vec3(0.);
 vec3 cs[5];cs[0]=uC0;cs[1]=uC1;cs[2]=uC2;cs[3]=uC3;cs[4]=mix(uC1,uC2,.5);
 float lv[5];lv[0]=uB;lv[1]=uM;lv[2]=uH;lv[3]=uE;lv[4]=(uB+uH)*.5;
 for(int i=0;i<5;i++){
  float fi=float(i),ph=fi*1.2566;
  float orb=(.12+.04*fi)*S;
  vec2 c=o+orb*vec2(cos(t*(.11+.023*fi)+ph),sin(t*(.13+.019*fi)+ph*1.3));
  float r=(.15-.012*fi)*S*(1.+.4*lv[i]);
  float k=blob(p,c,r);
  F+=k;C+=cs[i]*k;
 }
 vec3 col=C/max(F,1e-3);
 float body=smoothstep(.18,1.05,F);
 float glow=1.-exp(-F*.9);
 vec3 lit=col*(body*(.5+.5*uE+.12*sin(t*.4)+.55*uK)+glow*(.32+.3*uK));
 lit+=mix(col,vec3(1.),.4)*pow(clamp(F-1.,0.,2.)*.5,2.)*(.18+.4*uB);
 float gy=clamp(uv.y*.7+.5,0.,1.),gx=clamp(uv.x*.35+.5,0.,1.),vig=1.-.45*dot(uv,uv);
 vec3 bg=mix(mix(uC2*.30,uC0*.26,gx),mix(uC1*.22,uC3*.20,gx),gy)*vig*(1.-body*.5)+vec3(.012,.012,.03);
 col=bg+lit;
 col=1.-exp(-col*1.25);
 float lu=dot(col,vec3(.3,.55,.15));col=clamp(mix(vec3(lu),col,1.5),0.,1.);
 gl_FragColor=vec4(col,1.);
}`;
  function Plasma(cv) {
    const gl = cv.getContext("webgl", { antialias: false, alpha: false, premultipliedAlpha: false, preserveDrawingBuffer: false });
    if (!gl) return null;
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VSQ)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FSP)); gl.bindAttribLocation(pr, 0, "p"); gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
    gl.useProgram(pr);
    const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const U = {}; ["uR", "uT", "uB", "uM", "uH", "uE", "uK", "uC0", "uC1", "uC2", "uC3"].forEach(n => { U[n] = gl.getUniformLocation(pr, n); });
    return {
      ok: true, n: 0,
      draw(t, pal, bass, mid, high, en, kick) {
        const k = 0.5, W = Math.max(2, Math.round(cv.clientWidth * Math.min(2, root.devicePixelRatio || 1) * k)), H = Math.max(2, Math.round(cv.clientHeight * Math.min(2, root.devicePixelRatio || 1) * k));
        if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
        gl.viewport(0, 0, W, H);
        gl.uniform2f(U.uR, W, H); gl.uniform1f(U.uT, t); gl.uniform1f(U.uB, bass); gl.uniform1f(U.uM, mid); gl.uniform1f(U.uH, high); gl.uniform1f(U.uE, en); gl.uniform1f(U.uK, kick || 0);
        pal.now.forEach((c, i) => gl.uniform3f(U["uC" + i], c[0] / 255, c[1] / 255, c[2] / 255));
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        // проверка себя: через секунду после начала кадр совсем чёрный — видеокарта не справилась с шейдером, плазма уступает место
        if (++this.n === 1) this.t1 = performance.now();
        if (!this.done && this.n >= 3 && performance.now() - this.t1 > 900) {
          this.done = true;
          const px = new Uint8Array(4); let sum = 0;
          for (const [fx, fy] of [[0.5, 0.5], [0.42, 0.55], [0.58, 0.45], [0.5, 0.62], [0.2, 0.8]]) { gl.readPixels(Math.floor(W * fx), Math.floor(H * fy), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); sum += px[0] + px[1] + px[2]; }
          if (sum < 6) this.ok = false;
        }
      },
      lose() { const x = gl.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); }
    };
  }

  /* ---------- эквалайзер (2D): шесть видов (владелец 01.12, 22:29 — образцы: светящиеся волны с огоньками, шёлковая
     лента из точек, светодиоды зелёный → жёлтый → красный, радужная полоса с искрами, столбики, кольцо) ---------- */
  // 02.12 (владелец про «волны»: «очень красивые, прямо глаз радуется… ещё разных, лучшее, что есть в мире, — радует за счёт
  // разнообразия и приятных цветов»): ещё пять — дюны из света, горы-гребни (02.12 убраны: «странный квадрат из кривых полосок»), мандала,
  // ленты (как у Siri) и сфера из точек
  const STYLES = { bars: "столбики", spectrum: "радуга", ring: "кольцо", waves: "волны", silk: "шёлк", led: "огоньки",
    dunes: "дюны", mandala: "мандала", ribbons: "ленты", orb: "сфера",
    // 02.12, 13:59 («а в другом стиле? фигурами, частицами… методики визуализации»): поток частиц, тоннель, ретро-закат,
    // спирограф, салют
    flow: "поток", tunnel: "тоннель", retro: "ретро", spiro: "спирограф", fireworks: "салют" }, SK = Object.keys(STYLES);
  // «Сама» их не выбирает — только кнопкой по кругу (02.12, 15:37, про «огоньки»: «быстро надоедает»)
  const NO_AUTO = new Set(["led"]);
  // «Обложка» — обложка в рамке, вокруг эффект (03.12); «из частиц» — прежний вид сцены, только кнопкой
  const COVERS = { still: "просто обложка", halo: "круги", edge: "квадрат", hex: "соты", orbit: "орбиты", liquid: "капля", dots: "точки",
    petals: "цветок", neon: "неон", echo: "эхо", dust: "из частиц" }, CK = Object.keys(COVERS), NO_AUTO_C = new Set(["dust"]);
  const N = 40;                                       // полос спектра (ядро отдаёт fine — 40; старое — 8, растягиваем)
  const LED = [[150, 235, 60], [255, 205, 50], [255, 72, 48]];

  function create(host, onFail) {
    const pal = Palette();
    const pz = document.createElement("canvas"), cv = document.createElement("canvas");
    pz.className = "sc-plz"; cv.className = "sc-viz"; pz.setAttribute("aria-hidden", "true"); cv.setAttribute("aria-hidden", "true");
    host.insertBefore(pz, host.firstChild); host.appendChild(cv);
    let plasma = null; try { plasma = Plasma(pz); } catch (e) { plasma = null; }
    const g = cv.getContext("2d");
    const raw = new Float32Array(N), sm = new Float32Array(N), pk = new Float32Array(N), pv = new Float32Array(N), hist = [];
    const flowP = [], tunnelR = [], fw = []; let fwBeat = 0, fwAt = 0;
    const ORB = []; for (let i = 0, n = 1100; i < n; i++) { const y = 1 - (i + 0.5) / n * 2, r = Math.sqrt(1 - y * y), th = i * 2.399963; ORB.push([Math.cos(th) * r, y, Math.sin(th) * r]); }
    let view = null, style = "bars", prev = "", fadeAt = 0, styleAt = performance.now(), playing = false, raf = 0, dead = false, t0 = performance.now(),
      bass = 0, mid = 0, high = 0, energy = 0, avgE = 0.2, beatAt = 0, offAt = 0, manualAt = 0, T = 0,
      bassS = 0, thump = 0, extBeat = null, extAt = 0;      // удар баса: из ядра (beat — счётчик, kick — сила), без ядра — свой
    const sparks = [], bokeh = [];
    let tips = [];
    try { const s = localStorage.getItem("dw.scene.eq"); if (STYLES[s]) style = s; } catch (e) { }

    function feed(v) {
      const b = v && v.playing ? (Array.isArray(v.fine) && v.fine.length >= 8 ? v.fine : Array.isArray(v.bands) ? v.bands : null) : null;
      playing = !!b;
      if (b && typeof v.beat === "number") { if (extBeat !== null && v.beat !== extBeat) hit(+v.kick || 0.5); extBeat = v.beat; extAt = performance.now(); }
      for (let i = 0; i < N; i++) {
        if (!b) { raw[i] = 0; continue; }
        const x = i / (N - 1) * (b.length - 1), j = Math.min(b.length - 2, Math.floor(x)), f = x - j;
        raw[i] = clamp(b[j] + (b[j + 1] - b[j]) * f, 0, 1.1);
      }
    }
    const lerpA = (A, f) => { const x = clamp(f, 0, 1) * (N - 1), j = Math.min(N - 2, Math.floor(x)), u = x - j; return A[j] + (A[j + 1] - A[j]) * u; };
    const val = (f) => lerpA(sm, f), pkv = (f) => lerpA(pk, f);
    const rgb = (c, a, w) => `rgba(${c.map(v => Math.round(v + (255 - v) * (w || 0))).join(",")},${a == null ? 1 : a})`;
    const hue = (f, a) => `hsla(${Math.round((300 - f * 330 + 360) % 360)},95%,62%,${a == null ? 1 : a})`;

    function step(dt) {
      const k = Math.min(1, dt * 60);
      for (let i = 0; i < N; i++) {
        const r = raw[i]; sm[i] += (r - sm[i]) * (r > sm[i] ? 0.42 : 0.11) * k;
        if (sm[i] >= pk[i]) { pk[i] = sm[i]; pv[i] = 0; } else { pv[i] += 0.0009 * k; pk[i] = Math.max(sm[i], pk[i] - pv[i] * k); }
      }
      hist.unshift(Float32Array.from(sm)); if (hist.length > 14) hist.pop();
      let b = 0, m = 0, h = 0; for (let i = 0; i < 8; i++) b += sm[i]; for (let i = 8; i < 24; i++) m += sm[i]; for (let i = 24; i < N; i++) h += sm[i];
      thump *= Math.exp(-dt * 5.5);                   // удар гаснет за ~0,3 с
      bassS += (b / 8 - bassS) * 0.25 * k; bass = Math.min(1.25, bassS + thump * 0.5); mid += (m / 16 - mid) * 0.2 * k; high += (h / (N - 24) - high) * 0.2 * k;
      energy = bass * 0.5 + mid * 0.35 + high * 0.15; avgE += (energy - avgE) * 0.01 * k;
      T += dt * (0.6 + energy * 1.6);                 // «время» волн: под громкую музыку течёт быстрее
      const now = performance.now();
      if (playing && now - extAt > 3000 && bassS > 0.32 && bassS > avgE * 1.35 + 0.06 && now - beatAt > 260) hit(0.5);   // ядро ударов не шлёт — свой, грубее
      if (playing && Math.random() < high * 0.9 * k) burst(1);
    }
    /* 02.12 (владелец: «динамичная музыка с глубокими басами… визуально не чувствуется»): удар — толчок всего вида
       (чуть ближе и ярче), вспышка фона, выброс искр; плазма и частицы «Образов» получают тот же удар */
    function hit(kv) {
      const now = performance.now(); if (now - beatAt < 160) return;
      beatAt = now; thump = Math.max(thump, 0.55 + 0.45 * clamp(kv, 0, 1)); burst(14 + Math.round(thump * 22));
    }
    function burst(n) {
      if (!tips.length) return;
      for (let i = 0; i < n && sparks.length < 260; i++) {
        const tp = tips[Math.floor(Math.random() * tips.length)], sp = 0.5 + Math.random() * 1.4;
        sparks.push({ x: tp.x, y: tp.y, vx: tp.dx * sp + (Math.random() - 0.5) * 0.5, vy: tp.dy * sp + (Math.random() - 0.5) * 0.5, life: 1,
          dec: 0.008 + Math.random() * 0.012, r: 0.6 + Math.random() * 1.5, c: tp.c || pal.rgb(Math.floor(Math.random() * 4), 1, 0.55) });
      }
    }
    function drawSparks(W, H, dt) {
      const k = Math.min(2, dt * 60);
      g.globalCompositeOperation = "lighter";
      for (let i = sparks.length - 1; i >= 0; i--) {
        const s = sparks[i]; s.x += s.vx * k; s.y += s.vy * k; s.vx *= 0.985; s.vy = s.vy * 0.985 - 0.006 * k; s.life -= s.dec * k;
        if (s.life <= 0 || s.x < -20 || s.x > W + 20 || s.y < -20 || s.y > H + 20) { sparks.splice(i, 1); continue; }
        g.globalAlpha = s.life * s.life; g.fillStyle = s.c;
        g.beginPath(); g.arc(s.x, s.y, s.r, 0, TAU); g.fill();
      }
      g.globalAlpha = 1;
    }
    // огоньки-боке для волн и шёлка: плывут вдоль середины, светятся сильнее там, где громче
    /* свечение линии без shadowBlur (02.12: «подтормаживает, у меня мощный компьютер»): размытие тени считается процессором на
       каждый кадр; вместо него — тот же путь ещё раз широким прозрачным следом под тонкой яркой линией */
    function glowStroke(w, col, gcol, al, k) {
      g.lineJoin = "round"; g.globalAlpha = al * 0.2; g.lineWidth = w * (k || 4.5); g.strokeStyle = gcol; g.stroke();
      g.globalAlpha = al; g.lineWidth = w; g.strokeStyle = col; g.stroke();
    }
    function drawBokeh(W, H, a, cy, spread) {
      while (bokeh.length < 46) bokeh.push({ x: Math.random(), y: (Math.random() - 0.5) * 2, r: 1.5 + Math.pow(Math.random(), 3) * 7, s: (Math.random() - 0.5) * 0.02, ph: Math.random() * TAU, c: Math.floor(Math.random() * 4) });
      g.globalCompositeOperation = "lighter";
      for (const b of bokeh) {
        b.x = (b.x + b.s * 0.016 + 1) % 1; const x = W * (0.03 + 0.94 * b.x), v = val(b.x), y = cy + b.y * spread * (0.4 + v);
        const tw = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(T * 1.7 + b.ph)) * (0.4 + v), R = b.r * (1 + v * 0.6), gr = g.createRadialGradient(x, y, 0, x, y, R * 3.2);
        gr.addColorStop(0, pal.rgb(b.c, 0.95, 0.6)); gr.addColorStop(0.25, pal.rgb(b.c, 0.4, 0.3)); gr.addColorStop(1, pal.rgb(b.c, 0, 0));
        g.globalAlpha = a * tw; g.fillStyle = gr; g.fillRect(x - R * 3.2, y - R * 3.2, R * 6.4, R * 6.4);
      }
    }
    // фон эквалайзера — глубокая ночь в цвет трека (на светлом небе огни не светятся)
    // 02.12, 15:32 (владелец: «и эквалайзеры не на чёрном фоне, а на разных приятных градиентах»): мягкий градиент цветов
    // трека — светлее в глубине, темнее к краям (на нём огни ещё светятся); центр медленно плывёт, цвета — от обложки
    function backdrop(W, H) {
      const P = pal.now, cx = W * (0.5 + 0.18 * Math.sin(T * 0.05)), cy = H * (0.42 + 0.1 * Math.cos(T * 0.04)), R = Math.max(W, H) * 0.9;
      const mix = (c, k, b) => `rgb(${c.map(v => Math.round(b + v * k)).join(",")})`;
      const bg = g.createRadialGradient(cx, cy, 0, cx, cy, R);
      const f = thump * 0.22;                               // удар баса — фон на миг светлеет из глубины
      bg.addColorStop(0, mix(P[1], 0.26 + f, 8)); bg.addColorStop(0.38, mix(P[2], 0.17 + f * 0.6, 6)); bg.addColorStop(0.72, mix(P[0], 0.09, 5)); bg.addColorStop(1, mix(P[0], 0.03, 3));
      g.globalCompositeOperation = "source-over"; g.globalAlpha = 1; g.fillStyle = bg; g.fillRect(0, 0, W, H); bgFill = bg;
    }
    let bgFill = "rgb(4,5,11)";

    /* середина «кольца» (02.12, 15:36: «красивая, но в центре пустовато»): обложка трека — пластинкой, медленно вращается и
       чуть дышит басом; обложки нет — внутренний спектр лучами к центру, вращающиеся пунктирные орбиты и светлое ядро */
    function ringCore(cx, cy, R, a) {
      const im = pal.cover, sc = 1 + bass * 0.04;
      if (im && im.naturalWidth) {
        g.save(); g.globalCompositeOperation = "source-over"; g.globalAlpha = a;
        g.beginPath(); g.arc(cx, cy, R * 0.86 * sc, 0, TAU); g.clip();
        g.translate(cx, cy); g.rotate(T * 0.06); const d = R * 0.86 * sc * 2;
        g.drawImage(im, -d / 2, -d / 2, d, d);
        g.rotate(-T * 0.06); g.translate(-cx, -cy);              // назад к общему виду (в нём — и плотность пикселей, и удар баса)
        const sh = g.createRadialGradient(cx, cy, R * 0.5, cx, cy, R * 0.86 * sc); sh.addColorStop(0, "rgba(0,0,0,0)"); sh.addColorStop(1, "rgba(0,0,0,.45)");
        g.fillStyle = sh; g.fillRect(cx - R, cy - R, R * 2, R * 2);
        g.restore();
        g.globalCompositeOperation = "lighter"; g.globalAlpha = a * 0.9; g.fillStyle = "rgba(10,10,18,1)";
        g.beginPath(); g.arc(cx, cy, R * 0.07, 0, TAU); g.globalCompositeOperation = "source-over"; g.fill();   // дырочка пластинки
        return;
      }
      g.globalCompositeOperation = "lighter";
      const n = 60;                                         // внутренний спектр — лучи к центру, зеркально
      g.lineCap = "round"; g.lineWidth = 2; g.strokeStyle = pal.rgb(2, 1, 0.3); g.globalAlpha = a * 0.7; g.beginPath();
      for (let i = 0; i < n; i++) { const t = i / n, an = t * TAU - T * 0.15, f = Math.min(t, 1 - t) * 2, v = val(f * 0.9), r0 = R * 0.92, r1 = r0 - R * 0.42 * v - 2;
        g.moveTo(cx + Math.cos(an) * r0, cy + Math.sin(an) * r0); g.lineTo(cx + Math.cos(an) * r1, cy + Math.sin(an) * r1); }
      g.stroke();
      for (let k = 0; k < 3; k++) {                         // пунктирные орбиты вращаются навстречу
        g.setLineDash([2, 6 + k * 3]); g.lineDashOffset = T * (k % 2 ? -14 : 18); g.lineWidth = 1.2; g.strokeStyle = pal.rgb(k + 1, 1, 0.45);
        g.globalAlpha = a * (0.45 - k * 0.1); g.beginPath(); g.arc(cx, cy, R * (0.42 - k * 0.1) * (1 + mid * 0.15), 0, TAU); g.stroke();
      }
      g.setLineDash([]);
      const core = g.createRadialGradient(cx, cy, 0, cx, cy, R * 0.3); core.addColorStop(0, pal.rgb(3, 0.75 + bass * 0.25, 0.6)); core.addColorStop(0.4, pal.rgb(1, 0.35, 0.3)); core.addColorStop(1, pal.rgb(0, 0, 0));
      g.globalAlpha = a; g.fillStyle = core; g.beginPath(); g.arc(cx, cy, R * 0.3 * (1 + bass * 0.35), 0, TAU); g.fill();
    }

    /* виды: каждый рисует себя с прозрачностью a и отдаёт «кончики» — откуда летят искры */
    const S = {
      bars(W, H, a) {
        const n = N, w = Math.min(W * 0.8, 1100), x0 = (W - w) / 2, slot = w / n, bw = clamp(slot * 0.44, 2, 14), base = H * 0.64, mh = H * 0.42;
        const gr = g.createLinearGradient(0, base, 0, base - mh); gr.addColorStop(0, pal.rgb(0, 1, 0.1)); gr.addColorStop(0.55, pal.rgb(1, 1, 0.15)); gr.addColorStop(1, pal.rgb(3, 1, 0.3));
        const path = (k, up) => { g.beginPath(); for (let i = 0; i < n; i++) { const x = x0 + slot * (i + 0.5), h = Math.max(0.006, sm[i]) * mh * k; g.moveTo(x, base); g.lineTo(x, up ? base - h : base + bw * 1.6 + h); } };
        g.lineCap = "round"; g.globalCompositeOperation = "lighter";
        path(1, true); glowStroke(bw, gr, gr, a, 2.4);
        const rg = g.createLinearGradient(0, base, 0, base + mh * 0.3); rg.addColorStop(0, pal.rgb(0, 0.34, 0.1)); rg.addColorStop(1, pal.rgb(0, 0, 0));
        g.strokeStyle = rg; g.globalAlpha = a; path(0.26, false); g.stroke();
        g.fillStyle = "rgba(255,255,255,.92)"; g.beginPath(); tips = [];
        for (let i = 0; i < n; i++) { const x = x0 + slot * (i + 0.5), y = base - Math.max(0.006, pk[i]) * mh - bw * 1.3; g.moveTo(x + bw * 0.42, y); g.arc(x, y, bw * 0.42, 0, TAU); tips.push({ x, y: base - sm[i] * mh, dx: 0, dy: -1.6 }); }
        g.globalAlpha = a * 0.9; g.fill();
      },
      // радужная полоса: тонкие штрихи от средней линии вверх и вниз, бас — в середине
      spectrum(W, H, a) {
        const n = 112, w = Math.min(W * 0.86, 1250), x0 = (W - w) / 2, slot = w / n, bw = clamp(slot * 0.42, 1.5, 6), cy = H * 0.5, mh = H * 0.27;
        const gr = g.createLinearGradient(x0, 0, x0 + w, 0); for (let i = 0; i <= 6; i++) gr.addColorStop(i / 6, hue(i / 6));
        tips = [];
        const hs = []; for (let i = 0; i < n; i++) { const f = Math.abs(i / (n - 1) * 2 - 1), wob = 0.75 + 0.25 * Math.sin(i * 2.7 + T * 3.1) * Math.sin(i * 1.3 - T * 1.7); hs.push(Math.max(0.01, val(f * 0.95) * wob)); }
        const path = (k) => { g.beginPath(); for (let i = 0; i < n; i++) { const x = x0 + slot * (i + 0.5), h = hs[i] * mh * k; g.moveTo(x, cy - h); g.lineTo(x, cy + h); } };
        g.lineCap = "round"; g.globalCompositeOperation = "lighter"; g.strokeStyle = gr;
        path(1); glowStroke(bw, gr, "rgba(255,255,255,.6)", a, 3);
        g.globalAlpha = a * 0.5; g.lineWidth = 1; g.beginPath(); g.moveTo(x0, cy); g.lineTo(x0 + w, cy); g.stroke();
        for (let i = 0; i < n; i += 2) { const x = x0 + slot * (i + 0.5); tips.push({ x, y: cy - hs[i] * mh, dx: 0, dy: -1.1, c: hue(i / (n - 1)) }); }
      },
      ring(W, H, a) {
        const n = 84, m = Math.min(W, H), cx = W / 2, cy = H * 0.46, R = m * 0.17 * (1 + bass * 0.1), L = m * 0.2, bw = clamp(TAU * R / n * 0.42, 2, 8);
        const gr = g.createRadialGradient(cx, cy, R, cx, cy, R + L); gr.addColorStop(0, pal.rgb(0, 1, 0.15)); gr.addColorStop(0.5, pal.rgb(1, 1, 0.2)); gr.addColorStop(1, pal.rgb(3, 1, 0.35));
        const ig = g.createRadialGradient(cx, cy, 0, cx, cy, R); ig.addColorStop(0, pal.rgb(1, 0.28 + bass * 0.3, 0.2)); ig.addColorStop(1, pal.rgb(0, 0, 0));
        g.globalCompositeOperation = "lighter"; g.globalAlpha = a; g.fillStyle = ig; g.beginPath(); g.arc(cx, cy, R, 0, TAU); g.fill();
        tips = [];
        const path = () => { g.beginPath(); for (let i = 0; i < n; i++) { const t = (i + 0.5) / n, an = -Math.PI / 2 + t * TAU, f = Math.min(t, 1 - t) * 2, v = Math.max(0.02, val(f * 0.95)), c = Math.cos(an), s = Math.sin(an);
          g.moveTo(cx + c * (R + 4), cy + s * (R + 4)); g.lineTo(cx + c * (R + 4 + v * L), cy + s * (R + 4 + v * L)); tips.push({ x: cx + c * (R + 4 + v * L), y: cy + s * (R + 4 + v * L), dx: c * 1.4, dy: s * 1.4 }); } };
        g.lineCap = "round"; g.strokeStyle = gr;
        path(); glowStroke(bw, gr, gr, a, 2.6);
        g.globalAlpha = a * 0.55; g.lineWidth = 1.5; g.strokeStyle = pal.rgb(3, 1, 0.5); g.beginPath(); g.arc(cx, cy, R - 3, 0, TAU); g.stroke();
        ringCore(cx, cy, R - 6, a);
      },
      // светящиеся волны: много тонких прозрачных колебаний поверх друг друга, огоньки плывут вдоль
      waves(W, H, a) {
        const cy = H * 0.48, amp = H * 0.3, x0 = W * 0.02, x1 = W * 0.98, n = 150, K = 9;
        const band = g.createLinearGradient(0, cy - amp * 0.35, 0, cy + amp * 0.35);
        band.addColorStop(0, pal.rgb(1, 0, 0)); band.addColorStop(0.5, pal.rgb(3, 0.12 + energy * 0.2, 0.3)); band.addColorStop(1, pal.rgb(1, 0, 0));
        g.globalCompositeOperation = "lighter"; g.globalAlpha = a; g.fillStyle = band; g.fillRect(0, cy - amp * 0.35, W, amp * 0.7);
        tips = [];
        for (let k = 0; k < K; k++) {
          const fr = 5 + k * 2.3, sp = (k % 2 ? 1 : -1) * (0.6 + k * 0.17), ph = k * 1.9, ci = k % 4, src = hist[Math.min(hist.length - 1, k)] || sm, pts = [];
          for (let i = 0; i <= n; i++) {
            const f = i / n, env = Math.pow(Math.sin(Math.PI * f), 0.8), v = lerpA(src, Math.abs(f * 2 - 1) * 0.95);
            pts.push([x0 + (x1 - x0) * f, cy + amp * env * (0.08 + v * 0.95) * Math.sin(f * fr * TAU / 2 + T * sp + ph) * Math.cos(f * 3.1 - T * 0.4 + k)]);
          }
          const line = () => { g.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i <= n; i++) g.lineTo(pts[i][0], pts[i][1]); };
          g.globalAlpha = a * 0.07; g.fillStyle = pal.rgb(ci, 1, 0.1); g.beginPath(); g.moveTo(x0, cy); line(); g.lineTo(x1, cy); g.closePath(); g.fill();
          g.globalAlpha = a * (0.28 + 0.06 * (K - k) / K); g.strokeStyle = pal.rgb(ci, 1, 0.35); g.lineWidth = 1.1; g.beginPath(); line(); g.stroke();
          if (k < 3) for (let i = 6; i < n - 6; i += 9) tips.push({ x: pts[i][0], y: pts[i][1], dx: 0, dy: -0.8 });
        }
        drawBokeh(W, H, a, cy, amp * 0.55);
      },
      // шёлковая лента из точек: пунктирные линии между двумя кривыми — сетка, лента плавно перекручивается
      silk(W, H, a) {
        const cy = H * 0.48, x0 = W * 0.03, x1 = W * 0.97, L = 26, n = 90, amp = H * 0.2, wid = H * 0.13;
        const sv = (f) => (val(f - 0.06) + val(f - 0.03) * 2 + val(f) * 3 + val(f + 0.03) * 2 + val(f + 0.06)) / 9;   // сглаженный спектр — лента без зубцов
        g.globalCompositeOperation = "lighter"; g.lineCap = "round"; tips = [];
        for (const [layer, kA, kW, ph, al] of [[1, 0.75, 0.8, 2.2, 0.4], [0, 1, 1, 0, 0.95]]) {
          const gr = g.createLinearGradient(x0, 0, x1, 0); gr.addColorStop(0, pal.rgb(layer ? 2 : 0, 1, 0.2)); gr.addColorStop(0.5, pal.rgb(layer ? 3 : 1, 1, 0.3)); gr.addColorStop(1, pal.rgb(layer ? 0 : 2, 1, 0.2));
          const C = [], Wd = [];
          for (let i = 0; i <= n; i++) {
            const f = i / n, env = Math.pow(Math.sin(Math.PI * f), 0.7), v = sv(Math.abs(f * 2 - 1) * 0.9);
            C.push(cy + env * amp * kA * (0.25 + v) * Math.sin(f * 7.5 + T * 0.9 + ph) + env * amp * 0.22 * Math.sin(f * 15 - T * 1.4 + ph));
            Wd.push(env * wid * kW * (0.35 + v * 0.9) * Math.cos(f * 5.2 - T * 0.7 + ph));
          }
          // точки — квадратиками одним путём на линию (02.12: пунктир setLineDash рисуется процессором и тормозил даже на мощном
          // компьютере); дальний слой реже
          const Ll = layer ? 14 : L, M = Math.round((x1 - x0) / 4.4), d = 1.3;
          g.fillStyle = gr;
          for (let l = 0; l <= Ll; l++) {
            const s2 = l / Ll * 2 - 1; g.globalAlpha = a * al * (0.45 + 0.55 * (1 - Math.abs(s2)));
            g.beginPath();
            for (let j = 0; j <= M; j++) { const u = j / M * n, i = Math.min(n - 1, u | 0), fr = u - i, c = C[i] + (C[i + 1] - C[i]) * fr, w = Wd[i] + (Wd[i + 1] - Wd[i]) * fr;
              g.rect(x0 + (x1 - x0) * j / M - d / 2, c + w * s2 - d / 2, d, d); }
            g.fill();
          }
          if (!layer) for (let i = 4; i < n - 4; i += 4) tips.push({ x: x0 + (x1 - x0) * i / n, y: C[i] - Math.abs(Wd[i]), dx: 0, dy: -0.9 });
        }
        drawBokeh(W, H, a * 0.8, cy, H * 0.22);
      },
      // огоньки, как у старых усилителей: зелёный → жёлтый → красный, пик горит дольше
      led(W, H, a) {
        const cols = 32, rows = 14, w = Math.min(W * 0.82, 1050), h = H * 0.52, cell = Math.min(w / cols, h / rows), r = cell * 0.3,
          x0 = (W - cell * cols) / 2, base = H * 0.68, cOf = (q) => (q < rows * 0.58 ? 0 : q < rows * 0.82 ? 1 : 2);
        g.globalCompositeOperation = "lighter"; tips = [];
        g.globalAlpha = a * 0.05; g.fillStyle = "#fff"; g.beginPath();
        for (let c = 0; c < cols; c++) for (let q = 0; q < rows; q++) { const x = x0 + cell * (c + 0.5), y = base - cell * (q + 0.5); g.moveTo(x + r * 0.8, y); g.arc(x, y, r * 0.8, 0, TAU); }
        g.fill();
        for (let q = 0; q < rows; q++) {
          const C = LED[cOf(q)];
          for (const pass of [0, 1]) {
            g.globalAlpha = a * (pass ? 1 : 0.2); g.fillStyle = rgb(C, 1, pass ? 0.06 : 0); g.beginPath();
            for (let c = 0; c < cols; c++) {
              const lit = clamp(val(c / (cols - 1) * 0.95) * rows - q, 0, 1); if (lit <= 0.08) continue;
              const x = x0 + cell * (c + 0.5), y = base - cell * (q + 0.5), rr = pass ? r * (0.6 + 0.4 * lit) : r * 1.75;
              g.moveTo(x + rr, y); g.arc(x, y, rr, 0, TAU);
              if (pass && lit < 1) tips.push({ x, y, dx: 0, dy: -1, c: rgb(C, 1, 0.3) });
            }
            g.fill();
          }
        }
        g.globalAlpha = a;
        for (let c = 0; c < cols; c++) {
          const p = pkv(c / (cols - 1) * 0.95); if (p < 0.04) continue;
          const q = Math.min(rows - 1, Math.floor(p * rows)), x = x0 + cell * (c + 0.5), y = base - cell * (q + 0.5);
          g.globalAlpha = a * 0.25; g.fillStyle = rgb(LED[cOf(q)], 0.9); g.beginPath(); g.arc(x, y, r * 2.4, 0, TAU); g.fill();
          g.globalAlpha = a; g.fillStyle = rgb(LED[cOf(q)], 1, 0.35); g.beginPath(); g.arc(x, y, r * 0.9, 0, TAU); g.fill();
        }
      }
    };

    Object.assign(S, {
      // дюны из света: три мягких слоя цветов трека — высота от спектра, светлая кромка и лучи, плывут
      dunes(W, H, a) {
        const n = 150, x0 = W * 0.02, x1 = W * 0.98, base = H * 0.76, mh = H * 0.5;
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let layer = 0; layer < 3; layer++) {
          const ci = [0, 2, 1][layer], ph = layer * 1.9, top = [];
          for (let i = 0; i <= n; i++) {
            const f = i / n, v = (val(Math.abs(f * 2 - 1) * 0.9) * 2 + val(Math.abs(f * 2 - 1) * 0.9 + 0.04) + val(Math.max(0, Math.abs(f * 2 - 1) * 0.9 - 0.04))) / 4;
            const env = Math.pow(Math.sin(Math.PI * f), 0.6), x = x0 + (x1 - x0) * f + Math.sin(f * 5 + T * 0.45 + ph) * W * 0.02;
            top.push([x, base - layer * H * 0.04 - env * mh * (0.12 + v * 0.85) * (0.75 + 0.25 * Math.sin(f * 8 + T * 0.6 + ph))]);
          }
          const hi = Math.min(...top.map(p => p[1])), gr = g.createLinearGradient(0, hi, 0, base);
          gr.addColorStop(0, pal.rgb(ci, 0, 0)); gr.addColorStop(0.35, pal.rgb((ci + 1) % 4, 0.5, 0.35)); gr.addColorStop(0.85, pal.rgb(ci, 0.28, 0.1)); gr.addColorStop(1, pal.rgb(ci, 0, 0));
          g.globalAlpha = a * (0.55 - layer * 0.12); g.fillStyle = gr;
          g.beginPath(); g.moveTo(top[0][0], base); for (const [x, y] of top) g.lineTo(x, y); g.lineTo(top[n][0], base); g.closePath(); g.fill();
          g.strokeStyle = gr; g.lineWidth = 1.2; g.globalAlpha = a * (0.22 - layer * 0.05); g.beginPath();   // лучи занавеса
          for (let i = 0; i <= n; i += 2) { const [x, y] = top[i], d = (base - y) * (0.5 + 0.5 * Math.sin(i * 1.7 + T * 1.3 + ph)); g.moveTo(x, y); g.lineTo(x + Math.sin(T * 0.3 + i) * 3, y + d); }
          g.stroke();
          g.globalAlpha = a * 0.5; g.strokeStyle = pal.rgb((ci + 1) % 4, 1, 0.5); g.lineWidth = 1; g.beginPath();      // светлая кромка
          top.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
          if (!layer) for (let i = 10; i < n - 10; i += 8) tips.push({ x: top[i][0], y: top[i][1], dx: 0, dy: -0.6 });
        }
        drawBokeh(W, H, a * 0.45, H * 0.42, H * 0.2);
      },
      // мандала: спектр, отражённый восемь раз по кругу; несколько колец из недавнего прошлого вращаются навстречу
      mandala(W, H, a) {
        const cx = W / 2, cy = H * 0.47, m = Math.min(W, H), R0 = m * 0.07 * (1 + bass * 0.3), L = m * 0.3, sym = 8, n = 40;
        g.globalCompositeOperation = "lighter"; tips = [];
        const core = g.createRadialGradient(cx, cy, 0, cx, cy, R0 * 2.4); core.addColorStop(0, pal.rgb(3, 0.55 + bass * 0.4, 0.5)); core.addColorStop(1, pal.rgb(0, 0, 0));
        g.globalAlpha = a; g.fillStyle = core; g.fillRect(cx - R0 * 2.4, cy - R0 * 2.4, R0 * 4.8, R0 * 4.8);
        for (let k = 0; k < 5; k++) {
          const src = hist[Math.min(hist.length - 1, k * 3)] || sm, ci = k % 4, rot = T * 0.09 * (k % 2 ? -1 : 1) + k * 0.4;
          g.beginPath();
          for (let i = 0; i <= sym * n; i++) {
            const seg = (i % n) / n, mir = Math.floor(i / n) % 2 ? 1 - seg : seg, v = lerpA(src, mir * 0.9);
            const an = rot + i / (sym * n) * TAU, r = R0 + k * m * 0.028 + v * L * (1 - k * 0.13), x = cx + Math.cos(an) * r, y = cy + Math.sin(an) * r;
            if (i) g.lineTo(x, y); else g.moveTo(x, y);
            if (!k && i % 20 === 10) tips.push({ x, y, dx: Math.cos(an) * 1.2, dy: Math.sin(an) * 1.2 });
          }
          g.closePath();
          g.globalAlpha = a * 0.05; g.fillStyle = pal.rgb(ci, 1, 0.1); g.fill();
          glowStroke(1.4, pal.rgb(ci, 1, 0.35), pal.rgb(ci, 0.8, 0.2), a * (0.62 - k * 0.09));
        }
      },
      // ленты: пять полупрозрачных цветных волн, как у Siri, — каждая дышит своей полосой звука
      ribbons(W, H, a) {
        const cy = H * 0.48, x0 = W * 0.06, x1 = W * 0.94, n = 120, lv = [bass, mid, high, (bass + mid) / 2, (mid + high) / 2];
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let k = 0; k < 5; k++) {
          const ci = k % 4, A = H * 0.27 * (0.1 + lv[k] * 1.15), fr = 1.1 + k * 0.33, sp = 0.8 + k * 0.21, ph = k * 1.3, up = [];
          for (let i = 0; i <= n; i++) { const f = i / n, env = Math.pow(Math.sin(Math.PI * f), 2); up.push([x0 + (x1 - x0) * f, A * env * Math.sin(f * fr * TAU + T * sp + ph)]); }
          const gr = g.createLinearGradient(x0, 0, x1, 0);
          gr.addColorStop(0, pal.rgb(ci, 0, 0)); gr.addColorStop(0.5, pal.rgb(ci, 1, 0.25)); gr.addColorStop(1, pal.rgb(ci, 0, 0));
          g.beginPath(); g.moveTo(x0, cy); for (const [x, y] of up) g.lineTo(x, cy - y); for (let i = n; i >= 0; i--) g.lineTo(up[i][0], cy + up[i][1] * 0.45);
          g.closePath(); g.globalAlpha = a * 0.32; g.fillStyle = gr; g.fill();
          g.beginPath(); up.forEach(([x, y], i) => (i ? g.lineTo(x, cy - y) : g.moveTo(x, cy - y)));
          glowStroke(1.5, gr, gr, a * 0.8);
          if (k < 2) for (let i = 30; i <= 90; i += 10) tips.push({ x: up[i][0], y: cy - up[i][1], dx: 0, dy: -0.8 });
        }
        g.globalAlpha = a * 0.35; g.strokeStyle = pal.rgb(3, 1, 0.6); g.lineWidth = 1; g.beginPath(); g.moveTo(x0, cy); g.lineTo(x1, cy); g.stroke();
      },
      // сфера из точек: медленно вращается, точки отходят от центра там, где звучит их полоса (экватор — бас, полюса — верха)
      orb(W, H, a) {
        const cx = W / 2, cy = H * 0.47, R = Math.min(W, H) * 0.24 * (1 + bass * 0.08), ry = T * 0.25, rx = 0.45 + Math.sin(T * 0.13) * 0.2;
        const cY = Math.cos(ry), sY = Math.sin(ry), cX = Math.cos(rx), sX = Math.sin(rx), bins = [[], [], [], [], [], [], [], []];
        tips = [];
        for (const [px, py, pz] of ORB) {
          const v = val(Math.abs(py) * 0.92), r = 1 + v * 0.38;
          let x = px * r, y = py * r, z = pz * r; const x2 = x * cY + z * sY, z2 = -x * sY + z * cY, y2 = y * cX - z2 * sX, z3 = y * sX + z2 * cX;
          const pers = 2.6 / (2.6 + z3), sx = cx + x2 * R * pers, sy = cy + y2 * R * pers, ci = Math.min(3, Math.floor((py + 1) * 2));
          bins[ci + (z3 < 0 ? 0 : 4)].push(sx, sy, (0.8 + v * 1.4) * pers);
          if (z3 < -0.6 && v > 0.35 && Math.random() < 0.04) tips.push({ x: sx, y: sy, dx: (sx - cx) / R, dy: (sy - cy) / R });
        }
        const glow = g.createRadialGradient(cx, cy, 0, cx, cy, R * 1.5); glow.addColorStop(0, pal.rgb(1, 0.18 + energy * 0.25, 0.2)); glow.addColorStop(1, pal.rgb(0, 0, 0));
        g.globalCompositeOperation = "lighter"; g.globalAlpha = a; g.fillStyle = glow; g.fillRect(cx - R * 1.5, cy - R * 1.5, R * 3, R * 3);
        for (let b = 7; b >= 0; b--) {                     // сначала дальняя сторона (тусклее), потом ближняя
          const L = bins[b]; if (!L.length) continue;
          g.globalAlpha = a * (b >= 4 ? 0.42 : 0.95); g.fillStyle = pal.rgb(b % 4, 1, b >= 4 ? 0.15 : 0.45); g.beginPath();
          for (let i = 0; i < L.length; i += 3) { g.moveTo(L[i] + L[i + 2], L[i + 1]); g.arc(L[i], L[i + 1], L[i + 2], 0, TAU); }
          g.fill();
        }
      }
    });

    Object.assign(S, {
      // поток: тысяча частиц плывёт по невидимому течению (поле завитков), под громкую музыку — быстрее; хвосты — цветом трека
      flow(W, H, a) {
        while (flowP.length < 420) flowP.push({ x: Math.random() * W, y: Math.random() * H, t: [], c: Math.floor(Math.random() * 4), life: Math.random() * 400 });
        const sp = 1.2 + energy * 3.6, sc = 0.0042, tt = T * 0.15;
        g.globalCompositeOperation = "lighter"; g.lineCap = "round"; g.lineWidth = 1.2; tips = [];
        const bins = [[], [], [], []];
        for (const p of flowP) {
          const an = (Math.sin(p.x * sc + tt) + Math.sin(p.y * sc * 1.3 - tt * 1.2) + Math.sin((p.x + p.y) * sc * 0.7 + tt * 0.6)) * 1.6
            + val(clamp(p.x / W, 0, 1)) * 1.4;
          p.t.push(p.x, p.y); if (p.t.length > 32) p.t.splice(0, 2);
          p.x += Math.cos(an) * sp; p.y += Math.sin(an) * sp; p.life -= 1;
          if (p.x < -10 || p.x > W + 10 || p.y < -10 || p.y > H + 10 || p.life < 0) { p.x = Math.random() * W; p.y = Math.random() * H; p.t = []; p.life = 200 + Math.random() * 300; continue; }
          bins[p.c].push(p);
        }
        bins.forEach((L, ci) => {
          g.beginPath();
          for (const p of L) { const t = p.t; if (t.length < 4) continue; g.moveTo(t[0], t[1]); for (let i = 2; i < t.length; i += 2) g.lineTo(t[i], t[i + 1]); g.lineTo(p.x, p.y); }
          glowStroke(1.3, pal.rgb(ci, 1, 0.42), pal.rgb(ci, 0.8, 0.2), a * 0.55, 2.6);
        });
        for (let i = 0; i < 30; i++) { const p = flowP[i * 29 % flowP.length]; tips.push({ x: p.x, y: p.y, dx: 0, dy: -0.5 }); }
      },
      // тоннель: кольца летят навстречу, каждое — спектр по кругу; бас разгоняет полёт
      tunnel(W, H, a) {
        const cx = W / 2 + Math.sin(T * 0.3) * W * 0.03, cy = H * 0.47 + Math.cos(T * 0.23) * H * 0.03, m = Math.max(W, H), n = 64;
        while (tunnelR.length < 22) tunnelR.push({ z: tunnelR.length ? tunnelR[tunnelR.length - 1].z + 0.12 : 0.15, c: tunnelR.length % 4, v: Float32Array.from(sm), r: Math.random() * TAU });
        for (const r of tunnelR) r.z -= (0.004 + bass * 0.02) * 1.0;
        while (tunnelR.length && tunnelR[0].z < 0.08) { const o = tunnelR.shift(); o.z = tunnelR[tunnelR.length - 1].z + 0.12; o.v = Float32Array.from(sm); o.r = Math.random() * TAU; tunnelR.push(o); }
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let k = tunnelR.length - 1; k >= 0; k--) {
          const r = tunnelR[k], R = m * 0.06 / r.z, al = clamp((2.7 - r.z) / 2.4, 0, 1) * clamp((r.z - 0.08) * 6, 0, 1);
          if (al <= 0.01) continue;
          g.beginPath();
          for (let i = 0; i <= n; i++) {
            const t = i / n, f = Math.min(t, 1 - t) * 2, v = lerpA(r.v, f * 0.9), an = r.r + t * TAU + T * 0.1, rr = R * (1 + v * 0.35);
            const x = cx + Math.cos(an) * rr, y = cy + Math.sin(an) * rr; if (i) g.lineTo(x, y); else g.moveTo(x, y);
          }
          glowStroke(1 + 2 / r.z * 0.25, pal.rgb(r.c, 1, 0.35), pal.rgb(r.c, 0.8, 0.2), a * al * 0.8);
          if (k === 4) for (let i = 0; i < 8; i++) { const an = r.r + i / 8 * TAU; tips.push({ x: cx + Math.cos(an) * R, y: cy + Math.sin(an) * R, dx: Math.cos(an), dy: Math.sin(an) }); }
        }
        const core = g.createRadialGradient(cx, cy, 0, cx, cy, m * 0.08); core.addColorStop(0, pal.rgb(3, 0.5 + energy * 0.4, 0.5)); core.addColorStop(1, pal.rgb(0, 0, 0));
        g.globalAlpha = a; g.fillStyle = core; g.fillRect(cx - m * 0.08, cy - m * 0.08, m * 0.16, m * 0.16);
      },
      // ретро: закат восьмидесятых — полосатое солнце, горы из спектра на горизонте и неоновая сетка, бегущая навстречу
      retro(W, H, a) {
        const hz = H * 0.58, cx = W / 2, sr = Math.min(W, H) * 0.22;
        g.globalCompositeOperation = "lighter"; tips = [];
        const sun = g.createLinearGradient(0, hz - sr, 0, hz); sun.addColorStop(0, pal.rgb(2, 1, 0.25)); sun.addColorStop(0.55, pal.rgb(1, 1, 0.1)); sun.addColorStop(1, pal.rgb(0, 1, 0));
        g.save(); g.beginPath(); g.rect(0, 0, W, hz); g.clip();
        const sy = hz - sr * 0.05, srr = sr * (1 + bass * 0.05), halo = g.createRadialGradient(cx, sy, srr * 0.9, cx, sy, srr * 1.45);   // ореол — градиентом, не размытием тени
        halo.addColorStop(0, pal.rgb(1, 0.5, 0.2)); halo.addColorStop(1, pal.rgb(1, 0, 0)); g.globalAlpha = a; g.fillStyle = halo; g.fillRect(cx - srr * 1.5, sy - srr * 1.5, srr * 3, srr * 3);
        g.globalAlpha = a * 0.95; g.fillStyle = sun; g.beginPath(); g.arc(cx, sy, srr, 0, TAU); g.fill();
        g.globalCompositeOperation = "source-over"; g.fillStyle = bgFill;                            // прорези солнца
        for (let i = 0; i < 7; i++) { const y = hz - sr * 0.5 + i * sr * 0.085 + (T * 8 % (sr * 0.085)), h = 1.5 + i * 1.3; g.fillRect(cx - sr * 1.1, y, sr * 2.2, h); }
        g.restore();
        g.globalCompositeOperation = "source-over"; g.globalAlpha = a; g.fillStyle = "rgb(6,6,16)"; g.beginPath(); g.moveTo(0, hz);      // горы
        for (let i = 0; i <= 80; i++) { const f = i / 80, v = val(Math.abs(f * 2 - 1) * 0.9), y = hz - (0.02 + v * 0.16 + 0.03 * Math.sin(f * 23)) * H * (0.4 + Math.abs(f - 0.5) * 1.2); g.lineTo(f * W, y); if (i % 6 === 0) tips.push({ x: f * W, y, dx: 0, dy: -0.5 }); }
        g.lineTo(W, hz); g.closePath(); g.fill();
        g.globalCompositeOperation = "lighter"; g.globalAlpha = a * 0.7; g.strokeStyle = pal.rgb(0, 1, 0.3); g.lineWidth = 1.2; g.stroke();
        const fl = g.createLinearGradient(0, hz, 0, H); fl.addColorStop(0, pal.rgb(0, 0.25, 0.1)); fl.addColorStop(1, pal.rgb(0, 0, 0));
        g.globalAlpha = a; g.fillStyle = fl; g.fillRect(0, hz, W, H - hz);
        g.beginPath();
        const off = (T * (0.5 + energy * 1.5)) % 1;
        for (let i = 0; i < 16; i++) { const z = (i + 1 - off) / 16, y = hz + (H - hz) * Math.pow(z, 2.2); g.moveTo(0, y); g.lineTo(W, y); }
        for (let i = -14; i <= 14; i++) { g.moveTo(cx + i * W * 0.015, hz); g.lineTo(cx + i * W * 0.16, H); }
        glowStroke(1.1, pal.rgb(0, 1, 0.35), pal.rgb(0, 0.9, 0.2), a * 0.6, 3);
      },
      // спирограф: три кривые-розетки, их зубцы и размах — от баса, середины и верхов; медленно вращаются и перетекают
      spiro(W, H, a) {
        const cx = W / 2, cy = H * 0.47, M = Math.min(W, H) * 0.36, n = 720, lv = [bass, mid, high];
        g.globalCompositeOperation = "lighter"; g.lineJoin = "round"; tips = [];
        for (let k = 0; k < 3; k++) {
          const R = 1, r = [0.31, 0.43, 0.27][k] + Math.sin(T * 0.05 + k) * 0.03, d = 0.55 + lv[k] * 0.6, rot = T * (0.07 + k * 0.03) * (k % 2 ? -1 : 1);
          const sc = M / (R - r + d) * (0.8 + k * 0.08);
          g.beginPath();
          for (let i = 0; i <= n; i++) {
            const t = i / n * TAU * 11, x = (R - r) * Math.cos(t) + d * Math.cos((R - r) / r * t), y = (R - r) * Math.sin(t) - d * Math.sin((R - r) / r * t);
            const px = cx + (x * Math.cos(rot) - y * Math.sin(rot)) * sc, py = cy + (x * Math.sin(rot) + y * Math.cos(rot)) * sc;
            if (i) g.lineTo(px, py); else g.moveTo(px, py);
            if (!k && i % 60 === 0) tips.push({ x: px, y: py, dx: (px - cx) / M, dy: (py - cy) / M });
          }
          glowStroke(1, pal.rgb(k + 1, 1, 0.35), pal.rgb(k + 1, 0.7, 0.2), a * (0.42 - k * 0.08), 3.5);
        }
      },
      // салют: ракеты взлетают с хвостом и раскрываются шаром искр цветов трека; в воздухе всегда два-четыре; на сильной
      // доле — большой залп. Искры — светящиеся точки с тающими хвостами, падают и гаснут (02.12: «эффект салютов странный»)
      fireworks(W, H, a) {
        const now = performance.now();
        const rocket = (big) => fw.push({ k: 1, x: W * (0.15 + Math.random() * 0.7), y: H + 8, vx: (Math.random() - 0.5) * 1.2, vy: -(H * 0.0105 + Math.random() * H * 0.004),
          top: H * (0.24 + Math.random() * 0.24), c: Math.floor(Math.random() * 4), big, t: [] });
        const boom = (r) => { const n = r.big ? 120 : 70 + Math.round(mid * 40), sp = Math.min(W, H) * (r.big ? 0.016 : 0.012) * (0.85 + energy * 0.4), c2 = (r.c + 1 + Math.floor(Math.random() * 3)) % 4;
          for (let i = 0; i < n && fw.length < 2200; i++) { const an = Math.random() * TAU, v = sp * (0.55 + 0.45 * Math.random());
            fw.push({ k: 0, x: r.x, y: r.y, vx: Math.cos(an) * v + r.vx * 0.3, vy: Math.sin(an) * v, life: 1, dec: 0.007 + Math.random() * 0.007, c: Math.random() < 0.7 ? r.c : c2, tw: Math.random() * TAU, t: [] }); } };
        const inAir = fw.filter(p => p.k).length;
        if (playing && beatAt !== fwBeat) { fwBeat = beatAt; if (inAir < 2 && now - fwAt > 500) { fwAt = now; rocket(true); } }
        if (inAir < 2 && now - fwAt > (playing ? 1500 - energy * 600 : 2800)) { fwAt = now; rocket(false); }
        g.globalCompositeOperation = "lighter"; g.lineCap = "round"; tips = [];
        const trails = [[], [], [], []], heads = [[], [], [], []];
        for (let i = fw.length - 1; i >= 0; i--) {
          const p = fw[i]; p.t.push(p.x, p.y); if (p.t.length > (p.k ? 16 : 12)) p.t.splice(0, 2);
          if (p.k) {                                              // ракета: летит вверх, у вершины — взрыв
            p.x += p.vx; p.y += p.vy; p.vy *= 0.992;
            if (p.y <= p.top || p.vy > -1.2) { boom(p); fw.splice(i, 1); continue; }
            trails[p.c].push(p); heads[p.c].push([p.x, p.y, 2.2, 1]); continue;
          }
          p.x += p.vx; p.y += p.vy; p.vx *= 0.955; p.vy = p.vy * 0.955 + 0.05; p.life -= p.dec;
          if (p.life <= 0 || p.y > H + 10) { fw.splice(i, 1); continue; }
          trails[p.c].push(p);
          const tw = p.life < 0.35 ? 0.55 + 0.45 * Math.sin(now * 0.03 + p.tw) : 1;       // догорая — мерцают
          heads[p.c].push([p.x, p.y, 0.7 + p.life * 1.1, p.life * tw]);
        }
        for (let ci = 0; ci < 4; ci++) {
          g.globalAlpha = a * 0.4; g.strokeStyle = pal.rgb(ci, 1, 0.3); g.lineWidth = 1.3; g.beginPath();
          for (const p of trails[ci]) { const t = p.t; if (t.length < 4) continue; g.moveTo(t[0], t[1]); for (let k = 2; k < t.length; k += 2) g.lineTo(t[k], t[k + 1]); }
          g.stroke();
          const gl2 = pal.rgb(ci, 1, 0.25), cc = pal.rgb(ci, 1, 0.4);         // ореол искры — круг пошире и прозрачнее (не размытие тени)
          for (const [x, y, r, al] of heads[ci]) { const q = a * Math.min(1, al * 1.2);
            g.globalAlpha = q * 0.22; g.fillStyle = gl2; g.beginPath(); g.arc(x, y, r * 3.2, 0, TAU); g.fill();
            g.globalAlpha = q; g.fillStyle = cc; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill(); }
        }
      }
    });

    /* ---------- «Обложка» (владелец 03.12, 13:54: «понравилась идея — обложка вставлена в круг, а вокруг эффекты… с десяток
       вариантов, где вокруг круга-квадрата-многоугольника разные эффекты; может быть один — просто обложка с небольшой
       анимацией… часто обложки очень красивые»): обложка в рамке-фигуре, вокруг — свой эффект под музыку; фон — мягкое
       свечение цветами самой обложки. Обложки нет (плеер не отдаёт) — пластинка в цветах трека. ---------- */
    let cst = "halo", cprev = "", cFade = 0, cAt = performance.now(), cMan = 0, shown = "";
    try { const s = localStorage.getItem("dw.scene.cover"); if (COVERS[s]) cst = s; } catch (e) { }
    const ripples = [], orbs = []; let ripBeat = 0, ripAt = 0;
    // фигура рамки: круг, скруглённый квадрат, многоугольник (n углов); rot — поворот
    function shp(kind, cx, cy, r, rot) {
      g.beginPath();
      if (kind === "circle") { g.arc(cx, cy, r, 0, TAU); return; }
      if (kind === "wide") { const w = r * (rot || 1.78), q = r * 0.08; g.roundRect(cx - w, cy - r, w * 2, r * 2, q); return; }   // кадр видео: rot — ширина к высоте
      const n = kind === "square" ? 4 : kind === "hex" ? 6 : 8, a0 = (rot || 0) + (kind === "square" ? Math.PI / 4 : kind === "hex" ? -Math.PI / 2 : Math.PI / 8);
      const R = kind === "square" ? r * Math.SQRT2 : r / Math.cos(Math.PI / n), q = kind === "square" ? r * 0.1 : r * 0.05;   // r — до середины стороны
      const P = []; for (let i = 0; i < n; i++) P.push([cx + Math.cos(a0 + i / n * TAU) * R, cy + Math.sin(a0 + i / n * TAU) * R]);
      const mid = (i) => [(P[i][0] + P[(i + 1) % n][0]) / 2, (P[i][1] + P[(i + 1) % n][1]) / 2];
      const m0 = mid(n - 1); g.moveTo(m0[0], m0[1]);
      for (let i = 0; i < n; i++) { const m = mid(i); g.arcTo(P[i][0], P[i][1], m[0], m[1], q); }
      g.closePath();
    }
    // точка на контуре фигуры: f 0…1 по кругу (для лучей, огоньков и бегущего света); n — наружу
    function onShape(kind, cx, cy, r, rot, f) {
      const an = (rot || 0) - Math.PI / 2 + f * TAU, c = Math.cos(an), s = Math.sin(an);
      if (kind === "circle") return [cx + c * r, cy + s * r, c, s];
      const n = kind === "square" ? 4 : kind === "hex" ? 6 : 8, a0 = (rot || 0) + (kind === "square" ? 0 : kind === "hex" ? -Math.PI / 2 + Math.PI / 6 : 0);
      const seg = TAU / n, k = Math.round(((an - a0) / seg)), nx = Math.cos(a0 + k * seg), ny = Math.sin(a0 + k * seg), d = r / Math.max(0.2, c * nx + s * ny);
      return [cx + c * d, cy + s * d, nx, ny];
    }
    // обложка в фигуре: прошлая плавно уступает новой; нет обложки — пластинка в цветах трека с дорожками
    // круглая обложка не крутится по кругу, а слегка покачивается (владелец 04.12: «крутится, часто переворачивая обложку
    // вверх ногами… может, лёгкое покачивание»): ±3,5°, полный взмах — за 15–19 с
    const sway = (t, f) => Math.sin(t * f) * 0.06;
    function drawArt(kind, cx, cy, r, a, rot, spin, flat) {
      const A = pal.art, O = pal.artOld, e = clamp((performance.now() - pal.artAt) / 1100, 0, 1), d = kind === "circle" ? r : kind === "square" ? r * 1.02 : r / Math.cos(Math.PI / (kind === "hex" ? 6 : 8));
      g.save(); g.globalCompositeOperation = "source-over";
      const sh = g.createRadialGradient(cx, cy + r * 0.12, r * 0.7, cx, cy + r * 0.12, r * 1.5);           // тень под обложкой
      sh.addColorStop(0, "rgba(0,0,0,.5)"); sh.addColorStop(1, "rgba(0,0,0,0)"); g.globalAlpha = a; g.fillStyle = sh; if (!flat) g.fillRect(cx - r * 1.6, cy - r * 1.4, r * 3.2, r * 3.2);
      shp(kind, cx, cy, r, rot); g.clip();
      const one = (X, al) => {
        g.globalAlpha = a * al;
        if (X && kind === "wide") {                     // кадр видео — целиком; прошлая квадратная — по ширине кадра
          const w = r * (rot || 1.78);
          if (X.wim) g.drawImage(X.wim, cx - w, cy - r, w * 2, r * 2); else g.drawImage(X.im, cx - w, cy - w, w * 2, w * 2);
          return;
        }
        if (X) { g.save(); g.translate(cx, cy); g.rotate(spin || 0); g.drawImage(X.im, -d, -d, d * 2, d * 2); g.restore(); return; }
        const lb = g.createRadialGradient(cx - r * 0.3, cy - r * 0.35, 0, cx, cy, r * 1.2);
        lb.addColorStop(0, pal.rgb(3, 1, 0.1)); lb.addColorStop(0.45, pal.rgb(1, 1, 0)); lb.addColorStop(1, pal.rgb(0, 1, 0)); g.fillStyle = lb; g.fillRect(cx - d, cy - d, d * 2, d * 2);
        g.strokeStyle = "rgba(0,0,0,.18)"; g.lineWidth = 1; g.beginPath(); for (let i = 3; i < 12; i++) { g.moveTo(cx + r * i / 12, cy); g.arc(cx, cy, r * i / 12, 0, TAU); } g.stroke();
        g.fillStyle = "rgba(255,255,255,.85)"; g.beginPath(); g.arc(cx, cy, r * 0.06, 0, TAU); g.fill();
      };
      if (e < 1) one(O, 1);
      one(A, e);
      g.restore();
    }
    // контур фигуры тонкой светлой линией
    function rim(kind, cx, cy, r, a, rot, col, w) { shp(kind, cx, cy, r, rot); g.globalCompositeOperation = "lighter"; glowStroke(w || 1.4, col || pal.rgb(3, 1, 0.5), pal.rgb(1, 0.8, 0.2), a * 0.8, 3.2); }
    // фон «Обложки»: мягкое свечение цветами обложки поверх общего градиента и затемнение к краям
    function ambient(W, H, a) {
      const A = pal.art, O = pal.artOld, e = clamp((performance.now() - pal.artAt) / 1100, 0, 1), s = Math.max(W, H) * 1.25, x = (W - s) / 2, y = (H - s) / 2 - H * 0.04;
      g.globalCompositeOperation = "source-over"; g.imageSmoothingEnabled = true;
      if (O && e < 1) { g.globalAlpha = a * 0.5 * (1 - e); g.drawImage(O.amb, x, y, s, s); }
      if (A) { g.globalAlpha = a * 0.5 * e; g.drawImage(A.amb, x, y, s, s); }
      const v = g.createRadialGradient(W / 2, H * 0.46, Math.min(W, H) * 0.25, W / 2, H * 0.46, Math.max(W, H) * 0.75);
      v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.55)"); g.globalAlpha = a; g.fillStyle = v; g.fillRect(0, 0, W, H);
    }
    const ctr = (W, H) => [W / 2, H * 0.46, Math.min(W, H)];
    // «просто обложка» для кадра видео: тот же вид (парит, блик, отражение), только рамка — по кадру, а не квадрат
    function stillWide(W, H, a, cx, cy, m, asp) {
      const r = Math.min(m * 0.27, W * 0.4 / asp) * (1 + bass * 0.015), w = r * asp;
      tips = [];
      const y0 = cy + r * 1.03, hh = r * 0.5, K = 8;
      for (let i = 0; i < K; i++) {
        g.save(); g.beginPath(); g.rect(cx - w * 1.1, y0 + hh * i / K, w * 2.2, hh / K + 0.5); g.clip();
        g.translate(0, y0 * 2); g.scale(1, -1); drawArt("wide", cx, cy + r * 0.03, r, a * 0.18 * Math.pow(1 - i / K, 1.6), asp, 0, true); g.restore();
      }
      drawArt("wide", cx, cy, r, a, asp, 0);
      const ph = (T * 0.09) % 1, sx = cx - w * 2 + ph * w * 4;
      if (ph < 0.6) { g.save(); shp("wide", cx, cy, r, asp); g.clip(); const bl = g.createLinearGradient(sx - w * 0.3, cy - r, sx + w * 0.3, cy + r);
        bl.addColorStop(0, "rgba(255,255,255,0)"); bl.addColorStop(0.5, "rgba(255,255,255,.12)"); bl.addColorStop(1, "rgba(255,255,255,0)");
        g.globalCompositeOperation = "lighter"; g.globalAlpha = a; g.fillStyle = bl; g.fillRect(cx - w, cy - r, w * 2, r * 2); g.restore(); }
      rim("wide", cx, cy, r, a * 0.35, asp, "rgba(255,255,255,.5)", 1);
    }
    const C = {
      // просто обложка: чуть парит и дышит басом, по ней изредка проходит блик, снизу — отражение
      still(W, H, a) {
        const [cx, cy0, m] = ctr(W, H), cy = cy0 - m * 0.02 + Math.sin(T * 0.35) * m * 0.008, A = pal.art;
        if (A && A.wide) return stillWide(W, H, a, cx, cy, m, A.wide);
        const r = m * 0.25 * (1 + bass * 0.02);
        tips = [];
        const y0 = cy + r * 1.03, hh = r * 0.6, K = 8;                                                                      // отражение тает книзу
        for (let i = 0; i < K; i++) {
          g.save(); g.beginPath(); g.rect(cx - r * 1.2, y0 + hh * i / K, r * 2.4, hh / K + 0.5); g.clip();
          g.translate(0, y0 * 2); g.scale(1, -1); drawArt("square", cx, cy + r * 0.03, r, a * 0.2 * Math.pow(1 - i / K, 1.6), 0, 0, true); g.restore();
        }
        drawArt("square", cx, cy, r, a, 0, 0);
        const ph = (T * 0.09) % 1, sx = cx - r * 2.2 + ph * r * 4.4;                                                         // блик
        if (ph < 0.6) { g.save(); shp("square", cx, cy, r); g.clip(); const bl = g.createLinearGradient(sx - r * 0.5, cy - r, sx + r * 0.5, cy + r);
          bl.addColorStop(0, "rgba(255,255,255,0)"); bl.addColorStop(0.5, "rgba(255,255,255,.16)"); bl.addColorStop(1, "rgba(255,255,255,0)");
          g.globalCompositeOperation = "lighter"; g.globalAlpha = a; g.fillStyle = bl; g.fillRect(cx - r, cy - r, r * 2, r * 2); g.restore(); }
        rim("square", cx, cy, r, a * 0.35, 0, "rgba(255,255,255,.5)", 1);
      },
      // круги: пластинка вращается, на каждый удар баса — светящаяся волна расходится кругами
      halo(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.2 * (1 + bass * 0.04), now = performance.now();
        if (beatAt !== ripBeat) { ripBeat = beatAt; ripples.push({ t: now, c: Math.floor(Math.random() * 4), w: 1 + thump * 2 }); }
        if (now - ripAt > (playing ? 1400 : 2600)) { ripAt = now; ripples.push({ t: now, c: ripples.length % 4, w: 0.8 }); }
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let i = ripples.length - 1; i >= 0; i--) {
          const p = ripples[i], k = (now - p.t) / 2600; if (k >= 1) { ripples.splice(i, 1); continue; }
          const rr = r * (1.04 + k * 1.9), al = (1 - k) * (1 - k);
          g.beginPath(); g.arc(cx, cy, rr, 0, TAU); glowStroke(1.2 + p.w * (1 - k) * 1.6, pal.rgb(p.c, 1, 0.4), pal.rgb(p.c, 0.8, 0.2), a * al * 0.8, 4);
        }
        const gl = g.createRadialGradient(cx, cy, r * 0.9, cx, cy, r * 1.5); gl.addColorStop(0, pal.rgb(1, 0.35 + bass * 0.3, 0.3)); gl.addColorStop(1, pal.rgb(0, 0, 0));
        g.globalAlpha = a; g.fillStyle = gl; g.fillRect(cx - r * 1.5, cy - r * 1.5, r * 3, r * 3);
        drawArt("circle", cx, cy, r, a, 0, sway(T, 0.4));
        rim("circle", cx, cy, r, a, 0);
        for (let i = 0; i < 12; i++) { const an = i / 12 * TAU; tips.push({ x: cx + Math.cos(an) * r, y: cy + Math.sin(an) * r, dx: Math.cos(an) * 1.2, dy: Math.sin(an) * 1.2 }); }
      },
      // квадрат: спектр лучами со всех четырёх сторон, бас — в середине каждой стороны
      edge(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.18 * (1 + bass * 0.03), L = m * 0.13, n = 22;
        tips = [];
        const gr = g.createRadialGradient(cx, cy, r, cx, cy, r + L * 1.4); gr.addColorStop(0, pal.rgb(0, 1, 0.15)); gr.addColorStop(0.5, pal.rgb(1, 1, 0.25)); gr.addColorStop(1, pal.rgb(3, 1, 0.4));
        g.globalCompositeOperation = "lighter"; g.lineCap = "round"; g.beginPath();
        for (let sd = 0; sd < 4; sd++) {
          const an = sd * Math.PI / 2 - Math.PI / 2, nx = Math.cos(an), ny = Math.sin(an), tx = -ny, ty = nx;
          for (let i = 0; i < n; i++) {
            const u = (i + 0.5) / n * 2 - 1, v = Math.max(0.03, val(Math.abs(u) * 0.95)), x = cx + nx * (r + 8) + tx * u * r * 0.92, y = cy + ny * (r + 8) + ty * u * r * 0.92;
            g.moveTo(x, y); g.lineTo(x + nx * v * L, y + ny * v * L); if (i % 3 === 1) tips.push({ x: x + nx * v * L, y: y + ny * v * L, dx: nx * 1.3, dy: ny * 1.3 });
          }
        }
        glowStroke(clamp(r * 1.84 / n * 0.4, 2, 7), gr, gr, a, 2.6);
        drawArt("square", cx, cy, r, a, 0, 0);
        rim("square", cx, cy, r, a * 0.6, 0);
      },
      // соты: шестиугольник, вокруг — его отзвуки из недавнего прошлого расходятся и поворачиваются, в углах — огоньки
      hex(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.19 * (1 + bass * 0.03);
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let k = 6; k >= 1; k--) {
          const src = hist[Math.min(hist.length - 1, k * 2)] || sm; let e = 0; for (let i = 0; i < 16; i++) e += src[i]; e /= 16;
          const rr = r * (1 + k * 0.17 + e * 0.22), rot = Math.sin(T * 0.13 + k * 0.5) * 0.06 * k, ci = k % 4;
          shp("hex", cx, cy, rr, rot); glowStroke(1.3, pal.rgb(ci, 1, 0.35), pal.rgb(ci, 0.8, 0.2), a * (0.75 - k * 0.1), 3.4);
          if (k === 1 || k === 4) for (let i = 0; i < 6; i++) { const an = rot - Math.PI / 2 + i / 6 * TAU, R = rr / Math.cos(Math.PI / 6), x = cx + Math.cos(an) * R, y = cy + Math.sin(an) * R;
            g.globalAlpha = a * (0.5 + e); g.fillStyle = pal.rgb(3, 1, 0.6); g.beginPath(); g.arc(x, y, 1.6 + e * 3, 0, TAU); g.fill(); tips.push({ x, y, dx: Math.cos(an), dy: Math.sin(an) }); }
        }
        drawArt("hex", cx, cy, r, a, 0, 0);
        rim("hex", cx, cy, r, a * 0.7, 0);
      },
      // орбиты: три наклонные орбиты, по ним летят огоньки с хвостами — за обложкой и перед ней
      orbit(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.16 * (1 + bass * 0.03);
        if (!orbs.length) for (let i = 0; i < 3 * 26; i++) orbs.push({ o: i % 3, ph: Math.random() * TAU, sp: 0.6 + Math.random() * 0.6, c: Math.floor(Math.random() * 4), t: [] });
        const O = [[0.25, 1.5, 0.3], [-0.6, 1.75, 0.38], [1.1, 2.0, 0.24]];    // поворот, радиус (в r), наклон (сплющенность)
        const back = [], front = [];
        g.globalCompositeOperation = "lighter"; tips = [];
        O.forEach(([rot, k, fl], i) => { g.save(); g.translate(cx, cy); g.rotate(rot + T * 0.02); g.scale(1, fl); g.beginPath(); g.arc(0, 0, r * k, 0, TAU); g.restore();
          g.globalAlpha = a * 0.18; g.strokeStyle = pal.rgb(i + 1, 1, 0.4); g.lineWidth = 1; g.stroke(); });
        for (const p of orbs) {
          const [rot0, k, fl] = O[p.o], rot = rot0 + T * 0.02; p.ph += 0.004 * p.sp * (1 + energy * 3.5);
          const v = val(((p.ph / TAU) % 1 + 1) % 1 * 0.9), R = r * k * (1 + v * 0.12), lx = Math.cos(p.ph) * R, ly = Math.sin(p.ph) * R * fl;
          const x = cx + lx * Math.cos(rot) - ly * Math.sin(rot), y = cy + lx * Math.sin(rot) + ly * Math.cos(rot);
          p.t.push(x, y); if (p.t.length > 18) p.t.splice(0, 2);
          (Math.sin(p.ph) < 0 ? back : front).push([p, 1.2 + v * 2.4]);
          if (Math.random() < 0.05) tips.push({ x, y, dx: (x - cx) / r * 0.5, dy: (y - cy) / r * 0.5 });
        }
        const dots = (L) => { for (const [p, s] of L) { const t = p.t, n = t.length;
          if (n >= 4) { g.beginPath(); g.moveTo(t[0], t[1]); for (let i = 2; i < n; i += 2) g.lineTo(t[i], t[i + 1]); g.globalAlpha = a * 0.3; g.strokeStyle = pal.rgb(p.c, 1, 0.3); g.lineWidth = s * 0.7; g.stroke(); }
          g.globalAlpha = a * 0.25; g.fillStyle = pal.rgb(p.c, 1, 0.3); g.beginPath(); g.arc(t[n - 2], t[n - 1], s * 2.6, 0, TAU); g.fill();
          g.globalAlpha = a; g.fillStyle = pal.rgb(p.c, 1, 0.6); g.beginPath(); g.arc(t[n - 2], t[n - 1], s, 0, TAU); g.fill(); } };
        dots(back);
        drawArt("circle", cx, cy, r, a, 0, sway(T, 0.33));
        rim("circle", cx, cy, r, a * 0.7, 0);
        g.globalCompositeOperation = "lighter"; dots(front);
      },
      // капля: вокруг круга — три живых светящихся контура, их выпуклости — спектр
      liquid(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.18 * (1 + bass * 0.04), n = 140;
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let k = 2; k >= 0; k--) {
          const src = hist[Math.min(hist.length - 1, k * 3)] || sm, P = [];
          for (let i = 0; i < n; i++) {
            const t = i / n, f = Math.min(t, 1 - t) * 2, an = -Math.PI / 2 + t * TAU, v = (lerpA(src, f * 0.9) * 2 + lerpA(src, Math.min(1, f * 0.9 + 0.05)) + lerpA(src, Math.max(0, f * 0.9 - 0.05))) / 4;
            const rr = r * (1.06 + k * 0.1) + v * m * (0.11 - k * 0.02) + Math.sin(an * 3 + T * (0.7 + k * 0.2) + k * 2) * m * 0.01 + Math.sin(an * 5 - T * 0.5) * m * 0.006;
            P.push([cx + Math.cos(an) * rr, cy + Math.sin(an) * rr]);
          }
          g.beginPath(); g.moveTo((P[n - 1][0] + P[0][0]) / 2, (P[n - 1][1] + P[0][1]) / 2);
          for (let i = 0; i < n; i++) { const q = P[(i + 1) % n]; g.quadraticCurveTo(P[i][0], P[i][1], (P[i][0] + q[0]) / 2, (P[i][1] + q[1]) / 2); }
          g.closePath();
          const ci = [1, 2, 0][k], fg = g.createRadialGradient(cx, cy, r, cx, cy, r * 1.9); fg.addColorStop(0, pal.rgb(ci, 0.22, 0.1)); fg.addColorStop(1, pal.rgb(ci, 0, 0));
          g.globalAlpha = a * (0.9 - k * 0.2); g.fillStyle = fg; g.fill();
          glowStroke(1.6 - k * 0.3, pal.rgb(ci, 1, 0.4), pal.rgb(ci, 0.8, 0.2), a * (0.9 - k * 0.22), 3.6);
          if (!k) for (let i = 0; i < n; i += 10) tips.push({ x: P[i][0], y: P[i][1], dx: (P[i][0] - cx) / r, dy: (P[i][1] - cy) / r });
        }
        drawArt("circle", cx, cy, r, a, 0, sway(T, 0.4));
        rim("circle", cx, cy, r, a * 0.5, 0, "rgba(255,255,255,.6)", 1);
      },
      // точки: восьмиугольник, вокруг — кольца точек, точка тем крупнее и ярче, чем громче её полоса; кольца вращаются навстречу
      dots(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.18 * (1 + bass * 0.03), rings = 6;
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let k = 0; k < rings; k++) {
          const R = r * 1.2 + k * m * 0.03, cnt = 48 + k * 8, rot = T * 0.05 * (k % 2 ? -1 : 1), src = hist[Math.min(hist.length - 1, k)] || sm, ci = k % 4;
          for (const pass of [0, 1]) {
            g.globalAlpha = a * (pass ? 0.95 : 0.2) * (1 - k * 0.1); g.fillStyle = pal.rgb(ci, 1, pass ? 0.5 : 0.2); g.beginPath();
            for (let i = 0; i < cnt; i++) {
              const t = i / cnt, f = Math.min(t, 1 - t) * 2, v = lerpA(src, f * 0.92), on = clamp(v * 1.6 - k * 0.14, 0, 1), an = rot - Math.PI / 2 + t * TAU;
              if (on < 0.05 && pass) continue;
              const x = cx + Math.cos(an) * R, y = cy + Math.sin(an) * R, s = pass ? 0.6 + on * 2.4 : 1.1 + on * 5;
              g.moveTo(x + s, y); g.arc(x, y, s, 0, TAU);
              if (pass && k === 2 && on > 0.5 && i % 4 === 0) tips.push({ x, y, dx: Math.cos(an), dy: Math.sin(an) });
            }
            g.fill();
          }
        }
        drawArt("oct", cx, cy, r, a, 0, 0);
        rim("oct", cx, cy, r, a * 0.7, 0);
      },
      // цветок: вокруг круга — лепестки в два слоя, длина — громкость полосы, слегка покачиваются
      petals(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.16 * (1 + bass * 0.04);
        g.globalCompositeOperation = "lighter"; tips = [];
        for (const [layer, n, off, wk] of [[1, 18, 0.5, 0.2], [0, 18, 0, 0.16]]) {
          const ci = layer ? 0 : 2, rot = T * 0.03 * (layer ? -1 : 1);
          for (let i = 0; i < n; i++) {
            const t = (i + off) / n, f = Math.min(t, 1 - t) * 2, v = val(f * 0.9), an = rot - Math.PI / 2 + t * TAU + Math.sin(T * 0.8 + i) * 0.03;
            const L = r * (0.35 + layer * 0.15) + v * m * (0.16 + layer * 0.03), w = r * wk * (0.8 + v * 0.5), c = Math.cos(an), s = Math.sin(an), px = -s, py = c;
            const x0 = cx + c * r * 0.96, y0 = cy + s * r * 0.96, x1 = x0 + c * L, y1 = y0 + s * L;
            g.beginPath(); g.moveTo(x0, y0);
            g.bezierCurveTo(x0 + c * L * 0.3 + px * w, y0 + s * L * 0.3 + py * w, x1 - c * L * 0.25 + px * w * 0.5, y1 - s * L * 0.25 + py * w * 0.5, x1, y1);
            g.bezierCurveTo(x1 - c * L * 0.25 - px * w * 0.5, y1 - s * L * 0.25 - py * w * 0.5, x0 + c * L * 0.3 - px * w, y0 + s * L * 0.3 - py * w, x0, y0);
            const pg = g.createLinearGradient(x0, y0, x1, y1); pg.addColorStop(0, pal.rgb(ci, 0.05, 0)); pg.addColorStop(0.6, pal.rgb(ci + 1, 0.4 + v * 0.3, 0.2)); pg.addColorStop(1, pal.rgb(3, 0.7, 0.5));
            g.globalAlpha = a * (layer ? 0.5 : 0.75); g.fillStyle = pg; g.fill();
            g.globalAlpha = a * (layer ? 0.25 : 0.45); g.strokeStyle = pal.rgb(ci + 1, 1, 0.5); g.lineWidth = 1; g.stroke();
            if (!layer && v > 0.25) tips.push({ x: x1, y: y1, dx: c, dy: s });
          }
        }
        drawArt("circle", cx, cy, r, a, 0, sway(T, 0.33));
        rim("circle", cx, cy, r, a * 0.6, 0);
      },
      // неон: вокруг квадрата — три неоновые рамки, по каждой бежит огонёк, на сильной доле рамки вспыхивают
      neon(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.2 * (1 + bass * 0.02), fl = 0.35 + thump * 0.9;
        g.globalCompositeOperation = "lighter"; tips = [];
        for (let k = 0; k < 3; k++) {
          const rr = r + 10 + k * m * 0.028, ci = k + 1, sp = (k % 2 ? -1 : 1) * (0.05 + energy * 0.12 + k * 0.02), head = ((T * sp + k * 0.33) % 1 + 1) % 1, len = 0.14 + energy * 0.22;
          shp("square", cx, cy, rr); glowStroke(1.1, pal.rgb(ci, 1, 0.3), pal.rgb(ci, 0.7, 0.2), a * (0.22 + fl * 0.4) * (1 - k * 0.2), 4);
          g.beginPath();
          for (let i = 0; i <= 40; i++) { const f = head - len * (1 - i / 40), q = onShape("square", cx, cy, rr, 0, ((f % 1) + 1) % 1); if (i) g.lineTo(q[0], q[1]); else g.moveTo(q[0], q[1]); }
          glowStroke(2.2, pal.rgb(ci, 1, 0.6), pal.rgb(ci, 1, 0.35), a, 4.5);
          const q = onShape("square", cx, cy, rr, 0, head); tips.push({ x: q[0], y: q[1], dx: q[2], dy: q[3] });
          g.globalAlpha = a; g.fillStyle = "rgba(255,255,255,.95)"; g.beginPath(); g.arc(q[0], q[1], 2.2, 0, TAU); g.fill();
        }
        drawArt("square", cx, cy, r, a, 0, 0);
        rim("square", cx, cy, r, a * 0.5, 0, "rgba(255,255,255,.6)", 1);
      },
      // эхо: за обложкой — её прозрачные копии веером; на сильной доле расходятся шире
      echo(W, H, a) {
        const [cx, cy, m] = ctr(W, H), r = m * 0.21 * (1 + bass * 0.02);
        tips = [];
        for (let k = 5; k >= 1; k--) {
          const s = 1 + k * (0.06 + thump * 0.035 + bass * 0.02), rot = Math.sin(T * 0.23 + k * 0.9) * 0.045 * k, dx = Math.sin(T * 0.17 + k) * m * 0.006 * k;
          g.save(); g.translate(cx + dx, cy); g.rotate(rot); g.translate(-(cx + dx), -cy);
          drawArt("square", cx + dx, cy, r * s, a * (0.2 - k * 0.03), 0, 0);
          g.restore();
          shp("square", cx + dx, cy, r * s, rot); g.globalCompositeOperation = "lighter"; g.globalAlpha = a * (0.35 - k * 0.05); g.strokeStyle = pal.rgb(k, 1, 0.45); g.lineWidth = 1; g.stroke();
        }
        drawArt("square", cx, cy, r, a, 0, 0);
        rim("square", cx, cy, r, a * 0.5, 0, "rgba(255,255,255,.55)", 1);
      },
      // «из частиц» — рисует сцена (Morph), здесь пусто
      dust() { tips = []; }
    };
    function nextCover(manual) {
      cprev = cst;
      if (manual) { cst = CK[(CK.indexOf(cprev) + 1) % CK.length]; cMan = performance.now(); try { localStorage.setItem("dw.scene.cover", cst); } catch (e) { } }
      else { const l = CK.filter(k => k !== cst && !NO_AUTO_C.has(k)); cst = l[Math.floor(Math.random() * l.length)]; }
      cFade = cAt = performance.now(); kick(); return cst;
    }

    let last = performance.now(), frameMs = 16, qAt = 0; const qOf = {};
    function frame() {
      raf = 0; if (dead) return;
      const now = performance.now(), dt = Math.min(0.1, (now - last) / 1000), t = (now - t0) / 1000; last = now;
      step(dt); pal.tick(0.02 * Math.min(2, dt * 60));
      const on = view === "eq" || view === "cover", pon = view === "plasma", fam = on ? view : shown;
      if (pon && plasma && pz.clientWidth) {
        plasma.draw(t, pal, bass, mid, high, energy, thump);
        if (!plasma.ok) { plasma.lose(); plasma = null; pz.classList.remove("on"); if (onFail) try { onFail("plasma"); } catch (e) { } }
      }
      if ((on || now - offAt < 1600) && fam) {
        const cur = fam === "cover" ? cst : style;
        // слабая видеокарта: кадр стабильно дольше 28 мс — этот вид рисуем реже по пикселям (1 → 0,75 → 0,5), не дёргаясь
        if (on && playing && !fadeAt && !cFade) { frameMs = frameMs * 0.94 + dt * 1000 * 0.06;
          if (frameMs > 28 && (qOf[cur] || 1) > 0.5 && now - qAt > 2500) { qOf[cur] = (qOf[cur] || 1) - 0.25; qAt = now; frameMs = 16; } }
        const dpr = Math.min(2, root.devicePixelRatio || 1) * (qOf[cur] || 1), W = cv.clientWidth, H = cv.clientHeight;
        if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
        g.setTransform(dpr, 0, 0, dpr, 0, 0);
        backdrop(W, H);
        if (fam === "cover") ambient(W, H, 1);
        const z = 1 + thump * (fam === "cover" ? 0.02 : 0.045); g.setTransform(dpr * z, 0, 0, dpr * z, W * dpr * (1 - z) / 2, H * dpr * (1 - z) * 0.47);   // толчок баса
        if (fam === "cover") {
          // «Обложка» сама меняет вид раз в ~35 с (выбрали руками — держим минуту)
          if (on && playing && now - cAt > (now - cMan < 60000 ? 60000 : 35000)) nextCover(false);
          const k = cFade ? clamp((now - cFade) / 1400, 0, 1) : 1, e = k * k * (3 - 2 * k);
          // кадр видео — всегда целиком («просто обложка» в рамке по кадру); выбранный вид вернётся с квадратной обложкой
          const vw = pal.art && pal.art.wide ? "still" : null;
          if (cFade && cprev && k < 1 && !vw) { const keep = tips; C[cprev](W, H, 1 - e); tips = keep; } else cFade = 0;
          C[vw || cst](W, H, cFade ? e : 1);
        } else {
          // сам меняет вид раз в ~25 с (выбрали руками — держим минуту)
          if (on && playing && now - styleAt > (now - manualAt < 60000 ? 60000 : 25000)) next(false);
          const k = fadeAt ? clamp((now - fadeAt) / 1400, 0, 1) : 1, e = k * k * (3 - 2 * k);
          if (fadeAt && prev && k < 1) { const keep = tips; S[prev](W, H, 1 - e); tips = keep; } else fadeAt = 0;
          S[style](W, H, fadeAt ? e : 1);
        }
        drawSparks(W, H, dt);
        g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
      }
      if (view || now - offAt < 1600) raf = requestAnimationFrame(frame);
    }
    const kick = () => { if (!raf && !dead) { last = performance.now(); raf = requestAnimationFrame(frame); } };
    function next(manual) {
      prev = style;
      if (manual) { style = SK[(SK.indexOf(prev) + 1) % SK.length]; manualAt = performance.now(); try { localStorage.setItem("dw.scene.eq", style); } catch (e) { } }
      else { const l = SK.filter(k => k !== style && !NO_AUTO.has(k)); style = l[Math.floor(Math.random() * l.length)]; }
      fadeAt = performance.now(); styleAt = fadeAt; kick(); return style;
    }
    return {
      view(v) {
        v = v === "eq" || v === "plasma" || v === "cover" ? v : null; if (v === view) return;
        if (!v || view === "eq" || view === "cover") offAt = performance.now();
        if (v === "eq" || v === "cover") { if (shown && shown !== v) offAt = 0; shown = v; }
        view = v; cv.classList.toggle("on", v === "eq" || v === "cover"); pz.classList.toggle("on", v === "plasma" && !!plasma);
        if (v === "eq") { styleAt = performance.now(); sparks.length = 0; }
        if (v === "cover") { cAt = performance.now(); sparks.length = 0; ripples.length = 0; }
        kick();
      },
      data(v) { feed(v); if (view) kick(); },
      track(art, title) { pal.track(art, title); },
      shuffle() { pal.shuffle(); },
      next(manual) { return next(manual !== false); },
      set(s) { if (STYLES[s] && s !== style) { prev = style; style = s; fadeAt = styleAt = performance.now(); kick(); } },
      get style() { return style; },
      get current() { return view; },
      get plasmaOk() { return !!plasma; },
      styleName: (s) => STYLES[s || style],
      after: (s) => STYLES[SK[(SK.indexOf(s || style) + 1) % SK.length]],
      // «Обложка»: вид, его имя, следующий по кнопке
      nextCover(manual) { return nextCover(manual !== false); },
      get coverStyle() { return cst; },
      coverName: (s) => COVERS[s || cst],
      coverAfter: () => COVERS[CK[(CK.indexOf(cst) + 1) % CK.length]],
      pal: () => pal.now.map(c => c.slice()),
      levels: () => ({ bass, mid, high, energy, playing, thump }),
      destroy() { dead = true; if (raf) cancelAnimationFrame(raf); if (plasma) plasma.lose(); pz.remove(); cv.remove(); }
    };
  }

  /* ---------- «Космос»: природные формы из частиц, каждый раз новые ---------- */
  function mul(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const gs = (r) => { const v = (r() + r() + r() + r() - 2) * 0.866; return clamp(v, -2.6, 2.6); };
  // цвет по t 0…1 вдоль палитры (+ немного белого для «звёздности»)
  function grad(P, t, w) {
    t = clamp(t, 0, 0.999) * (P.length - 1); const i = Math.floor(t), u = t - i, a = P[i], b = P[i + 1];
    return [0, 1, 2].map(k => { const v = (a[k] + (b[k] - a[k]) * u) / 255; return v + (1 - v) * (w || 0); });
  }
  // плавная 3D-шумовая функция (для туманностей и потоков)
  function noise3(seed) {
    const h = (x, y, z) => { let n = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(z, 2147483647) + seed; n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
    const sm2 = (t) => t * t * (3 - 2 * t);
    const n = (x, y, z) => { const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z), u = sm2(x - X), v = sm2(y - Y), w = sm2(z - Z);
      const L = (a, b, t) => a + (b - a) * t;
      return L(L(L(h(X, Y, Z), h(X + 1, Y, Z), u), L(h(X, Y + 1, Z), h(X + 1, Y + 1, Z), u), v), L(L(h(X, Y, Z + 1), h(X + 1, Y, Z + 1), u), L(h(X, Y + 1, Z + 1), h(X + 1, Y + 1, Z + 1), u), v), w); };
    return (x, y, z) => { let s = 0, a = 0.5; for (let i = 0; i < 4; i++) { s += a * n(x, y, z); x = x * 2.03 + 3.1; y = y * 2.03 + 1.7; z = z * 2.03 + 5.3; a *= 0.5; } return s; };
  }
  // траектория ОДУ (странные аттракторы): шаг Рунге — Кутты, разгон, M точек
  function flow(f, p, dt, M, warm) {
    const out = new Float32Array(M * 3);
    const st = (q) => { const k1 = f(q), a = q.map((v, i) => v + k1[i] * dt / 2), k2 = f(a), b = q.map((v, i) => v + k2[i] * dt / 2), k3 = f(b), c = q.map((v, i) => v + k3[i] * dt), k4 = f(c);
      return q.map((v, i) => v + dt / 6 * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i])); };
    for (let i = 0; i < warm; i++) p = st(p);
    for (let i = 0; i < M; i++) { p = st(p); if (!p.every(Number.isFinite) || Math.abs(p[0]) > 1e4) return null; out[i * 3] = p[0]; out[i * 3 + 1] = p[1]; out[i * 3 + 2] = p[2]; }
    return out;
  }
  const ATTR = [
    ["lorenz", (r) => { const s = 10, R = 26 + r() * 8, b = 8 / 3; return { f: (p) => [s * (p[1] - p[0]), p[0] * (R - p[2]) - p[1], p[0] * p[1] - b * p[2]], p: [0.1 + r(), 0, 20], dt: 0.006 }; }],
    ["aizawa", (r) => { const a = 0.9 + r() * 0.07, b = 0.7, c = 0.6, d = 3.5, e = 0.25, f = 0.1; return { f: (p) => { const [x, y, z] = p; return [(z - b) * x - d * y, d * x + (z - b) * y, c + a * z - z * z * z / 3 - (x * x + y * y) * (1 + e * z) + f * z * x * x * x]; }, p: [0.1, 0, 0.01 + r() * 0.1], dt: 0.01 }; }],
    ["thomas", (r) => { const b = 0.18 + r() * 0.025; return { f: (p) => [Math.sin(p[1]) - b * p[0], Math.sin(p[2]) - b * p[1], Math.sin(p[0]) - b * p[2]], p: [1.1 + r(), 1.1, -0.01], dt: 0.06 }; }],
    ["halvorsen", (r) => { const a = 1.35 + r() * 0.5; return { f: (p) => [-a * p[0] - 4 * p[1] - 4 * p[2] - p[1] * p[1], -a * p[1] - 4 * p[2] - 4 * p[0] - p[2] * p[2], -a * p[2] - 4 * p[0] - 4 * p[1] - p[0] * p[0]], p: [-1.48, -1.51, 2.04], dt: 0.005 }; }],
    ["dadras", (r) => { const a = 3, b = 2.7, c = 1.7, d = 2, e = 9 - r(); return { f: (p) => [p[1] - a * p[0] + b * p[1] * p[2], c * p[1] - p[0] * p[2] + p[2], d * p[0] * p[1] - e * p[2]], p: [1.1, 2.1, -2], dt: 0.005 }; }],
    ["rossler", (r) => { const a = 0.2, b = 0.2, c = 5.2 + r() * 1.5; return { f: (p) => [-p[1] - p[2], p[0] + a * p[1], b + p[2] * (p[0] - c)], p: [1, 1, 0], dt: 0.03 }; }]];

  const GENS = {
    galaxy(r, P) {
      const arms = 2 + Math.floor(r() * 3), tw = 2.2 + r() * 2.6, spread = 0.18 + r() * 0.22, rot = r() * TAU, bul = 0.12 + r() * 0.12;
      return { rot: [62 + r() * 18, 0, r() * 30 - 15], pitch: 0.35, gen(i, n, R) {
        const u = R();
        if (u < bul) { const s = Math.abs(gs(R)) * 0.16, a = R() * TAU, y = gs(R) * 0.09; return [Math.cos(a) * s, y * 0.7, Math.sin(a) * s].concat(grad([[255, 244, 225], P[3], P[1]], s * 4, 0.25)); }
        if (u > 0.93) { const rr = Math.sqrt(R()) * 1.25, a = R() * TAU; return [Math.cos(a) * rr, gs(R) * 0.03, Math.sin(a) * rr].concat(grad(P, R(), 0.1).map(v => v * 0.45)); }
        const k = Math.floor(R() * arms), rr = 0.08 + Math.pow(R(), 0.8) * 1.05, a = rot + k * TAU / arms + Math.log(rr / 0.08) * tw / 2.4 + gs(R) * spread / (0.4 + rr);
        const th = 0.025 + 0.05 * (1 - rr);
        return [Math.cos(a) * rr + gs(R) * 0.02, gs(R) * th, Math.sin(a) * rr + gs(R) * 0.02].concat(grad(P, rr / 1.13 + gs(R) * 0.08, R() < 0.12 ? 0.6 : 0.05)); } };
    },
    nebula(r, P) {
      const G = 30, seed = Math.floor(r() * 1e9), nz = noise3(seed), nc = noise3(seed + 77), fq = 1.6 + r() * 1.6, cut = 0.5 + r() * 0.06, sx = 1 + r() * 0.6, sy = 0.6 + r() * 0.5;
      const cdf = new Float32Array(G * G * G); let tot = 0;
      for (let z = 0; z < G; z++) for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const X = x / G * 2 - 1, Y = y / G * 2 - 1, Z = z / G * 2 - 1, d = Math.hypot(X / sx, Y / sy, Z);
        let v = nz(X * fq + 9, Y * fq + 3, Z * fq + 5) - cut + 0.32 * (1 - d); v = v > 0 ? Math.pow(v, 1.6) : 0;
        const fil = 1 - Math.abs(nc(X * fq * 1.7, Y * fq * 1.7, Z * fq * 1.7) - 0.5) * 2; v *= 0.35 + 0.65 * Math.pow(fil, 3);
        tot += v; cdf[(z * G + y) * G + x] = tot;
      }
      return { rot: [0, 0, 0], pitch: 0.1, gen(i, n, R) {
        if (R() < 0.04) { const a = R() * TAU, y = R() * 2 - 1, s = Math.sqrt(1 - y * y), rr = 0.5 + R() * 0.6; return [Math.cos(a) * s * rr * sx, y * rr * sy, Math.sin(a) * s * rr].concat([1, 1, 1].map(v => v * (0.6 + R() * 0.4))); }
        const q = R() * tot; let lo = 0, hi = cdf.length - 1; while (lo < hi) { const m = (lo + hi) >> 1; if (cdf[m] < q) lo = m + 1; else hi = m; }
        const x = lo % G, y = Math.floor(lo / G) % G, z = Math.floor(lo / G / G), X = (x + R()) / G * 2 - 1, Y = (y + R()) / G * 2 - 1, Z = (z + R()) / G * 2 - 1;
        const c = nc(X * 1.3 + 2, Y * 1.3, Z * 1.3);
        return [X, Y, Z].concat(grad(P, (c - 0.3) * 2.2, R() < 0.05 ? 0.5 : 0)); } };
    },
    attractor(r, P) {
      for (let tries = 0; tries < 4; tries++) {
        const [, mk] = ATTR[Math.floor(r() * ATTR.length)], A = mk(r), M = 24000, tr = flow(A.f, A.p, A.dt, M, 6000);
        if (!tr) continue;
        let sp = 0; const spd = new Float32Array(M);
        for (let i = 1; i < M; i++) { const d = Math.hypot(tr[i * 3] - tr[i * 3 - 3], tr[i * 3 + 1] - tr[i * 3 - 2], tr[i * 3 + 2] - tr[i * 3 - 1]); spd[i] = d; sp = Math.max(sp, d); }
        if (!(sp > 0)) continue;
        return { rot: [r() * 360, r() * 360, 0], pitch: 0.2, gen(i, n, R) {
          const k = Math.floor(R() * (M - 1)), u = R(), o = k * 3;
          const x = tr[o] + (tr[o + 3] - tr[o]) * u, y = tr[o + 1] + (tr[o + 4] - tr[o + 1]) * u, z = tr[o + 2] + (tr[o + 5] - tr[o + 2]) * u, j = 0.004;
          return [x * (1 + gs(R) * j), y * (1 + gs(R) * j), z * (1 + gs(R) * j)].concat(grad(P, Math.pow(spd[k + 1] / sp, 0.7), R() < 0.06 ? 0.55 : 0)); } };
      }
      return GENS.galaxy(r, P);
    },
    silk(r, P) {                                         // аттрактор Клиффорда — «шёлк»
      let a, b, c, d, ok = false;
      for (let tries = 0; tries < 40 && !ok; tries++) {
        a = (r() * 2 - 1) * 2.1; b = (r() * 2 - 1) * 2.1; c = (r() * 2 - 1) * 1.6; d = (r() * 2 - 1) * 1.6;
        const seen = new Map(); let x = 0.1, y = 0.1, top = 0;
        for (let i = 0; i < 4000; i++) { const nx = Math.sin(a * y) + c * Math.cos(a * x), ny = Math.sin(b * x) + d * Math.cos(b * y); x = nx; y = ny;
          if (i > 100) { const k = Math.floor((x + 3) * 8) * 64 + Math.floor((y + 3) * 8), v = (seen.get(k) || 0) + 1; seen.set(k, v); top = Math.max(top, v); } }
        ok = seen.size > 380 && top < 90;                // и не сгусток в одной точке с редкими нитями
      }
      let x = 0.1, y = 0.1, ph = r() * TAU, dep = 0.12 + r() * 0.25;
      return { rot: [r() * 30 - 15, r() * 40 - 20, r() * 360], pitch: 0.05, gen(i, n, R) {
        const nx = Math.sin(a * y) + c * Math.cos(a * x), ny = Math.sin(b * x) + d * Math.cos(b * y), dx = nx - x, dy = ny - y; x = nx; y = ny;
        const ang = (Math.atan2(dy, dx) / TAU + 1) % 1;
        return [x, y, Math.sin(x * 1.3 + ph) * Math.cos(y * 1.1) * dep + gs(R) * 0.01].concat(grad(P, ang, R() < 0.04 ? 0.5 : 0)); } };
    },
    abc(r, P) {                                          // поток Арнольда — Бельтрами — Чилдресса: ленты, как стаи
      const A = 1, B = 0.6 + r() * 0.6, C = 0.4 + r() * 0.5, L = 6 + Math.floor(r() * 8), paths = [], dt = 0.05, M = 700;
      const f = (p) => [A * Math.sin(p[2]) + C * Math.cos(p[1]), B * Math.sin(p[0]) + A * Math.cos(p[2]), C * Math.sin(p[1]) + B * Math.cos(p[0])];
      for (let k = 0; k < L; k++) { const t = flow(f, [r() * 6, r() * 6, r() * 6], dt, M, 0); if (t) paths.push(t); }
      const cx = Math.PI, box = Math.PI * 1.05;
      return { rot: [r() * 360, r() * 360, 0], pitch: 0.2, gen(i, n, R) {
        const k = Math.floor(R() * paths.length), t = paths[k], j = Math.floor(R() * (M - 1)) * 3;
        let x = t[j] - cx, y = t[j + 1] - cx, z = t[j + 2] - cx;
        x = clamp(x, -box, box); y = clamp(y, -box, box); z = clamp(z, -box, box);
        const w = 0.05 * (0.4 + R()); return [x + gs(R) * w, y + gs(R) * w, z + gs(R) * w].concat(grad(P, (k + 0.5) / paths.length * 0.8 + j / (M * 3) * 0.2, R() < 0.05 ? 0.5 : 0)); } };
    },
    ringneb(r, P) {                                      // кольцевая (планетарная) туманность, иногда с «крыльями»
      const R0 = 0.55 + r() * 0.15, th = 0.12 + r() * 0.1, lobes = false, nz = noise3(Math.floor(r() * 1e9));
      return { rot: [50 + r() * 40, r() * 360, 0], pitch: 0.25, gen(i, n, R) {
        const u = R();
        if (u < 0.03) { const s = Math.abs(gs(R)) * 0.03, a = R() * TAU; return [Math.cos(a) * s, gs(R) * 0.03, Math.sin(a) * s, 1, 0.97, 0.9]; }
        if (lobes && u < 0.33) { const sg = R() < 0.5 ? -1 : 1, a = R() * TAU, h = Math.pow(R(), 0.7), rr = R0 * 0.55 * Math.sin(Math.PI * h) * (0.85 + 0.15 * R());
          return [Math.cos(a) * rr, sg * h * 1.25, Math.sin(a) * rr].concat(grad(P, 0.25 + h * 0.6, 0).map(v => v * 0.6)); }
        const a = R() * TAU, k = nz(Math.cos(a) * 2 + 5, Math.sin(a) * 2, 1), rr = R0 * (0.85 + 0.35 * k) + gs(R) * th * 0.5;
        return [Math.cos(a) * rr, gs(R) * th * (0.6 + k), Math.sin(a) * rr].concat(grad(P, (rr - R0 * 0.75) / (R0 * 0.8), R() < 0.05 ? 0.5 : 0)); } };
    },
    aurora(r, P) {                                       // сияние: занавесь с лучами
      const ph = [r() * TAU, r() * TAU, r() * TAU], fr = [1.1 + r(), 2.3 + r() * 1.5, 4 + r() * 2], am = [0.35, 0.16, 0.07], ray = 30 + r() * 40;
      return { rot: [0, r() * 60 - 30, 0], pitch: 0.12, gen(i, n, R) {
        let x = 0; for (let t = 0; t < 8; t++) { x = R() * 2.8 - 1.4; if (R() < 0.35 + 0.65 * Math.pow(Math.sin(x * ray + ph[0]) * 0.5 + 0.5, 2)) break; }
        const z = am[0] * Math.sin(x * fr[0] + ph[0]) + am[1] * Math.sin(x * fr[1] + ph[1]) + am[2] * Math.sin(x * fr[2] + ph[2]);
        const h = Math.pow(R(), 1.8), y = -0.5 + h * (0.9 + 0.3 * Math.sin(x * 2 + ph[1]));
        return [x, y, z + gs(R) * 0.02].concat(grad(P, h * 1.05, h < 0.04 ? 0.4 : 0).map(v => v * (1 - h * 0.35))); } };
    },
    burst(r, P) {                                        // вспышка: лучи-нити от центра, слегка закручены
      const K = 180 + Math.floor(r() * 220), rays = [], tw = (r() - 0.5) * 1.6;
      for (let k = 0; k < K; k++) { const y = r() * 2 - 1, s = Math.sqrt(1 - y * y), a = r() * TAU; rays.push([Math.cos(a) * s, y, Math.sin(a) * s, 0.3 + Math.pow(r(), 2.2) * 0.9]); }
      return { rot: [r() * 360, r() * 360, 0], pitch: 0.2, gen(i, n, R) {
        const q = rays[Math.floor(R() * K)], t = Math.pow(R(), 0.65) * q[3], an = t * tw, c = Math.cos(an), s = Math.sin(an);
        const x = q[0] * c - q[2] * s, z = q[0] * s + q[2] * c, w = 0.006 + t * 0.01;
        return [x * t + gs(R) * w, q[1] * t + gs(R) * w, z * t + gs(R) * w].concat(grad(P, t / 1.2, t < 0.08 ? 0.7 : 0)); } };
    },
    phyllo(r, P) {                                       // подсолнух: золотой угол, купол
      const G = 2.39996323 + (r() - 0.5) * 0.002, dome = 0.2 + r() * 0.5, M = 3000 + Math.floor(r() * 3000), cap = r() < 0.4;
      return { rot: [60 + r() * 25, 0, 0], pitch: 0.3, gen(i, n, R) {
        const k = Math.floor(R() * M), rr = Math.sqrt(k / M), a = k * G, s = 0.012 * (0.5 + rr);
        const y = cap ? -Math.sqrt(Math.max(0, 1 - rr * rr)) * dome * 2 : -dome * rr * rr;
        return [Math.cos(a) * rr + gs(R) * s, y + gs(R) * s, Math.sin(a) * rr + gs(R) * s].concat(grad(P, rr, k % 21 === 0 ? 0.5 : 0)); } };
    }
  };
  const ORDER = ["galaxy", "galaxy", "nebula", "attractor", "attractor", "attractor", "silk", "silk", "silk", "ringneb", "burst", "phyllo"];   // ABC-поток и сияние на смотре вышли невнятными — не показываем
  let recent = [];
  function cosmos(pal, want) {
    const r = mul((Math.random() * 4294967296) >>> 0);
    const free = ORDER.filter(k => !recent.includes(k)), kind = GENS[want] ? want : free[Math.floor(r() * free.length)] || "galaxy";
    recent = recent.concat(kind).slice(-4);
    // цвета: трека (если есть) или природный набор; иногда — переставлены, чтобы одна форма не была одного цвета
    let P = pal && r() < 0.6 ? pal.map(c => c.slice()) : PALS[Math.floor(r() * PALS.length)].map(c => c.slice());
    if (r() < 0.4) P = [P[1], P[0], P[2], P[3]];
    const g = GENS[kind](r, P);
    return { name: kind, spec: { title: "cosmos:" + kind, parts: [{ type: "field", gen: g.gen, rot: g.rot, area: 4 }] },
      cam: { yaw: r() * 2 - 1, pitch: g.pitch, spin: (0.025 + r() * 0.04) * (r() < 0.5 ? -1 : 1) } };
  }

  root.SceneViz = { create, cosmos, STYLES, COVERS, KINDS: Object.keys(GENS), _gens: GENS };
})(typeof window !== "undefined" ? window : globalThis);
