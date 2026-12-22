"""Тема «Нефрит» (владелец 22.12: «новую визуальную тему, тоже в стиле Неоморфизм», по его макетам): одна и та же на
виджете, в студии, блокноте и телефоне; акцент — нефритовый, а не синий; вкладки — вогнутый жёлоб, выбранная — выпуклая;
текст читается (контраст не ниже 4,5); у прежних мягких тем цвета не изменились."""
import json, os, re, shutil, subprocess, sys, tempfile, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def rgb(s):
    s = s.strip()
    if s.startswith("#"):
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(float(x) for x in re.findall(r"[\d.]+", s)[:3])


def contrast(a, b):
    def lum(c):
        v = [x / 255 for x in rgb(c)]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


JADE, INK, BG = "rgb(12, 124, 114)", "rgb(11, 107, 98)", "rgb(233, 237, 242)"
ok(contrast("#ffffff", JADE) >= 4.5 and contrast(INK, BG) >= 4.5, f"кнопка и цветной текст читаются: {contrast('#ffffff', JADE):.1f} / {contrast(INK, BG):.1f}")
FAKE = "window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };"
CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} }
  core.connected = true;
  core.call = async (c, a) => c === "pad_tabs" ? { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" } : c === "pad_read" ? { name: a.name, text: "", mtime: 1 } : {};
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "SK", skin_v2: true, pult_seen: true }, features: {}, llm: {} }, status: { state: "idle" } }), 150); }; ready(); })();"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    def page(url, sk, w, h):
        pg = b.new_page(viewport={"width": w, "height": h}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"^https?://"), lambda r: r.abort())
        pg.add_init_script("window.DEWIAR_AUTO_ASK = true;" + FAKE); pg.add_init_script(CORE.replace("SK", sk))
        pg.goto(url); pg.wait_for_timeout(1200)
        return pg

    V = "(e, k) => getComputedStyle(e).getPropertyValue(k).trim()"
    for sk, brand, acc in (("jade", "#0c7c72", "#0b6b62"), ("neusky", "linear-gradient(135deg, #6a8dff 0%, #4f6cf0 100%)", None)):
        pg = page((ROOT / "ui/settings.html").as_uri() + f"?port=1&skin={sk}", sk, 1280, 860)
        r = pg.evaluate("() => { const c = getComputedStyle(document.documentElement); return [document.documentElement.className, c.getPropertyValue('--brand').trim(), c.getPropertyValue('--accent').trim()]; }")
        ok("st-neu" in r[0] and "st-light" in r[0] and r[1] == brand and r[2] == (acc or "#4560ea"), f"студия, {sk}: свой цвет кнопок и акцента {r[1:]}")
        pg.evaluate("document.querySelector('nav button[data-p=\"reminders\"]').click()"); pg.wait_for_timeout(500)
        t = pg.evaluate("""() => { const x = [...document.querySelectorAll('.tabs')].find(t => t.offsetParent && t.querySelector('button.on')); if (!x) return null;
            const on = getComputedStyle(x.querySelector('button.on')), off = getComputedStyle(x.querySelector('button:not(.on)'));
            return { box: getComputedStyle(x).boxShadow, on: on.color, onBg: on.backgroundColor, off: off.boxShadow }; }""")
        if sk == "jade":
            ok(t and "inset" in t["box"] and t["on"] == INK and t["onBg"] == BG and t["off"] == "none", f"студия: вкладки — вогнутый жёлоб, выбранная — выпуклая: {t}")
        else:
            ok(t and t["box"] == "none" and t["on"] == "rgb(255, 255, 255)", f"«Небесный» — вкладки прежние: {t}")
        pg.close()
        pg = page((ROOT / "ui/hud.html").as_uri() + "?mode=card&port=1", sk, 300, 420)
        r = pg.evaluate("() => { const c = getComputedStyle(document.body); return [document.body.className, c.getPropertyValue('--brand').trim(), c.getPropertyValue('--accent').trim(), entity.tone]; }")
        ok(f"skin-{sk}" in r[0] and "neu" in r[0].split() and r[1] == brand and r[2] == (acc or "#5b7cff") and r[3] == "neu", f"виджет, {sk}: {r}")
        pg.close()
        pg = page((ROOT / "ui/pad.html").as_uri() + f"?skin={sk}&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []})), sk, 640, 480)
        r = pg.evaluate("getComputedStyle(document.body).getPropertyValue('--acc').trim()")
        ok(r == (acc or "#4f6cf0"), f"блокнот, {sk}: акцент {r}")
        pg.close()

    tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
    shutil.copytree(ROOT / "android/assets/www", www)
    for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js"):
        shutil.copy(ROOT / "ui/assets" / x, www / x)
    (www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                    capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    pg = b.new_page(viewport={"width": 390, "height": 780}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    for sk in ("jade", "neusky"):
        pg.evaluate("s => { S.skin = s; applyLook(); openSheet('#sh-day'); renderDay(); }", sk); pg.wait_for_timeout(500)      # цвет меняется плавно
        r = pg.evaluate("""() => { const t = document.querySelector('#sh-day .tabs'), on = getComputedStyle(t.querySelector('button.on')), c = getComputedStyle(document.body);
            return { brand: c.getPropertyValue('--brand').trim(), box: getComputedStyle(t).boxShadow, on: on.color }; }""")
        want = r["brand"] == "#0c7c72" and "inset" in r["box"] and r["on"] == INK if sk == "jade" else "6a8dff" in r["brand"] and r["box"] == "none" and r["on"] == "rgb(255, 255, 255)"
        ok(want, f"телефон, {sk}: {r}")
    b.close(); shutil.rmtree(tmp, ignore_errors=True)
ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
