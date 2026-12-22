"""1.2.11, независимая проверка: правка заметки листом не портит и не теряет чужой текст. Нетронутые блоки возвращаются в файл
байт в байт (PadMD.load, data-k), код — кодом в любом ограждении, переводы строк в нём целы; «__», «==», «~~» и [[…]] внутри
слов — не оформление; галочка меняет одну строку того файла, что лежит сейчас; не записалось — правка не пропадает; ссылка из
заметки не уводит окно студии; большая заметка и старая кодировка — только чтение; вставка из Google Документов — абзацами."""
import os, random, re, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


OBS = """---
tags: [код, сервер]
source: Obsidian
---
# Сервер
Сразу текст под заголовком  
вторая строка с двумя пробелами в конце


Две пустые строки выше. `код` и my__init__file, x == 5 и y == 6, a ~~ b ~~ c, C:\\my__dir__x

1. Поставить

   ```python
   def __init__(self):
       if a == b and c == d:
           return "* не список"


   def next(): pass
   ```
2. Настроить:
   ```yaml
   services:
     - web
     - db
   ```
* звёздочкой
* второй
    * вложенный с отступом 4

~~~bash
# комментарий
* a
~~~

|a|b|
|-|-|
|1|2|

    def __init__(self):   # отступом
        pass

> [!note] Внимание
> [[план__2026__итог|План]] и ![[схема__v2__x.png]]

=== a ===
0. ноль
![снимок](Вложения/Сервер/a.png)

- [ ] раз
- [x] два

Конец.

📎 [файл.zip](Вложения/Сервер/файл.zip)
"""
CORE = """(() => { window.calls = []; window.FILES = {}; window.FAIL = false; window.SLOW = 0; const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
    core.call = async (c, a) => { calls.push([c, a]); if (SLOW) await new Promise(r => setTimeout(r, SLOW));
      if (c === "ws_read") { const f = FILES[a.path]; if (f == null) throw new Error("файла нет"); return Object.assign({ text: f, mtime: 1766400000 }, (window.FLAGS || {})[a.path]); }
      if (c === "ws_write") { if (FAIL) throw new Error("диск полон"); FILES[a.path] = a.text; return {}; }
      if (c === "note_meta") { FILES[a.path] = FILES[a.path].replace(/^/, "---\\ncolor: " + (a.patch.color || "") + "\\n---\\n"); return {}; }
      if (c === "ws_rename") { const to = "Заметки/" + a.title + ".md"; FILES[to] = FILES[a.path]; delete FILES[a.path]; return { path: to }; }
      if (c === "notes_list") return Object.keys(FILES).map(p => ({ path: p, title: p.split("/").pop().replace(".md", ""), folder: p.split("/").slice(1, -1).join("/"), mtime: 1, snippet: "", tags: [] }));
      if (c === "note_attach") return { kind: "file", name: a.name, line: "📎 [" + a.name + "](Вложения/x/" + a.name + ")" };
      return []; }; }; ready(); })();
window.opened = []; window.pywebview = { api: new Proxy({}, { get: (t, k) => k === "open_url" ? (u) => { opened.push(u); return Promise.resolve(true); } : () => Promise.resolve(null) }) };"""
A, B = "Заметки/Сервер.md", "Заметки/Другая.md"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(CORE)
    url = (ROOT / "ui/settings.html").as_uri() + "?port=1"; pg.goto(url); pg.wait_for_timeout(1000)
    pg.evaluate("document.querySelector('nav button[data-p=notes]').click()"); pg.wait_for_timeout(300)

    def put(text, path=A, edit=True):
        pg.evaluate("async ([p, t, e]) => { NT.saveT = 0; FAIL = false; FILES[p] = t; await ntOpen(p, e); }", [path, text, edit]); pg.wait_for_timeout(120)

    def file(path=A):
        return pg.evaluate("p => FILES[p]", path)

    def caret(sel, end=False):
        pg.evaluate("([q, e]) => { const x = document.querySelector(q); document.querySelector('#nt-text').focus(); const r = document.createRange(); r.selectNodeContents(x); r.collapse(!e); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }", [sel, end])

    def save():
        pg.evaluate("ntFlush()"); pg.wait_for_timeout(120)
    # 1. одна буква в чужой заметке — меняется одна строка
    put(OBS); pg.evaluate("ntDirty()"); save()
    ok(file() == OBS, "открыли на правку и записали без изменений — байт в байт")
    put(OBS); caret("#nt-text > p:last-of-type", True); pg.keyboard.type("!"); save()
    d = [(x, y) for x, y in zip(OBS.split("\n"), file().split("\n")) if x != y]
    ok(d == [("Конец.", "Конец.!")] and len(OBS.split("\n")) == len(file().split("\n")), f"дописали знак в конце — изменилась только эта строка: {d[:3]}")
    put(OBS); caret("#nt-text ol li", True); pg.keyboard.type(" ещё"); save()
    f = file(); ok("def __init__(self):\n       if a == b and c == d:" in f and "  - web\n" in f and "my__init__file, x == 5 и y == 6, a ~~ b ~~ c, C:\\my__dir__x" in f and "~~~bash\n# комментарий\n* a\n~~~" in f and "    * вложенный с отступом 4" in f,
                    "правили пункт списка — код рядом и остальная заметка целы")
    put(OBS)
    ok(pg.locator("#nt-text img").count() == 1 and pg.locator("#nt-atts .nt-f").count() == 1 and pg.locator("#nt-text pre").count() == 4 and pg.locator("#nt-text table").count() == 1, "фото — на своём месте в тексте, файл из конца — под текстом; код в пунктах и «~~~» — блоком, таблица «|-|-|» — таблицей")
    # 2. код: Enter, вставка, кнопка
    put("# С\n\nначало\n"); caret("#nt-text p", True); pg.keyboard.press("Enter"); pg.keyboard.type("```"); pg.keyboard.press("Enter")
    for x in ("import os", "print(1)", "print(2)"):
        pg.keyboard.type(x); pg.keyboard.press("Enter") if x != "print(2)" else None
    save(); ok("```\nimport os\nprint(1)\nprint(2)\n```" in file() and "\u200b" not in file(), f"набрали код строками — строки целы: {file()[-60:]!r}")
    put("# С\n\n```python\nx = 1\n```\n"); caret("#nt-text code", True)
    pg.evaluate("""t => { const dt = new DataTransfer(); dt.setData('text/plain', t); document.querySelector('#nt-text').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }""", "\ndef f():\n    return 1\n\n\nf()"); save()
    ok("```python\nx = 1\ndef f():\n    return 1\n\n\nf()\n```" in file(), f"вставка в блок — с переводами строк и двумя пустыми: {file()!r}")
    put("# С\n\nраз\n\nдва\n\nтри\n"); pg.evaluate("getSelection().selectAllChildren(document.querySelector('#nt-text'))"); pg.click('.nt-fmt [data-f="code"]'); save()
    ok(re.search(r"```\nраз\n+два\n+три\n```", file()), f"«Код» на трёх строках — три строки: {file()!r}")
    # 3. вставка из Google Документов; несколько строк — делами и заголовками; таблица вместо выделенного
    put("# С\n\nx\n"); caret("#nt-text p", True)
    pg.evaluate("""() => { const dt = new DataTransfer(); dt.setData('text/html', '<meta charset="utf-8"><b style="font-weight:normal;" id="docs-internal-guid-1"><p dir="ltr"><span>Первый абзац</span></p><p dir="ltr"><span>Второй</span></p><ul><li><p>пункт</p></li></ul></b>'); dt.setData('text/plain', 'Первый абзац\\nВторой\\nпункт'); document.querySelector('#nt-text').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }"""); save()
    ok("Первый абзац\n\nВторой\n\n- пункт" in file() and "**" not in file(), f"из Google Документов — абзацами и без сплошного жирного: {file()!r}")
    three = "# С\n\nодин\n\nдва\n\nтри\n"
    for key, want in (("task", "- [ ] один\n- [ ] два\n- [ ] три"), ("h2", "## один\n\n## два\n\n## три")):
        put(three); pg.evaluate("getSelection().selectAllChildren(document.querySelector('#nt-text'))"); pg.click(f'.nt-fmt [data-f="{key}"]'); save(); ok(want in file(), f"«{key}» на трёх строках — всем трём: {file()!r}")
    put("# С\n\nодин два\n\nтри четыре\n")
    pg.evaluate("""() => { const [x, y] = document.querySelectorAll('#nt-text p'); document.querySelector('#nt-text').focus(); getSelection().setBaseAndExtent(x.firstChild, 5, y.firstChild, 3); }"""); pg.click('.nt-fmt [data-f="table"]'); save()
    f = file(); ok(f.index("один") < f.index("| Столбец") < f.index("четыре"), f"таблица вместо выделенного через две строки — между остатками: {f!r}")
    # 4. галочка
    put(OBS, edit=False); pg.locator(".nt-body li.task").first.scroll_into_view_if_needed()
    li = pg.locator(".nt-body li.task").first.bounding_box(); pg.evaluate("FILES['Заметки/Сервер.md'] = FILES['Заметки/Сервер.md'].replace('Конец.', 'Конец.\\nДописано в Obsidian')")
    pg.mouse.click(li["x"] + 8, li["y"] + 12); pg.wait_for_timeout(300)
    ok(file() == OBS.replace("- [ ] раз", "- [x] раз").replace("Конец.", "Конец.\nДописано в Obsidian"), "галочка — одна строка в нынешнем файле, дописанное снаружи цело")
    ok("Дописано в Obsidian" in pg.inner_text(".nt-body"), "и дописанное сразу видно")
    put("- [ ] раз\n- [ ] раз\n", edit=False); li = pg.locator(".nt-body li.task").nth(1).bounding_box(); pg.mouse.dblclick(li["x"] + 8, li["y"] + 12); pg.mouse.click(li["x"] + 8, li["y"] + 12); pg.wait_for_timeout(400)
    ok(file() == "- [ ] раз\n- [x] раз\n", f"одинаковые дела и быстрые щелчки — верная строка, без лишнего заголовка: {file()!r}")
    pg.evaluate("window.FLAGS = { 'Заметки/Сервер.md': { truncated: true } }"); put("- [ ] раз\n", edit=False); li = pg.locator(".nt-body li.task").first.bounding_box(); pg.mouse.click(li["x"] + 8, li["y"] + 12); pg.click("#nt-edit"); pg.wait_for_timeout(250)
    ok(file() == "- [ ] раз\n" and pg.locator("#nt-text").count() == 0, "большая (обрезанная) заметка — только чтение"); pg.evaluate("window.FLAGS = {}")
    # 5. ссылки
    put("# С\n\n[файл](Другая.md)\n\n[w](www.ya.ru) [абс](/etc/hosts) [чужой](//evil.com/x) [якорь](#x) [почта](mailto:a@b.c) [сайт](https://ya.ru)\n\n[[Другая|та самая]]\n", edit=False); pg.evaluate("FILES['Заметки/Другая.md'] = '# Другая\\n\\nтекст\\n'; ntLoad()"); pg.wait_for_timeout(200)
    here = pg.url
    for i in range(1, 7):
        pg.locator(".nt-body p").nth(1).locator("a").nth(i - 1).click(); pg.wait_for_timeout(60)
    ok(pg.url == here and pg.evaluate("opened") == ["https://www.ya.ru", "mailto:a@b.c", "https://ya.ru"], f"ссылки не уводят окно студии: {pg.evaluate('opened')}")
    ok(pg.inner_text(".nt-body p >> nth=2") == "та самая", "[[Заметка|имя]] — именем"); pg.click(".nt-body a[data-wl]"); pg.wait_for_timeout(200)
    ok(pg.evaluate("NT.cur") == B, "и открывает заметку")
    # 6. не записалось — правка не пропадает
    put("# С\n\nтекст\n"); caret("#nt-text p", True); pg.evaluate("FAIL = true"); pg.keyboard.type(" важный"); pg.wait_for_timeout(900)
    ok("Не сохранилось" in pg.inner_text("#nt-res"), "не записалось — видно у «Готово»")
    pg.evaluate("window.ask = async (t) => { window.asked = t; return false; }; ntOpen('Заметки/Другая.md')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[NT.cur, /диск полон/.test(asked)]") == [A, True] and "важный" in pg.inner_text("#nt-text"), "переход к другой — спросит, правка на месте")
    pg.evaluate("FAIL = false; ntOpen('Заметки/Другая.md')"); pg.wait_for_timeout(200); ok("текст важный" in file() and pg.evaluate("NT.cur") == B, "диск освободился — записано, и переход")
    put("# С\n\nтекст\n"); caret("#nt-text p", True); pg.keyboard.type(" раз"); pg.click("#nt-side [data-f='']"); pg.wait_for_timeout(300); ok("текст раз" in file(), "сразу щёлкнули раздел — набранное записано")
    # 7. медленное ядро: цвет и набор одновременно; файл — в свою заметку
    put("# С\n\nтекст\n"); caret("#nt-text p", True); pg.evaluate("SLOW = 200; ntMetaSet({ color: 'RED' })"); pg.keyboard.type(" дописал", delay=30); pg.wait_for_timeout(1700); pg.evaluate("SLOW = 0")
    ok("color: RED" in file() and "текст дописал" in file(), f"цвет и набор разом — оба на месте: {file()!r}")
    put("# С\n\nтекст\n"); pg.evaluate("SLOW = 150; ntAdd([new File(['1'], 'план.txt')]); setTimeout(() => ntOpen('Заметки/Другая.md'), 40); 0"); pg.wait_for_timeout(1300); pg.evaluate("SLOW = 0")
    ok("план.txt" in file() and "план.txt" not in file(B), "файл лёг в свою заметку, хотя открыли другую")
    put("# Сервер\n\nтекст А\n"); pg.evaluate("FILES['Заметки/Другая.md'] = '# Другая\\n\\nтекст Б\\n'"); caret("#nt-text p", True); pg.keyboard.type(" XYZ")
    pg.evaluate("SLOW = 250; document.querySelector('#nt-title').value = 'Новая'; document.querySelector('#nt-title').onchange(); ntOpen('Заметки/Другая.md')"); pg.wait_for_timeout(2500); pg.evaluate("SLOW = 0")
    ok("текст А XYZ" in (file("Заметки/Новая.md") or "") and "# Новая" in file("Заметки/Новая.md") and file(B) == "# Другая\n\nтекст Б\n" and pg.evaluate("NT.cur") == B, f"переименовали и сразу открыли другую — каждая со своим текстом: {file('Заметки/Новая.md')!r}")
    put("# С\n\nтекст\n"); pg.evaluate("SLOW = 200; ntAdd([new File(['1'], 'p.txt')]); setTimeout(async () => { await ntOpen('Заметки/Другая.md'); await ntOpen('Заметки/Сервер.md', true); SLOW = 0; }, 30); 0"); pg.wait_for_timeout(1800)
    caret("#nt-text p", True); pg.keyboard.type(" ещё"); save(); ok("p.txt" in file() and "текст ещё" in file(), f"ушли и вернулись, пока файл грузился, — и файл, и набранное на месте: {file()!r}")
    put("# С\n\n```\nкод без конца\n"); ok((pg.evaluate("ntDirty()"), save(), file())[2] == "# С\n\n```\nкод без конца\n", "незакрытый код без правок — как был")
    pg.evaluate("() => { const e = document.querySelector('#nt-text'), p = document.createElement('p'); p.textContent = 'после'; e.append(p); ntDirty(); }"); save(); ok("код без конца\n```\n" in file() and file().rstrip().endswith("после"), f"дописали под ним — блок закрыт, текст не стал кодом: {file()!r}")
    put("- [ ] раз\n- [ ] дело  \n", edit=False); li = pg.locator(".nt-body li.task").nth(1).bounding_box(); pg.mouse.click(li["x"] + 8, li["y"] + 12); pg.wait_for_timeout(250); ok(file() == "- [ ] раз\n- [x] дело  \n", f"последнее дело с пробелами в конце — отмечается: {file()!r}")
    put("# С\n\n1. один\n2. два\n3. три\n"); pg.evaluate("() => { const l = document.querySelectorAll('#nt-text li'); document.querySelector('#nt-text').focus(); getSelection().setBaseAndExtent(l[0].firstChild, 0, l[1].firstChild, 3); }"); pg.click('.nt-fmt [data-f="h2"]'); save()
    ok("## один\n\n## два\n\n1. три" in file(), f"заголовок на двух пунктах списка — два заголовка, третий пункт цел: {file()!r}")
    # случайные сочетания разметки: открыть и записать — то же самое; правка одного абзаца не теряет слов вокруг
    random.seed(5); P = ["# Тема", "текст", "- a", "  - b", "    - c", "1. x", "2) y", "* z", "+ q", "```py", "```", "~~~", "> цит", "> - [ ] д", "- [ ] дело", "   ```js", "   ```", "", "", "", "\u00a0", "|a|b|", "|-|-|", "|1|2|",
        "---", "    отступ", "x == 5 и y == 6", "**ж *к* ж**", "__a__ и b__c__d", "![a](b.png)", "![a](b.png) ![c](d.png)", "📎 [f](Вложения/f)", "[a](a.md)", "https://a.b/c", "import os", "x = 1; y = 2", "sudo apt install x", "конец  ", "<b>x</b>",
        "0. ноль", "***", "`код`", "\tтаб", "- ", "-", "#", "```js {1,3}", "$ git clone https://a.b", "[[a|b]]", "==m==", "🙂"]
    docs = ["\n".join(random.choice(P) for _ in range(random.randint(1, 14))) for _ in range(4000)] + [x.read_text(encoding="utf-8") for x in ROOT.glob("*.md")]
    r = pg.evaluate("""D => { const bad = []; let lost = 0; const strip = (t) => t.replace(/^(?:\\u00a0?[ \\t]*\\n)+/, "").replace(/[\\s\\u00a0]+$/, ""), W = /[\\p{L}\\p{N}]+/gu;
      for (const t of D) { const e = document.createElement("div"); e.innerHTML = PadMD.load(t, DewiarRich.code.ranges(t)); if (strip(PadMD.html2md(e)) !== strip(t)) bad.push(t);
        const m = e.children[e.children.length >> 1]; if (m && /^(P|H\\d)$/.test(m.tagName)) { m.append("ЯЯ"); if ((PadMD.html2md(e).match(W) || []).length < (t.match(W) || []).length) lost++; } }
      return [bad.length, lost, bad.slice(0, 2)]; }""", docs)
    ok(r[:2] == [0, 0], f"{len(docs)} заметок с любой разметкой — байт в байт, слова вокруг правки целы: {r}")
    pg.close()
    # 8. английский интерфейс не переводит текст заметки и запертой вкладки
    pad = (ROOT / "ui/pad.html").read_text(encoding="utf-8"); nj = (ROOT / "ui/studio/notes.js").read_text(encoding="utf-8")
    ok('id="ed" translate="no"' in pad and nj.count('translate="no"') == 2, "переводчик страниц не трогает текст заметки и блокнота")
    b.close()
# ядро: переводы строк Windows и старая кодировка
os.environ["DEWIAR_CONFIG_DIR"] = tempfile.mkdtemp(); os.environ["DEWIAR_STATE_DIR"] = tempfile.mkdtemp()
import workspace  # noqa: E402
w = workspace.Workspace.__new__(workspace.Workspace); d = Path(tempfile.mkdtemp()); w.safe = lambda rel: d / rel
(d / "a.md").write_bytes("# А\r\n\r\n- [ ] раз\r\n".encode()); w.write("a.md", w.read("a.md")["text"].replace("[ ]", "[x]"))
ok((d / "a.md").read_bytes() == "# А\r\n\r\n- [x] раз\r\n".encode(), "переводы строк Windows — какими были")
(d / "b.md").write_bytes("Привет".encode("cp1251")); (d / "c.md").write_text("Привет", encoding="utf-8")
ok([w.read("b.md")["lossy"], w.read("c.md")["lossy"]] == [True, False], "старая кодировка — помечена, обычная — нет")
(w.safe("Заметки")).mkdir(exist_ok=True); w.notes = lambda limit=0: []
(d / "Заметки/w.md").write_bytes("# А\r\n\r\nтекст\r\n".encode()); w.note_meta("Заметки/w.md", {"pinned": True}); raw = (d / "Заметки/w.md").read_bytes()
ok(raw.count(b"\r\n") == raw.count(b"\n") and "текст".encode() in raw, "«Закрепить» — переводы строк Windows целы")
(d / "Заметки/k.md").write_bytes("Привет".encode("cp1251"))
try:
    w.note_meta("Заметки/k.md", {"pinned": True}); ok(False, "старая кодировка — шапку не пишем")
except workspace.WorkspaceError as e:
    ok((d / "Заметки/k.md").read_bytes() == "Привет".encode("cp1251"), f"старая кодировка — шапку не пишем, буквы целы: {e}")
ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
