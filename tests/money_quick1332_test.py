"""№1332 (05.12, телефон 1.0.21, владелец: «опять не записала трату, сгаллюцинировало»): «Запиши мои расходы 11 руб 80 коп
вызвал такси дочке забрать спортивный инвентарь» — модель дважды сказала «Записала», money_add не вызвала. Теперь явная
запись траты на телефоне — без модели (как на компьютере, core/money.py): сумма, копейки, «вчера», категория по словам."""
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
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    run = "async (q) => { saveMoney([]); const r = await quick(q); return { r, m: money() }; }"
    r = pg.evaluate(run, "Запиши мои расходы 11 руб 80 коп вызвал такси дочке забрать э спортивный инвентарь")
    x = (r["m"] or [{}])[0]
    ok(r["r"] and r["r"]["say"].startswith("Записала") and len(r["m"]) == 1 and abs(x.get("amount", 0) - 11.8) < 0.001,
       f"«11 руб 80 коп … такси» — записано сразу, без модели: {r['r'] and r['r']['say']} · {x.get('amount')} {x.get('category')}")
    ok("такси" in (x.get("note") or "") and "руб" not in (x.get("note") or "") and "коп" not in (x.get("note") or ""), "что — словами, без суммы и «руб/коп»: " + str(x.get("note")))
    r = pg.evaluate(run, "запиши 8,19 за столовую")
    ok(r["r"] and len(r["m"]) == 1 and abs(r["m"][0]["amount"] - 8.19) < 0.001, "«запиши 8,19 за столовую» — трата 8,19")
    r = pg.evaluate(run, "Запиши в расходы вчера 5 рублей кофе")
    ok(r["r"] and r["m"] and r["m"][0]["date"] == time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400)), "«вчера» — вчерашним днём")
    for q in ("запиши купить молоко", "запиши в расходы", "запиши трату", "сколько я потратил за неделю", "запиши 5 за неделю"):
        r = pg.evaluate(run, q)
        ok(not r["m"], f"«{q}» — не трата без суммы / не запись (решает модель или заметка)")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
if fails:
    sys.exit(1)
print("ALL OK")
