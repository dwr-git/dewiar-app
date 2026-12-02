"""№1259 и №485 (02.12): планшет и раскрытый складной телефон лёжа — меню наезжало на «Настройки», а разговор сжимался
в столбик по букве. Причины: увеличение шрифта (zoom на html, №813) не учитывалось в ширине (медиазапросы и 100vw), а лёжа
облик и разговор ставились рядом и там, где разговору не оставалось места.
Проверяем в Chromium: 770×650 с шрифтом ×1,15 и 900×600 — раскладка телефона лёжа (без меню слева), разговор шире 300;
1280×800 с шрифтом ×1,15 — меню слева, открытый лист «Настройки» не уходит под меню и не вылезает за экран;
1280×800 — разговор не уже 300; планшет стоя 800×1280 — меню слева, как было."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
SRC = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from playwright.sync_api import sync_playwright  # noqa: E402
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(SRC / "android/assets/www", www)
for f in ("entities.js", "skins.css", "skins.js", "privacy.js", "closecrypto.js", "qrcode.js", "codes.js", "call.js", "refnet.js", "vendor/zxing.min.js"):
    shutil.copy(SRC / "ui/assets" / f, www / Path(f).name)
shutil.copytree(SRC / "ui/assets/skins", www / "skins")
(www / "personas.js").write_text(subprocess.run([sys.executable, str(SRC / "android/tools/personas_json.py"), str(SRC)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
GEOM = """() => { const z = parseFloat(document.documentElement.style.zoom) || 1;
  const r = (s) => { const e = document.querySelector(s); if (!e || getComputedStyle(e).display === 'none' || getComputedStyle(e).visibility === 'hidden') return null;
    const b = e.getBoundingClientRect(); return [b.left, b.right, b.width]; };   // getBoundingClientRect — уже в точках экрана (с увеличением)
  return { tab: document.body.classList.contains('tab'), rail: r('#rail'), talk: r('#talk'), sheet: r('.sheet.on'), W: innerWidth }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for (w, h, font) in ((770, 650, 1.15), (900, 600, 1), (1280, 800, 1.15), (1280, 800, 1), (800, 1280, 1)):
        pg = b.new_page(viewport={"width": w, "height": h}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script(f"window.__font = {font};")
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(700)
        pg.evaluate("(f) => { D.fontScale = () => f; fontApply(); showYou('Лира, какая погода завтра в Минске и что надеть?'); "
                    "showBot('Завтра в Минске около нуля, ветер умеренный, к вечеру мокрый снег. Наденьте куртку потеплее и непромокаемую обувь.'); }", font)
        pg.wait_for_timeout(500)
        g = pg.evaluate(GEOM)
        tag = f"{w}×{h}, шрифт ×{font}"
        talk_w = g["talk"][2] if g["talk"] else 0
        if (w, h) in ((770, 650), (900, 600)):
            ok(not g["tab"] and talk_w >= 300, f"{tag}: раскладка телефона лёжа, разговор {talk_w:.0f} точек: {g}")
        else:
            ok(g["tab"] and g["rail"] and talk_w >= 300, f"{tag}: меню слева, разговор {talk_w:.0f} точек: {g}")
        if g["tab"]:
            pg.evaluate("() => openSheet('#sh-set')"); pg.wait_for_timeout(500)
            g = pg.evaluate(GEOM)
            ok(g["sheet"] and g["sheet"][0] >= g["rail"][1] - 1 and g["sheet"][1] <= g["W"] + 1,
               f"{tag}: «Настройки» — правее меню и в пределах экрана: лист {g['sheet']}, меню {g['rail']}")
        pg.close()
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
sys.exit(1 if fails else 0)
