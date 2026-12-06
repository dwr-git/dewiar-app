"""Пульт, лента «Сегодня» (владелец 06.12, снимок: «из радара часто самая нижняя новость обрезается»): в ленту справа от
циферблата влезает не всё — показываем только строки, что влезли целиком; срезанной наполовину строки нет.
И полоса «Лира · на связи» (владелец: «нефункциональное… настройки появлялись бы прямо в кнопке „Пульт“ — чище экран»):
полосы нет, настройки — значком на вкладке открытого Пульта; значок «Образов» — тонкий контур, как облачко рядом."""
import json, os, re, sys, time, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = int(time.time())
DAY = [{"k": "radar", "ts": now - (i + 1) * 25 * 60, "t": f"Новость {i + 1}: длинный заголовок статьи про нейросети, редакторы, публикации и гайды по стилю — две строки"} for i in range(5)]
FAKE = """window.apiCalls = []; window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => { apiCalls.push([k, ...a]);
  if (k === 'pad_size') return Promise.resolve([840, 560]); return Promise.resolve(true); } }) };"""
CORE = r"""
(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.connected = true;
    core.call = async (c, a) => { if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
      if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pult_data") return { notes: [], day: DAYS }; return {}; };
    setTimeout(() => core.emit("hello", { settings: { ui: { pult_seen: true }, features: {} } }), 250); };
  ready(); })();
"""
URL = (ROOT / "ui/pad.html").as_uri() + "?skin=neusky&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))
with sync_playwright() as p:
    b = p.chromium.launch()
    for h in (560, 420, 360):
        pg = b.new_page(viewport={"width": 840, "height": h}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"^https?://"), lambda q: q.abort())
        pg.add_init_script(FAKE); pg.add_init_script(CORE.replace("DAYS", json.dumps(DAY, ensure_ascii=False)))
        pg.goto(URL); pg.wait_for_timeout(1100)
        pg.evaluate("document.getElementById('pt-tab').click()"); pg.wait_for_timeout(600)
        r = pg.evaluate("""() => { const f = document.getElementById('pu-feed'); if (f.hidden) return null; const fb = f.getBoundingClientRect().bottom;
          const li = [...f.querySelectorAll('li')]; return { n: li.length, shown: li.filter(x => !x.hidden).length,
          cut: li.filter(x => !x.hidden && x.getBoundingClientRect().bottom > fb + 0.5).length }; }""")
        ok(r is not None and r["shown"] >= 1 and r["cut"] == 0, f"высота {h}: в ленте только целые строки ({r})")
        os.environ.get("PULT_SHOTS") and pg.screenshot(path=os.environ["PULT_SHOTS"] + f"/pult-feed-{h}.png")
        if h == 560:
            r = pg.evaluate("""() => ({ head: !!document.querySelector('#pult .pu-head'), gear: !!document.querySelector('#pt-tab #pu-gear'),
              vis: getComputedStyle(document.getElementById('pu-gear')).display !== 'none', title: document.getElementById('pt-tab').title,
              orbit: !!document.querySelector('#sc-tab svg circle[r="3.2"]') && !!document.querySelector('#sc-tab svg circle[r="1.4"]') })""")
            ok(not r["head"] and r["gear"] and r["vis"] and "на связи" in r["title"], f"полосы «на связи» нет, настройки — на вкладке Пульта, состояние — в подсказке ({r})")
            ok(r["orbit"], "значок «Образов» — орбита тонким контуром (выбор владельца 06.12)")
            pg.evaluate("document.getElementById('pu-gear').click()"); pg.wait_for_timeout(200)
            ok(pg.evaluate("!document.getElementById('pu-pop').hidden && document.getElementById('pt-tab').classList.contains('on')"),
               "значок на вкладке открывает настройки, Пульт остаётся открытым")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        pg.close()
    b.close()
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
