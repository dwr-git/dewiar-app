"""Лира 2, глубокая дорожка (владелец 06.12: «рисуется схема задачи, пишется план и подзадачи, ведётся дневник статуса — с
таким подходом я готов ждать и по 20 минут»): идущая фоновая задача — карточкой на Пульте: что делает, план с отметками
(сделано / делаю / ждёт), полоса хода, сколько идёт, кнопка «Журнал задачи». Задача кончилась — карточка уходит. Данные — из
события task (Task.public: status_ru и todos — только у идущих)."""
import json, os, re, sys, tempfile, time, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT), str(ROOT / "core")]
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ядро: план идущей задачи — в public()
import tasks_base as TB  # noqa: E402
src = (ROOT / "core/tasks_base.py").read_text(encoding="utf-8")
ok('d["todos"] = [{"text"' in src, "идущая задача отдаёт план (todos) в событии task")

FAKE = """window.apiCalls = []; window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => { apiCalls.push([k, ...a]);
  if (k === 'pad_size') return Promise.resolve([440, 560]); return Promise.resolve(true); } }) };"""
CORE = r"""
(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.connected = true;
    core.call = async (c, a) => { if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
      if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pult_data") return { notes: [], day: [] }; return {}; };
    setTimeout(() => core.emit("hello", { settings: { ui: { pult_seen: true }, features: {} } }), 250); };
  ready(); })();
"""
URL = (ROOT / "ui/pad.html").as_uri() + "?skin=neusky&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))
TASK = {"id": "t1", "title": "Почистить Загрузки от дубликатов", "status": "running", "status_ru": "в работе",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 7 * 60)), "updated": "2026-12-06T13:00:00",
        "todos": [{"text": "Найти одинаковые файлы в Загрузках", "status": "done"}, {"text": "Сравнить содержимое", "status": "in_progress"},
                  {"text": "Показать список и спросить «удалять?»", "status": "pending"}]}
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 454, "height": 620}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script(FAKE); pg.add_init_script(CORE)
    pg.goto(URL); pg.wait_for_timeout(1100)
    pg.evaluate("document.getElementById('pt-tab').click()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.getElementById('pu-map').hidden"), "задач нет — карты нет, циферблат на месте")
    pg.evaluate(f"core.emit('task', {{ task: {json.dumps(TASK, ensure_ascii=False)} }})"); pg.wait_for_timeout(400)
    r = pg.evaluate("""() => { const m = document.getElementById('pu-map'); return { hidden: m.hidden, text: m.innerText,
        nodes: m.querySelectorAll('polygon').length, cur: [...m.querySelectorAll('text.cur')].map(x => x.textContent),
        done: m.querySelectorAll('text.done').length, tasking: document.getElementById('pult').classList.contains('tasking'),
        pulses: m.querySelectorAll('animateMotion').length }; }""")
    ok(not r["hidden"] and r["tasking"] and "Почистить Загрузки" in r["text"] and "в работе" in r["text"] and "1 из 3" in r["text"],
       f"идущая задача — карта вместо циферблата: {r['text'][:140]!r}")
    ok(r["nodes"] == 3 and r["cur"] == ["Сравнить содержимое"] and r["done"] == 1 and "Сейчас: Сравнить содержимое" in r["text"],
       f"узлы — пункты плана, текущий выделен: {r['nodes']} {r['cur']} {r['done']}")
    ok(r["pulses"] >= 1, "по пройденным дорожкам бегут сигналы")
    clk = pg.evaluate("document.querySelector('#pu-map .tm-clock').textContent")
    ok(clk.startswith("7:"), f"живой таймер: {clk}")
    os.environ.get("PULT_SHOTS") and pg.screenshot(path=os.environ["PULT_SHOTS"] + "/pult-task.png")
    long_ = dict(TASK, id="t2", updated="2026-12-06T13:05:00", todos=[{"text": f"Шаг {i + 1}: проверить папку {i + 1}", "status": "done" if i < 6 else "in_progress" if i == 6 else "pending"} for i in range(11)])
    pg.evaluate(f"core.emit('task', {{ task: {json.dumps(long_, ensure_ascii=False)} }})"); pg.wait_for_timeout(300)
    r2 = pg.evaluate("() => ({ n: document.querySelectorAll('#pu-map polygon').length, t: document.getElementById('pu-map').innerText })")
    ok(r2["n"] <= 7 and "ещё" in r2["t"] and "сделано" in r2["t"] and "7 из 11" not in r2["t"] and "6 из 11" in r2["t"], f"длинный план — сделанное свёрнуто в один узел: {r2['n']}")
    os.environ.get("PULT_SHOTS") and pg.screenshot(path=os.environ["PULT_SHOTS"] + "/pult-task-long.png")
    # светлая тема — светлая карта, а не чёрное пятно (владелец 06.12)
    light = pg.evaluate("document.body.classList.contains('light')")
    bg = pg.evaluate("getComputedStyle(document.body).getPropertyValue('--tm-bg3').trim()")
    ok(not light or bg.lower() == "#f6f8fc", f"тема блокнота светлая — карта светлая: {light} {bg}")
    pg.evaluate("document.querySelector('#pu-map [data-go=\"tasks\"]').click()"); pg.wait_for_timeout(100)
    ok(any(c[0] == "open_settings" and c[1] == "tasks" for c in pg.evaluate("apiCalls")), "«Журнал задачи» — открывает задачи в студии")
    for tid in ("t1", "t2"):
        done = dict(TASK, id=tid, status="done", status_ru="готово", todos=None)
        pg.evaluate(f"core.emit('task', {{ task: {json.dumps(done, ensure_ascii=False)} }})")
    pg.wait_for_timeout(200)
    ok(pg.evaluate("document.getElementById('pu-map').hidden && !document.getElementById('pult').classList.contains('tasking')"),
       "задачи кончились — карта уходит, циферблат возвращается")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
