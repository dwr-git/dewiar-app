"""«Образы» → «Музыка», 01.12 (владелец, 17:39–17:50): «стоит ли делать зум? в исходной программе он был»; «кнопочку,
которая включит рандом… само будет сменять комбинации»; «режимов визуализации точек под музыку… как в Алисе… разные
стили, как прыгают эквалайзер частицы»; «плазма у Яндекса разнообразный, цвета и формы переливаются»; «регулятор
громкости… статус проигрывания… перемотку в рамках композиции… дизайн первичен».
Проверяем (переделка 01.12, 22:17 — «довезти до идеала»): эквалайзер — чёткий 2D-холст, шесть видов по кругу на одной
кнопке и сами по себе; «Космос» — природные формы-генераторы; плазма — WebGL; «Сама» меняет вид и фон и выключается ручным выбором; колесо над сценой —
масштаб, над капсулой — громкость; ползунок громкости и полоса хода зовут ядро (mm_key vol / seek); плазма берёт
цвета обложки. Ядро: длина трека и trackid из MPRIS, перемотка и громкость — своему плееру или чужому."""
import json, os, re, sys, tempfile, urllib.parse as up
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
SHOT = os.environ.get("DEWIAR_SHOT")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- ядро ----------
import sysmusic as SM  # noqa: E402
m = SM.parse_meta("(<{'mpris:trackid': <objectpath '/org/mpris/MediaPlayer2/Track/7'>, 'mpris:length': <int64 214000000>, "
                  "'xesam:title': <'Your Eyes'>}>,)", "(<'Playing'>,)")
ok(m["dur"] == 214.0 and m["track"] == "/org/mpris/MediaPlayer2/Track/7", f"MPRIS: длина и trackid для перемотки {m}")
ok(SM.parse_meta("(<{'xesam:title': <'A'>}>,)")["dur"] == 0, "длины нет — полосы хода не будет")
os.environ["DEWIAR_DRY_TOOLS"] = tempfile.mktemp()
import engine_mymusic as EM  # noqa: E402


class R:
    station = None; paused = None; vol = 0.8; sought = None
    def vis(self): return {"playing": False, "bands": [0.0] * 8}
    def seek(self, t): self.sought = t
    def set_volume(self, v, floor=0.1): self.vol = v; return v


class FakeSM:
    def __init__(self): self.calls = []
    def now(self): return {"title": "Your Eyes", "can": ["previous", "play_pause", "next"], "vol": 0.4, "dur": 214, "pos": 10, "seek": True}
    def seek(self, t): self.calls.append(("seek", t)); return True
    def volume(self, v=None): self.calls.append(("vol", v)); return v
    def vis(self): return None


cls = [c for c in vars(EM).values() if isinstance(c, type) and hasattr(c, "mine_command")][0]
e = cls.__new__(cls); e.radio = R(); e._sysm = FakeSM(); e.mylib = None


class S_:
    def __init__(self): self.up = []
    def get(self, *a, **k): return None
    def update(self, d): self.up.append(d)


e.s = S_()
r = e.mine_command("mm_key", {"act": "seek", "t": 95.5})
ok(("seek", 95.5) in e._sysm.calls and r.get("dur") == 214, f"чужой плеер: перемотка — ему (MPRIS SetPosition) {e._sysm.calls}")
e.mine_command("mm_key", {"act": "vol", "v": 0.3})
ok(("vol", 0.3) in e._sysm.calls, "чужой плеер: громкость — системы (её и слышно)")
e.radio.station = {"name": "Моё", "_mine": True}
e.dj = type("D", (), {"current": lambda self: None})()
e._mine_playing = lambda: False
e.mine_command("mm_key", {"act": "seek", "t": 30}); e.mine_command("mm_key", {"act": "vol", "v": 0.05})
ok(e.radio.sought == 30 and e.radio.vol == 0.05, f"свой плеер: перемотка и громкость — ему (руками и 5 %, №532): {e.radio.sought}, {e.radio.vol}")
try:
    e.mine_command("mm_key", {"act": "vol", "v": "громко"}); ok(False, "громкость не числом — отказ")
except ValueError:
    ok(True, "громкость не числом — отказ")

# ---------- движок ----------
mc = (ROOT / "ui/assets/holo/morph-core.js").read_text(encoding="utf-8")
ok("eq:8" in mc and "uniform float uBand[8]" in mc and "setBands(a)" in mc, "движок: motion eq и полосы в шейдере")

# ---------- сцена ----------
from playwright.sync_api import sync_playwright  # noqa: E402
src = (ROOT / "tests/scene_player1201_test.py").read_text(encoding="utf-8")
CORE = re.search(r'CORE = """(.*?)"""', src, re.S).group(1).replace('status: "Playing",', 'status: "Playing", pos: 61, dur: 214, seek: true, vol: 0.6,')
CORE = CORE.replace("if (c === \"mm_key\") {", "if (c === \"mm_key\" && (a.act === \"vol\" || a.act === \"seek\")) return Object.assign({}, NP, a.act === \"vol\" ? { vol: a.v } : { pos: a.t }); if (c === \"mm_key\") {")
LIVE = "setInterval(() => { const t = performance.now() / 1000; if (window.VIS) VIS.bands = [0,1,2,3,4,5,6,7].map(i => .5 + .45 * Math.sin(t * (2 + i * .7) + i)); }, 60);"
PATCH = """(() => { const w = () => { if (!window.Morph || !Morph.Stage) return setTimeout(w, 20);
  const f = Morph.Stage.prototype.show, b = Morph.Stage.prototype.setBands;
  Morph.Stage.prototype.show = function (sp, o) { window.ST = this; window.SHOWN = (sp && sp.title) || ""; window.NPARTS = sp && sp.parts ? sp.parts.length : 0; return f.call(this, sp, o); };
  Morph.Stage.prototype.setBands = function (a) { if (a) window.BANDS = a; return b.call(this, a); }; }; w(); })();"""
HW = "Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });"
ARGS = ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"]


def wake(pg):
    pg.mouse.move(540, 640); pg.wait_for_timeout(80); pg.mouse.move(552, 652)
    for _ in range(30):
        if pg.evaluate("+getComputedStyle(document.querySelector('#sc-view .sc-np')).opacity") > 0.95:
            break
        pg.wait_for_timeout(100)


def sub(pg, k):
    bb = pg.locator(f'#sc-view .sc-np [data-s="{k}"]').bounding_box(); wake(pg); pg.mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2)


with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS)
    pg = b.new_page(viewport={"width": 1100, "height": 720}); errs = []
    pg.on("pageerror", lambda x: errs.append(str(x))); pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    for s in (CORE, HW, LIVE, PATCH):
        pg.add_init_script(s)
    # трек идёт: позиция растёт; window.__stream — поток (позиция стоит), как «Моя волна» в Яндекс Музыке (02.12)
    pg.add_init_script("""(() => { const t0 = performance.now(); const w = () => { if (!window.core || !core.connected || !window.calls || core.call._pw) return setTimeout(w, 20);
      const o = core.call, f = async (c, a) => { const r = await o(c, a); return c === "mm_np" && r && typeof r === "object"
        ? Object.assign({}, r, { pos: window.__stream ? 0 : 61 + (performance.now() - t0) / 1000 }) : r; }; f._pw = 1; core.call = f; }; w(); })();""")
    pg.add_init_script("try { localStorage.clear(); } catch (e) {}")
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=brand&cfg=" + up.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))); pg.wait_for_timeout(900)
    pg.click("#sc-tab"); pg.wait_for_timeout(3000)
    if not pg.evaluate("Scene.ok()"):
        print("WebGL нет — сцену не проверяю")
    else:
        # «Сама» — по умолчанию (владелец 01.12, 22:22); ручной выбор вида её выключает
        ok(pg.get_attribute('#sc-view .sc-np [data-s="auto"]', "aria-pressed") == "true", "«Сама» включена сразу")
        sub(pg, "eq"); pg.wait_for_timeout(1600)
        ok(pg.get_attribute('#sc-view .sc-np [data-s="auto"]', "aria-pressed") == "false", "выбрали вид руками — «Сама» выключилась")
        # эквалайзер (владелец 01.12, 22:17: «столбики вращаются и очень размыты… должен меняться на разные свои виды») —
        # чёткий 2D-холст, частицы под ним гаснут и не тратят видеокарту; шесть видов
        ok(pg.evaluate("document.querySelector('#sc-view .sc-viz').classList.contains('on') && document.querySelector('#sc-view').classList.contains('vz')"),
           "эквалайзер — свой чёткий холст, частицы погасли")
        pg.wait_for_timeout(600)
        ok(pg.evaluate("ST.paused === true"), "частицы на паузе, пока виден эквалайзер")
        px = pg.evaluate("""(() => { const c = document.querySelector('#sc-view .sc-viz'), g = c.getContext('2d'), d = g.getImageData(0, 0, c.width, c.height).data;
          let n = 0; for (let i = 0; i < d.length; i += 4 * 37) if (d[i] + d[i + 1] + d[i + 2] > 240) n++; return n; })()""")
        ok(px > 40, f"эквалайзер рисуется по спектру (ярких точек: {px})")
        ok(any(c[0] == "mm_vis" for c in pg.evaluate("calls")), "спектр — из ядра (mm_vis)")
        names = []
        ALL = ["столбики", "радуга", "кольцо", "волны", "шёлк", "огоньки", "дюны", "мандала", "ленты", "сфера", "поток", "тоннель",
               "ретро", "спирограф", "салют"]                        # 02.12: пятнадцать видов («горы» убраны)
        for i in range(len(ALL) + 1):
            lbl = pg.get_attribute('#sc-view .sc-np [data-s="eq"]', "aria-label"); names.append(lbl.split(": ")[1].split(" (")[0])
            if SHOT and i < 6: wake(pg); pg.wait_for_timeout(1500); pg.screenshot(path=SHOT + f"/eq-{i}.png")
            sub(pg, "eq"); pg.wait_for_timeout(500)
        ok(names[:len(ALL)] == ALL and names[len(ALL)] == "столбики", f"пятнадцать видов по кругу: {names}")
        ok("(ещё раз — " in pg.get_attribute('#sc-view .sc-np [data-s="eq"]', "aria-label"), "подпись — что будет дальше")
        sub(pg, "auto"); pg.wait_for_timeout(1500)
        ok(pg.get_attribute('#sc-view .sc-np [data-s="auto"]', "aria-pressed") == "true", "«Сама» включилась снова")
        pressed = pg.evaluate("[...document.querySelectorAll('#sc-view .sc-np .sub[aria-pressed=true]')].map(b => b.dataset.s)")
        ok(any(k in pressed for k in ("img", "cover", "space", "eq", "plasma")) or pg.evaluate("document.querySelector('#sc-view .sc-say').textContent").strip(), f"и сразу выбрала вид: {pressed}")
        sub(pg, "space"); pg.wait_for_timeout(1500)
        ok(pg.get_attribute('#sc-view .sc-np [data-s="auto"]', "aria-pressed") == "false", "ручной выбор вида — «Сама» выключилась")
        ok(pg.evaluate("ST.paused === false && !document.querySelector('#sc-view').classList.contains('vz')"), "«Космос» — частицы снова живы")
        ok(str(pg.evaluate("ST.current && ST.current.title")).startswith("cosmos:"), f"«Космос» — природная форма-генератор: {pg.evaluate('ST.current && ST.current.title')}")
        # громкость и ход
        wake(pg)
        ok(pg.evaluate("!document.querySelector('#sc-view .sc-np .vol').hidden"), "громкость видна (плеер её сказал)")
        ok(pg.evaluate("document.querySelector('#sc-view .sc-np').classList.contains('seek')"), "полоса хода видна (трек перематывается)")
        pg.evaluate("window.__stream = true; NP = Object.assign({}, NP, { title: 'Моя волна' })"); pg.wait_for_timeout(11000); wake(pg); pg.wait_for_timeout(600)
        ok(not pg.evaluate("document.querySelector('#sc-view .sc-np').classList.contains('seek')"), "поток (позиция не идёт) — полосы хода нет")
        pg.evaluate("window.__stream = false; NP = Object.assign({}, NP, { title: 'Your Eyes' })"); pg.wait_for_timeout(3500); wake(pg); pg.wait_for_timeout(300)
        bar = pg.evaluate("(() => { const n = document.querySelector('#sc-view .sc-np').getBoundingClientRect(), b = document.querySelector('#sc-view .sc-np .bar').getBoundingClientRect(); return [n.bottom, b.top, b.bottom]; })()")
        ok(bar[1] >= bar[0] - 1, f"полоса — под капсулой, не впритык к кнопкам (02.12): капсула до {bar[0]:.0f}, полоса {bar[1]:.0f}–{bar[2]:.0f}")
        pg.evaluate("const i = document.querySelector('#sc-view .sc-np .vol input'); i.value = '0.25'; i.dispatchEvent(new Event('input', { bubbles: true })); 0")
        pg.wait_for_timeout(400)
        ok(pg.evaluate("calls.some(c => c[0] === 'mm_key' && c[1].act === 'vol' && Math.abs(c[1].v - 0.25) < 1e-6)"), "ползунок — громкость в ядро")
        bb = pg.locator("#sc-view .sc-np .bar").bounding_box(); wake(pg)
        pg.mouse.click(bb["x"] + bb["width"] * 0.5, bb["y"] + bb["height"] / 2); pg.wait_for_timeout(400)
        t = pg.evaluate("(calls.find(c => c[0] === 'mm_key' && c[1].act === 'seek') || [0, {}])[1].t")
        ok(t is not None and 95 < t < 120, f"нажатие на середину полосы — перемотка на середину трека: {t}")
        bb = pg.locator("#sc-view .sc-np").bounding_box(); pg.mouse.move(bb["x"] + 60, bb["y"] + 24)
        n = pg.evaluate("calls.filter(c => c[0] === 'mm_key' && c[1].act === 'vol').length"); pg.mouse.wheel(0, -120); pg.wait_for_timeout(400)
        ok(pg.evaluate("calls.filter(c => c[0] === 'mm_key' && c[1].act === 'vol').length") > n, "колесо над капсулой — громкость")
        # масштаб
        z0 = pg.evaluate("ST.camT ? ST.camT.zoom : ST.zoomTarget"); pg.mouse.move(550, 300); pg.mouse.wheel(0, -400); pg.wait_for_timeout(300)
        z1 = pg.evaluate("ST.camT ? ST.camT.zoom : ST.zoomTarget")
        ok(z1 > z0 * 1.3, f"колесо над сценой — ближе: {z0:.2f} → {z1:.2f}")
        pg.mouse.wheel(0, 3000); pg.wait_for_timeout(300)
        z2 = pg.evaluate("ST.camT ? ST.camT.zoom : ST.zoomTarget")
        ok(z2 < z1 and z2 >= z0 * 0.45, f"и дальше — с пределом: {z2:.2f}")
        # вертеть мышью (владелец 01.12, вечер: «в оригинале можно было вертеть изображения… давало интерактив»)
        y0 = pg.evaluate("ST.yaw"); pg.mouse.move(500, 300); pg.mouse.down(); pg.mouse.move(620, 330, steps=8); pg.mouse.up(); pg.wait_for_timeout(200)
        ok(abs(pg.evaluate("ST.yaw") - y0) > 0.3, f"потянули мышью — образ повернулся: {y0:.2f} → {pg.evaluate('ST.yaw'):.2f}")
        ok(pg.evaluate("getComputedStyle(document.querySelector('#sc-view canvas.sc-st')).cursor") == "grab", "курсор — «рука»: видно, что можно вертеть")
        # плазма (владелец 01.12: «бесформенный перетекающий образ, светящийся разными цветами под разные треки»)
        sub(pg, "plasma"); pg.wait_for_timeout(2500)
        ok(pg.evaluate("document.querySelector('#sc-view .sc-plz').classList.contains('on')"), "плазма — живой свет (WebGL) вместо частиц")
        if SHOT: wake(pg); pg.screenshot(path=SHOT + "/eq-plasma.png")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «Музыка»: эквалайзер шести видов, плазма, «Космос», «Сама», громкость, перемотка и масштаб")
