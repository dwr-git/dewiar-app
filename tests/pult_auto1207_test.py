"""Пульт сам открывается, где бы человек ни был (владелец 07.12: «даже если я на другой вкладке редактора, на флешке
облачной или в „Образах“ — в момент рассуждения и сложных задач временно должен открываться Пульт и потом возвращаться
на ту вкладку, где я был»):
— Лира думает — Пульт; ответила — через несколько секунд обратно: в «Облако Лиры», в «Образы» или на лист;
— сложная задача пошла — Пульт с её картой и не уходит, пока она идёт; кончилась — обратно туда, где был;
— 13:59: «слушаю музыку, там образы… Лира что-то крутое нашла в Радаре — покажет на Пульте и через секунд 30 вернётся;
  то же со сложными задачами, mermaid-схемами»: «Главное за час» и важное Радара, ответ со схемой — на Пульт на полминуты;
— человек тронул Пульт — остаётся; печатает — только полоса, без переключения."""
import json, os, sys, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


DATA = json.dumps({"notes": [], "counts": {}, "diary": None, "next": [], "leads": [], "who": "", "radar": {"items": [], "n": 0}, "day": []})
FAKE = """window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => Promise.resolve(k === 'pad_size' ? [800, 560] : true) }) };"""
CORE = r"""
(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.connected = true;
    core.call = async (c, a) => { if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }, { name: "Видюхи", mtime: 1 }], active: "Видюхи" };
      if (c === "pad_read") return { name: a.name, text: "текст", mtime: 1 }; if (c === "pult_data") return %s;
      if (c === "cloud_list" || c === "cloud_status") return { files: [], used: 0, limit: 200e6 }; return {}; };
    setTimeout(() => core.emit("hello", { settings: { ui: { skin: "neusky", pult_seen: true }, features: {} } }), 250); };
  ready(); })();
""" % DATA
URL = (ROOT / "ui/pad.html").as_uri() + "?skin=neusky&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 900, "height": 620})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(FAKE); pg.add_init_script(CORE)
    pg.goto(URL); pg.wait_for_timeout(1200)
    where = lambda: pg.evaluate("() => ['pult', 'cloud', 'scene'].filter(c => document.body.classList.contains(c)).join(',') || 'notes'")  # noqa: E731
    emit = lambda k, d: pg.evaluate("([k, d]) => core.emit(k, d)", [k, d])  # noqa: E731
    pg.evaluate("() => { window.PUKEY = 0; }")

    for tab, name in (("#cl-tab", "cloud"), ("#sc-tab", "scene")):
        pg.click(tab); pg.wait_for_timeout(300)
        ok(where() == name, f"открыли «{name}»")
        pg.wait_for_timeout(5200)                                   # «печатают» — 5 с после клавиш; здесь клавиш не было
        emit("state", {"state": "thinking"}); pg.wait_for_timeout(300)
        ok(where() == "pult", f"из «{name}»: Лира думает — Пульт открылся сам ({where()})")
        emit("state", {"state": "speaking"}); emit("state", {"state": "idle"}); pg.wait_for_timeout(4600)
        ok(where() == name, f"ответила — Пульт вернул в «{name}» ({where()})")

    pg.click("#tabs .tab:not(.pt):not(.cl):not(.sc)"); pg.wait_for_timeout(300)
    ok(where() == "notes", "на листе блокнота")
    pg.wait_for_timeout(5200)
    emit("state", {"state": "thinking"}); pg.wait_for_timeout(200)
    emit("task", {"task": {"id": "t1", "title": "Сравнить тарифы", "status": "running", "todos": [{"text": "Найти", "status": "in_progress"}], "created": "2026-12-07T10:00:00"}})
    emit("state", {"state": "idle"}); pg.wait_for_timeout(5000)
    ok(where() == "pult" and pg.is_visible("#pu-map"), f"сложная задача идёт — Пульт с её картой остаётся ({where()})")
    emit("task", {"task": {"id": "t1", "title": "Сравнить тарифы", "status": "done", "todos": []}}); pg.wait_for_timeout(6600)
    ok(where() == "notes", f"задача кончилась — обратно на лист ({where()})")

    # Радар нашёл важное, пока смотрят «Образы»: Пульт на полминуты и обратно
    pg.click("#sc-tab"); pg.wait_for_timeout(5300)
    emit("insight", {"what": "hour"}); pg.wait_for_timeout(400)
    ok(where() == "pult", f"«Главное за час» — Пульт сам ({where()})")
    pg.wait_for_timeout(20000)
    ok(where() == "pult", "через 20 с ещё на Пульте — успеть прочитать")
    pg.wait_for_timeout(11000)
    ok(where() == "scene", f"через полминуты — обратно в «Образы» ({where()})")
    emit("insight", {"what": "tick"}); pg.wait_for_timeout(400)
    ok(where() == "scene", "обычный такт Радара — не перебивает")
    # ответ со схемой: Пульт держит схему полминуты, а не 4 с
    emit("state", {"state": "thinking"}); pg.wait_for_timeout(300)
    emit("answer", {"done": True, "text": "Вот схема:\n```mermaid\ngraph TD\nA[Заявка] --> B[Счёт]\nB --> C[Оплата]\n```"})
    emit("state", {"state": "idle"}); pg.wait_for_timeout(6000)
    ok(where() == "pult" and pg.is_visible("#pu-ans"), f"ответ со схемой — Пульт не уходит через 4 с ({where()})")
    pg.wait_for_timeout(25500)
    ok(where() == "scene", f"схему посмотрели — через полминуты обратно в «Образы» ({where()})")
    pg.click("#tabs .tab:not(.pt):not(.cl):not(.sc)"); pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('.pu-ans-x') && document.querySelector('.pu-ans-x').click()")

    pg.wait_for_timeout(5200)
    emit("state", {"state": "thinking"}); pg.wait_for_timeout(200)
    pg.mouse.click(300, 300)                                     # тронули Пульт — человек смотрит, не уводим
    emit("state", {"state": "idle"}); pg.wait_for_timeout(4600)
    ok(where() == "pult", "тронули Пульт — остаётся")
    pg.click("#cl-tab"); pg.wait_for_timeout(200)
    pg.keyboard.type("ab")
    emit("state", {"state": "thinking"}); pg.wait_for_timeout(300)
    ok(where() == "cloud", "только что печатали — не перебиваем, только полоса")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
