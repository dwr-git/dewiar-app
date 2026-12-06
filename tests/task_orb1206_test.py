"""Лира 2, глубокая дорожка на телефоне (владелец 06.12: «на мобильном… пиксельная анимация вместо фото Лиры в кружочке,
там можно нечто подобное показывать, где это уместно… главное, не поломать ничего»; «чёрная обводка — не нравится…
кружок тенью — значительно более красивый»). Большая задача идёт на компьютере — в кружке вместо лица орбита задачи
(25-taskorb.js): шаги плана узлами, «3 из 5», что сейчас, таймер. Только в покое; заговорили — сразу лицо; задача кончилась
или давно не обновлялась — лицо; нажатие на кружок — как всегда, говорить. План приходит синхронизацией (sync_snap: todos)."""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


snap = (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
ok('["todos"] = [{"text"' in snap and "t.todos()[:12]" in snap, "компьютер отдаёт телефону план идущей задачи (todos)")
css = (ROOT / "android/assets/www/app.css").read_text(encoding="utf-8")
orbjs = (ROOT / "ui/assets/taskorb.js").read_text(encoding="utf-8")
ok(".taskorb svg * { stroke: none; }" in orbjs and "body.neu .taskorb .tko-bg { fill: transparent; }" in orbjs,
   "без обводок: общие правила значков не рисуют контур, у мягкой темы — её кружок с тенью")
ok('<script src="taskorb.js">' in (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
   and "ui/assets/taskorb.js" in (ROOT / "android/tools/www_assemble.sh").read_text(encoding="utf-8"), "сборка телефона и веба кладёт taskorb.js")

www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
shutil.copy(ROOT / "ui/assets/taskorb.js", www / "taskorb.js")                  # общий с виджетом (www_assemble.sh)
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
t0 = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 7 * 60))
TODOS = [{"text": "Найти одинаковые файлы", "status": "done"}, {"text": "Сравнить содержимое", "status": "done"},
         {"text": "Сравнить по байтам", "status": "in_progress"}, {"text": "Показать список", "status": "pending"},
         {"text": "Спросить «удалять?»", "status": "pending"}]
SET = """(a) => { const [st, age, todos] = a; saveMind(Object.assign(mind(), { tasks: st ? { t1: { title: "Почистить Загрузки", status: st,
  created: "%s", updated: "%s", u: Date.now() - age, todos } } : {} })); }""" % (t0, t0)
LOOK = """() => { const w = document.getElementById('orbwrap'), b = document.getElementById('orbtask');
  return { on: w.classList.contains('tasking'), text: b ? b.innerText : '', nodes: b ? b.querySelectorAll('polygon').length : 0,
    cur: b ? b.querySelectorAll('polygon.cur').length : 0, paused: !!orb.paused, pe: b ? getComputedStyle(b).pointerEvents : '' }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 400, "height": 820}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    r = pg.evaluate(LOOK)
    ok(not r["on"], "задач нет — в кружке лицо")
    pg.evaluate(SET, ["running", 0, TODOS]); pg.wait_for_timeout(1300)
    r = pg.evaluate(LOOK)
    ok(r["on"] and "3 из 5" in r["text"] and "Сравнить по байтам" in r["text"] and "Почистить Загрузки" in r["text"] and ":" in r["text"],
       f"идёт задача, Лира в покое — орбита: «3 из 5», текущий шаг, таймер: {r['text'][:90]!r}")
    ok(r["nodes"] == 5 and r["cur"] == 1, f"шаги плана — узлами, текущий выделен: {r['nodes']} {r['cur']}")
    ok(r["paused"] and r["pe"] == "none", "лицо спрятано — не рисуется; нажатие проходит к кружку (говорить, как всегда)")
    pg.evaluate("setState('listening')"); pg.wait_for_timeout(1200)
    r = pg.evaluate(LOOK)
    ok(not r["on"] and not r["paused"], "заговорили — сразу лицо, облик снова живой")
    pg.evaluate("setState('idle')"); pg.wait_for_timeout(1200)
    ok(pg.evaluate(LOOK)["on"], "снова тишина — снова карта задачи")
    pg.evaluate(SET, ["running", 0, []]); pg.wait_for_timeout(1200)
    ok("Составляю план" in pg.evaluate(LOOK)["text"], "плана ещё нет — «Составляю план»")
    pg.evaluate(SET, ["running", 3 * 3600e3, TODOS]); pg.wait_for_timeout(1200)
    ok(not pg.evaluate(LOOK)["on"], "задача давно не обновлялась (компьютер уснул) — лицо, а не вечная карта")
    pg.evaluate(SET, ["done", 0, None]); pg.wait_for_timeout(1200)
    r = pg.evaluate(LOOK)
    ok(not r["on"] and not r["paused"], "задача готова — лицо возвращается")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
