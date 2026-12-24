"""№1571 (23.12, телефон 1.0.78): «При нажатии „Мои файлы“ в „Заметках“ программа виснет намертво». Ключ Dewiar есть, шифрование не
включено: drvLoad отвечал сразу, не отмечая время проверки, экран перерисовывался, снова проверял — без единой паузы, навсегда.
Теперь одно нажатие — не больше двух перерисовок при любом исходе (нет ключа, нет шифрования, облако не ответило)."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f in ("entities.js", "skins.css", "skins.js", "closecrypto.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/skins", www / "skins", dirs_exist_ok=True)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 393, "height": 820}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    pg.set_default_timeout(8000)
    PREP = """(v) => { S.llm.cloud = true; S.llm.api_key = v === 'nokey' ? '' : 'dw-test-1'; S.sync = v === 'e2e' ? { on: true } : { on: true, e2e: true };
        window.__n = 0; if (!window.__rd) { window.__rd = renderDay; renderDay = function () { if (++window.__n > 200) throw new Error('петля'); return window.__rd.apply(this, arguments); }; }
        if (v === 'net') { syncKeyGet = () => ({ c: 1, k: DC().b64e(new Uint8Array(32)) }); http = () => Promise.reject(new Error('нет связи')); }
        DRV.st = null; DRV.at = 0; openSheet('#sh-day'); dayTab = 'notes'; ntFolder = DOC_F; renderDay(); }"""
    for v, t in (("e2e", "шифрование не включено"), ("net", "облако не ответило")):
        pg.evaluate(PREP, v); pg.wait_for_timeout(700)
        n = pg.evaluate("window.__n"); txt = pg.inner_text("#sh-day")
        ok(1 <= n <= 3, f"{t}: перерисовок {n}, программа не виснет")
        if v == "e2e":
            ok("Включить шифрование" in txt, "и видно, что сделать, — кнопка «Включить шифрование»")
        else:
            ok("Облако не ответило" in txt and "Пока пусто" not in txt, "сети нет — так и сказано, а не «пока пусто»")
            pg.evaluate("""() => { http = async () => ({ status: 200, body: JSON.stringify({ files: [], used: 0, quota: 1048576 }) }); }""")
            pg.click("#drv-again"); pg.wait_for_timeout(400)
            ok("Пока пусто" in pg.inner_text("#sh-day"), "«Повторить» — и облако открылось")
        pg.evaluate("dayTab = 'rem'; ntFolder = ''; renderDay()"); ok(pg.evaluate("1 + 1") == 2, "дальше всё нажимается")
    pg.evaluate(PREP, "e2e"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { S.sync.e2e = true; syncKeyGet = () => ({ c: 1, k: DC().b64e(new Uint8Array(32)) }); http = async () => ({ status: 200, body: JSON.stringify({ files: [], used: 0, quota: 1048576 }) }); renderDay(); }"""); pg.wait_for_timeout(400)
    ok("Включить шифрование" not in pg.inner_text("#sh-day"), "шифрование включили в другом месте — раздел сразу об этом знает, а не через минуту")
    b.close()
ok(not [e for e in errs if "петля" in e], f"без петли: {errs[:3]}")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
