"""№1558 (22.12, владелец, «Заметки»): «не хватает возможности вставлять код… сырым текстом ставлю, при сохранении решётка в
комментариях к коду превращается в заголовок… сам заголовок смотрится странным некрасивым шрифтом». Правило одно на
«Заметки» студии, блокнот и телефон (rich.js, DewiarRich.code): вставленный код — блоком, «голый» код в старых заметках
показывается блоком (файл не меняем), кнопка «Код», заголовки заметки — шрифтом текста.
№1557 (22.12, Windows): «с декабря перескочил на февраль» — месяц в календаре меняется сразу, не дожидаясь ядра."""
import json, os, re, shutil, subprocess, sys, tempfile, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


PY = '# Подключаемся к базе\nimport sqlite3\nfrom pathlib import Path\n\n# путь к файлу\ndb = sqlite3.connect("a.db")\ndef main():\n    # выбираем всё\n    for r in db.execute("select 1"):\n        print(r)\n\nmain()'
SH = "# обновляем систему\nsudo apt update && sudo apt upgrade -y\n# ставим nginx\nsudo apt install nginx"
CODE = {"python": PY, "bash": SH, "bash-2": "# запуск\ndocker compose up -d", "js": "const a = 5; // пять\nlet b = a + 1;\nfunction f(x) {\n  return x * 2;\n}",
        "json": '{\n  "name": "Лира",\n  "version": 1\n}', "html": '<div class="a">\n  <p>Привет</p>\n</div>', "css": ".a {\n  color: red;\n  margin: 0;\n}",
        "sql": "SELECT id, name FROM users\nWHERE age > 18\nORDER BY name", "nginx": "server {\n    listen 80;\n    # адрес сайта\n    server_name dewiar.pro;\n}",
        "env": "# ключи\nDB_HOST=localhost\nDB_PORT=5432", "php": "<?php\n$x = 5;\necho $x;\n?>", "c": '#include <stdio.h>\nint main() {\n  printf("hi");\n}',
        "yaml": "services:\n  web:\n    image: nginx\n    ports:\n      - \"80:80\"", "docstring": 'def f(x):\n    """Считает сумму.\n    Пишет в журнал всё, что нашла.\n    """\n    return x + 1\n# конец\nprint(f(2))',
        "ini": "[Service]\nExecStart=/usr/bin/a\nRestart=always", "console": "$ git clone https://x.y/z\n$ cd z\n$ npm install"}
TEXT = {"план": "# План на день\nПозвонить маме\nКупить молоко (2 л);\nВстреча в 15:00", "список": "- молоко\n- хлеб\n- яйца = 10 шт",
        "английский": "Meeting with John at 5pm.\nImport the contacts from the old phone.\nReturn the book to the library.", "заголовки": "# Отпуск\n## Что взять\nПаспорт, билеты",
        "одна команда": "sudo apt install nginx", "телефоны": "Мама: +375 29 123\nПапа: +375 29 456", "деньги": "Доход = 5000\nРасход = 3000\nИтого = 2000",
        "рецепт": "Мука — 500 г;\nВода — 300 мл;\nСоль — 10 г;", "ссылки": "https://ya.ru\nhttps://dewiar.pro/?a=1;b=2",
        "немецкий": "Guten Tag Herr Müller,\nvielen Dank für Ihre Nachricht.\nMit freundlichen Grüßen", "расписание": "10:00 встреча\n11:30 звонок",
        "оформление": "**Важно**\n1. Раз\n2. Два (потом)", "стих": "Let it be so.\nFor you and I in time;\nWith all my heart", "таблица": "| a | b |\n|---|---|\n| 1 | 2 |",
        "english list": "Milk\nBread\nEggs (10)", "хештеги": "#работа #дом\nСдать отчёт", "словарик": "dog = собака\ncat = кошка", "траты": "rent = 500\nfood = 200", "валюта": "Netflix = 10$\nSpotify = $5", "доступы": "mail = a@b.c\npass = qwerty",
        "реквизиты": "IBAN = BY12\nSWIFT = ABC", "формулы": "F = ma\nU = IR", "функции": "sin(x)\ncos(x)", "тренировка": "squat = 5x5\nbench(80kg)", "точка с запятой": "milk;\neggs;",
        "стих нем.": "Wer reitet so spät;\ndurch Nacht und Wind;", "csv": "name;age;\nivan;30;", "возраст": "Ivanov(5)\nPetrov(4)", "смайлы": ":)\n))", "ники": "@ivan\n@olga",
        "неделя": "Monday:\n  gym: 10:00\n  lunch: 12:00\nTuesday:\n  rest: all", "дела англ.": "return books\npass the exam\nbuy milk", "тесто": "for the dough:\nflour\nfor the sauce:",
        "книги": '"Dune": Herbert\n"1984": Orwell', "вещи": "cd player\nnano cleaning", "стрелки": "A => B\nB => C", "жирный": "<b>Важно</b>\n<b>Срочно</b>", "если": "if you go:\ntake water\nif you stay:\nrest",
        "словарь с делом": "dog = собака\n" * 39 + "- [ ] купить хлеб", "дни": "Monday:\nTuesday:\nWednesday:", "адрес": "Minsk, Lenina 5\nflat 12, floor 3"}
MIX = f"# Как поставить\nСначала обновим систему, потом сервер.\n\n## Шаг 1\n{SH}\n\nДальше — проверка:\n\n{PY}\n\n- [ ] Включить https\n- [ ] Проверить"
node = r"""global.window={};global.document={createElement:()=>({}),head:{appendChild(){}},addEventListener(){}};require(process.argv[1]);const C=window.DewiarRich.code,I=JSON.parse(process.argv[2]);
const m=o=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,C.lang(v)]));console.log(JSON.stringify({code:m(I.code),text:m(I.text),mix:C.fenced(I.mix),twice:C.fenced(C.fenced(I.mix)),
slow:[("The quick brown fox ".repeat(5000))+"(","Total"+" ".repeat(100000)+"(usd)\nx = 1","A"+" ".repeat(100000)+"(\n(","\n".repeat(100000)+"x = 1;","a-".repeat(50000)+"\n"+"a.".repeat(50000)].map(x=>{const t=Date.now();C.fenced(x);C.pasted(x,"");return Date.now()-t}),
pasted:Object.entries(I.text).filter(([k,v])=>C.pasted(v,"")).map(x=>x[0]),ranges:C.ranges("```\n"+I.code.python+"\n```"),title:C.fenced("# Скрипт\n\n"+I.code.python),inside:C.pasted(I.code.python,"```\nx = 1\n"),after:C.pasted(I.code.bash,"текст"),mixin:C.pasted(I.mix,"")}));"""
r = json.loads(subprocess.run(["node", "-e", node, str(ROOT / "ui/assets/rich.js"), json.dumps({"code": CODE, "text": TEXT, "mix": MIX})], capture_output=True, text=True, timeout=60).stdout)
ok(all(r["code"].values()), f"код узнаём — языки и настройки: {[k for k, v in r['code'].items() if not v]}")
ok(r["code"]["python"] == "python" and r["code"]["bash"] == "bash" and r["code"]["sql"] == "sql", "и язык — где он ясен")
ok(not any(r["text"].values()), f"обычные заметки — не код: {[k for k, v in r['text'].items() if v]}")
ok(r["mix"].count("```") == 4 and "## Шаг 1\n```bash\n# обновляем" in r["mix"] and "\n- [ ] Включить https" in r["mix"] and r["mix"].startswith("# Как поставить\nСначала"),
   "заметка вперемешку: код — блоками, заголовки, текст и дела — как были")
ok(r["twice"] == r["mix"] and r["ranges"] == [], "то, что уже в ```, не трогаем")
ok(r["title"].startswith("# Скрипт\n\n```python\n# Подключаемся"), "«# Скрипт» с пустой строкой — заголовок заметки, а не комментарий")
ok(max(r["slow"]) < 1500, f"длинные строки (100 тыс. знаков) — без зависания: {r['slow']} мс")
ok(r["pasted"] == [], f"и вставка обычных заметок — как есть: {r['pasted']}")
ok(r["mixin"] == r["mix"] + "\n", "вставили инструкцию с кодом вперемешку — код блоками, текст текстом")
ok(r["inside"] == "" and r["after"].startswith("\n\n```bash\n"), "внутри блока — вставка как есть; после текста — с новой строки")

FAKE = "window.DEWIAR_AUTO_ASK = true; window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };"
CORE = r"""(() => { window.calls = []; window.DELAY = 0; const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async (c, a) => { calls.push([c, a]);
    if (c === "ws_read") return { text: "# Сервер\n\n" + NOTE, mtime: 1766400000 };
    if (c === "calendar_month") { await new Promise(r => setTimeout(r, DELAY)); return { year: a.year, month: a.month, days: { [`${a.year}-${String(a.month).padStart(2, "0")}-05`]: [{ type: "reminder", title: "Дело " + a.month }] }, money: { by_currency: [] }, currency: "BYN" }; }
    if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" }; if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pad_write") return { mtime: 2 };
    return { items: [], notes: [], files: [], tree: [] }; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "neusky", skin_v2: true, pult_seen: true }, llm: {}, features: {} }, status: { state: "idle" } }), 150); }; ready(); })();""".replace("NOTE", json.dumps(MIX, ensure_ascii=False))
PASTE = """([sel, text]) => { const el = document.querySelector(sel); el.focus(); const dt = new DataTransfer(); dt.setData("text/plain", text);
  const e = new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }); el.dispatchEvent(e); return e.defaultPrevented; }"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    def page(url, w=1280, h=900):
        pg = b.new_page(viewport={"width": w, "height": h}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"^https?://"), lambda q: q.abort()); pg.add_init_script(FAKE); pg.add_init_script(CORE); pg.goto(url); pg.wait_for_timeout(1200)
        return pg
    pg = page((ROOT / "ui/settings.html").as_uri() + "?port=1&skin=neusky")
    # календарь: ядро отвечает 1,5 с — месяц на экране сразу
    pg.evaluate("document.querySelector('nav button[data-p=calendar]').click()"); pg.wait_for_timeout(600)
    pg.evaluate("async () => { calY = 2026; calM = 12; await loadCalendar(); DELAY = 1500; document.querySelector('#cal-next').click(); }")
    st = pg.evaluate("[document.querySelector('#cal-title').textContent, document.querySelector('#cal-grid .day:not(.out)').dataset.d, document.querySelectorAll('#cal-grid .day:not(.out)').length, document.querySelectorAll('#cal-grid .ev').length]")
    ok(st == ["январь 2027", "2027-01-01", 31, 0], f"№1557: нажали «следующий» — январь 2027 сразу (1 января — пт), дела ещё едут: {st}")
    ok(pg.evaluate("[...document.querySelectorAll('#cal-grid .day')].findIndex(x => x.dataset.d === '2027-01-01')") == 4, "1 января 2027 — пятница")
    pg.wait_for_timeout(1900)
    ok(pg.inner_text("#cal-grid .ev") == "Дело 1", "дела января пришли следом")
    # заметки
    pg.evaluate("document.querySelector('nav button[data-p=notes]').click()"); pg.wait_for_timeout(500)
    pg.evaluate("ntOpen('Заметки/Сервер.md')"); pg.wait_for_timeout(600)
    v = pg.evaluate("""() => { const q = (s) => [...document.querySelectorAll('#nt-view .nt-body ' + s)]; return { pre: q('pre').map(x => x.textContent), h: q(':is(h1, h2)').map(x => x.textContent),
        font: getComputedStyle(q('h1')[0]).fontFamily + getComputedStyle(q('h2')[0]).fontFamily, title: getComputedStyle(document.querySelector('#nt-view .nt-h')).fontFamily }; }""")
    ok(len(v["pre"]) == 2 and "# обновляем систему" in v["pre"][0] and "# выбираем всё" in v["pre"][1] and v["h"] == ["Как поставить", "Шаг 1"], f"старая заметка с «голым» кодом: код блоками, заголовки — только свои: {v['h']}")
    ok("Unbounded" not in v["font"] and "Unbounded" not in v["title"], "заголовки заметки — шрифтом текста")
    ok(not [c for c in pg.evaluate("calls") if c[0] == "ws_write"], "сам файл при показе не меняется")
    # 1.2.11: правка — листом, как в блокноте (общий редактор ui/assets/sheet.js), в файл уходит Markdown
    ED = "() => PadMD.html2md(document.querySelector('#nt-text'))"
    SET = "h => { NT.edit = true; NT.doc.body = h; ntShow(); const t = document.querySelector('#nt-text'); t.focus(); const s = getSelection(), r = document.createRange(); r.selectNodeContents(t); r.collapse(false); s.removeAllRanges(); s.addRange(r); }"
    pg.evaluate(SET, "Проверка"); pg.evaluate(PASTE, ["#nt-text", PY]); pg.wait_for_timeout(900)
    ok(pg.evaluate(ED) == f"Проверка\n\n```python\n{PY}\n```\n", f"вставили код — лёг блоком: {pg.evaluate(ED)[:60]!r}")
    ok(f"```python\n{PY}\n```" in [c for c in pg.evaluate("calls") if c[0] == "ws_write"][-1][1]["text"], "и записан в файл")
    pg.evaluate(SET, ""); pg.evaluate(PASTE, ["#nt-text", TEXT["план"]])
    ok("```" not in pg.evaluate(ED) and pg.evaluate("document.querySelectorAll('#nt-text h1').length") == 1, "обычный текст — без блока кода")
    pg.evaluate(SET, "команда ls"); pg.keyboard.press("Shift+ArrowLeft"); pg.keyboard.press("Shift+ArrowLeft"); pg.click(".nt-fmt [data-f=code]")
    ok(pg.evaluate(ED).strip() == "команда `ls`", f"кнопка «Код» на слове: {pg.evaluate(ED)!r}")
    pg.evaluate(SET, "```bash\n" + SH + "\n```"); pg.click("#nt-text pre"); pg.click(".nt-fmt [data-f=code]")
    ok("```" not in pg.evaluate(ED) and "sudo apt install nginx" in pg.evaluate(ED), "«Код» внутри блока — снимает")
    # «месяц → Деньги», пока месяц едет: деньги не подменяют календарь прошлым месяцем
    pg.evaluate("async () => { DELAY = 0; NT.edit = false; document.querySelector('nav button[data-p=calendar]').click(); await new Promise(r => setTimeout(r, 300)); calY = 2026; calM = 12; await loadCalendar(); DELAY = 400; document.querySelector('#cal-next').click(); setTimeout(() => loadMoney().catch(() => 0), 50); }")
    pg.wait_for_timeout(1300)
    ok(pg.evaluate("[calData.year, calData.month, calY, calM]") == [2027, 1, 2027, 1], "«Деньги» посреди загрузки — календарь на своём месяце")
    pg.close()
    pg = page((ROOT / "ui/pad.html").as_uri() + "?skin=neusky&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []})), 640, 560)
    pg.evaluate(PASTE, ["#ed", PY]); pg.wait_for_timeout(200)
    st = pg.evaluate("[document.querySelectorAll('#ed pre').length, document.querySelectorAll('#ed h1').length, document.querySelector('#ed pre') && document.querySelector('#ed pre').textContent]")
    ok(st[0] == 1 and st[1] == 0 and st[2].strip() == PY, f"блокнот: код — блоком, решётки не стали заголовками: {st[:2]}")
    pg.evaluate("document.querySelector('#ed').innerHTML = '<p><br></p>'; 0")
    pg.evaluate("""([t, h]) => { const el = document.querySelector('#ed'); el.focus(); const dt = new DataTransfer(); dt.setData('text/plain', t); dt.setData('text/html', h);
        el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }""", [f"Установка\nСм. документацию\n\n{SH}\n\nГотово", f"<h2>Установка</h2><p>См. <a href='https://x.y/'>документацию</a></p><pre><code>{SH}</code></pre><p>Готово</p>"]); pg.wait_for_timeout(200)
    ok(pg.evaluate("[document.querySelectorAll('#ed h2').length, document.querySelectorAll('#ed a').length, document.querySelectorAll('#ed pre').length]") == [1, 1, 1], "статья из браузера — с заголовком, ссылкой и своим блоком кода")
    pg.evaluate("document.querySelector('#ed').innerHTML = '<p><br></p>'; 0"); pg.evaluate(PASTE, ["#ed", TEXT["заголовки"]]); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelectorAll('#ed h1').length") == 1 and pg.evaluate("document.querySelectorAll('#ed pre').length") == 0, "обычный Markdown — как раньше")
    pg.close()
    tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
    subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(www)], check=True, capture_output=True)
    pg = b.new_page(viewport={"width": 390, "height": 780}); pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    st = pg.evaluate("""(t) => { saveNotes([{ id: 'k1', title: 'Сервер', text: t, time: Date.now() }]); openNote('k1'); const q = (s) => [...document.querySelectorAll('#nt-read ' + s)];
        const n = q('.tk').length, ln = q('.tk').map(x => t.split('\\n')[+x.dataset.ln]); return { pre: q('pre').map(x => x.textContent), h: q(':is(h2, h3)').map(x => x.textContent), n, ln }; }""", MIX.split("\n", 1)[1])
    ok(len(st["pre"]) == 2 and st["pre"][1] == PY and st["h"] == ["Шаг 1"], f"телефон: код блоками: {st['h']}")
    ok(st["ln"] == ["- [ ] Включить https", "- [ ] Проверить"], f"телефон: галочки дел — у своих строк: {st['ln']}")
    pg.evaluate("openNote(''); 0"); pg.wait_for_timeout(400)
    ok(pg.evaluate(PASTE, ["#nt-text", SH]) is True and pg.input_value("#nt-text") == f"```bash\n{SH}\n```\n", "телефон: вставили код — блоком")
    b.close(); shutil.rmtree(tmp, ignore_errors=True)
ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
