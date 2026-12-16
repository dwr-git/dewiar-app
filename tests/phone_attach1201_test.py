"""Телефон, владелец 01.12, 21:10: «пытался прикрепить фото — думал, как в мессенджерах, можно сразу сфотографировать… а нет,
только выбрать готовое; пришлось сначала фотографировать, потом вставлять отдельно» и «почему кнопка скрепки вдавленная,
хотя я на неё ещё не нажимал». Теперь 📎 — меню «Сфотографировать» (input capture → камера, MainActivity.shoot →
ShotProvider) и «Фото или файл»; скрепка — выпуклая кнопка, как соседние, а не поле ввода."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
SHOT = os.environ.get("DEWIAR_SHOT")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


ma = (ROOT / "android/src/pro/dewiar/app/MainActivity.java").read_text(encoding="utf-8")
ok("p.isCaptureEnabled()" in ma and "ACTION_IMAGE_CAPTURE" in ma and "ShotProvider.URI" in ma and "SHOT_PERM" in ma,
   "Android: «Сфотографировать» — камера сразу (разрешение спросит, если его нет), снимок — вложением")
mf = (ROOT / "android/AndroidManifest.xml").read_text(encoding="utf-8")
ok('android:name=".ShotProvider"' in mf and 'android:exported="false"' in mf.split(".ShotProvider")[1][:200], "ShotProvider закрыт снаружи, доступ — по выданному разрешению")
css = (ROOT / "android/assets/www/app.css").read_text(encoding="utf-8")
press = re.search(r"body\.neu :is\(#typebox textarea[^)]*\) \{[^}]*--press", css)
ok(press and "#row .ib.att" not in press.group(0), "скрепка в «неоморфизме» — не вдавленная (не в списке полей)")

tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f in ("entities.js", "skins.css", "skins.js", "privacy.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for neu in (False, True):
        pg = b.new_page(viewport={"width": 393, "height": 820}, device_scale_factor=2 if SHOT else 1); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        pg.evaluate("document.body.classList.add('typing'); " + ("document.body.classList.add('neu', 'light');" if neu else "") +
                    " window.CLK = []; const c = HTMLInputElement.prototype.click; HTMLInputElement.prototype.click = function () { CLK.push(this.id); }; 0")
        pg.wait_for_timeout(200)
        sh = pg.evaluate("getComputedStyle(document.getElementById('b-att')).boxShadow")
        if neu:
            ok("inset" not in sh, f"неоморфизм: скрепка выпуклая, не вдавленная ({sh[:60]}…)")
        pg.click("#b-att"); pg.wait_for_timeout(250)
        ok(pg.evaluate("!document.getElementById('att-menu').hidden") and pg.get_attribute("#b-att", "aria-expanded") == "true",
           "📎 — открылось меню")
        ok(pg.inner_text("#att-menu").split("\n")[:2] == ["Сфотографировать", "Фото или файл"], f"первые два пункта — снимок и файл (1.1.93: ниже — «Аудиофайл», «Записать звук»): {pg.inner_text('#att-menu')!r}")
        if SHOT: pg.screenshot(path=f"{SHOT}/phone-attach{'-neu' if neu else ''}.png")
        pg.click('#att-menu [data-a="cam"]'); pg.wait_for_timeout(150)
        ok(pg.evaluate("CLK") == ["att-cam"] and pg.evaluate("document.getElementById('att-menu').hidden"), "«Сфотографировать» — камера (input capture), меню закрылось")
        ok(pg.get_attribute("#att-cam", "capture") == "environment" and pg.get_attribute("#att-cam", "accept") == "image/*", "input камеры: capture=environment, только фото")
        pg.click("#b-att"); pg.wait_for_timeout(150); pg.click('#att-menu [data-a="file"]'); pg.wait_for_timeout(150)
        ok(pg.evaluate("CLK")[-1] == "att-file", "«Фото или файл» — как раньше")
        pg.click("#b-att"); pg.wait_for_timeout(150); pg.mouse.click(200, 300); pg.wait_for_timeout(150)
        ok(pg.evaluate("document.getElementById('att-menu').hidden"), "нажали мимо — меню закрылось")
        pg.close()
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ 📎 на телефоне: «Сфотографировать» сразу и скрепка — обычная кнопка")
