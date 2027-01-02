"""№1379 (07.12, Windows): «В блокноте некорректно работают образы. Если раскрыть на полный экран, то кнопка выбрать файл…» —
окно образов поверх всех, и системное окно выбора могло открыться под ним. На время выбора окно отпускаем (scene_pick), после
выбора и после отмены — снова поверх; выбранная картинка не мешает переключить сценарий."""
import os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok("def scene_pick(self, on=False)" in app and '"scene_pick"' in app and "_topmost_ui(win, not on)" in app, "программа: окно на время выбора — не поверх всех, и это есть в мосте")
API = """window.seen = []; window.pywebview = { api: new Proxy({}, { get: (t, k) => (...a) => { seen.push([k, ...a]); return Promise.resolve(true); } }) };"""
HW = "Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 }); window.HOLO_SOFT = 1;"
PNG = ROOT / "ui/assets/icon.png"
if not PNG.exists():
    PNG = next(p for p in sorted((ROOT / "ui").rglob("*.png")) if p.stat().st_size < 400000)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"])
    pg = b.new_page(viewport={"width": 900, "height": 640}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script(API); pg.add_init_script(HW)
    pg.goto((ROOT / "ui/scene.html").as_uri() + "?mode=mine"); pg.wait_for_selector(".sc-mine:visible", timeout=15000)
    picks = lambda: [x[-1] for x in pg.evaluate("seen.filter(x => x[0] === 'scene_pick')")]   # noqa: E731
    with pg.expect_file_chooser() as fc:
        pg.click(".sc-mine")
    ok(picks() == [True], f"нажали «Выбрать картинку» — окно отпущено до окна выбора: {picks()}")
    fc.value.set_files(str(PNG)); pg.wait_for_timeout(1800)
    ok(picks() == [True, False], f"выбрали — снова поверх всех: {picks()}")
    ok("Другая" in pg.inner_text(".sc-mine"), "картинка принята")
    pg.evaluate("seen.length = 0")
    with pg.expect_file_chooser() as fc:
        pg.click(".sc-mine")
    pg.evaluate("window.dispatchEvent(new Event('blur')); window.dispatchEvent(new Event('focus'))"); pg.wait_for_timeout(700)
    ok(picks() == [True, False], f"отменили (вернулся фокус) — снова поверх всех: {picks()}")
    pg.evaluate("window.dispatchEvent(new Event('blur')); window.dispatchEvent(new Event('focus'))"); pg.wait_for_timeout(600)
    ok(picks() == [True, False], "обычная смена окна — ничего не дёргает")
    pg.mouse.move(300, 300); pg.click(".sc-pick > button:first-child"); pg.wait_for_timeout(300)
    pg.click('.sc-menu [data-m="calm"]'); pg.wait_for_timeout(1200)
    ok(not pg.is_visible(".sc-mine"), "после выбора картинки сценарий переключается")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()
print("\nИТОГ:", "провалов: " + str(len(fails)) if fails else "все проверки пройдены")
sys.exit(1 if fails else 0)
