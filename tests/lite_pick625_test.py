"""№625 (15.12, компьютер): «в облегчённом виде панель персонажей прозрачная и просвечивает основное меню». В обычном виде
всплывающие панели студии непрозрачны за счёт копии фона (--scene) или размытия, а «Облегчённый вид» («Оформление» →
«Скорость») убирает и то, и другое — меню выбора персонажа (и «Ещё», и окна «Оплат») становились полупрозрачными. Слой:
у всплывающих панелей в облегчённом виде — сплошной цвет темы под полупрозрачным; проверка — на всех темах студии
(фирменная, тёмная, светлая, неоморфизм): у панели непрозрачный фон и в обычном, и в облегчённом виде."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
SHOTS = os.environ.get("DEWIAR_SHOTS") or ""
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


try:
    from playwright.sync_api import sync_playwright
except Exception as e:  # noqa: BLE001
    print(f"нет playwright ({e}) — пропуск"); sys.exit(0)

FAKE = """(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => ({}); setTimeout(() => core.emit("hello", {}), 100); };
  ready(); })();"""

# под меню (внутри той же панели) — яркий пурпурный квадрат: просвечивает меню — пурпур виден на снимке
UNDER = """() => { const m = document.querySelector('#br-pick'); const r = m.getBoundingClientRect(); const br = document.querySelector('.brand').getBoundingClientRect();
  const u = document.createElement('div'); u.id = 'under625';
  u.style.cssText = `position:absolute;z-index:59;left:${r.left - br.left}px;top:${r.top - br.top}px;width:${r.width}px;height:${r.height}px;background:#ff00ff`;
  document.querySelector('.brand').appendChild(u); return [r.x, r.y, r.width, r.height]; }"""


def magenta(png):
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(png)).convert("RGB")
    d = im.tobytes()
    n = sum(1 for i in range(0, len(d), 3) if d[i] > 170 and d[i + 2] > 170 and d[i + 1] < 120)
    return n / max(1, len(d) // 3)


errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 820}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(FAKE)
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: (t, k) => (...a) => Promise.resolve(true) }) };")
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1200)
    pg.evaluate("() => { const w = document.querySelector('#wlc'); if (w) w.remove(); }")
    pg.evaluate("() => { personas = [{ id: 'lira', name: 'Лира', color: '#8A9BFF' }, { id: 'patrick', name: 'Патрик', color: '#FFB547' }]; active = 'lira'; }")
    skins = pg.evaluate("() => (window.DEWIAR_SKINS || []).map(s => s.id)") or []
    want = [s for s in ("neusky", "vision", "brand", "snow", "neu", "glass", "skynight") if s in skins]
    ok(len(want) >= 5, f"темы студии на месте: {want}")
    for lite in (False, True):
        for sk in want:
            pg.evaluate("([sk, lite]) => { window.studioSkin(sk, true); document.documentElement.classList.toggle('st-lite', lite); }", [sk, lite])
            pg.evaluate("() => { for (const id of ['#br-pick', '#under625']) { const o = document.querySelector(id); if (o) o.remove(); } brandPick(); }")
            pg.wait_for_timeout(150)
            x, y, w, h = pg.evaluate(UNDER)
            pg.wait_for_timeout(80)
            share = magenta(pg.screenshot(clip={"x": x + 3, "y": y + 3, "width": max(4, w - 6), "height": max(4, h - 6)}))
            ok(share < 0.01, f"{'облегчённый' if lite else 'обычный'} вид, тема {sk}: меню персонажа не просвечивает (сквозь видно {share:.0%})")
            if SHOTS and lite and sk == 'vision':
                pg.screenshot(path=f"{SHOTS}/lite_pick625.png", clip={"x": 0, "y": 0, "width": 420, "height": 420})
    # тема из плагина задала стекло градиентом — в облегчённом виде меню всё равно не просвечивает (сплошной слой — отдельно)
    pg.evaluate("() => { window.studioSkin('vision', true); document.documentElement.classList.add('st-lite'); window.studioPluginTheme({ id: 'p', vars: { '--glass': 'linear-gradient(135deg, rgba(255,0,0,.1), rgba(0,0,255,.1))', '--frost-hi': 'linear-gradient(135deg, rgba(255,255,255,.1), rgba(255,255,255,.05))', mode: 'light' } }); }")
    pg.evaluate("() => { for (const id of ['#br-pick', '#under625']) { const o = document.querySelector(id); if (o) o.remove(); } brandPick(); }")
    pg.wait_for_timeout(150)
    x, y, w, h = pg.evaluate(UNDER)
    share = magenta(pg.screenshot(clip={"x": x + 3, "y": y + 3, "width": max(4, w - 6), "height": max(4, h - 6)}))
    ok(share < 0.01, f"тема из плагина со стеклом-градиентом: меню не просвечивает (сквозь видно {share:.0%})")
    base = pg.evaluate("() => getComputedStyle(document.querySelector('#br-pick')).backgroundColor")
    ok(base.replace(" ", "") in ("rgb(238,241,248)",), f"светлая тема из плагина — светлая подложка, а не тёмная: {base}")
    pg.evaluate("() => window.studioPluginTheme(null)")
    css = (ROOT / "ui/studio/theme.css").read_text(encoding="utf-8")
    ok(re.search(r"html\.st-lite\[data-ptheme\][^{]*\.py-mbox[^{]*\{[^}]*background-color: var\(--pop-solid\)", css) is not None,
       "тема из плагина: под всеми всплывающими панелями — сплошной цвет отдельным свойством")
    for sel in (".nmore-pop", ".py-drawer", ".py-icpop", ".py-mbox", "#wlc .box"):
        ok(re.search(r"html\.st-lite[^{]*" + re.escape(sel) + r"[^{]*\{[^}]*var\(--pop-base\)", css) is not None,
           f"облегчённый вид: и у {sel} — сплошной цвет темы под стеклом")
    b.close()
ok(not errs, f"без ошибок страницы: {errs[:3]}")
if fails:
    sys.exit(1)
print("ALL OK")
