"""Телефон 1.0.28 (владелец 07.12, 14:48: «кружок с аватарой Лиры то круглый, то растягивается вверх… раньше Лира чуть
покачивалась — это было красиво»). В 1.1.50 размер холста облика стали брать из getBoundingClientRect — он учитывает
transform, а на телефоне #orb покачивается и «дышит» (scale/translate): холст получал размер покачнувшегося прямоугольника,
и круг вытягивался. Размер холста — по раскладке: при любом transform пропорции кадра те же, что у самого холста."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/assets/entities.js").read_text(encoding="utf-8")
body = src.split("function box(cv) {")[1].split("}")[0]
ok("getBoundingClientRect" not in body and "clientWidth" in body, "размер холста — по раскладке, а не по прямоугольнику с transform")
tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 400, "height": 820}, device_scale_factor=2)
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1200)
    rows = []
    for tf in ("none", "scale(1, 1.6)", "translateY(-12px) scale(1.04)", "scale(0.97)"):
        pg.evaluate("(t) => { const o = document.getElementById('orb'); if (o) o.style.transform = t; }", tf)
        pg.wait_for_timeout(450)
        rows.append(pg.evaluate("""() => { const c = document.getElementById('orb'); if (!c) return null;
            return [c.width, c.height, c.clientWidth, c.clientHeight]; }"""))
    ok(rows[0] and all(r == rows[0] for r in rows) and abs(rows[0][0] / rows[0][1] - rows[0][2] / rows[0][3]) < 0.02,
       f"покачивание и «дыхание» (transform) не меняют ни размер холста, ни пропорции кадра (было: высота росла до 24 000): {rows}")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
