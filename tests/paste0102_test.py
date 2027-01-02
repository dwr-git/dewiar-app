"""Вставка в блокноте (владелец 02.01.2027, Ubuntu: «Перестал вставляться текст сочетанием Ctrl+V в пульте-редакторе… а сейчас вот сработало»).
Найдено в настоящем WebKitGTK: 1) курсор не в листе (нажали кнопку, вернулись из другого окна) — вставка молча пропадала; 2) одна русская раскладка —
движок окна Ctrl+М за вставку не считает, как и копирование, вырезание, «выделить всё»; 3) буфер отдал пустоту — говорили «нет картинки», не спросив текст у окна.
Здесь — те же случаи в браузере; вживую, в движке окна, — tools/gtk_paste.py (нужны gir1.2-webkit2-4.1, xvfb, xdotool, xclip)."""
import json, os, re, sys, urllib.parse as up   # noqa: E401
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "tests/scene1130_test.py").read_text(encoding="utf-8"); i = src.index('CORE = """') + 10; CORE = src[i:src.index('"""', i)]
API = """window.CLIP = ""; window.asked = []; window.pywebview = { api: new Proxy({}, { get: (t, k) => () => { asked.push(k); return Promise.resolve(k === "clip_read" ? CLIP : k === "clipboard_image" ? "" : true); } }) };
window.press = (code, key) => (document.activeElement || document.body).dispatchEvent(new KeyboardEvent("keydown", { code, key, ctrlKey: true, bubbles: true, cancelable: true }));
window.trusted = false;                                // событие самой страницы — не от движка: для «движок справился сам» помечаем
const add = EventTarget.prototype.addEventListener; document.addEventListener = function (n, f, o) { return add.call(this, n, n === "paste" && o === true ? (e) => f(trusted ? { isTrusted: true } : e) : f, o); };
window.paste = (t, el) => { const d = new DataTransfer(); if (t) d.setData("text/plain", t); (el || document.activeElement || document.body).dispatchEvent(new ClipboardEvent("paste", { clipboardData: d, bubbles: true, cancelable: true })); };
window.put = (html, n, at) => { const e = document.getElementById("ed"); e.innerHTML = html; e.focus(); getSelection().collapse(e.children[n].firstChild || e.children[n], at); };"""
WK = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(user_agent=WK, viewport={"width": 900, "height": 640}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script(API); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=brand&cfg=" + up.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))); pg.wait_for_timeout(1200)
    text = lambda: pg.inner_text("#ed").strip()   # noqa: E731
    pg.evaluate("put('<p>первая строка</p><p>вторая</p>', 0, 6)"); pg.wait_for_timeout(60)
    pg.evaluate("document.querySelector('button').focus(); paste(' ВСТАВКА')")
    ok("первая ВСТАВКА строка" in text(), f"нажата кнопка — вставка туда, где был курсор: {text()[:60]!r}")
    pg.evaluate("put('<p>раз</p>', 0, 3)"); pg.wait_for_timeout(60); pg.evaluate("document.activeElement.blur(); getSelection().removeAllRanges(); paste(' два')")
    ok(text() == "раз два", f"курсора нет нигде — тоже в лист: {text()!r}")
    pg.evaluate("put('<p>тут</p>', 0, 3); const q = document.createElement('input'); q.id = 'q1'; document.body.append(q); q.focus(); paste('чужое')")
    ok(text() == "тут", "пишут в другом поле — лист не трогаем")
    pg.evaluate("document.getElementById('ed').contentEditable = 'false'; document.activeElement.blur(); paste('запертое')"); ok(text() == "тут", "вкладка заперта — не вставляем")
    pg.evaluate("document.getElementById('ed').contentEditable = 'true'; put('<p>а</p>', 0, 1); CLIP = ' б'; paste('')"); pg.wait_for_timeout(200)
    ok(text() == "а б", f"буфер отдал странице пустоту — текст берём у окна: {text()!r}")
    pg.evaluate("put('<p>в</p>', 0, 1); CLIP = ' г'; press('KeyV', 'м')"); pg.wait_for_timeout(300); ok(text() == "в г", f"русская раскладка, событие не пришло — вставляем сами: {text()!r}")
    pg.evaluate("put('<p>в</p>', 0, 1); press('KeyV', 'м'); trusted = true; paste(' д'); trusted = false"); pg.wait_for_timeout(300); ok(text() == "в д", f"событие пришло — второй раз не вставляем: {text()!r}")
    pg.evaluate("put('<p>е</p>', 0, 1); CLIP = 'ж'; for (let i = 0; i < 3; i++) press('KeyV', 'м')"); pg.wait_for_timeout(400); ok(text() == "ежжж", f"три нажатия подряд — три вставки: {text()!r}")
    pg.evaluate("put('<p>з</p>', 0, 1)"); pg.wait_for_timeout(60); pg.evaluate("(() => { const d = document.createElement('div'); d.className = 'dwq'; d.innerHTML = '<button>Удалить</button>'; document.body.append(d); d.firstChild.focus(); paste('под вопросом'); d.remove(); })()")
    ok(text() == "з", "открыт вопрос — под ним лист не меняем")
    pg.evaluate("put('<p>старое</p>', 0, 2)"); pg.wait_for_timeout(60); pg.evaluate("document.getElementById('ed').innerHTML = '<h1>Заголовок</h1><p>текст</p>'"); pg.wait_for_timeout(60)
    pg.evaluate("document.querySelector('button').focus(); paste(' КОНЕЦ')"); ok(text().endswith("КОНЕЦ") and text().startswith("Заголовок"), f"лист перечитан — вставка в конец: {text()!r}")
    pg.evaluate("document.getElementById('q1').value = ''; document.getElementById('q1').focus(); CLIP = 'поле'; press('KeyV', 'м')"); pg.wait_for_timeout(300)
    ok(pg.input_value("#q1") == "поле", "и в обычном поле ввода")
    pg.evaluate("press('KeyA', 'ф')"); ok(pg.evaluate("document.activeElement.selectionEnd") == 4, "Ctrl+Ф — выделить всё")
    n = pg.evaluate("asked.length = 0, press('KeyV', 'v'), new Promise(r => setTimeout(() => r(asked.length), 250))"); ok(n == 0, "латинская раскладка — движок справляется сам, не вмешиваемся")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()
print("\nИТОГ:", "провалов: " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
