"""«Музыка» в «Образах» — удар баса (владелец 02.12, 16:04: «звучит динамичная музыка с глубокими басами… и это визуально
не чувствуется… картинки пикселями почти не синхронизированы, метаморфозы — как лава-лампа»).
Проверяем: ядро находит удары баса (бочка 120 ударов в минуту — все 16, ровный бас и шум — ни одного), отдаёт их счётчиком
beat и силой kick (звук компьютера и свой плеер); эквалайзер на удар толкает вид и фон, плазма получает удар, частицы
«Образов» вздрагивают (stage.kick), «Музыка» спрашивает ядро чаще."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import numpy as np  # noqa: E402
import sysmusic as SM  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def run(sig, rate, hop):
    b, n = SM.Beat(), 0
    for i in range(0, sig.size - hop, hop):
        b.feed(sig[max(0, i + hop - 4096):i + hop], np, rate, now=i / rate)
    return b.beat


def kicks(rate, sec=8):
    t = np.arange(rate * sec) / rate; k = np.zeros_like(t)
    for s in np.arange(0.25, sec, 0.5):
        m = (t >= s) & (t < s + 0.15); u = t[m] - s
        k[m] += 0.6 * np.sin(2 * np.pi * (60 + 80 * np.exp(-u * 30)) * u) * np.exp(-u * 18)
    return t, k


rng = np.random.default_rng(0)
t, k = kicks(16000)
hats = 0.05 * rng.standard_normal(t.size) * np.sin(2 * np.pi * 3000 * t)
pad = 0.08 * np.sin(2 * np.pi * 440 * t) + 0.06 * np.sin(2 * np.pi * 660 * t)
ok(run(hats + pad + k, 16000, 800) == 16, "бочка 120 в минуту под тарелки и аккорды — все 16 ударов (звук компьютера, 20 раз в секунду)")
ok(run(hats + pad + 0.3 * np.sin(2 * np.pi * 55 * t), 16000, 800) == 0, "ровный бас без ударов — ни одного")
ok(run(hats, 16000, 800) == 0 and run(hats + pad, 16000, 800) == 0, "тарелки и аккорды без баса — ни одного (дрожь шума — не удар)")
t2, k2 = kicks(44100)
ok(run(k2 + 0.09 * np.sin(2 * np.pi * 55 * t2), 44100, 2205) == 16, "свой плеер (44,1 кГц, окна по 50 мс) — тоже все 16")
b = SM.Beat(); b.beat, b.kick = 5, 0.8
ok(b.out(True) == {"beat": 5, "kick": 0.8} and b.out(False)["kick"] == 0.0, "в ответе — счётчик ударов и сила (тишина — сила 0)")
sm = (ROOT / "core/sysmusic.py").read_text(encoding="utf-8"); rd = (ROOT / "core/radio.py").read_text(encoding="utf-8")
ok("**self._beat.out(self.playing)" in sm and "self._beat.feed(buf, np, 16000)" in sm, "звук компьютера: удары — в mm_vis")
ok("**self._beat.out(self.sounding)" in rd and "self._beat.feed(xm, np, RATE)" in rd, "свой плеер Лиры: удары — в mm_vis")

sj = (ROOT / "ui/assets/scene.js").read_text(encoding="utf-8")
ok("vis.beat !== beatN) stage.kick(" in sj, "частицы «Образов» на удар вздрагивают (stage.kick)")
ok('setTimeout(poll, mode === "music" ? 70 : 140)' in sj, "«Музыка» спрашивает ядро раз в 70 мс — удар совпадает со звуком")
vz = (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8")
ok("uK" in vz.split("const FSP")[1].split("function Plasma")[0] and "plasma.draw(t, pal, bass, mid, high, energy, thump)" in vz,
   "плазма получает удар: капли разом крупнее и ярче")

# ---------- эквалайзер в браузере: удар из ядра толкает вид, без ядра — свой ----------
from playwright.sync_api import sync_playwright  # noqa: E402
HTML = """<!doctype html><meta charset="utf-8"><style>html,body{margin:0;width:100%;height:100%;background:#000}#h{position:absolute;inset:0}
#h canvas{position:absolute;inset:0;width:100%;height:100%}</style><div id="h"></div><script src="@SRC@"></script><script>
const V = SceneViz.create(document.getElementById("h")); V.view("eq"); window.V = V; window.B = 0; window.EXT = true;
const fine = () => Array.from({length: 40}, (_, i) => 0.45 * Math.exp(-i / 14));
setInterval(() => V.data(Object.assign({ playing: true, fine: fine() }, EXT ? { beat: B, kick: 0.9 } : {})), 50);
</script>""".replace("@SRC@", (ROOT / "ui/assets/sceneviz.js").as_uri())
import tempfile  # noqa: E402
tmp = Path(tempfile.mkdtemp(prefix="dw-beat-")) / "v.html"; tmp.write_text(HTML, encoding="utf-8")
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 900, "height": 520}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(tmp.as_uri()); pg.wait_for_timeout(1200)
    calm = pg.evaluate("V.levels().thump")
    PEAK = "new Promise(r => { let m = 0; const t0 = performance.now(); (function f() { m = Math.max(m, V.levels().thump); performance.now() - t0 < 320 ? requestAnimationFrame(f) : r(m); })(); })"
    pg.evaluate("B = 1"); hitv = pg.evaluate(PEAK)
    pg.wait_for_timeout(1100)
    after = pg.evaluate("V.levels().thump")
    ok(calm < 0.05 and hitv > 0.6 and after < 0.05, f"удар из ядра — толчок вида и гаснет за доли секунды: {calm:.2f} → {hitv:.2f} → {after:.2f}")
    pg.evaluate("B = 2"); p2 = pg.evaluate(PEAK); pg.evaluate("B = 3"); p3 = pg.evaluate(PEAK)
    ok(p2 > 0.6 and p3 > 0.6, f"удары подряд (каждые 0,3 с) — каждый толкает: {p2:.2f}, {p3:.2f}")
    ok(not errs, f"без ошибок на странице: {errs}")
    br.close()

print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
