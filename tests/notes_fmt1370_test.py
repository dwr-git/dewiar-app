"""№1370 (07.12, компьютер 1.1.49): «в тексте заметки — выделить, курсив, подчеркнуть, зачеркнуть; размер от текста до
заголовка; чек-боксы, цифры по порядку, пункты списка». Студия → «Заметки» → правка: панель оформления над полем (как у
блокнота) ставит Markdown вокруг выделенного или в начале строк — повторное нажатие снимает; Ctrl+B / Ctrl+I; просмотр
показывает оформленным (==выделенное== — цветом, как в блокноте)."""
import os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


FAKE = """(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async () => { throw new Error("нет"); }; }; ready(); })();"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(FAKE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1000)
    R = pg.evaluate("""() => {
      const box = document.createElement('div'); box.id = 'nt-view'; box.innerHTML = NT_FMT_HTML + '<textarea id="tt"></textarea>'; document.body.appendChild(box);
      const t = document.getElementById('tt'); ntFmtBind(t);
      const sel = (a, z) => { t.selectionStart = a; t.selectionEnd = z; };
      const click = (f) => document.querySelector('#nt-view .nt-fmt [data-f="' + f + '"]').click();
      const out = {};
      t.value = 'Купить хлеб'; sel(7, 11); click('b'); out.b = t.value; click('b'); out.b2 = t.value;
      t.value = 'важно'; sel(0, 5); click('mark'); out.mark = t.value;
      t.value = 'хлеб\\nмолоко\\nсыр'; sel(0, t.value.length); click('task'); out.task = t.value; click('task'); out.task2 = t.value;
      t.value = 'раз\\nдва\\nтри'; sel(0, t.value.length); click('ol'); out.ol = t.value;
      t.value = '- [ ] пункт'; sel(3, 3); click('h2'); out.h2 = t.value; click('p'); out.p = t.value;
      t.value = 'слово'; sel(0, 5); t.dispatchEvent(new KeyboardEvent('keydown', { key: 'i', ctrlKey: true, bubbles: true })); out.ci = t.value;
      out.btns = [...document.querySelectorAll('#nt-view .nt-fmt button')].map(b => b.dataset.f);
      out.html = ntRender('## Дела\\n\\n**жирный**, _курсив_, ~~старое~~, ==важное==\\n\\n- [ ] хлеб\\n\\n1. раз');
      return out; }""")
    ok(R["b"] == "Купить **хлеб**" and R["b2"] == "Купить хлеб", f"«Жирный» — вокруг выделенного, второе нажатие снимает: {R['b']!r} → {R['b2']!r}")
    ok(R["mark"] == "==важно==", f"«Выделить цветом»: {R['mark']!r}")
    ok(R["task"] == "- [ ] хлеб\n- [ ] молоко\n- [ ] сыр" and R["task2"] == "хлеб\nмолоко\nсыр", f"дела с галочками — каждой строке, и снять: {R['task']!r}")
    ok(R["ol"] == "1. раз\n2. два\n3. три", f"нумерация по порядку: {R['ol']!r}")
    ok(R["h2"] == "## пункт" and R["p"] == "пункт", f"размер: заголовок вместо пункта, «Обычный текст» — снова текст: {R['h2']!r} {R['p']!r}")
    ok(R["ci"] == "_слово_", f"Ctrl+I — курсив: {R['ci']!r}")
    ok(R["btns"] == ["h1", "h2", "h3", "p", "b", "i", "s", "mark", "ul", "ol", "task", "quote", "code"], f"кнопки панели: {R['btns']}")
    h = R["html"]
    ok("<h2" in h and "<b>жирный</b>" in h and "<em>курсив</em>" in h and "<s>старое</s>" in h and "<mark>важное</mark>" in h
       and 'type="checkbox"' in h and "<ol" in h, "просмотр — оформленным: заголовок, жирный, курсив, зачёркнутый, выделенный, дела, нумерация")
    nj = (ROOT / "ui/studio/notes.js").read_text(encoding="utf-8")
    ok("${NT_FMT_HTML}" in nj and "ntFmtBind(t);" in nj, "панель — в правке заметки, над полем")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
