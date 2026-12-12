"""12.12, владелец (Пульт — «редактор, которым пользуюсь постоянно»):
1. «Вставил изображение, захотел просмотреть в полный экран — никак; пытался скачать — тоже никак, есть только кнопка
   удаления»: двойной щелчок, «⤢» рядом с «×» и правая кнопка → «Открыть крупно» / «Скачать…» / «Убрать картинку»;
   в крупном просмотре — «Скачать» (окно «Сохранить как», Api.save_file_b64 с именем файла вложения).
2. «На Mac скопировал текст, хотел вставить — в правой клавише нет вставки, там только ИИ-функции»: первая строка меню —
   «Вырезать / Копировать / Вставить» (без выделения — «Вставить / Выделить всё»); буфер читает окно (Api.clip_read:
   Windows, Linux — GTK, Mac — NSPasteboard), дальше — тот же путь, что Ctrl+V (Markdown — в наш вид).
3. «Темы скучноватые… чтобы разные элементы и вложенность раскрашивались органично в разнообразные цвета»: схема
   «Витраж» (заняла место «Монокая», что повторял «Редактор»; старая настройка monokai → vivid)."""
import ast, json, re, sys, urllib.parse, base64, os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- окно читает буфер на всех системах
src = (ROOT / "ui/macui.py").read_text(encoding="utf-8")
mac = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ClassDef) and n.name == "MacWindows")
ok(any(isinstance(f, ast.FunctionDef) and f.name == "clip_read" for f in mac.body) and "NSPasteboardTypeString" in src,
   "Mac: свой clip_read (NSPasteboard) — WKWebView без жеста буфер странице не отдаёт")
app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
body = app[app.index("    def clip_read(self):"):app.index("    def clip_text(self, text):")]
ok("wait_for_text" in body and "if not WIN:\n            return None" not in body, "Linux: clip_read читает буфер GTK, а не отдаёт None")

PNG = base64.b64encode((ROOT / "android/res/mipmap-xxxhdpi/ic_launcher.png").read_bytes() if (ROOT / "android/res/mipmap-xxxhdpi/ic_launcher.png").exists()
                       else bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0000003010100c9fe92ef0000000049454e44ae426082")).decode()
MD = "# План\n\n- **Как это:** пункт\n  - вложенный\n\nТекст абзаца для вставки.\n\n![](Вложения/Скриншот%20экрана.png)\n"
PAD_CORE = r"""(() => { window.calls = []; const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async (c, a) => { calls.push([c, a]); if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
    if (c === "pad_file") return { url: "data:image/png;base64,PNGB64" };
    if (c === "pad_read") return { name: a.name, text: MDTEXT, mtime: 1 }; return {}; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "vision", pad_colors: "monokai" } }, status: { state: "idle" } }), 150); }; ready(); })();""".replace("MDTEXT", json.dumps(MD)).replace("PNGB64", PNG)
FAKE = """window.pywebview = { api: { clip_read: () => Promise.resolve('**жирное** из буфера'),
  save_file_b64: (b, n) => { window.saved = [b, n]; return Promise.resolve('/home/me/' + n); },
  pad_full: (on) => { (window.fulls = window.fulls || []).push(on); return Promise.resolve(on); },
  scene_pic: (src, name) => { window.scenePic = [src, name]; return Promise.resolve(true); } } };"""

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 760, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script(FAKE); pg.add_init_script(PAD_CORE)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=vision&cfg=" + urllib.parse.quote(json.dumps({"side": "right", "gap": 14, "clips": []})))
    pg.wait_for_timeout(2500)
    # ---------- 3) «Витраж»
    ok(pg.evaluate("document.querySelector('#ed').dataset.cs") == "vivid", "старая настройка «Монокай» открывается «Витражом»")
    names = pg.evaluate("[...document.querySelectorAll('#cs button[data-cs]')].map(b => b.dataset.cs)")
    ok("vivid" in names and "monokai" not in names and len(names) == 9, f"в палитре «Витраж» вместо «Монокая», схем столько же: {names}")
    c = pg.evaluate("""(() => { const g = (s) => getComputedStyle(document.querySelector(s)); const m = (s) => getComputedStyle(document.querySelector(s), '::marker').color;
      return { h1: g('#ed h1').color, b1: g('#ed ul li strong').color, mk1: m('#ed ul > li'), mk2: m('#ed li li') }; })()""")
    ok(len({c["h1"], c["b1"]}) == 2 and c["mk1"] != c["mk2"], f"заголовок, жирное в пункте и маркеры по глубине — разных цветов: {c}")
    # ---------- 2) «Вставить» в меню правой кнопки
    p0 = pg.locator("#ed p").first; bb = p0.bounding_box()
    pg.mouse.click(bb["x"] + bb["width"] - 4, bb["y"] + 8); pg.mouse.click(bb["x"] + bb["width"] - 4, bb["y"] + 8, button="right"); pg.wait_for_timeout(150)
    acts = pg.evaluate("[...document.querySelectorAll('#aim .aiclip [data-act]')].map(b => b.dataset.act)")
    ok(acts == ["paste", "all"], f"без выделения первой строкой — «Вставить» и «Выделить всё»: {acts}")
    pg.click("#aim [data-act='paste']"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[...document.querySelectorAll('#ed strong')].some(s => s.textContent === 'жирное')") and "из буфера" in pg.inner_text("#ed"),
       "«Вставить» берёт буфер у окна и кладёт как Ctrl+V (Markdown — в наш вид)")
    pg.evaluate("(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector('#ed h1')); const s = getSelection(); s.removeAllRanges(); s.addRange(r); })()")
    hb = pg.locator("#ed h1").bounding_box(); pg.mouse.click(hb["x"] + 10, hb["y"] + hb["height"] / 2, button="right"); pg.wait_for_timeout(150)
    acts = pg.evaluate("[...document.querySelectorAll('#aim .aiclip [data-act]')].map(b => b.dataset.act)")
    ok(acts == ["cut", "copy", "paste"], f"с выделением — «Вырезать / Копировать / Вставить», ИИ — ниже: {acts}")
    ok(pg.evaluate("document.querySelector('#aim .aiclip').compareDocumentPosition(document.querySelector('#aim [data-act=rephrase]')) & 4") > 0,
       "обычные действия — над ИИ-действиями")
    pg.keyboard.press("Escape")
    ok(pg.evaluate("!document.querySelector('#b-ai') || (document.querySelector('#b-ai').click(), !document.querySelector('#aim .aiclip'))"),
       "кнопка ✨ на панели — только ИИ (без строки буфера)")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    # ---------- 1) картинка: крупно и скачать
    im = pg.locator("#ed img"); im.scroll_into_view_if_needed(); ib = im.bounding_box()
    pg.mouse.click(ib["x"] + 40, ib["y"] + 20); pg.wait_for_timeout(100)
    bar = pg.evaluate("""(() => { const b = document.querySelector('#imgbar'), i = document.querySelector('#ed img').getBoundingClientRect(), r = b.getBoundingClientRect();
      return { shown: !b.hidden, btns: [...b.querySelectorAll('button')].filter(x => !x.hidden).map(x => x.id), inside: r.left >= i.left && r.right <= i.right + 1 && r.top >= i.top,
               trash: document.querySelector('#imgx svg path').getAttribute('d').startsWith('M4.5 7h15') }; })()""")
    ok(bar["shown"] and bar["btns"] == ["imgz", "imgd", "imgx"] and bar["inside"] and bar["trash"],
       f"щелчок по картинке — одна панель на ней: во весь экран, скачать, удалить (корзина, а не крестик): {bar}")
    pg.click("#imgz"); pg.wait_for_timeout(300)
    sp = pg.evaluate("window.scenePic")
    ok(sp and sp[0] == "data:image/png;base64," + PNG and sp[1] == "Скриншот экрана.png" and pg.locator(".dw-view").count() == 0 and not pg.evaluate("window.fulls"),
       "«⤢» — картинка в окне сцены на весь экран (Api.scene_pic), Пульт не растягивается и просмотр не внутри листа")
    pg.evaluate("window.saved = null"); pg.mouse.click(ib["x"] + 40, ib["y"] + 20); pg.wait_for_timeout(100); pg.click("#imgd"); pg.wait_for_timeout(300)
    sv = pg.evaluate("window.saved")
    ok(sv and sv[1] == "Скриншот экрана.png" and sv[0] == PNG, f"«Скачать» на панели картинки — окно «Сохранить как» с именем вложения и самой картинкой: {sv and sv[1]}")
    ok("сохранена" in pg.inner_text("#st"), "после сохранения — где лежит файл")
    pg.evaluate("window.scenePic = null"); pg.dblclick("#ed img"); pg.wait_for_timeout(300)
    ok(pg.evaluate("window.scenePic") is not None, "двойной щелчок по картинке — тоже во весь экран")
    pg.mouse.click(ib["x"] + 40, ib["y"] + 20, button="right"); pg.wait_for_timeout(150)
    acts = pg.evaluate("[...document.querySelectorAll('#aim [data-act]')].map(b => b.dataset.act)")
    ok(acts == ["imgview", "imgsave", "imgdel"], f"правая кнопка по картинке — «Во весь экран / Скачать / Удалить картинку»: {acts}")
    pg.click("#aim [data-act='imgdel']"); pg.wait_for_timeout(150)
    ok(pg.locator("#ed img").count() == 0 and pg.evaluate("document.querySelector('#imgbar').hidden"), "«Удалить картинку» — удалена, панель спрятана")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    # окно сцены, mode=pic: просмотр на всё окно, «Скачать», ✕/Esc — закрыть окно сцены
    sc = b.new_page(viewport={"width": 1280, "height": 800}); sc.on("pageerror", lambda e: errs.append(str(e)))
    sc.route(re.compile(r"^https?://"), lambda r: r.abort())
    sc.add_init_script("""window.pywebview = { api: { scene_pic_get: () => Promise.resolve(window.__p ? {} : (window.__p = 1, { src: 'data:image/png;base64,PNGB64', name: 'Снимок.png' })),
      scene_show: () => { window.shownScene = 1; return Promise.resolve(true); }, scene_close: () => { window.closedScene = 1; return Promise.resolve(true); },
      save_file_b64: (b, n) => { window.saved2 = [b, n]; return Promise.resolve('/home/me/' + n); } } };""".replace("PNGB64", PNG))
    sc.goto((ROOT / "ui/scene.html").as_uri() + "?mode=pic"); sc.wait_for_timeout(1500)
    ok(sc.locator(".dw-view.pic").count() == 1 and sc.evaluate("window.shownScene") == 1 and sc.evaluate("document.querySelector('#x').offsetParent === null"),
       "окно сцены: картинка на всё окно, окно показано, своего ✕ сцены нет (у просмотра — свой)")
    sc.click(".dw-view [data-z='save']"); sc.wait_for_timeout(300)
    ok((sc.evaluate("window.saved2") or [0, ""])[1] == "Снимок.png" and "сохранена" in sc.inner_text("#toast"), "в окне сцены «Скачать» — сохраняет и говорит куда")
    sc.keyboard.press("Escape"); sc.wait_for_timeout(200)
    ok(sc.evaluate("window.closedScene") == 1, "Esc — окно сцены закрыто, Пульт — как был")
    # рецензия 1.1.80: общее меню правой кнопки (виджет, студия) — в буфере не текст, окно отдаёт "" — выделенное не стирается
    cm = b.new_page()
    cm.set_content('<input id="f" value="Важный текст">')
    cm.evaluate("window.api = () => ({ clip_read: async () => '' })")
    cm.add_script_tag(path=str(ROOT / "ui/assets/ctxmenu.js"))
    cm.evaluate("(() => { const f = document.getElementById('f'); f.focus(); f.setSelectionRange(0, 6); })()")
    fb = cm.locator("#f").bounding_box(); cm.mouse.click(fb["x"] + 20, fb["y"] + 8, button="right"); cm.wait_for_timeout(100)
    cm.evaluate("(() => { const f = document.getElementById('f'); f.setSelectionRange(0, 6); })()")
    cm.locator(".dwcm button", has_text="Вставить").click(); cm.wait_for_timeout(150)
    ok(cm.input_value("#f") == "Важный текст", f"общее меню: «Вставить» без текста в буфере не стирает выделенное: {cm.input_value('#f')!r}")
    b.close()

print("\n" + ("ВСЁ ЗЕЛЁНОЕ" if not fails else f"ПРОВАЛОВ: {len(fails)}"))
sys.exit(1 if fails else 0)
