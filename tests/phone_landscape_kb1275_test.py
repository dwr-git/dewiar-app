"""№1275 (02.12, складной Samsung лёжа, открыта клавиатура): «Дизайн плывёт в ландшафтный режим. Всё наезжает на всё.
В режиме планшета то же самое». Клавиатура оставляет 120–400 точек высоты: шапка (персонаж, кнопки), облик и разговор
ложились на поле ввода и кнопки. Теперь: до 360 точек, пока пишем, — только поле и кнопки; выше — разговор над полем, не под
ним. Клавиатуру убрали — всё как было."""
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
R = """(s) => { const e = document.querySelector(s); if (!e) return null; const cs = getComputedStyle(e);
  if (cs.display === 'none' || cs.visibility === 'hidden') return null; const b = e.getBoundingClientRect(); return [b.top, b.bottom]; }"""
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for (w, h) in ((905, 150), (905, 200), (905, 330), (823, 390), (905, 369)):
        pg = b.new_page(viewport={"width": w, "height": h}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(700)
        pg.evaluate("() => { showYou('Привет! Как дела?'); showBot('Привет! Всё отлично. Чем займёмся сегодня — делами или музыкой?'); }")
        typing = (w, h) != (905, 369)
        if typing:
            pg.click("#b-kb"); pg.fill("#typed", "Привет! Как дела?")
        pg.wait_for_timeout(300)
        tb, top, stage, talk, row = (pg.evaluate(R, s) for s in ("#typebox", "#top", "#stage", "#talk", "#row"))
        tag = f"{w}×{h}{', клавиатура' if typing else ''}"
        if not typing:
            ok(top and stage, f"{tag}: без клавиатуры — шапка и облик на месте")
        elif h <= 360:
            ok(top is None and stage is None and tb and tb[0] >= 0 and row and row[1] <= h + 30,
               f"{tag}: только поле и кнопки — ничего не наезжает: поле {tb}, кнопки {row}")
        else:
            ok(tb and talk and talk[1] <= tb[0] + 2 and top and top[1] <= tb[0],
               f"{tag}: разговор и шапка — над полем ввода: разговор {talk}, шапка {top}, поле {tb}")
        pg.close()
    # стоя с клавиатурой (Fold 6, отзыв под видео 02.12: «как читать, что пишет Лира, и отвечать текстом?»): облик маленький
    for (w, h) in ((412, 500), (390, 640)):
        pg = b.new_page(viewport={"width": w, "height": h}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(700)
        big = pg.evaluate("document.querySelector('#orbwrap').getBoundingClientRect().width")
        pg.click("#b-kb"); pg.wait_for_timeout(300)
        small = pg.evaluate("document.querySelector('#orbwrap').getBoundingClientRect().width")
        ok(small <= 110 and big > small * 1.5, f"{w}×{h} стоя, клавиатура: облик {big:.0f} → {small:.0f} точек — место ответу")
        pg.close()
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
