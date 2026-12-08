"""Владелец 08.12: «в Личке сделанное изображение не увеличивается в полный просмотр кликом». Картинка в «Чате» студии
(вложение, нарисованное Лирой) и фото «Близких» открываются на весь экран в самой студии — тем же просмотром, что у схем
(ui/assets/rich.js DewiarRich.picture: колёсико — масштаб, «По размеру», «В папке» — программой компьютера, Esc — закрыть);
оригинал — из папки ассистента (ядро ws_image), не дался — миниатюра."""
import base64, os, re, sys, struct, zlib
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))

bad = 0
def ok(c, m):
    global bad
    bad += 0 if c else 1
    print(("✅ " if c else "❌ ") + m)


def png(w, h):
    raw = b"".join(b"\x00" + b"\x80\x40\x20" * w for _ in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


# ядро: ws_image — только картинки папки ассистента
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    os.environ["DEWIAR_WORKSPACE"] = d
    from workspace import Workspace  # noqa: E402
    from commands_files import FilesCommands  # noqa: E402
    (Path(d) / "Рисунки").mkdir()
    (Path(d) / "Рисунки" / "девушка.png").write_bytes(png(64, 48))
    (Path(d) / "Рисунки" / "пароли.txt").write_text("секрет", encoding="utf-8")
    fc = FilesCommands(); fc.workspace = Workspace(None)
    r = fc._cmd_files("ws_image", {"path": "Рисунки/девушка.png"})
    ok(r["data"].startswith("data:image/png;base64,") and base64.b64decode(r["data"].split(",", 1)[1])[:4] == b"\x89PNG",
       "ws_image: картинка из папки ассистента — данными")
    for path, why in (("Рисунки/пароли.txt", "не картинка"), ("../../etc/passwd", "вне папки"), ("Рисунки/нет.png", "нет файла")):
        try:
            fc._cmd_files("ws_image", {"path": path}); ok(False, f"ws_image: {why} — отказ")
        except Exception:  # noqa: BLE001
            ok(True, f"ws_image: {why} — отказ")

ua = (ROOT / "ui/studio/chat.js").read_text(encoding="utf-8")
ok('data-pic="' in ua and "picOpen(" in ua, "чат: картинка-вложение — на весь экран (picOpen), а не программой компьютера")
ok("picture" in (ROOT / "ui/assets/rich.js").read_text(encoding="utf-8"), "один просмотр для схем и картинок (rich.js)")

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("⚠️ playwright нет — только проверки исходников"); sys.exit(1 if bad else 0)

DATA = "data:image/png;base64," + base64.b64encode(png(1600, 1200)).decode()
THUMB = "data:image/png;base64," + base64.b64encode(png(64, 48)).decode()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 860})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1300)
    ok(pg.evaluate("typeof picOpen === 'function' && !!(window.DewiarRich && DewiarRich.picture)"), "просмотр загрузился")
    pg.evaluate("""([data, thumb]) => {
      window.__calls = [];
      core.call = (cmd, a) => { __calls.push([cmd, a]);
        if (cmd === 'ws_image') return a.path === 'Рисунки/девушка.png' ? Promise.resolve({data, name: 'девушка.png'}) : Promise.reject(new Error('нет'));
        return Promise.resolve({}); };
      CH.items = [{id: 1, role: 'user', text: 'Сделай девушку с тёмными волосами', ts: Date.now() / 1000,
                   att: [{kind: 'image', name: 'девушка.png', path: 'Рисунки/девушка.png', thumb}]},
                  {id: 2, role: 'assistant', text: 'Вот она.', ts: Date.now() / 1000 + 1,
                   att: [{kind: 'image', name: 'потеряна.png', path: 'Рисунки/потеряна.png', thumb}]}];
      chatRender(); }""", [DATA, THUMB])
    pg.evaluate("document.querySelectorAll('#ch-msgs .ch-img')[0].click()"); pg.wait_for_timeout(500)
    v = pg.locator(".dw-view.pic")
    ok(v.count() == 1, "щелчок по картинке — просмотр на весь экран в студии")
    ok(pg.evaluate("__calls.some(c => c[0] === 'ws_image') && !__calls.some(c => c[0] === 'ws_open')"), "оригинал из папки, программа компьютера не открывалась")
    nat = pg.evaluate("(() => { const im = document.querySelector('.dw-view.pic img'); return im && [im.naturalWidth, im.getBoundingClientRect().width]; })()")
    ok(nat and nat[0] == 1600 and 300 < nat[1] <= 1300, f"оригинал 1600 пикселей, вписан в окно: {nat}")
    ok("девушка.png" in (pg.locator(".dw-vt").inner_text() if pg.locator(".dw-vt").count() else ""), "подпись — имя картинки")
    w0 = nat[1] if nat else 0
    pg.locator('.dw-vbar [data-z="+"]').click(); pg.wait_for_timeout(100)
    w1 = pg.evaluate("document.querySelector('.dw-view.pic img').getBoundingClientRect().width")
    ok(w1 > w0 * 1.1, f"«+» — крупнее: {w0:.0f} → {w1:.0f}")
    pg.locator('.dw-vbar [data-z="open"]').click(); pg.wait_for_timeout(100)
    ok(pg.evaluate("__calls.some(c => c[0] === 'ws_open' && c[1].path === 'Рисунки/девушка.png')"), "«В папке» — файл программой компьютера")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    ok(pg.locator(".dw-view").count() == 0, "Esc — закрыть")
    pg.evaluate("document.querySelectorAll('#ch-msgs .ch-img')[1].click()"); pg.wait_for_timeout(500)
    ok(pg.locator(".dw-view.pic").count() == 1, "оригинал не дался — открывается миниатюра, а не тишина")
    pg.keyboard.press("Escape")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()

print("ИТОГ:", "всё прошло" if not bad else f"провалов {bad}")
sys.exit(1 if bad else 0)
