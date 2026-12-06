"""Орбита задачи в виджете (владелец 06.12: «если Пульт скрыт, а используется виджет без открытого редактора… показывать
вместо аватарки, как на телефоне»). Идёт большая задача, Лира молчит, Пульт не на виду — в кружке виджета схема задачи
(ui/assets/taskorb.js), строка задачи под обликом прячется; открыт Пульт, заговорили, есть ответ — лицо; вопрос задачи
(«ждёт ответа») — строкой с кнопками, как раньше; задача кончилась — лицо."""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async () => ({}); setTimeout(() => { core.emit("hello", { settings: { ui: { skin: "neon" }, llm: { active: "m" }, features: {} }, status: {}, persona: "lira", personas: [{ id: "lira", name: "Лира" }], reminders: [], state: "idle" }); }, 150); }; ready(); })();"""
TASK = {"id": "t1", "title": "Почистить Загрузки", "status": "running", "status_ru": "в работе", "steps": 4, "progress": [1, 3],
        "created": "2026-12-06T13:00:00", "updated": "2026-12-06T13:05:00",
        "todos": [{"text": "Найти одинаковые", "status": "done"}, {"text": "Сравнить содержимое", "status": "in_progress"}, {"text": "Спросить «удалять?»", "status": "pending"}]}
LOOK = """() => ({ on: document.getElementById('orb').classList.contains('tasking'), run: document.getElementById('card').classList.contains('tko-run'),
  text: (document.getElementById('hko') || {}).innerText || '', line: getComputedStyle(document.getElementById('task')).display, paused: !!entity.paused })"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 300, "height": 520}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/hud.html").as_uri() + "?port=1&mode=card"); pg.wait_for_timeout(1200)
    ok(not pg.evaluate(LOOK)["on"], "задач нет — лицо")
    pg.evaluate(f"core.emit('task', {{ task: {json.dumps(TASK, ensure_ascii=False)} }})"); pg.wait_for_timeout(1300)
    r = pg.evaluate(LOOK)
    ok(r["on"] and "2 из 3" in r["text"] and "Сравнить содержимое" in r["text"] and r["paused"], f"Пульт скрыт — орбита вместо лица: {r['text'][:80]!r}")
    ok(r["run"] and r["line"] == "none", "строка задачи под обликом не дублирует кружок")
    os.environ.get("PULT_SHOTS") and pg.screenshot(path=os.environ["PULT_SHOTS"] + "/hud-task.png")
    pg.evaluate("padMark(true, 'pult')"); pg.wait_for_timeout(1200)
    r = pg.evaluate(LOOK)
    ok(not r["on"] and r["line"] != "none" and not r["paused"], "открыт Пульт (там своя карта) — в виджете лицо и строка, как раньше")
    pg.evaluate("padMark(true, 'notes')"); pg.wait_for_timeout(1200)
    ok(pg.evaluate(LOOK)["on"], "блокнот на заметках — Пульт не на виду: снова орбита")
    pg.evaluate("core.emit('state', { state: 'listening' })"); pg.wait_for_timeout(1200)
    ok(not pg.evaluate(LOOK)["on"], "заговорили — сразу лицо")
    pg.evaluate("core.emit('state', { state: 'idle' })"); pg.wait_for_timeout(1200)
    w = dict(TASK, status="waiting", question="Удалить 12 дубликатов в Корзину?")
    pg.evaluate(f"core.emit('task', {{ task: {json.dumps(w, ensure_ascii=False)} }})"); pg.wait_for_timeout(1200)
    r = pg.evaluate(LOOK)
    ok(r["on"] and "Ждёт ответа" in r["text"] and not r["run"] and r["line"] != "none", "ждёт ответа — в кружке вопрос, а строка с «Да / Нет» на месте")
    d = dict(TASK, status="done", todos=None)
    pg.evaluate(f"core.emit('task', {{ task: {json.dumps(d, ensure_ascii=False)} }})"); pg.wait_for_timeout(1200)
    r = pg.evaluate(LOOK)
    ok(not r["on"] and not r["paused"], "задача кончилась — лицо")
    b.close()
ok(not errs, f"без ошибок страницы: {errs[:2]}")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
