"""«Рисунки» — одно место (1.1.50; владелец 07.12: «плагин генерации изображений очень круто работает… разместить в
„Лира делает сама“… там есть „Рисунки“, может как-то объединить?» и «не вижу вопросика и лампочки, у нас же в каждом
разделе есть объяснение как работает и идеи»):
— стоит «Фото» — кнопка «Рисунки» открывает его страницу: «Создать» и «Все рисунки», в меню подсвечены «Рисунки»;
  в группе «Плагины» отдельного «Фото» нет; заголовок — «Рисунки»;
— у страницы — «?» (своя справка), жучок и лампочка; у страниц других плагинов — тоже (справка из описания плагина);
— «Фото» не стоит — «Рисунки» как раньше (галерея «Художника»), и у них тоже есть «?»."""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


man = json.loads((ROOT / "data/plugins/photo/plugin.json").read_text(encoding="utf-8"))
PLUGS = [dict(id="photo", name=man["name"], icon=man["icon"], color=man["color"], installed=True, tagline=man["tagline"]),
         dict(id="artist", name="Художник", icon="🎨", color="#FF7AB6", installed=True, tagline="Лира рисует сама"),
         dict(id="kitchen", name="Кухня", icon="🍳", color="#5b8def", installed=True, tagline="Рецепты")]


def page_of(pid):
    p = next(x for x in PLUGS if x["id"] == pid)
    return {"state": "none", "tools": [], "plugin": dict(p, page=pid == "photo", made=False, settings=[], jobs=[], data=[], ui=man["ui"] if pid == "photo" else {},
                                                       description=man["description"] if pid == "photo" else "Рецепты из того, что есть в холодильнике.",
                                                       phrases=man["phrases"] if pid == "photo" else ["Что приготовить из курицы?"])}


FAKE = """(() => { window.calls = []; const PAGES = %s;
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "plugins") return { plugins: PAGES.list };
      if (c === "plugin_page") return PAGES[a.id];
      if (c === "plugin_ui") return { html: "<p>страница</p>" };
      if (c === "art_list") return { items: [{ title: "Готовим с Аней", kind: "photo", at: "2026-12-07T09:25:00", page: "Рисунки/Фото/x.png", preview: "" }] };
      if (c === "month_get" || c === "ideas_list") throw new Error("нет");
      return {}; };
    setTimeout(() => core.emit("hello", {}), 200); };
  ready(); })();""" % json.dumps({"list": PLUGS, **{p["id"]: page_of(p["id"]) for p in PLUGS}}, ensure_ascii=False)
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    st = b.new_page(viewport={"width": 1300, "height": 900}); st.on("pageerror", lambda e: errs.append(str(e)))
    st.route(re.compile(r"^https?://"), lambda r: r.abort()); st.add_init_script(FAKE)
    st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(1200)
    st.evaluate("""() => { if (!S) S = { ui: {} }; S.plugins = { on: { photo: true, artist: true, kitchen: true } };
      const w = document.querySelector('#wlc'); if (w) w.remove(); plpNav(%s); artNav(); }""" % json.dumps(PLUGS, ensure_ascii=False))
    st.wait_for_timeout(300)
    ids = st.evaluate("[...document.querySelectorAll('#nav-plugins .nav-plg')].map(b => b.dataset.plg)")
    ok("photo" not in ids and "artist" not in ids and "kitchen" in ids, f"в «Плагинах» нет отдельных «Фото» и «Художника» — они в «Рисунках»: {ids}")
    ok(st.is_visible('nav button[data-p="art"]'), "«Рисунки» в меню")
    st.click('nav button[data-p="art"]'); st.wait_for_timeout(500)
    ok(st.evaluate("document.querySelector('#p-plg').classList.contains('cur') && PLP.cur === 'photo'"), "«Рисунки» открывают страницу «Фото»")
    ok(st.evaluate("document.querySelector('nav button[data-p=\"art\"]').classList.contains('cur')"), "в меню подсвечены «Рисунки»")
    ok(st.inner_text("#plp-h1") == "Рисунки", f"заголовок — «Рисунки»: {st.inner_text('#plp-h1')!r}")
    tabs = st.evaluate("[...document.querySelectorAll('#plp .plp-tabs button')].map(b => b.textContent)")
    ok(tabs == ["Создать", "Все рисунки"], f"вкладки «Создать» и «Все рисунки»: {tabs}")
    ok(st.locator("#plp-head h1 .hbtn").count() == 3 and st.locator("#plp-head h1 .hb-bug").count() == 1 and st.locator("#plp-head h1 .hb-idea").count() == 1,
       "у «Рисунков» — «?», жучок и лампочка")
    st.click("#plp-head h1 .hbtn:not(.hb-x)"); st.wait_for_timeout(200)
    ok(st.evaluate("document.querySelector('#help').classList.contains('open')") and "Обложка и баннер" in st.inner_text("#help-body"),
       "«?» — как работают «Рисунки», с обложками")
    st.click("#help-x")
    ok('"artist":true' in st.evaluate("plpSrcdoc('<p>x</p>', PLP.page.plugin)"), "странице «Рисунков» мост говорит, что «Художник» стоит (режим «Анимация»)")
    st.click('#plp .plp-tabs button[data-tab="art"]'); st.wait_for_timeout(300)
    ok(st.locator("#plp-art .art-w").count() == 1 and st.locator("#plp-artall").count() == 0, "«Все рисунки» — галерея, без лишней кнопки")
    st.evaluate("plpOpen('kitchen')"); st.wait_for_timeout(400)
    ok(st.locator("#plp-head h1 .hb-bug").count() == 1 and st.locator("#plp-head h1 .hb-idea").count() == 1 and st.locator("#plp-head h1 .hbtn:not(.hb-x)").count() == 1,
       "у любого плагина — «?», жучок и лампочка")
    st.click("#plp-head h1 .hbtn:not(.hb-x)"); st.wait_for_timeout(200)
    ok("холодильнике" in st.inner_text("#help-body") and "курицы" in st.inner_text("#help-body"), "«?» плагина — его описание и фразы")
    st.click("#help-x")
    st.click("#plp-head h1 .hb-idea"); st.wait_for_timeout(300)
    ok(st.evaluate("document.querySelector('#p-ideas').classList.contains('cur')"), "лампочка — к «Идеям Лиры»")
    # 1.1.52, владелец (Windows): «открыл Рисунки — пустой раздел, почему нет редактора» — «Фото» не стоял. Встроенный «Фото»
    # есть — «Рисунки» ставят его по нажатию и открывают кабинет; не ставится (нет в программе) — прежняя галерея
    st.evaluate("S.plugins = { on: { artist: true } }; artNav(); window.__inst = []; const c0 = core.call.bind(core); core.call = async (c, a) => { if (c === 'plugin_install') { __inst.push(a.id); throw new Error('нет'); } return c0(c, a); };")
    st.click('nav button[data-p="art"]'); st.wait_for_timeout(500)
    ok(st.evaluate("__inst") == ["photo"] and st.evaluate("document.querySelector('#p-art').classList.contains('cur')"),
       "«Фото» не стоит — «Рисунки» пробуют поставить его; не вышло — прежняя галерея")
    st.evaluate("core.call = async (c, a) => c === 'plugin_install' ? { plugins: [] } : {}; S.plugins = { on: { artist: true } };")
    st.evaluate("const c1 = core.call; core.call = async (c, a) => { if (c === 'plugin_install') { S.plugins.on.photo = {}; return { plugins: [] }; } return c1(c, a); }; window.__plp = []; const po = window.plpOpen; window.plpOpen = (id) => { __plp.push(id); };")
    st.click('nav button[data-p="art"]'); st.wait_for_timeout(500)
    ok("photo" in st.evaluate("__plp"), "поставился — открывается кабинет «Рисунки» с редактором")
    ok(st.locator("#p-art h1 .hbtn:not(.hb-x)").count() == 1, "и у них есть «?»")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
