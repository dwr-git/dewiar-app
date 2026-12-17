"""Блокнот (17.12, владелец): «добавил в редактор изображения и архив, но не понимаю, как удалить: правой клавишей сразу
открывает папку; на изображениях — скачать, удалить, во весь экран, а с архивом не ясно» и «добавил кучу фото, потом хотел
дальше печатать — до фото можно, а после нет; с трудом догадался Tab'ом перейти на последнее фото и нажать Enter».
Теперь файл в тексте — как картинка: правая кнопка — меню «Открыть», «Показать в папке», «Удалить файл»; в конце листа после
картинок, файла, таблицы, схемы всегда строка для курсора, щелчок ниже последнего блока ставит курсор туда."""
import base64, json, os, re, subprocess, sys, tempfile, urllib.parse
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st")
os.environ["DEWIAR_WORKSPACE_DIR"] = str(tmp / "ws")
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
import settings as ST  # noqa: E402
import workspace as W  # noqa: E402
import pad as PD  # noqa: E402
import export as X  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402
PNG = base64.b64encode(bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0000003010100c9fe92ef0000000049454e44ae426082")).decode()
MD = "# Замечания\n\n📎 [скрины (2).zip](Вложения/скрины%20%282%29.zip)\n\n![a](Вложения/a.png) ![b](Вложения/b.png) ![c](Вложения/c.png)\n"
PAD_CORE = r"""(() => { window.calls = []; window.n = 0; const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async (c, a) => { calls.push([c, a]); if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
    if (c === "pad_file") return { url: "data:image/png;base64,PNGB64" };
    if (c === "pad_info") return Object.fromEntries(a.links.map(l => [l, /нет/.test(l) ? null : { size: 4404019, name: decodeURIComponent(l.split("/").pop()) }]));
    if (c === "pad_attach") { n++; const img = /\.png$/.test(a.filename); const l = "Вложения/" + encodeURIComponent(a.filename);
      return { line: img ? `![${a.filename}](${l})` : `📎 [${a.filename}](${l})`, image: img, size: 4404019 }; }
    if (c === "pad_write") { window.wrote = a.text; return { mtime: 2 }; }
    if (c === "pad_read") return { name: a.name, text: MDTEXT, mtime: 1 }; return {}; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "vision" } }, status: { state: "idle" } }), 150); }; ready(); })();""".replace("MDTEXT", json.dumps(MD)).replace("PNGB64", PNG)
FAKE = "window.pywebview = { api: { scene_pic: (src, name) => { window.scenePic = [src, name]; return Promise.resolve(true); } } };"
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 760, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script(FAKE); pg.add_init_script(PAD_CORE)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=vision&cfg=" + urllib.parse.quote(json.dumps({"side": "right", "gap": 14, "clips": []})))
    pg.wait_for_timeout(2500)
    last = pg.evaluate("() => { const l = document.querySelector('#ed').lastElementChild; return [l.tagName, l.textContent, !!l.querySelector('img, .pfile')]; }")
    ok(last == ["P", "", False], f"после ряда фото в конце листа — пустая строка для курсора: {last}")
    # щелчок ниже последнего блока — курсор в конец; набранное — после фото
    r = pg.evaluate("() => { const e = document.querySelector('#ed'), l = e.lastElementChild.getBoundingClientRect(); return [l.left + 40, Math.min(innerHeight - 20, l.bottom + 60)]; }")
    pg.mouse.click(r[0], r[1]); pg.keyboard.type("Дальше текст")
    after = pg.evaluate("() => { const ps = [...document.querySelectorAll('#ed > *')]; const gi = ps.findIndex(x => x.classList.contains('pgal')); const ti = ps.findIndex(x => x.textContent.includes('Дальше текст')); return [gi, ti]; }")
    ok(after[0] >= 0 and after[1] > after[0], f"щелчок ниже фото и набор — текст после фото: {after}")
    pg.wait_for_timeout(1200)
    ok("Дальше текст" in (pg.evaluate("window.wrote || ''")) and pg.evaluate("(window.wrote || '').trim().endsWith('Дальше текст')"), "сохранилось: текст после ряда фото")
    # файл: правая кнопка — меню из трёх пунктов, «Удалить файл» убирает плашку
    pg.click("#ed .pfile", button="right")
    items = pg.evaluate("[...document.querySelectorAll('[data-act^=fil]')].filter(b => b.offsetParent).map(b => b.textContent.trim())")
    if os.environ.get("SHOTS"):
        pg.screenshot(path=str(Path(os.environ["SHOTS"]) / "pad-file-menu.png"))
    ok(items == ["Открыть", "Показать в папке", "Удалить файл"], f"правая кнопка по файлу — меню, как у картинки: {items}")
    ok(not pg.evaluate("calls.some(c => c[0] === 'pad_open')"), "правая кнопка сама ничего не открывает")
    pg.evaluate("() => { const st = document.querySelector('#st'); new MutationObserver(() => { window.stLog = (window.stLog || '') + st.textContent + '|'; }).observe(st, { childList: true, characterData: true, subtree: true }); }")
    pg.click("[data-act=fildel]")
    ok(pg.evaluate("document.querySelectorAll('#ed .pfile').length") == 0, "«Удалить файл» — плашки нет")
    pg.wait_for_timeout(1200)
    ok("📎" not in pg.evaluate("window.wrote || ''"), "и в сохранённом тексте её нет")
    ok("Ctrl+Z" in pg.evaluate("window.stLog || ''") or "Ctrl+Z" in pg.evaluate("document.querySelector('#st').textContent"), "подсказка: Ctrl+Z вернёт")
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.querySelectorAll('#ed .pfile').length") == 1, "Ctrl+Z вернул плашку")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
