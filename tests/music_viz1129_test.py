"""1.1.0 «Музыка из частиц» (владелец 29.11: «пластинку из частиц не нужно… частицы — внутрь, вот там важнее… как может
выглядеть на виджете»): в виджете, пока играет радио, под пластинкой — эквалайзер из точек по настоящему спектру (mm_vis);
нет музыки, показ «Лира показывает» или окно свёрнуто — не рисуется и ядро не спрашивается. Плеер студии — music_player1027."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


mm = (ROOT / "ui/studio/mymusic.js").read_text(encoding="utf-8")
ok("эквалайзер из светящихся точек" in mm and "MMV.pk" in mm, "студия: эквалайзер из точек с пиками в плеере")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok("frost && cx > fx0 && cx < fx1 && y > fy0" in hud and "body.noblur #card.radio-eq:not(.holo-on) #bubble" in hud,
   "Linux без ускорения: точки за капсулой — мягкими пятнами, как сквозь матовое стекло (владелец 29.11, Ubuntu)")
import json
sys.path.insert(0, str(ROOT / "core"))
from settings import DEFAULTS
ok(DEFAULTS["music"].get("holo") is True and 'id="mm-holo-tg"' in (ROOT / "ui/settings.html").read_text(encoding="utf-8"),
   "«Образы к песням»: по умолчанию вкл., капсула «✦ Образы» в плеере студии")
ok("document.hidden || !box.offsetParent" in mm and "!x.a.env" in mm and "if (n && !s.paused) mmHolo(" in mm and "if (!L.paused) mmHolo(" in mm,
   "образ — только когда играет и страница «Музыка» открыта; не фон-«небо» (владелец 29.11: «не испортит ничего?»)")
from playwright.sync_api import sync_playwright
CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  window.VIS = 0; core.call = async (c) => c === "mm_vis" ? (VIS++, { playing: true, bands: [.9, .8, .7, .6, .5, .4, .3, .2] }) : ({});
  setTimeout(() => { core.emit("hello", { settings: { ui: { skin: "neusky" }, llm: { active: "m" }, features: {}, tts: { text_only: true } }, status: {},
    persona: "lira", personas: [{ id: "lira", name: "Лира", color: "#9BD4FF" }], reminders: [], state: "idle" }); }, 120); }; ready(); })();"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 300, "height": 540}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/hud.html").as_uri() + "?port=1&mode=card"); pg.wait_for_timeout(1200)
    ok(not pg.evaluate("document.getElementById('card').classList.contains('radio-eq')") and pg.evaluate("VIS") == 0, "тихо — эквалайзера нет, ядро не спрашиваем")
    pg.evaluate("core.emit('radio', { playing: true, station: 'Радио Jazz' })"); pg.wait_for_timeout(1500)
    r = pg.evaluate("""() => { const c = document.getElementById('rq'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;
      for (let i = 3; i < d.length; i += 4) if (d[i] > 40) n++; const o = document.getElementById('orb').getBoundingClientRect(), q = c.getBoundingClientRect(),
      bu = document.getElementById('bubble').getBoundingClientRect();
      return { on: document.getElementById('card').classList.contains('radio-eq'), n, vis: VIS, top: q.top - o.top, bottom: q.bottom - (bu.top + bu.height / 2) }; }""")
    ok(r["on"] and r["n"] > 200 and r["vis"] >= 5, f"играет радио — точки рисуются по спектру из ядра: {r}")
    ok(r["top"] > 0 and abs(r["bottom"]) <= 2, f"от низа пластинки до середины капсулы: {r}")
    pg.evaluate("core.emit('radio', { playing: false })"); pg.wait_for_timeout(1800)
    v1 = pg.evaluate("VIS"); pg.wait_for_timeout(700)
    ok(not pg.evaluate("document.getElementById('card').classList.contains('radio-eq')") and pg.evaluate("VIS") == v1, "музыка стихла — эквалайзер ушёл, опрос остановился")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:2]}")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
