"""«Диктофон» в студии (1.1.95; владелец 16.12: «в Студию Лиры — кнопку диктофон или транскрибация, подумай как лучше»).
Нового раздела нет: страница плагина «Расшифровка» стала «Диктофоном» — сверху две плитки «Записать звук» (то же ядро и
тот же вид, что у скрепки виджета: rec_start / rec_pause / rec_stop / rec_cancel, событие «rec», assets/recui.js) и
«Расшифровать файл»; у готовых записей — «Выжимка» общим окном (rbOpen, assets/recbrief.js), тем же, что в «Облаке Лиры»
(drive.js cldBrief). Запись, начатая в виджете, видна и здесь."""
import json
import os
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


man = json.loads((ROOT / "data/plugins/transcribe/plugin.json").read_text(encoding="utf-8"))
ok(man["name"] == "Диктофон" and "диктофон" in man["words"], "плагин называется «Диктофон» (страница, меню, значок на «Главной»)")
html = (ROOT / "ui/settings.html").read_text(encoding="utf-8")
ok(html.index("assets/recui.js") < html.index("studio/transcribe.js"), "вид записи (recui.js) загружается в студии до страницы «Диктофона»")
drive = (ROOT / "ui/studio/drive.js").read_text(encoding="utf-8")
ok("rbOpen(x, { retry: () => cldTranscribe(name) })" in drive and "DewiarBrief.bind" not in drive, "«Облако Лиры» показывает выжимку тем же окном, что «Диктофон»")

GOOD = {"title": "Планёрка по запуску", "summary": "Обсудили запуск: переносим на март, бюджет утверждён.", "points": ["Бюджет утверждён", "Дизайн — к 20 января"],
        "decisions": ["Запуск — в марте"], "tasks": [{"what": "Подготовить смету", "who": "Олег", "when": "до пятницы"}, {"what": "Позвонить юристу", "who": "Анна", "when": "завтра"}]}
ITEMS = [{"id": "b1b1b1b1b1", "name": "Планёрка по запуску", "src": "/home/u/Мои файлы/Запись 17.12 10-02.ogg", "state": "done", "bstate": "done", "brief": GOOD,
          "dur": 2714, "n": 120, "words": 4210, "at": 1765958520, "preview": "[00:00] Начинаем планёрку. Сегодня три вопроса…", "files": ["/x.txt"]},
         {"id": "c2c2c2c2c2", "name": "Созвон с юристом", "src": "/home/u/созвон.m4a", "state": "done", "dur": 1260, "n": 60, "words": 1900, "at": 1765872000,
          "preview": "[00:00] Добрый день, по договору аренды…", "files": ["/y.txt"]},
         {"id": "d3d3d3d3d3", "name": "Лекция по истории", "src": "/home/u/лекция.mp4", "state": "run", "pct": 63, "dur": 5400, "n": 0, "at": 1765999000}]
CORE = r"""
(() => { window.calls = []; window.ITEMS = %s; window.GOOD = %s;
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "transcribe_list") return { items: ITEMS };
      if (c === "transcribe_get") return ITEMS.find(i => i.id === a.id) || ITEMS[0];
      if (c === "rec_status") return { active: !!window.REC_ON, paused: false, sec: 61 };
      if (c === "rec_start") return { active: true, sec: 0 };
      if (c === "rec_stop") return { path: "/home/u/Мои файлы/Запись 17.12 11-30.ogg", name: "Запись 17.12 11-30.ogg", sec: 754, size: 3100000 };
      if (c === "transcribe_start") { const it = { id: "e4e4e4e4e4", name: a.name, src: a.path, state: "run", pct: 12, brief_want: a.brief, at: Date.now() / 1000 }; ITEMS.unshift(it); return it; }
      if (c === "transcribe_note") return { note: "Записи/Планёрка по запуску.md", title: "Планёрка по запуску" };
      return {}; };
    setTimeout(() => core.emit("hello", {}), 200); };
  ready(); })();
""" % (json.dumps(ITEMS, ensure_ascii=False), json.dumps(GOOD, ensure_ascii=False))
SHOTS = os.environ.get("DEWIAR_SHOTS")
OPEN = """() => { document.querySelectorAll('section.cur').forEach(s => s.classList.remove('cur'));
  const s = document.getElementById('p-plg'); s.classList.add('cur'); const box = document.getElementById('plp');
  box.style.setProperty('--pc', '#4F8DF7'); box.innerHTML = '<div id="plp-body"></div>'; trPage(document.getElementById('plp-body')); }"""
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1360, "height": 960}, device_scale_factor=2 if SHOTS else 1)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1400)
    pg.evaluate(OPEN); pg.wait_for_timeout(500)
    t = pg.inner_text("#plp-body")
    ok("Записать звук" in t and "Расшифровать файл" in t and "Планёрка по запуску" in t, "сверху — «Записать звук» и «Расшифровать файл», ниже — записи")
    ok(pg.locator("#tr-body [data-brief]").count() == 2, "у готовых записей — «Выжимка», у идущей — нет")
    if SHOTS:
        pg.screenshot(path=str(Path(SHOTS) / "studio-dict.png"))
    # запись
    pg.click("#tr-recb"); pg.wait_for_timeout(300)
    ok(any(c == "rec_start" for c, _ in pg.evaluate("calls")) and pg.evaluate("document.querySelector('#tr-recw').classList.contains('rec')")
       and pg.evaluate("!!document.querySelector('#tr-orb .dwrec-ring.on') && !!document.querySelector('#tr-recp .dwrec-p.on')"),
       "«Записать» — запись в ядре, кольцо волны вокруг значка и плашка с временем")
    pg.evaluate("() => { for (let i = 1; i <= 40; i++) core.emit('rec', { state: 'rec', sec: 4334 + i * 0.1, level: Math.abs(Math.sin(i / 3)) * .8 }); }"); pg.wait_for_timeout(700)
    ok(pg.inner_text("#tr-recp .dwrec-t") == "1:12:18", "время записи — крупно, с часами")
    if SHOTS:
        pg.locator("#tr-recw").screenshot(path=str(Path(SHOTS) / "studio-dict-rec.png"))
        pg.screenshot(path=str(Path(SHOTS) / "studio-dict-recpage.png"))
    pg.click("#tr-recp .dwrec-pz"); pg.wait_for_timeout(100)
    ok(any(c == "rec_pause" and a.get("on") is True for c, a in pg.evaluate("calls")), "«Пауза» — в ядро")
    pg.click("#tr-recp .dwrec-st"); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.querySelector('#tr-recw').classList.contains('saved')") and "Запись сохранена" in pg.inner_text("#tr-recw"),
       "«Стоп» — «Запись сохранена»")
    pg.click("#tr-recp .dwrec-go"); pg.wait_for_timeout(500)
    st = [a for c, a in pg.evaluate("calls") if c == "transcribe_start"]
    ok(st and st[-1]["brief"] is True and st[-1]["path"].endswith("Запись 17.12 11-30.ogg") and st[-1]["name"] == "Запись 17.12 11-30",
       f"«Расшифровать и сделать выжимку» — расшифровка с выжимкой: {st[-1:]}")
    ok(pg.evaluate("document.getElementById('ldb').classList.contains('on')") and "Расшифровываю" in pg.inner_text("#ldb"),
       "сразу открыто окно выжимки — ход расшифровки")
    pg.evaluate("() => core.emit('transcribe', { item: Object.assign({}, ITEMS[0], { state: 'done', bstate: 'done', brief: GOOD, files: ['/z.txt'] }) })"); pg.wait_for_timeout(300)
    ok("Подготовить смету" in pg.inner_text("#ldb") and "В заметки" in pg.inner_text("#ldb"), "готово — выжимка в том же окне: задачи, «В заметки»")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    ok(not pg.evaluate("document.getElementById('ldb').classList.contains('on')") and not pg.evaluate("document.querySelector('#tr-recw').classList.contains('saved')"),
       "Esc закрывает окно; плитка записи — снова «Записать»")
    # «Выжимка» у записи в списке
    pg.evaluate(OPEN); pg.wait_for_timeout(500)
    pg.click("#tr-body [data-brief='b1b1b1b1b1']"); pg.wait_for_timeout(400)
    ok("Планёрка по запуску" in pg.inner_text("#ldb") and "Олег" in pg.inner_text("#ldb"), "«Выжимка» у записи — суть и задачи")
    if SHOTS:
        pg.screenshot(path=str(Path(SHOTS) / "studio-dict-brief.png"))
    pg.click("#ldb [data-act=note]"); pg.wait_for_timeout(300)
    ok(any(c == "transcribe_note" and a["id"] == "b1b1b1b1b1" for c, a in pg.evaluate("calls")) and "В заметках" in pg.inner_text("#ldb"),
       "«В заметки» — заметка, кнопка стала «✓ В заметках — открыть»")
    pg.keyboard.press("Escape")
    # запись, начатая в виджете, — видна здесь
    pg.evaluate("() => { window.REC_ON = true; }"); pg.evaluate(OPEN); pg.wait_for_timeout(500)
    ok(pg.evaluate("document.querySelector('#tr-recw').classList.contains('rec')") and pg.inner_text("#tr-recp .dwrec-t") == "1:01",
       "запись идёт (начали в виджете) — студия показывает её с тем же временем")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
