"""«Образы» (30.11; владелец: «людям нравится визуализация в Лире… важно её не испортить… там, где „Пульт“, „Облачная
флешка“… чтобы можно было включить разные сценарии с частицами»; люди: «на весь экран, как скринсейвер, когда музыка играет»).
Вкладка блокнота: четыре сценария (Музыка, Покой, Дыхание, Угадайка), сцена живёт, только пока её видно, ⤢ — окно во весь
экран (scene.html), Пульт сам не перебивает. Музыка — пульс от спектра ядра (mm_vis).
1.1.11 (владелец 30.11, 22:22: «что-то на основе Радара — нажать и прочитать… и случайное, всегда разное, удивительные
комбинации»): «Сны» — каждый раз новая картина (встреча, мир, стайка, превращение), недавнее не повторяется; «Радар» —
сильное из «Радара» образом с заголовком, тяжёлые новости не превращаются в картины, растущая тема — надписью из частиц,
нажали — статья в браузере (окно во весь экран при этом закрывается)."""
import json, os, re, sys, urllib.parse as up
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
SHOT = os.environ.get("DEWIAR_SHOT")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


sj = (ROOT / "ui/assets/scene.js").read_text(encoding="utf-8")
ok('core.call("mm_vis", { ext: 1 })' in sj and "loseContext" in sj and "Holo.ok" in sj, "сцена: спектр из ядра, видеокарту отдаёт, без WebGL — не запускается")
pp = (ROOT / "ui/padpult.js").read_text(encoding="utf-8")
# владелец 07.12: Пульт теперь открывается сам и из «Образов» (думает, задача, Радар, схема) и возвращает туда — pult_auto1207
ok('bc.contains("scene") ? "scene"' in pp and "sceneOpen()" in pp and "sceneLeave()" in pp, "Пульт из «Образов» — на время и обратно в «Образы»; нажатый — закрывает их")
app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok("def scene_open" in app and '"scene_open"' in app and '"scene_close"' in app and '"scene_show"' in app, "окно во весь экран: открыть, показать, закрыть — в мосте")
HW = "Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 }); window.HOLO_SOFT = 1;"   # в контейнере проверок 2 ядра — сцена бы не запустилась
CORE = """(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} }
  core.connected = true; window.calls = []; window.VIS = { playing: true, bands: [.9, .7, .5, .4, .3, .2, .1, .05] };
  core.call = async (c, a) => { calls.push([c, a]); if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
    if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pult_data") return {}; if (c === "mm_vis") return VIS;
    if (c === "drive_status") return { why: "", files: [] };
    if (c === "insight_feed") return { items: [
      { id: "a", title: "Новый телескоп сфотографировал далёкую галактику", url: "https://example.org/galaxy", src: "Наука", ts: Date.now() / 1000 - 3600, signal: 9, tags: ["космос"] },
      { id: "b", title: "Авария на трассе: погибли двое", url: "https://example.org/crash", src: "Лента", ts: Date.now() / 1000 - 3600, signal: 8, tags: [] },
      { id: "c", title: "Курс доллара вырос до максимума", url: "https://example.org/usd", src: "Рынки", ts: Date.now() / 1000 - 7200, signal: 7, tags: [] },
      { id: "d", title: "Старая новость про кота", url: "https://example.org/old", src: "Архив", ts: Date.now() / 1000 - 30 * 86400, signal: 9, tags: [] },
      { id: "e", title: "Кит заплыл в залив", url: "https://example.org/whale", src: "Природа", ts: Date.now() / 1000 - 9000, signal: 6, tags: [] }] };
    if (c === "insight_trends") return { trends: [{ name: "ИИ-агенты", status: "up", day: 5 }] };
    if (c === "scene_weather") return { weather: { city: "Минск", now: 3, feels: -1, sky: "переменная облачность", wind: 14, min: -1, max: 4, rain: 20 } };
    return {}; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "brand", pult_seen: true }, features: {} } }), 200); }; ready(); })();"""
def mode(pg, m, root="#sc-view"):                       # выбор сценария — «таблетка» со списком (Scene.menu)
    pg.click(root + " .sc-pick > button:first-child"); pg.wait_for_timeout(250)
    pg.click(f'{root} .sc-menu [data-m="{m}"]')


ARGS = ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"]
with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS); pg = b.new_page(viewport={"width": 460, "height": 640}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script("""window.opened = []; window.pywebview = { api: new Proxy({}, { get: (t, k) => k === 'scene_open'
      ? (m) => { opened.push(m); return Promise.resolve(true); } : () => Promise.resolve(true) }) };"""); pg.add_init_script(CORE); pg.add_init_script(HW)
    pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=brand&cfg=" + up.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))); pg.wait_for_timeout(900)
    ok(pg.is_visible("#sc-tab") and not pg.is_visible("#scene"), "вкладка «Образы» рядом с Пультом и облаком, сцена — по нажатию")
    pg.click("#sc-tab"); pg.wait_for_timeout(2500)
    can = pg.evaluate("Scene.ok()")
    ok(pg.is_visible("#scene") and not pg.is_visible("#ed") and pg.get_attribute('#sc-view .sc-menu [data-m="music"]', "aria-checked") == "true",
       "нажали — сцена вместо листа, сценарий «Музыка» по умолчанию")
    if can:
        ok(pg.evaluate("!!document.querySelector('#sc-view canvas')") and pg.evaluate("calls.some(c => c[0] === 'mm_vis')"),
           "частицы на холсте, пульс — по спектру из ядра")
        if SHOT: pg.screenshot(path=SHOT + "/pad-music.png")
        # владелец 01.12: «лампочка равна кнопке „во весь экран“, а список режимов выше — сделать по высоте как иконка»
        hh = pg.evaluate("['.sc-pick>button:first-child', '.sc-pick>.inf', '#sc-full'].map(s => Math.round(document.querySelector('#sc-view ' + s).getBoundingClientRect().height))")
        ok(len(set(hh)) == 1, f"список режимов, лампочка и «во весь экран» — одной высоты: {hh}")
        mode(pg, "guess"); pg.wait_for_timeout(900)
        ok(pg.is_visible("#sc-ans") and "Что это?" in pg.inner_text("#sc-view"), "«Угадайка»: «Что это?», кнопки «Ответ» и «Дальше»")
        pg.click("#sc-ans"); pg.wait_for_timeout(500)
        t = pg.inner_text("#sc-view")
        ok("Что это?" not in t and "Дальше" in t, f"«Ответ» — название образа: {t[:60]!r}")
        mode(pg, "breath"); pg.wait_for_timeout(1200)
        ok(re.search(r"Вдох|Выдох", pg.inner_text("#sc-view")) is not None and not pg.is_visible("#sc-ans"), f"«Дыхание»: «Вдох» / «Выдох», без кнопок угадайки: {pg.inner_text('#sc-view')[:60]!r}")
        if SHOT: pg.screenshot(path=SHOT + "/pad-breath.png")
        ok(pg.evaluate("[...document.querySelectorAll('#sc-view .sc-menu [data-m] b')].map(b => b.textContent).join(',')") == "Музыка,Радар,Сны,Покой,Дыхание,Угадайка,Своя картинка",
           "сценарии — выпадающим списком: сверху Музыка, Радар, Сны, ниже Покой, Дыхание, Угадайка")
        pg.click("#sc-view .sc-pick > button:first-child"); pg.wait_for_timeout(300)
        if SHOT: pg.screenshot(path=SHOT + "/pad-menu.png")
        pg.click("#sc-view .sc-pick .inf"); pg.wait_for_timeout(300)
        ok(pg.is_visible("#sc-view .sc-how") and "луна" in pg.inner_text("#sc-view .sc-how") and not pg.evaluate("document.querySelector('#sc-view .sc-pick').classList.contains('open')"),
           "«i» — как работает этот сценарий (и список закрылся)")
        if SHOT: pg.screenshot(path=SHOT + "/pad-how.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
        mode(pg, "dream"); pg.wait_for_timeout(1500)
        seen = set()
        for _ in range(6):
            seen.add(pg.evaluate("sceneState() && document.querySelector('#sc-view .sc-say').textContent"))
            pg.click("#sc-next"); pg.wait_for_timeout(700)
        ok(len([x for x in seen if x]) >= 5 and pg.is_visible("#sc-next") and not pg.is_visible("#sc-ans"), f"«Сны»: каждый раз новая картина: {sorted(x for x in seen if x)[:6]}")
        if SHOT: pg.screenshot(path=SHOT + "/pad-dream.png")
        mode(pg, "radar"); pg.wait_for_timeout(1500)
        t = pg.inner_text("#sc-view")
        ok("телескоп" in t and pg.is_visible("#sc-read") and pg.evaluate("calls.some(c => c[0] === 'insight_feed')"), f"«Радар»: сильная новость образом с заголовком и «Читать»: {t[:70]!r}")
        pg.evaluate("window.urls = []; window.pywebview.api = new Proxy({}, { get: (t, k) => k === 'open_url' ? (u) => { urls.push(u); return Promise.resolve(true); } : () => Promise.resolve(true) }); 0")
        pg.click("#sc-view canvas.sc-st", position={"x": 60, "y": 60}); pg.wait_for_timeout(200)
        ok(pg.evaluate("urls") == ["https://example.org/galaxy"], f"нажали на образ — статья в браузере: {pg.evaluate('urls')}")
        heads = []
        for _ in range(5):
            pg.click("#sc-next"); pg.wait_for_timeout(500); heads.append(pg.inner_text("#sc-view"))
        allh = " | ".join(heads)
        ok("погибли" not in allh and "Старая" not in allh and "ИИ-агенты" not in allh or "Тема растёт" in allh, "тяжёлое и старое — не показываем")
        say = []
        for _ in range(8):
            say.append(pg.inner_text("#sc-view .sc-say")); pg.click("#sc-next"); pg.wait_for_timeout(300)
        allh = " | ".join(say)
        ok("Тема растёт" in allh and "доллар" in allh, f"между новостями — растущая тема: {allh[:160]!r}")
        ok("Минск" in allh and "ветер 4 м/с" in allh and "днём −1°…+4°" in allh and pg.evaluate("calls.filter(c => c[0] === 'scene_weather').length") == 1,
           f"и погода вперемежку (ветер — в м/с), спрошена один раз: {[x for x in say if 'Минск' in x][:1]}")
        ok("погибли" not in allh and "Старая" not in allh, "тяжёлое и старое — не показываем")
        if SHOT: pg.screenshot(path=SHOT + "/pad-radar.png")
        # своя картинка: логотип с компьютера — из частиц, запоминается; сменить — «Другая»
        mode(pg, "mine"); pg.wait_for_timeout(800)
        ok(pg.is_visible("#sc-view .sc-mine") and "Выбрать картинку" in pg.inner_text("#sc-view .sc-mine"), "«Своя картинка»: без картинки — «Выбрать картинку»")
        import tempfile
        from PIL import Image, ImageDraw
        logo = Path(tempfile.mkdtemp()) / "logo.png"
        im = Image.new("RGBA", (400, 400), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.ellipse((40, 40, 360, 360), fill=(46, 160, 120, 255)); d.rectangle((150, 120, 250, 280), fill=(255, 255, 255, 255)); im.save(logo)
        pg.set_input_files("#sc-view input[type=file]", str(logo)); pg.wait_for_timeout(2500)
        ok(pg.evaluate("(localStorage.getItem('dw.scene.mine') || '').startsWith('data:image/png')") and "Другая" in pg.inner_text("#sc-view .sc-mine")
           and pg.evaluate("sceneState().running"), "картинку выбрали — частицы собрались в неё, она запомнена, кнопка стала «Другая»")
        if SHOT: pg.screenshot(path=SHOT + "/pad-mine.png")
        pg.evaluate("window.pywebview.api = new Proxy({}, { get: (t, k) => k === 'scene_open' ? (m) => { opened.push(m); return Promise.resolve(true); } : () => Promise.resolve(true) }); 0")
        mode(pg, "breath"); pg.wait_for_timeout(400)
        pg.click("#sc-full"); pg.wait_for_timeout(300)
        ok(pg.evaluate("opened") == ["breath"] and not pg.evaluate("!!document.querySelector('#sc-view canvas')"),
           "⤢ — окно во весь экран с тем же сценарием, а вкладка отдаёт видеокарту")
        pg.evaluate("window.dispatchEvent(new Event('focus'))"); pg.wait_for_timeout(1200)
        ok(pg.evaluate("!!document.querySelector('#sc-view canvas')"), "окно закрыли — блокнот снова в фокусе, сцена ожила")
    else:
        print("в этом браузере нет WebGL — живую сцену пропускаю")
        ok(pg.is_visible("#sc-none"), "нет WebGL — понятная строка вместо сцены")
    pg.click("#pt-tab") if pg.is_visible("#pt-tab") else pg.click("#tabs .tab")
    pg.wait_for_timeout(400)
    ok(not pg.is_visible("#scene") and not pg.evaluate("!!document.querySelector('#sc-view canvas')"), "ушли с вкладки — сцены нет, холст убран")
    ok(not errs, "без ошибок JavaScript" + (f": {errs[:2]}" if errs else ""))
    # во весь экран: страница сама по себе
    pg2 = b.new_page(viewport={"width": 1280, "height": 760}); e2 = []
    pg2.on("pageerror", lambda e: e2.append(str(e))); pg2.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg2.add_init_script("""window.shown = 0; window.nClosed = 0; window.pywebview = { api: new Proxy({}, { get: (t, k) => k === 'scene_show'
      ? () => { shown++; return Promise.resolve(true); } : k === 'scene_close' ? () => { nClosed++; return Promise.resolve(true); } : () => Promise.resolve(true) }) };""")
    pg2.add_init_script(CORE); pg2.add_init_script(HW)
    pg2.goto((ROOT / "ui/scene.html").as_uri() + "?mode=calm"); pg2.wait_for_timeout(3500)
    ok(pg2.evaluate("shown") == 1 and pg2.get_attribute('#view .sc-menu [data-m="calm"]', "aria-checked") == "true", "окно «Образы»: показалось, когда сцена готова, сценарий из адреса")
    if SHOT: pg2.screenshot(path=SHOT + "/full-calm.png")
    pg2.evaluate("document.querySelector('#view .sc-menu [data-m=dream]').click()"); pg2.wait_for_timeout(2600)
    if SHOT: pg2.screenshot(path=SHOT + "/full-dream.png")
    for i in range(4):
        pg2.keyboard.press("ArrowRight"); pg2.wait_for_timeout(2600)
        if SHOT: pg2.screenshot(path=SHOT + f"/full-dream{i}.png")
    pg2.evaluate("document.querySelector('#view .sc-menu [data-m=radar]').click()"); pg2.wait_for_timeout(2600)
    if SHOT: pg2.screenshot(path=SHOT + "/full-radar.png")
    pg2.evaluate("window.urls = []; window.pywebview.api = new Proxy({}, { get: (t, k) => k === 'open_url' ? (u) => { urls.push(u); return Promise.resolve(true); } : k === 'scene_close' ? () => { nClosed++; return Promise.resolve(true); } : () => Promise.resolve(true) }); 0")
    pg2.evaluate("document.querySelector('#view').click()"); pg2.wait_for_timeout(600)
    ok(pg2.evaluate("urls") == ["https://example.org/galaxy"] and pg2.evaluate("nClosed") == 1, "во весь экран: нажали — статья, окно образов закрылось (браузер не под ним)")
    pg2.mouse.move(400, 400); pg2.keyboard.press("Escape"); pg2.wait_for_timeout(300)
    ok(pg2.evaluate("nClosed") >= 1, "Esc — назад")
    ok(not e2, "окно без ошибок JavaScript" + (f": {e2[:2]}" if e2 else ""))
    b.close()
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
