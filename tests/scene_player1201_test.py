"""«Образы», 01.12 (владелец: «музыка играет в наушниках… визуализация не видит этого?»; «элементы управления музыкой
стильно добавить… пауза, играть, следующий трек, предыдущий»; «Своя картинка — выбирается, но потом ничего не происходит…
„Выбрать картинку“ — в нижний угол»; «„Сны“, „Покой“ — не очень понятно, чем отличаются… возле лампочки одной строчкой»).
Проверяем: в «Музыке» — капсула ⏮ ⏯ ⏭ с названием трека (mm_np), кнопки идут в ядро (mm_key), в других режимах её нет;
спектр просим с ext (звук компьютера, core/sysmusic.py); у лампочки — строка о режиме, в узком окне её нет; «Покой» —
пейзажи, а «Сны» их не берут; своя картинка помнится и без хранилища, кнопка уходит в угол. Ядро: полосы из звука
компьютера нормируются (тихая и громкая система — одинаково живые), разбор MPRIS, mm_np / mm_key без своего плеера."""
import json, os, re, sys, tempfile, time, urllib.parse as up
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
SHOT = os.environ.get("DEWIAR_SHOT")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- ядро ----------
import numpy as np  # noqa: E402
import sysmusic as SM  # noqa: E402
t = np.arange(16000) / 16000.0
loud = (0.5 * np.sin(2 * np.pi * 110 * t) + 0.2 * np.sin(2 * np.pi * 2000 * t)).astype(np.float32)
b1, p1 = SM.bands(loud, np)
b2, p2 = SM.bands(loud * 0.02, np)                       # та же музыка, громкость системы в 50 раз тише
ok(max(b1) > 0.7 and abs(max(b1) - max(b2)) < 0.05 and p1 > p2 + 30, f"полосы нормируются: громко {max(b1):.2f}, тихо {max(b2):.2f}")
ok(b1[1] > b1[6], "бас — в нижних полосах")

meta = ("(<{'mpris:trackid': <objectpath '/org/mpris/MediaPlayer2/1'>, 'xesam:title': <'Your Eyes'>, "
        "'xesam:artist': <['Rautu', 'Other']>, 'xesam:album': <'Night'>}>,)")
m = SM.parse_meta(meta, "(<'Playing'>,)", "(<'Яндекс Музыка'>,)")
ok({k: m[k] for k in ("title", "artist", "player", "status")} == {"title": "Your Eyes", "artist": "Rautu", "player": "Яндекс Музыка", "status": "Playing"},
   f"MPRIS: название, исполнитель, плеер: {m}")
m2 = SM.parse_meta("(<{'xesam:title': <\"Don't Stop\">, 'xesam:artist': <['Кино']>}>,)", "(<'Paused'>,)")
ok(m2["title"] == "Don't Stop" and m2["artist"] == "Кино" and m2["status"] == "Paused", f"кавычки и кириллица: {m2}")


class FakeCap:                                            # «звук компьютера»: громкая песня, потом тишина
    def __init__(self): self.n = 0
    def open(self): return "звук компьютера (проверка)"
    def read(self):
        self.n += 1; time.sleep(0.01)
        k = 1.0 if self.n < 150 else 0.0
        x = (k * 0.3 * np.sin(2 * np.pi * 220 * (np.arange(512) + self.n * 512) / 16000)).astype(np.float32)
        return (x * 32767).astype(np.int16).tobytes()
    def close(self): self.closed = True


sm = SM.SysMusic(capture=FakeCap)
if SM.MAC:
    ok(sm.vis() is None, "Mac: звука компьютера нет — сцена ждёт плеер Лиры")
else:
    v = None
    for _ in range(60):
        v = sm.vis(); time.sleep(0.05)
        if v and v["playing"]:
            break
    ok(v and v["playing"] and max(v["bands"]) > 0.3 and v["src"] == "system", f"звук компьютера: играет, полосы живые {v}")
    SM.IDLE = 0.5
    time.sleep(1.5)
    ok(sm._thread is None, "сцена перестала спрашивать — звук компьютера закрыт сам")

# mm_np / mm_key без своего плеера — открытому плееру (t_media), с понятной ошибкой
os.environ["DEWIAR_DRY_TOOLS"] = tempfile.mktemp()
import engine_mymusic as EM  # noqa: E402


class R:
    station = None; paused = None
    def vis(self): return {"playing": False, "bands": [0.0] * 8}


e = EM.MyMusicMixin.__new__(EM.MyMusicMixin) if hasattr(EM, "MyMusicMixin") else None
if e is None:
    cls = [c for c in vars(EM).values() if isinstance(c, type) and hasattr(c, "mine_command")][0]
    e = cls.__new__(cls)
e.radio = R(); e._sysm = SM.SysMusic(capture=FakeCap); e.mylib = None


class S_:
    def get(self, *a): return None


e.s = S_()
r = e.mine_command("mm_key", {"act": "next"})
ok(r.get("said") and not r.get("own"), f"⏭ без своего плеера — открытому плееру: {r}")
ok(json.loads(Path(os.environ["DEWIAR_DRY_TOOLS"]).read_text().splitlines()[-1])[:2] == ["media", "next"], "команда ушла плееру (медиа-клавиша / MPRIS)")
try:
    e.mine_command("mm_key", {"act": "rm -rf"}); ok(False, "чужая кнопка отклонена")
except ValueError:
    ok(True, "чужая кнопка отклонена")
ok((e.mine_command("mm_np", {}) or {}).get("can") == ["previous", "play_pause", "next"], "mm_np: кнопки есть всегда")

# ---------- сцена ----------
from playwright.sync_api import sync_playwright  # noqa: E402
HW = "Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });"
CORE = """(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} }
  core.connected = true; window.calls = []; window.VIS = { playing: true, bands: [.9, .7, .5, .4, .3, .2, .1, .05], src: "system" };
  window.NP = { title: "Your Eyes", artist: "Rautu", player: "Яндекс Музыка", status: "Playing", can: ["previous", "play_pause", "next"], art: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABiUlEQVR4Xu2aUU7EMAxEu4gjlNtwHI7FDeEQCEVaLV3sjO1xnVR535U9k0laV+1t39+3mXmZWfwvy0A1K4FqVgLVvGYI+Pr4lsq+fe7cjjfWg0wRnWqGYMAh/ZFgJiEDQekUG/67EFH9tvmreRLgSj9g3VHmBFLVO6KwGchW3zB1MRgw1Q2C90IN4BVZgB1RA8MCGQAXgw7St28AqZJHt3vfwOB0DHQX4AR0DZdOYITl7z7apk8g5Y2scRjLkvLMSuB5qLSOmSCigciCSVojHiQ9/AR0lREP/0I2gOhDrsEhGzifZaCalcBfkJsvcg0OPwFdH1e99okpcrOTVEbUS3r4CUjzY0S9QuIwl6T4QFYCp6EZiBwDLoqSSyfw/FJSgr4Rrp5AeQjdcwgl0K2SBNIXMjAyqAFkMbiAHVEDJx8GUL35fyG8bgRTF0MCDVN1B9b6ns+s0rwZxCq9YU7gjq+fhLuaP4E7wbHZLb1BMODeUUHpZAOPTPm/UBX+QzwIy0A1K4Fqpk/gBwYoeKC1H76JAAAAAElFTkSuQmCC" };
  core.call = async (c, a) => { calls.push([c, a]); if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
    if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pult_data") return {}; if (c === "mm_vis") return VIS;
    if (c === "mm_np") return NP; if (c === "mm_key") { if (a.act === "play_pause") NP = Object.assign({}, NP, { status: NP.status === "Playing" ? "Paused" : "Playing" }); return NP; }
    if (c === "drive_status") return { why: "", files: [] };
    return {}; };
  setTimeout(() => core.emit("hello", { settings: { ui: { skin: "brand", pult_seen: true }, features: {} } }), 200); }; ready(); })();"""
NOLS = "try { Object.defineProperty(window, 'localStorage', { get() { throw new Error('нет хранилища'); } }); } catch (e) {}"
ARGS = ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"]


def press(pg, sel):                                      # как человек: подвёл курсор (капсула проявилась) — нажал
    bb = pg.locator(sel).bounding_box(); x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
    pg.mouse.move(x - 30, y - 30); pg.mouse.move(x, y)
    for _ in range(30):
        if pg.evaluate("+getComputedStyle(document.querySelector('#sc-view .sc-np')).opacity") > 0.95:
            break
        pg.wait_for_timeout(100)
    pg.mouse.click(x, y)


def mode(pg, m):
    pg.click("#sc-view .sc-pick > button:first-child"); pg.wait_for_timeout(250)
    pg.click(f'#sc-view .sc-menu [data-m="{m}"]'); pg.wait_for_timeout(500)


sj = (ROOT / "ui/assets/scene.js").read_text(encoding="utf-8")
calm = json.loads("[" + re.search(r"calm: \[([^\]]*)\]", sj.split("const SETS")[1]).group(1) + "]")
ok(not {"whale", "jellyfish", "butterfly", "owl", "deer", "swan"} & set(calm) and {"aurora", "sea"} <= set(calm) and "stars" not in calm,
   f"«Покой» — пейзажи без героев и без «пустых звёзд» (владелец 01.12, 22:37): {calm}")
ok("!SETS.calm.includes(a.id)" in sj, "«Сны» не берут пейзажи «Покоя»")

with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS)
    for w, h, nols in ((1100, 720, True), (460, 640, False)):
        pg = b.new_page(viewport={"width": w, "height": h}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.route(re.compile(r"^https?://"), lambda q: q.abort())
        pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
        pg.add_init_script(CORE); pg.add_init_script(HW)
        if nols:
            pg.add_init_script(NOLS)
        pg.goto((ROOT / "ui/pad.html").as_uri() + "?skin=brand&cfg=" + up.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))); pg.wait_for_timeout(900)
        pg.click("#sc-tab"); pg.wait_for_timeout(3200)
        if not pg.evaluate("Scene.ok()"):
            print("WebGL нет — сцену не проверяю"); break
        wide = w > 600
        ln = pg.evaluate("(() => { const l = document.querySelector('#sc-view .sc-pick .ln'); return l && !l.hidden ? l.textContent : null; })()")
        if wide:
            ok(ln == "частицы танцуют под то, что играет", f"у лампочки — строка о режиме: {ln!r}")
            ok(pg.evaluate("calls.some(c => c[0] === 'mm_vis' && c[1] && c[1].ext)"), "спектр — и звука компьютера (ext)")
            np_ = pg.evaluate("(() => { const n = document.querySelector('#sc-view .sc-np'); return { on: n.classList.contains('on'), t: n.innerText } })()")
            ok(np_["on"] and "Your Eyes" in np_["t"] and "Rautu" in np_["t"], f"капсула плеера: название и исполнитель {np_}")
            hh = pg.evaluate("[...document.querySelectorAll('#sc-view .sc-np button[data-k]')].filter(b => !b.hidden).length")
            ok(hh == 3, f"⏮ ⏯ ⏭: {hh}")
            pg.mouse.move(520, 600)
            for _ in range(30):                              # проявление — переход 0,45 с (на программной видеокарте кадры редкие)
                if pg.evaluate("+getComputedStyle(document.querySelector('#sc-view .sc-np')).opacity") > 0.95:
                    break
                pg.wait_for_timeout(150)
            if SHOT: pg.screenshot(path=SHOT + "/scene-player.png")
            press(pg, "#sc-view .sc-np .pp"); pg.wait_for_timeout(600)
            ok(pg.evaluate("calls.some(c => c[0] === 'mm_key' && c[1].act === 'play_pause')")
               and pg.get_attribute("#sc-view .sc-np .pp", "aria-label") == "Играть", "⏯ — пауза ушла плееру, кнопка стала «Играть»")
            press(pg, '#sc-view .sc-np [data-k="next"]'); pg.wait_for_timeout(500)
            ok(pg.evaluate("calls.some(c => c[0] === 'mm_key' && c[1].act === 'next')"), "⏭ — следующий трек")
            pg.evaluate("NP = Object.assign({}, NP, { status: 'Playing' })"); pg.mouse.move(400, 300); pg.wait_for_timeout(3000)
            pg.mouse.move(500, 320); pg.wait_for_timeout(200)
            ok(not pg.evaluate("document.querySelector('#sc-view .sc-np').classList.contains('idle')"), "курсор пошевелили — капсула видна")
            pg.wait_for_timeout(4200)
            ok(pg.evaluate("document.querySelector('#sc-view .sc-np').classList.contains('idle')"), "играет, курсор не трогали 3 с — капсула прячется")
            pg.evaluate("window.FI = 0; const f = Morph.fromImage; Morph.fromImage = (...a) => { FI++; return f(...a); }; 0")
            press(pg, '#sc-view .sc-np [data-s="cover"]'); pg.wait_for_timeout(1500)
            ok(pg.get_attribute('#sc-view .sc-np [data-s="cover"]', "aria-pressed") == "true" and pg.evaluate("document.querySelector('#sc-view .sc-viz').classList.contains('on')"),
               "«Обложка»: обложка в рамке, вокруг эффекты (03.12)")
            if SHOT: pg.mouse.move(520, 600); pg.wait_for_timeout(600); pg.screenshot(path=SHOT + "/scene-cover-frame.png")
            for _ in range(12):                              # по кругу до «из частиц» — прежний вид, обложка собирается частицами
                if "из частиц" in (pg.get_attribute('#sc-view .sc-np [data-s="cover"]', "aria-label") or "").split("(")[0]:
                    break
                press(pg, '#sc-view .sc-np [data-s="cover"]'); pg.wait_for_timeout(250)
            pg.wait_for_timeout(1500)
            ok(pg.evaluate("FI") >= 1 and not pg.evaluate("document.querySelector('#sc-view .sc-viz').classList.contains('on')"), "«Обложка» → «из частиц»: обложка трека собирается из частиц")
            if SHOT: pg.mouse.move(520, 600); pg.wait_for_timeout(600); pg.screenshot(path=SHOT + "/scene-cover.png")
            press(pg, '#sc-view .sc-np [data-s="plasma"]'); pg.wait_for_timeout(1800)
            ok(pg.evaluate("document.querySelector('#sc-view .sc-plz').classList.contains('on') && document.querySelector('#sc-view').classList.contains('vz')"), "«Плазма» — живой свет вместо частиц (частицы гаснут)")
            if SHOT: pg.mouse.move(520, 600); pg.wait_for_timeout(600); pg.screenshot(path=SHOT + "/scene-plasma.png")
            press(pg, '#sc-view .sc-np [data-s="space"]'); pg.wait_for_timeout(1200)
            ok(pg.get_attribute('#sc-view .sc-np [data-s="space"]', "aria-pressed") == "true", "«Космос» выбран")
            mode(pg, "calm")
            ok(not pg.evaluate("document.querySelector('#sc-view .sc-np').classList.contains('on')"), "в «Покое» капсулы нет")
            ok(not pg.evaluate("document.querySelector('#sc-view .sc-plz').classList.contains('on') || document.querySelector('#sc-view').classList.contains('vz')"), "и плазмы нет — она только в «Музыке»")
            ln = pg.evaluate("document.querySelector('#sc-view .sc-pick .ln').textContent")
            ok("пейзажи" in ln, f"«Покой» — у лампочки: {ln!r}")
            mode(pg, "dream")
            ok("истории" in pg.evaluate("document.querySelector('#sc-view .sc-pick .ln').textContent"), "«Сны» — истории")
            mode(pg, "mine")
            btn = pg.evaluate("(() => { const b = document.querySelector('#sc-view .sc-mine'); return { small: b.classList.contains('small'), t: b.innerText } })()")
            ok(not btn["small"] and "Выбрать" in btn["t"], f"картинки ещё нет — кнопка посередине {btn}")
            png = Path(tempfile.mkdtemp()) / "logo.png"
            png.write_bytes(__import__("base64").b64decode("iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAKElEQVR42mP8z8Dwn4EIwDiqgVEDRg0YNWDUgFEDRg0YNWDUgFEDAEbGH/G2s7xyAAAAAElFTkSuQmCC"))
            pg.set_input_files("#sc-view input[type=file]", str(png)); pg.wait_for_timeout(2500)
            btn = pg.evaluate("(() => { const b = document.querySelector('#sc-view .sc-mine'); const r = b.getBoundingClientRect(); return { small: b.classList.contains('small'), t: b.innerText, x: r.left, y: r.top } })()")
            ok(btn["small"] and "Другая" in btn["t"] and btn["x"] > w * 0.6 and btn["y"] > h * 0.6,
               f"картинка выбрана (хранилища нет — помним в памяти): кнопка «Другая» — в правом нижнем углу {btn}")
            if SHOT: pg.screenshot(path=SHOT + "/scene-mine.png")
        else:
            ok(ln is None, "узкое окно — строки у лампочки нет, чтобы не теснить")
        ok(not errs, f"без ошибок на странице: {errs[:2]}")
        pg.close()
    b.close()

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «Образы»: плеер в «Музыке», строка о режиме, живая своя картинка")
