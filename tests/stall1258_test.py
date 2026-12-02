"""№1258 (02.12, телефон 1.0.7, OnePlus): «программа постоянно зависает… при нажатии „Обновить“ и при переходе между
вкладками — приходится закрывать вручную». В отчёте не было ни строчки: пока интерфейс стоит, он не пишет в журнал.
Теперь сторож Stall.java (пока окно на экране) замечает, что главный поток или страница не отвечают дольше 3 с, и
оставляет запись stall_last; страница при запуске и возвращении пишет её в журнал — с последним нажатием человека.
Проверяем: сторож включается в onResume и выключается в onPause; запись в журнале — со временем, длительностью и
нажатой кнопкой; запись забирается один раз; содержимое полей ввода в журнал не попадает."""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
SRC = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


ma = (SRC / "android/src/pro/dewiar/app/MainActivity.java").read_text(encoding="utf-8")
st = (SRC / "android/src/pro/dewiar/app/Stall.java").read_text(encoding="utf-8")
on_res = ma[ma.find("protected void onResume"):ma.find("protected void onPause")]
on_pau = ma[ma.find("protected void onPause"):ma.find("protected void onPause") + 400]
ok("Stall.start(this)" in on_res and "Stall.stop()" in on_pau, "сторож: включается в onResume, выключается в onPause")
ok('"stall_last"' in st and "evaluateJavascript" in st and "LIMIT = 3000" in st, "сторож: спрашивает и главный поток, и страницу; порог 3 с")

from playwright.sync_api import sync_playwright  # noqa: E402
www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(SRC / "android/assets/www", www)
for f in ("entities.js", "skins.css", "skins.js", "privacy.js", "closecrypto.js", "qrcode.js", "codes.js", "call.js", "refnet.js", "vendor/zxing.min.js"):
    shutil.copy(SRC / "ui/assets" / f, www / Path(f).name)
shutil.copytree(SRC / "ui/assets/skins", www / "skins")
(www / "personas.js").write_text(subprocess.run([sys.executable, str(SRC / "android/tools/personas_json.py"), str(SRC)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 412, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(2200)
    r = pg.evaluate("""() => {
      const prefs = {}; D.pref = k => prefs[k] || ""; D.setPref = (k, v) => { prefs[k] = v; };
      const btn = document.createElement('button'); btn.textContent = 'Обновить'; document.body.appendChild(btn); btn.click();
      const inp = document.createElement('input'); inp.value = 'секретный текст'; document.body.appendChild(inp); inp.click();
      prefs.stall_last = JSON.stringify({ kind: 'page', at: Date.now() + 500, ms: 12400, still: true });
      const n0 = PLOG.length; stallNote(); const first = PLOG.slice(n0).join('\\n');
      const n1 = PLOG.length; stallNote(); const second = PLOG.slice(n1).join('\\n');
      return { first, second, left: prefs.stall_last };
    }""")
    ok("не отвечал 12 с (страница)" in r["first"] and "нажали «Обновить»" in r["first"] and "окно закрыли" in r["first"],
       f"в журнале: сколько стояло, что и после какого нажатия: {r['first'][-160:]}")
    ok(r["second"] == "" and r["left"] == "", "запись забирается один раз")
    ok("секретный" not in r["first"], "содержимое полей в журнал не попадает")
    pg.close(); b.close()
ok(not errs, f"без ошибок на странице: {errs[:3]}")
sys.exit(1 if fails else 0)
