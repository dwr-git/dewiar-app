"""№1372 (07.12, телефон 1.0.28): «если один раз открыл сканер штрихкода, при последующих запросах говорит, что уже открыт,
но окно сканера не появляется». «Открой сканер штрих-кодов», «включи сканер QR-кодов» (род. падеж, мн. число) не узнавались
быстрой командой — уходили модели, и она второй раз отвечала «сканер уже открыт», не открыв его. Теперь — сразу сканер,
без модели; «сканер уже открыт» без scan_code ловит проверка ответа."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js"):
    shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
PH = ["Лира, включи сканер QR-кодов", "Лира, открой сканер штрих-кодов", "открой сканер штрих-кода", "Открой сканер штрихкодов",
      "открой сканер", "отсканируй код", "запусти мне сканер кодов"]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 400, "height": 820})
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    pg.evaluate("() => { window.SCANS = 0; window.scanCode = () => { SCANS++; }; }")
    for t in PH:
        r = pg.evaluate("async (t) => { const n = SCANS; const r = await quick(t); await new Promise(z => setTimeout(z, 400)); return [r && r.say || '', SCANS - n]; }", t)
        ok(r[1] == 1 and "Наведите" in r[0], f"«{t}» — сканер открывается сразу, без модели (и второй, и третий раз): {r}")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("сканер\\s+(?:уже\\s+)?(?:открыт|включ[её]н|запущен)" in app, "ответ «сканер уже открыт» без scan_code — проверка ответа ловит")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
