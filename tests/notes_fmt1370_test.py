"""№1370 (07.12) и №1558 (22.12): «Заметки» студии правятся сразу оформленными — тем же листом, что блокнот Пульта
(ui/assets/sheet.js, 1.2.11), а не полем с разметкой. Проверяем в Chromium настоящими клавишами: панель (заголовки, жирный,
курсив, выделить цветом, списки, дела, «обычный текст», ↶ ↷), Markdown на лету, вложения не сбивают курсор, галочки дел
нажимаются при чтении, запертая — нет; открыть и сохранить — ничего не теряет (адреса, «1)», таблицы, отступы кода)."""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


SAME = ["[a.md](a.md) и [x](file:///c/x.doc) и [n](onenote:abc)", "![к](data:image/png;base64,AAAA)", "[кнопка](javascript:alert)", "1) раз\n2) два", "5 * 3 * 2 = 30",
        "- пункт\n  ```\n  def f():\n      return 1\n  ```", "1. a\n   - b\n   - c\n2. d", "- a\n  - b\n    - c", "> [!note] Внимание\n> текст", "[[Вики ссылка]]", "сноска[^1]\n\n[^1]: текст",
        "#### Четвёртый", "```js title=\"x\"\nlet a\n```", "***жирный курсив***", "https://ya.ru/a_b_c_d", "snake_case_name", "- [ ] дело\n  - [x] под", "| a | b |\n| :--- | ---: |\n| 1 | 2 |",
        "| a \\| b | c |\n| --- | --- |\n| 1<br>2 | 3 |", "[ссылка](https://x.y \"подпись\")", "%% комментарий %%", "<details><summary>x</summary>\nтекст\n</details>", "термин\\*не курсив\\*",
        "текст ==выделено== ~~зачёркнуто~~ `код`", "2024. Год был", "первая\n\n\u00a0\n\nвторая", "```python\ndef f():\n    return 1\n```"]
NOTE = "# Покупки\n\n- [ ] хлеб\n- [x] молоко\n\n```\n- [ ] не дело\n```\n\n1. раз\n   - вложенный\n\n#### Мелко\n\n- [ ] сыр\n\n![снимок](Вложения/Покупки/a.png)\n"
FAKE = """(() => { window.calls = []; window.LOCK = false; window.FAIL = false; const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
    core.call = async (c, a) => { calls.push([c, a]); if (c === "ws_read") return { text: (LOCK ? "---\\nlocked: true\\n---\\n" : "") + NOTE, mtime: 1766400000 };
      if (c === "ws_write" && FAIL) throw new Error("диск полон");
      if (c === "note_attach") return { kind: "file", name: a.name, line: "📎 [" + a.name + "](Вложения/Покупки/" + a.name + ")" };
      if (c === "note_file") return { url: "data:image/gif;base64,R0lGODlhAQABAAAAACw=" }; return []; }; }; ready(); })();""".replace("NOTE", json.dumps(NOTE, ensure_ascii=False))
BODY = "() => { NT.pull(); return NT.doc.body; }"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(FAKE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1000)
    pg.evaluate("document.querySelector('nav button[data-p=notes]').click()"); pg.wait_for_timeout(300)
    bad = pg.evaluate("L => L.map(t => { const d = document.createElement('div'); d.innerHTML = PadMD.md2html(t); return [t, PadMD.html2md(d).trim()]; }).filter(x => x[0] !== x[1])", SAME)
    ok(not bad, f"открыть и сохранить — без потерь ({len(SAME)} видов разметки): {bad[:2]}")

    def edit(text):
        pg.evaluate("t => { NT.edit = true; NT.doc.body = t; ntShow(); const e = document.querySelector('#nt-text'); e.focus(); const s = getSelection(); s.selectAllChildren(e); s.collapseToEnd(); }", text)

    def sel(n):
        for _ in range(n):
            pg.keyboard.press("Shift+ArrowLeft")

    def click(f):
        pg.click(f'#nt-view .nt-fmt [data-f="{f}"]')
    pg.evaluate("ntOpen('Заметки/Покупки.md')"); pg.wait_for_timeout(500)
    # чтение
    ok(pg.evaluate("[...document.querySelectorAll('.nt-body li li')].map(x => x.textContent)") == ["вложенный"] and pg.inner_text(".nt-body h4") == "Мелко", "чтение: вложенный список и подзаголовок 4-го уровня")
    ok(pg.evaluate("document.querySelectorAll('.nt-body li.tap').length") == 3, "галочки нажимаются при чтении — без «Изменить»")
    fonts = pg.evaluate("[...document.querySelectorAll('.nt-body :is(h1,h2,h3,h4), .nt-h')].map(x => getComputedStyle(x).fontFamily)")
    ok(fonts and not [x for x in fonts if "Unbounded" in x], "заголовки — шрифтом текста")
    n0 = len(pg.evaluate("calls.filter(c => c[0] === 'ws_write')"))
    ok(n0 == 0, "открыли — файл не тронут")

    def tap(k):
        bx = pg.locator(".nt-body li.task").nth(k).bounding_box(); pg.mouse.click(bx["x"] + 8, bx["y"] + 12); pg.wait_for_timeout(200)
    tap(2); w = pg.evaluate("calls.filter(c => c[0] === 'ws_write').map(c => c[1].text)")
    ok(len(w) == 1 and w[0] == NOTE.replace("- [ ] сыр", "- [x] сыр"), "отметили «сыр» — изменилась только его строка, код и остальное как было")
    pg.evaluate("FAIL = true"); tap(0)
    ok(pg.evaluate("[document.querySelector('.nt-body li.task').dataset.done, /\\[ \\] хлеб/.test(NT.doc.body)]") == ["0", True], "не записалось — галочка вернулась, а не соврала")
    pg.evaluate("FAIL = false; LOCK = true; ntOpen('Заметки/Покупки.md')"); pg.wait_for_timeout(300); k = len(pg.evaluate("calls.filter(c => c[0] === 'ws_write')")); tap(0)
    ok(len(pg.evaluate("calls.filter(c => c[0] === 'ws_write')")) == k, "запертая — галочку не меняет")
    pg.evaluate("LOCK = false; ntOpen('Заметки/Покупки.md')"); pg.wait_for_timeout(300)
    # панель
    edit("Купить хлеб"); sel(4); click("bold"); r1 = pg.evaluate(BODY); click("bold"); r2 = pg.evaluate(BODY)
    ok([r1, r2] == ["Купить **хлеб**", "Купить хлеб"], f"«Жирный» — и снять: {r1!r} → {r2!r}")
    edit("это важно"); sel(5); click("mark"); r1 = pg.evaluate(BODY); click("mark"); r2 = pg.evaluate(BODY)
    ok([r1, r2] == ["это ==важно==", "это важно"], f"«Выделить цветом» — и снять: {r1!r} → {r2!r}")
    edit("обычный"); pg.keyboard.type(" "); pg.keyboard.press("Control+b"); pg.keyboard.type("жирный"); pg.keyboard.press("Control+b"); pg.keyboard.type(" снова")
    ok(pg.evaluate(BODY) == "обычный **жирный** снова", f"Ctrl+B, набор, Ctrl+B — жирным только набранное между ними: {pg.evaluate(BODY)!r}")
    edit("слово"); sel(5); pg.evaluate("document.querySelector('#nt-text').dispatchEvent(new KeyboardEvent('keydown', { key: 'ш', code: 'KeyI', ctrlKey: true, bubbles: true, cancelable: true }))"); ok(pg.evaluate(BODY) == "*слово*", "Ctrl+I в русской раскладке — курсив")
    edit("пункт"); click("task"); r1 = pg.evaluate(BODY); click("h3"); r2 = pg.evaluate(BODY); click("clear"); r3 = pg.evaluate(BODY)
    ok([r1, r2, r3] == ["- [ ] пункт", "### пункт", "пункт"], f"дело → заголовок → обычный текст: {[r1, r2, r3]}")
    pg.keyboard.press("Control+z"); ok(pg.evaluate(BODY) == "### пункт", "Ctrl+Z — шаг назад"); click("redo"); ok(pg.evaluate(BODY) == "пункт", "↷ — шаг вперёд")
    edit(""); ok(pg.evaluate("getComputedStyle(document.querySelector('#nt-text'), '::before').content").startswith('"Текст заметки'), "пустая — с подсказкой")
    for line in ("## Список", "- хлеб", "сыр"):
        pg.keyboard.type(line); pg.keyboard.press("Enter")
    pg.keyboard.press("Enter"); pg.keyboard.type("[] позвонить")
    ok(pg.evaluate(BODY) == "## Список\n\n- хлеб\n- сыр\n- [ ] позвонить", f"Markdown на лету: {pg.evaluate(BODY)!r}")
    # вложение посреди набора: курсор и история на месте
    pg.set_input_files("#nt-file", {"name": "план.txt", "mimeType": "text/plain", "buffer": b"1"}); pg.wait_for_timeout(300); pg.evaluate("document.querySelector('#nt-text').focus()"); pg.keyboard.type(" маме")
    ok(pg.evaluate(BODY).endswith("- [ ] позвонить маме") and pg.locator("#nt-atts .nt-f").count() == 1, f"добавили файл — печатаем дальше с того же места: {pg.evaluate(BODY)[-24:]!r}")
    ok(pg.is_enabled('.nt-fmt [data-f="undo"]'), "и Ctrl+Z помнит всё, что было до файла")
    pg.click("#nt-atts .nt-f .nt-x"); pg.wait_for_timeout(900)
    ok(pg.locator("#nt-atts .nt-f").count() == 0 and "план.txt" not in pg.evaluate("calls.filter(c => c[0] === 'ws_write').pop()[1].text"), "убрали файл — и из заметки")
    edit("до после"); sel(5); pg.keyboard.press("ArrowLeft"); click("table")
    ok(pg.evaluate(BODY).startswith("до\n\n| Столбец |") and pg.evaluate(BODY).endswith("|\n\nпосле"), f"таблица посреди строки — строка делится, текст цел: {pg.evaluate(BODY)!r}")
    edit("| a | b |\n| --- | --- |\n| 1 | 2 |"); ok(pg.locator("#nt-text td").count() == 2, "таблица — таблицей, а не чертами")
    ok(pg.evaluate("[...document.querySelectorAll('#nt-view .nt-fmt button')].map(x => x.dataset.f)") == ["undo", "redo", "h1", "h2", "h3", "clear", "bold", "italic", "strike", "mark", "ul", "ol", "task", "quote", "code", "link", "table"], "кнопки панели")
    nj, pj = [(ROOT / f).read_text(encoding="utf-8") for f in ("ui/studio/notes.js", "ui/pad.js")]
    ok("DewiarSheet.make(" in nj and "DewiarSheet.make(" in pj and "<textarea" not in nj and "function preUnwrap" not in pj, "редактор один — на «Заметки» и блокнот")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
