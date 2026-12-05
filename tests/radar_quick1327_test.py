"""№1327 (05.12, телефон, Sereg@): «Что у меня в радаре?» — Лира искала близких («Рядом») и отвечала, что на радаре никого
нет. «Радар» — лента новостей компьютера; его бриф приходит на телефон (1.1.39). Теперь «что в радаре?» — ответ по брифу
сразу, без модели; брифа нет — где он; у действия «Рядом» в описании больше нет слова «радар»."""
import os, shutil, subprocess, sys, tempfile, time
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
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
today = time.strftime("%Y-%m-%d")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    r0 = pg.evaluate("async () => { saveMind(Object.assign(mind(), { radarhl: null })); return (await quick('Что у меня в радаре?')) }")
    ok(r0 and "студия → «Радар»" in r0["say"] and "близк" not in r0["say"].lower(), "брифа нет — где Радар и как попадёт сюда: " + (r0 or {}).get("say", "")[:80])
    pg.evaluate("(d) => saveMind(Object.assign(mind(), { radarhl: { day: d, headline: 'Чипы для вывода', items: [{ title: 'NVIDIA и Cerebras', why: '' }, { title: 'Qwen 4', why: '' }] } }))", today)
    for q in ("Что у меня в радаре?", "что нового в радаре", "покажи радар", "Расскажи бриф дня"):
        r = pg.evaluate("async (q) => await quick(q)", q)
        ok(r and "Чипы для вывода" in r["say"] and "NVIDIA и Cerebras" in r["say"], f"«{q}» — по брифу: {(r or {}).get('say', '')[:70]}")
    for q in ("где мама?", "что такое радар", "радар близких включи"):
        r = pg.evaluate("async (q) => await quick(q)", q)
        ok(not r or "Главное в Радаре" not in r.get("say", ""), f"«{q}» — не про бриф")
    desc = pg.evaluate("(toolSpecs().find(t => t.name === 'close_where') || {}).description || ''")
    ok("по радару" not in desc and "это НЕ сюда" in desc or not desc, "у «Рядом» в описании нет «по радару»")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
if fails:
    sys.exit(1)
print("ALL OK")
