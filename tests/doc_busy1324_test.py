"""№1324/№1326 (05.12, телефон, Дмитрий): «уже прошло больше 4 минут… одни отговорки и бездействие». Модель спрашивала
компьютер по документам (pc_documents) снова и снова — на компьютере копились задачи «Документы…», одна «ждёт ответа»,
а телефон каждый раз говорил «ответ придёт через минуту». Теперь, пока вопрос по документам у компьютера не закончен,
второй не шлётся: модель получает, что с первым, а если он ждёт ответа человека — сам вопрос."""
import json, os, shutil, subprocess, sys, tempfile, time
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
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):                 # словари — как в сборке (www_assemble.sh)
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
now = time.strftime("%Y-%m-%dT%H:%M:%S")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    setup = """(m) => { S.sync.on = true; window.syncChan = () => ({ url: "x" }); window.docList = () => [];
      syncStatus.devices = [{ name: "LIRA_DOM", pc: true, seen: Date.now() / 1000 }]; syncStatus.all = [{ id: "pc-1", name: "LIRA_DOM", app: "pc" }];
      prefSet("taskq", "[]"); saveMind(Object.assign(mind(), { tasks: m })); }"""
    run = "async () => ({ r: await runTool('pc_documents', { question: 'какой остаток в выписке' }), q: qGet('taskq').length })"
    pg.evaluate(setup, {})
    r = pg.evaluate(run)
    ok(r["q"] == 1 and "Спросила компьютер" in r["r"], "первый вопрос — уходит компьютеру: " + r["r"][:60])
    r = pg.evaluate(run)
    ok(r["q"] == 1 and "уже ищет" in r["r"] and "Новый запрос не отправлен" in r["r"], "сразу второй — не шлём, ещё в очереди: " + r["r"][:90])
    pg.evaluate(setup, {"t1": {"title": "Документы Какая сумма остатка", "status": "waiting", "question": "Какой банк и за какой период выписка?", "updated": now}})
    r = pg.evaluate(run)
    ok(r["q"] == 0 and "Какой банк и за какой период" in r["r"] and "answer_task" in r["r"] and "не отвечай" in r["r"],
       "задача ждёт ответа — модели её вопрос: передать человеку, а не отвечать за него")
    pg.evaluate(setup, {"t1": {"title": "Документы Какая сумма остатка", "status": "done", "updated": now}})
    r = pg.evaluate(run)
    ok(r["q"] == 1, "прошлая закончилась — новый вопрос уходит")
    pg.evaluate(setup, {"t1": {"title": "Документы Какая сумма остатка", "status": "running", "updated": "2026-01-01T10:00:00"}})
    r = pg.evaluate(run)
    ok(r["q"] == 1, "давно зависшая (больше 20 минут) — не мешает новому вопросу")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
if fails:
    sys.exit(1)
print("ALL OK")
