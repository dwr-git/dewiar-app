"""№1335 и идея №560 (05.12): «нет кнопки „Удалить“ в карточке сайта» — удаление пряталось во вкладке «Контакты» редактора,
двое не нашли, а Лира пообещала удалить сама (такого действия у неё нет). Теперь корзина — на карточке в «Мои сайты»,
с вопросом «Удалить сайт … совсем?»; во вкладке «Контакты» её больше нет (одна функция — одно место). Студия в Chromium."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from playwright.sync_api import sync_playwright  # noqa: E402
import settings as SET  # noqa: E402
ST = json.loads(json.dumps(SET.DEFAULTS)); ST["ui"]["preset"] = "all"; ST["ui"]["welcome"] = "done"
ITEMS = [{"id": "s1", "name": "Маржа", "tagline": "калькулятор", "updated": 1, "published": None},
         {"id": "s2", "name": "Кофейня", "tagline": "", "updated": 2, "published": {"name": "cafe", "url": "https://cafe.dewiar.pro"}}]
META = {"templates": [], "blocks": {}, "contacts": {"phone": "Телефон"}}
FAKE = """(() => { window._calls = []; window._asks = []; window._items = ITEMS;
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { _calls.push([c, a]);
      if (c === "sites_list") return { items: _items }; if (c === "sites_meta") return META;
      if (c === "sites_delete") { _items = _items.filter(x => x.id !== a.id); return { ok: true }; }
      if (c === "sites_render") return { html: "<p>x</p>" };
      if (c === "ideas_list") return { items: [], counts: {} };
      return {}; };
    setTimeout(() => core.emit("hello", { settings: ST, personas: [], persona: "lira", presets: {}, piper_voices: [] }), 150);
  };
  ready(); })();""".replace("ITEMS", json.dumps(ITEMS, ensure_ascii=False)).replace("META", json.dumps(META, ensure_ascii=False)).replace("ST,", json.dumps(ST) + ",")
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1400, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script(FAKE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1200)
    pg.evaluate("""() => { document.querySelectorAll('main > section').forEach(s => s.classList.remove('cur')); document.querySelector('#p-sites').classList.add('cur');
      window.ask = (t) => { _asks.push(t); return Promise.resolve(true); }; }""")
    pg.evaluate("() => loadSites()"); pg.wait_for_timeout(400)
    ok(pg.locator("#st-mine .st-del").count() == 2, "у каждой карточки в «Мои сайты» — кнопка «Удалить сайт»")
    lab = pg.get_attribute("#st-mine .st-del[data-id=s1]", "aria-label")
    ok(lab == "Удалить сайт «Маржа»", f"подпись для экранного диктора называет сайт: {lab!r}")
    pg.hover("#st-mine .st-cw:first-child"); pg.wait_for_timeout(250)
    ok(pg.evaluate("getComputedStyle(document.querySelector('#st-mine .st-cw:first-child .st-del')).opacity") == "1", "при наведении на карточку корзина видна")
    pg.click("#st-mine .st-del[data-id=s2]"); pg.wait_for_timeout(300)
    asks = pg.evaluate("_asks")
    ok(asks and "«Кофейня»" in asks[-1] and "снять с dewiar.pro" in asks[-1], f"сначала вопрос, с тем, что сайт снимется с публикации: {asks[-1:]}")
    calls = pg.evaluate("_calls")
    ok(["sites_delete", {"id": "s2"}] in calls, "удалён именно этот сайт")
    ok("sites_get" not in [c for c, _ in calls], "редактор не открывался — удалили прямо с карточки")
    ok(pg.locator("#st-mine .st-card").count() == 1, "карточка исчезла из списка")
    pg.evaluate("() => { window.ask = (t) => { _asks.push(t); return Promise.resolve(false); }; }")
    pg.click("#st-mine .st-del[data-id=s1]"); pg.wait_for_timeout(300)
    ok(pg.locator("#st-mine .st-card").count() == 1, "«Отмена» — сайт остаётся")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
js = (ROOT / "ui/studio/sites.js").read_text(encoding="utf-8")
ok('id="st-delsite"' not in js, "во вкладке «Контакты» редактора удаления больше нет — одно место")
ok("return stDeleteSite();" in js, "«удали сайт» в поле «Сказать Лире» по-прежнему спрашивает и удаляет открытый сайт")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
