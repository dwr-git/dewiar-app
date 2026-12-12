"""«Образы» → «Музыка» до идеала (владелец 01.12, 22:17–22:40): «эквалайзер-столбики вращаются и очень размыты… должен
меняться на разные свои виды»; «плазма — бесформенный перетекающий образ… под разные треки»; «космос — разнообразные
созвездия, плавные, рандомные, не повторяющиеся»; «рандомный режим включён по умолчанию… иногда показывать погоду»;
«перетянул изображение — думал, включится „Своя картинка“»; «много картинок непонятных… щиты… пустые звёзды»;
«во весь экран — открылось на втором мониторе»; в «Музыке» во весь экран — лишняя кнопка «Дальше».
Проверяем: виды эквалайзера и генераторы «Космоса» (точки конечные, формы разные), 40 полос спектра из ядра (наклон —
розовый шум ровный), набор образов «Музыки», «Сама» по умолчанию и погода в ней, перетаскивание картинки, окно во весь
экран — на мониторе блокнота, «Дальше» спрятана."""
import json, os, re, subprocess, sys, urllib.parse as up
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- генераторы и виды (node) ----------
JS = r"""
require(process.argv[1]); const V = globalThis.SceneViz;
const out = { styles: Object.keys(V.STYLES), kinds: {} };
const P = [[124,58,237],[219,39,160],[56,140,255],[255,196,235]];
for (let rep = 0; rep < 3; rep++) for (const k of ["galaxy","nebula","attractor","silk","ringneb","burst","phyllo"]) {
  const c = V.cosmos(P, k), f = c.spec.parts[0];
  let bad = 0, n = 6000, lo = [1e9,1e9,1e9], hi = [-1e9,-1e9,-1e9];
  for (let i = 0; i < n; i++) { const q = f.gen(i, n, Math.random); if (q.length < 6 || !q.every(Number.isFinite) || q.slice(3).some(v => v < 0 || v > 1.001)) bad++;
    for (let j = 0; j < 3; j++) { lo[j] = Math.min(lo[j], q[j]); hi[j] = Math.max(hi[j], q[j]); } }
  const o = out.kinds[k] = out.kinds[k] || { bad: 0, ext: [], name: c.name, type: f.type };
  o.bad += bad; o.ext.push(Math.max(...hi.map((h, j) => h - lo[j])));
}
const names = new Set(); for (let i = 0; i < 12; i++) names.add(V.cosmos(null).name); out.variety = names.size;
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "-e", JS, str(ROOT / "ui/assets/sceneviz.js")], capture_output=True, text=True, timeout=120)
try:
    d = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:  # noqa: BLE001
    d = {}
    print(r.stderr[-800:])
ok(d.get("styles") == ["bars", "spectrum", "ring", "waves", "silk", "led", "dunes", "mandala", "ribbons", "orb",
                       "flow", "tunnel", "retro", "spiro", "fireworks"],
   f"эквалайзер — пятнадцать видов (02.12: «ещё разных… фигурами, частицами»; «горы» убраны — «странный квадрат из кривых полосок»): {d.get('styles')}")
vz = (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8")
ok('NO_AUTO = new Set(["led"])' in vz and "!NO_AUTO.has(k)" in vz, "«огоньки» — только кнопкой, «Сама» их не выбирает (02.12: «быстро надоедает»)")
ok("function ringCore" in vz and "pal.cover" in vz, "«кольцо»: в середине — обложка пластинкой, без неё — внутренний спектр и орбиты (02.12: «пустовато»)")
K = d.get("kinds") or {}
ok(len(K) == 7 and all(v["bad"] == 0 and v["type"] == "field" for v in K.values()), f"«Космос»: 7 природных форм, все точки конечные, цвета 0…1: { {k: v['bad'] for k, v in K.items()} }")
ok(all(min(v["ext"]) > 0.3 for v in K.values()), "формы не вырождены в точку")
ok(d.get("variety", 0) >= 6, f"12 раз подряд — разные формы, без повторов подряд ({d.get('variety')} видов)")
mc = (ROOT / "ui/assets/holo/morph-core.js").read_text(encoding="utf-8")
ok("PRIMS.field=function(p)" in mc, "движок: деталь field — точки от генератора")

# ---------- 40 полос из ядра ----------
import numpy as np  # noqa: E402
import sysmusic as SM  # noqa: E402
rng = np.random.default_rng(1)
w = rng.standard_normal(4096); X = np.fft.rfft(w); f = np.fft.rfftfreq(4096, 1 / 16000); X[1:] /= np.sqrt(f[1:]); pink = np.fft.irfft(X); pink /= np.abs(pink).max() * 3
v, pk = SM.fine(pink.astype(np.float32), np)
ok(len(v) == 40 and max(v[8:]) - min(v[8:]) < 0.4, f"розовый шум — ровная полоса, верха не пустые (наклон): {min(v):.2f}…{max(v):.2f}")
t = np.arange(2048) / 16000
v2, _ = SM.fine((0.3 * np.sin(2 * np.pi * 80 * t)).astype(np.float32), np)
ok(max(v2[:6]) > 0.8 and max(v2[20:]) < 0.15, "бас — слева, верха молчат")
ok(SM.fine(np.zeros(10, dtype=np.float32), np)[0] == [0.0] * 40, "мало звука — нули")
src = (ROOT / "core/sysmusic.py").read_text(encoding="utf-8")
ok('"fine": list(self.fine)' in src and "n < 800" in src, "звук компьютера: 40 полос, 20 раз в секунду")
rs = (ROOT / "core/radio.py").read_text(encoding="utf-8")
ok('"fine": list(self.fine)' in rs and "_fine(chunk, np, self._fref)" in rs, "свой плеер Лиры — тоже 40 полос")

# ---------- сцена: набор образов, «Сама», погода ----------
sj = (ROOT / "ui/assets/scene.js").read_text(encoding="utf-8")
music = json.loads("[" + re.search(r"music: \[([^\]]*)\]", sj.split("const SETS")[1]).group(1) + "]")
ok(not {"headphones", "piano", "microphone", "speaker", "trumpet", "stars", "fire", "waterfall"} & set(music)
   and {"swan", "hummingbird", "butterfly", "sakura", "galaxy"} <= set(music), f"«Музыка» — птицы, деревья, цветы, небо (без невнятных): {len(music)}")
ok("wave" not in music, "«волны» в «Музыке» нет (02.12: «странная и непонятная, часто мелькает»)")
hb = next(x for x in json.loads((ROOT / "data/holo/library.json").read_text(encoding="utf-8")) if x["id"] == "hummingbird")
ok(not [q for q in hb["shape"]["parts"] if q["type"] == "tube"], "колибри — клюв одно целое с головой, без отдельной «палочки» (02.12)")
ok("shadowBlur =" not in vz and "setLineDash([1.2" not in vz and "function glowStroke" in vz,
   "эквалайзеры без размытия тени и пунктира (02.12: «подтормаживает, у меня мощный компьютер»): свечение — вторым широким следом")
ok("qOf[cur]" in vz and "frameMs > 28" in vz, "кадр стабильно долгий — вид рисуется реже по пикселям (слабая видеокарта)")
ok('keyGet("dw.scene.autoOn", "1") === "1"' in sj, "«Сама» — по умолчанию включена")
ok("wxShow(w)" in sj.split("function autoNext")[1].split("function view")[0], "«Сама» иногда показывает погоду")
ok("cosmo(" in sj and "VZ.cosmos(" in sj, "«Космос» — генераторы, а не одни и те же картинки")
sh = (ROOT / "ui/scene.html").read_text(encoding="utf-8")
ok("#act[hidden]" in sh, "во весь экран: «Дальше» в «Музыке» спрятана (display:flex перебивал hidden)")
ok(sh.index("sceneviz.js") < sh.index('<script src="assets/scene.js">') and (ROOT / "ui/pad.html").read_text(encoding="utf-8").count("sceneviz.js") == 1, "sceneviz.js подключён в блокноте и окне")
ap = (ROOT / "ui/app.py").read_text(encoding="utf-8")
show = ap[ap.index("    def scene_show(self):"):ap.index("    def scene_close(self):")]
ok("_fullscreen_like(gw, PAD_TITLE)" in show and "winshell.hwnd(PAD_TITLE)" in show and "fullscreen_on_monitor" in ap,
   "во весь экран — на мониторе блокнота (Linux и Windows)")
ok('("music", "radar", "dream", "calm", "breath", "guess", "mine", "pic")' in ap, "во весь экран — любой сценарий, а не только четыре (и картинка из Пульта — pic)")

# ---------- перетаскивание картинки (браузер) ----------
from playwright.sync_api import sync_playwright  # noqa: E402
CORE = re.search(r'CORE = """(.*?)"""', (ROOT / "tests/scene_player1201_test.py").read_text(encoding="utf-8"), re.S).group(1)
ARGS = ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"]
with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS)
    pg = b.new_page(viewport={"width": 1000, "height": 700}); errs = []
    pg.on("pageerror", lambda x: errs.append(str(x))); pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    pg.add_init_script(CORE); pg.add_init_script("Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
    pg.add_init_script("try { localStorage.clear(); localStorage.setItem('dw.scene.mode', 'music'); } catch (e) {}")
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=brand&cfg=" + up.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))); pg.wait_for_timeout(900)
    pg.click("#sc-tab"); pg.wait_for_timeout(2500)
    if not pg.evaluate("Scene.ok()"):
        print("WebGL нет — перетаскивание не проверяю")
    else:
        ok(pg.get_attribute('#sc-view .sc-np [data-s="auto"]', "aria-pressed") == "true", "в «Музыке» «Сама» нажата сразу")
        pg.evaluate("""(async () => { const c = document.createElement('canvas'); c.width = c.height = 40; const g = c.getContext('2d');
          g.fillStyle = '#ff4488'; g.fillRect(4, 4, 32, 32); const blob = await new Promise(r => c.toBlob(r, 'image/png'));
          const dt = new DataTransfer(); dt.items.add(new File([blob], 'logo.png', { type: 'image/png' }));
          const v = document.querySelector('#sc-view');
          v.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true }));
          window.DROPCLS = v.classList.contains('drop');
          v.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); })()""")
        pg.wait_for_timeout(1500)
        ok(pg.evaluate("DROPCLS"), "картинку несут над сценой — рамка «бросьте сюда»")
        ok(pg.evaluate("localStorage.getItem('dw.scene.mode')") == "mine" and pg.get_attribute('#sc-view .sc-menu [data-m="mine"]', "aria-checked") == "true",
           "бросили — «Своя картинка» выбрана и в списке")
        ok((pg.evaluate("localStorage.getItem('dw.scene.mine')") or "").startswith("data:image/"), "и картинка запомнена")
    # плазма на видеокарте, где шейдер даёт чёрный кадр (владелец 02.12, Ubuntu: «чёрный экран, и всё»): сама уступает «Космосу»
    sh_ = (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8")
    ok("smoothstep(R+" not in sh_ and "smoothstep(.32,.0" not in sh_ and "precision highp float" in sh_, "шейдер плазмы: края smoothstep по порядку, highp, где есть")
    pg2 = b.new_page(viewport={"width": 1000, "height": 700})
    pg2.on("pageerror", lambda x: errs.append(str(x))); pg2.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg2.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    pg2.add_init_script(CORE); pg2.add_init_script("Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
    pg2.add_init_script("try { localStorage.clear(); localStorage.setItem('dw.scene.mode', 'music'); localStorage.setItem('dw.scene.msub', 'plasma'); localStorage.setItem('dw.scene.autoOn', '0'); } catch (e) {}")
    pg2.add_init_script("const rp = WebGLRenderingContext.prototype.readPixels; WebGLRenderingContext.prototype.readPixels = function (x, y, w, h, f, t, px) { const r = rp.apply(this, arguments); if (this.canvas && this.canvas.classList.contains('sc-plz') && px) px.fill(0); return r; };")
    pg2.goto((ROOT / "ui/pad.html").as_uri() + "?skin=brand&cfg=" + up.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))); pg2.wait_for_timeout(900)
    pg2.click("#sc-tab"); pg2.wait_for_timeout(4000)
    if pg2.evaluate("Scene.ok()"):
        st_ = pg2.evaluate("({ on: document.querySelector('#sc-view .sc-plz').classList.contains('on'), btn: document.querySelector('#sc-view .sc-np [data-s=plasma]').hidden, space: document.querySelector('#sc-view .sc-np [data-s=space]').getAttribute('aria-pressed') })")
        ok(not st_["on"] and st_["btn"] and st_["space"] == "true", f"плазма дала чёрный кадр — кнопка ушла, вместо неё «Космос»: {st_}")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()

if fails:
    print(f"\nИТОГ: провалов {len(fails)}")
    sys.exit(1)
print("\nИТОГ: всё прошло")
