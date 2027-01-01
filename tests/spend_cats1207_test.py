"""«Платежи» → «Траты» и телефон «Мой день» → «Деньги» (1.1.52, владелец 07.12: «„Еда“ должна соотноситься с продуктами…
основные разделы — красивые иконки, сумма и процент… удобно на малом экране»):
— категория для показа одна на компьютере и телефоне: core/money.show_category и ui/assets/spend.js (DewiarSpend.show)
  дают одно и то же на одинаковых входах;
— студия: вкладки «Траты» (первая) и «Обязательные», период день/неделя/месяц, плитки с долей, нажатие — траты категории,
  в «Обязательных» — карточка «Траты за месяц»;
— телефон: те же плитки в две колонки, период, итог, удалить трату."""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import money as M  # noqa: E402
CASES = [("Еда", "Столовая"), ("Еда", "Пирожное Картошка"), ("Кофе", ""), ("Питание", "обед с коллегами"), ("продукты", "хлеб"),
         ("кафе", ""), ("Такси", ""), ("", "что-то"), ("Работа", "сервер"), ("Продукты питания", ""), ("Рестораны", "")]
py = [M.show_category(c, "expense", n) for c, n in CASES]
ok(py[:3] == ["Кафе и рестораны", "Продукты", "Кафе и рестораны"] and py[6] == "Транспорт" and py[7] == "Другое" and py[8] == "Работа", f"ядро: «Еда» по записи, своя — внутри общей (1.1.54: «Такси» — «Транспорт»), неузнанная — как есть: {py}")
now = dt.date(2026, 12, 17)               # день закреплён: 1 января (01.01.2027) месяц из одного дня ломал проверку, а не программу
items = [{"id": f"m{i}", "kind": "expense", "amount": a, "currency": "BYN", "category": c, "note": n, "date": (now - dt.timedelta(days=o)).isoformat(), "ts": i}
         for i, (a, c, n, o) in enumerate([(20, "Кофе", "кофе", 0), (7.8, "Еда", "Столовая", 0), (2.24, "Продукты", "Пирожное", 0), (48, "Такси", "Такси", 1),
                                            (100, "Работа", "Сервер", 3)])]
with sync_playwright() as p:
    b = p.chromium.launch()
    # общий модуль — те же категории, что ядро
    pg = b.new_page(); pg.clock.set_fixed_time(dt.datetime.combine(now, dt.time(12))); pg.set_content("<script>" + (ROOT / "android/assets/www/moneyparse.js").read_text(encoding="utf-8") + "</script><script>"
                   + (ROOT / "ui/assets/spend.js").read_text(encoding="utf-8") + "</script>")   # как на телефоне: с общим разбором (1.1.54)
    js = pg.evaluate("(cs) => cs.map(([c, n]) => DewiarSpend.show(c, n))", CASES)
    ok(js == py, f"телефон и студия считают категории как ядро: {[(c, a, b_) for (c, _), a, b_ in zip(CASES, py, js) if a != b_]}")
    ok(pg.evaluate("DewiarSpend.icon('Такси').includes('<svg') && DewiarSpend.hue('Продукты') === 1"), "значок по смыслу своей категории, цвет — постоянный")
    pg.close()
    # студия
    FAKE = """(() => { const ITEMS = %s;
      const ready = () => { if (!window.core) return setTimeout(ready, 5);
        core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
        core.call = async (c, a) => {
          if (c === "money_list") return ITEMS.filter(x => x.date >= a.from && x.date <= a.to).map(x => Object.assign({ cat: x.category }, x));
          if (c === "money_summary") { const l = ITEMS.filter(x => x.date >= a.from && x.date <= a.to); return { by_currency: [{ currency: "BYN", income: 0, expense: l.reduce((s, x) => s + x.amount, 0), expense_cats: [] }] }; }
          if (c === "calendar_month") return { currency: "BYN" };
          if (c === "pay_overview") return { bills: [{ id: "b1", name: "Газ", icon: "🔥", kind: "meter", archived: false, now: { s: "wait" } }], total_year: 100, year: 2026 };
          if (c === "fam_get") return { active: false };
          throw new Error("нет"); };
        setTimeout(() => core.emit("hello", {}), 200); }; ready(); })();""" % json.dumps([dict(x, category={"Кофе": "Кафе и рестораны", "Еда": "Кафе и рестораны"}.get(x["category"], x["category"])) for x in items], ensure_ascii=False)
    st = b.new_page(viewport={"width": 1300, "height": 1000}); st.clock.set_fixed_time(dt.datetime.combine(now, dt.time(12))); st.on("pageerror", lambda e: errs.append(str(e)))
    st.route(re.compile(r"^https?://"), lambda r: r.abort()); st.add_init_script(FAKE)
    st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(900)
    st.evaluate("() => { const w = document.querySelector('#wlc'); if (w) w.remove(); document.querySelector('nav button[data-p=\"pay\"]').click(); }"); st.wait_for_timeout(1200)
    tabs = st.evaluate("[...document.querySelectorAll('#py-tabs button')].map(b => b.textContent)")
    ok(tabs[:2] == ["Траты", "Обязательные"] and st.locator("#py-tabs button.on").inner_text() == "Траты", f"вкладки: «Траты» первая, «Обязательные»: {tabs}")
    tiles = st.evaluate("[...document.querySelectorAll('.sp-tile')].map(t => [t.dataset.cat, t.querySelector('.sp-pct').textContent])")
    ok(tiles and tiles[0][0] == "Работа" and any(c == "Кафе и рестораны" for c, _ in tiles), f"плитки — по сумме, с долей: {tiles}")
    st.evaluate("() => document.querySelector('.sp-tile[data-cat=\"Кафе и рестораны\"]').click()"); st.wait_for_timeout(200)
    ok(st.locator(".sp-ops li").count() == 2 and st.locator(".sp-tile.on").count() == 1, "нажали плитку — ниже только её траты")
    st.evaluate("() => document.querySelector('.sp-per button[data-per=\"day\"]').click()"); st.wait_for_timeout(500)
    ok("Сегодня" in st.inner_text(".sp-nav") and st.locator(".sp-tile").count() == 2, "«День» — сегодняшние траты (кофе и столовая — одна плитка)")
    st.evaluate("() => document.querySelector('#py-tabs button[data-t=\"month\"]').click()"); st.wait_for_timeout(500)
    ok(st.locator("#sp-card").count() == 1 and "Траты за" in st.inner_text("#sp-card"), "«Обязательные» — с карточкой «Траты за месяц»")
    st.click("#sp-card"); st.wait_for_timeout(500)
    ok(st.locator("#py-tabs button.on").inner_text() == "Траты", "карточка трат — открывает «Траты»")
    st.close()
    # телефон
    tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
    shutil.copytree(ROOT / "android/assets/www", www)
    for x in ("entities.js", "rich.js", "spend.js", "privacy.js"):
        shutil.copy(ROOT / "ui/assets" / x, www / x)
    shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
    (www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)], capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    ph = b.new_page(viewport={"width": 390, "height": 844}); ph.clock.set_fixed_time(dt.datetime.combine(now, dt.time(12))); ph.on("pageerror", lambda e: errs.append(str(e)))
    ph.goto((www / "index.html").as_uri()); ph.wait_for_timeout(1000)
    ph.evaluate("(m) => { fileSave('money.json', JSON.stringify(m)); }", items)
    ph.evaluate("() => { openDone(); document.querySelector('#day-tabs button[data-t=\"money\"]').click(); }"); ph.wait_for_timeout(700)
    cols = ph.evaluate("getComputedStyle(document.querySelector('.spp .sp-tiles')).gridTemplateColumns.split(' ').length")
    ok(cols == 2 and ph.locator(".spp .sp-tile").count() >= 3, f"телефон: плитки в две колонки: {cols}")
    w = ph.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    ok(w, "телефон: без прокрутки вбок")
    ph.evaluate("() => document.querySelector('.spp .sp-tile[data-cat=\"Кафе и рестораны\"]').click()"); ph.wait_for_timeout(300)
    ok(ph.locator(".spp-it").count() == 2, "телефон: нажали плитку — её траты")
    n0 = ph.evaluate("money().length"); ph.evaluate("() => document.querySelector('.spp-it .x').click()"); ph.wait_for_timeout(200)
    ok(ph.evaluate("money().length") == n0 - 1, "телефон: трату можно удалить")
    ph.close()
    ok(not errs, f"без ошибок на страницах: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
