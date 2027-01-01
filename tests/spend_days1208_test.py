"""Траты по дням (владелец 08.12, «Платежи» → «Траты»: «много записей, может пагинацию или по дням… скроллю, аж
подтормаживает, длинный список уже»). Класс, а не один экран:
— одно устройство списка на компьютере и телефоне (ui/assets/spend.js: days, DAYS_PAGE): заголовок дня — «Сегодня», «Вчера»
  или «5 ноября» с днём недели и суммой дня; в строке — время и категория, дата не повторяется;
— сразу — неделя дней с тратами, «Ещё N дней» дописывает следующие (студия — не перестраивая страницу, фокус на кнопке);
  дни считаются по выбранному периоду и категории, при смене — снова с недели;
— прокрутка: высокая карточка «Трат» не размывает фон (размытие перерисовывалось на каждом кадре: замер 08.12 — кадр
  100 мс → 17 мс); размытие — только у выезжающей панели и окна, которые лежат поверх содержимого;
— английский интерфейс: «Ещё 3 дня» → «3 more days»."""
import datetime as dt, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# прошлый месяц: 17 дней с тратами, по 2 в день (одна — в другой валюте у студии), время у каждой
today = dt.date(2026, 12, 17)               # день закреплён: 1 января (01.01.2027) месяц из одного дня ломал проверку, а не программу
first_prev = (today.replace(day=1) - dt.timedelta(days=1)).replace(day=1)
items = []
for d in range(17):
    day = first_prev + dt.timedelta(days=d)
    for k in range(2):
        t = dt.datetime.combine(day, dt.time(9 + k * 8, 5 * k))
        items.append({"id": f"m{d}_{k}", "kind": "expense", "amount": 10 + d + k, "currency": "BYN", "category": ["Продукты", "Транспорт"][k],
                      "note": ["Хлеб", "Такси"][k], "date": day.isoformat(), "created": t.timestamp()})
# сегодня и вчера — для заголовков «Сегодня» и «Вчера»
for o, n in ((0, "Кофе"), (1, "Обед")):
    day = today - dt.timedelta(days=o)
    items.append({"id": f"n{o}", "kind": "expense", "amount": 5, "currency": "BYN", "category": "Кафе и рестораны", "note": n, "date": day.isoformat(),
                  "created": dt.datetime.combine(day, dt.time(12, 0)).timestamp()})

with sync_playwright() as p:
    b = p.chromium.launch()
    # общий модуль
    pg = b.new_page(); pg.clock.set_fixed_time(dt.datetime.combine(today, dt.time(12))); pg.set_content("<script>" + (ROOT / "ui/assets/spend.js").read_text(encoding="utf-8") + "</script>")
    g = pg.evaluate("""(IT) => { const S = DewiarSpend, ops = IT.slice().sort(S.newest), d = S.days(ops, x => x.amount);
      return { n: d.length, page: S.DAYS_PAGE, first: [d[0].title, d[0].sub, d[0].sum], second: [d[1].title, d[1].sub], third: [d[2].title, d[2].sub, d[2].sum, d[2].items.length],
               order: d.every((x, i) => !i || d[i - 1].iso > x.iso), clock: S.clock(IT[1]),
               late: S.clock(Object.assign({}, IT[1], { created: IT[1].created + 86400 })) }; }""", items)
    ok(g["n"] == 19 and g["page"] == 7 and g["order"], f"дни — новые сверху, по 7 на страницу: {g['n']} дней, страница {g['page']}")
    ok(g["first"][0] == "Сегодня" and re.match(r"^\w+, \d+ \w+$", g["first"][1]) and g["first"][2] == 5, f"«Сегодня» — с датой и днём недели, сумма дня: {g['first']}")
    ok(g["second"][0] == "Вчера", f"«Вчера»: {g['second']}")
    ok(re.match(r"^\d+ \w+$", g["third"][0]) and g["third"][1] in ("понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье")
       and g["third"][3] == 2 and g["third"][2] == 10 + 16 + 10 + 16 + 1, f"другие дни — «16 ноября» и день недели, сумма двух трат: {g['third']}")
    ok(g["clock"] == "17:05" and g["late"] == "", f"время в строке — когда записали в тот же день; записали назавтра — без времени: {g['clock']!r} {g['late']!r}")
    pg.close()

    # студия
    FAKE = """(() => { const ITEMS = %s;
      const ready = () => { if (!window.core) return setTimeout(ready, 5);
        core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
        core.call = async (c, a) => {
          if (c === "money_list") return ITEMS.filter(x => x.date >= a.from && x.date <= a.to).map(x => Object.assign({ cat: x.category }, x));
          if (c === "calendar_month") return { currency: "BYN" };
          if (c === "pay_overview") return { bills: [{ id: "b1", name: "Газ", icon: "🔥", kind: "meter", archived: false, now: { s: "wait" } }], total_year: 100, year: 2026 };
          if (c === "fam_get") return { active: false };
          throw new Error("нет"); };
        setTimeout(() => core.emit("hello", {}), 200); }; ready(); })();""" % json.dumps(items, ensure_ascii=False)
    st = b.new_page(viewport={"width": 1400, "height": 1000}); st.clock.set_fixed_time(dt.datetime.combine(today, dt.time(12))); st.on("pageerror", lambda e: errs.append(str(e)))
    st.route(re.compile(r"^https?://"), lambda r: r.abort()); st.add_init_script(FAKE)
    st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(900)
    st.evaluate("() => { const w = document.querySelector('#wlc'); if (w) w.remove(); document.querySelector('nav button[data-p=\"pay\"]').click(); }"); st.wait_for_timeout(1200)
    st.click("#sp-prev"); st.wait_for_timeout(900)
    v = st.evaluate("""() => ({ heads: [...document.querySelectorAll('.sp-dg h4')].map(h => h.innerText.replace(/\\s+/g, ' ')), rows: document.querySelectorAll('.sp-dg li').length,
      more: (document.querySelector('#sp-more') || {}).textContent, row: document.querySelector('.sp-dg li small').textContent,
      k: document.querySelector('.sp-k').textContent, blur: getComputedStyle(document.querySelector('.spd')).backdropFilter,
      drawer: getComputedStyle(document.querySelector('#py-drawer')).backdropFilter })""")
    ok(len(v["heads"]) == 7 and v["rows"] == 14 and v["more"] == "Ещё 7 дней", f"студия: неделя дней (7 заголовков, 14 строк) и «Ещё 7 дней»: {len(v['heads'])} {v['rows']} {v['more']!r}")
    ok(re.match(r"^17 \w+ \w+ −\d+", v["heads"][0] or "") and "34 записи" in v["k"], f"заголовок дня — дата, день недели, сумма; всего записей: {v['heads'][:1]} {v['k']!r}")
    ok(re.match(r"^\d\d:\d\d · ", v["row"]) and not re.search(r"\d+ (января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)", v["row"]),
       f"в строке — время и категория, дата не повторяется: {v['row']!r}")
    ok(v["blur"] == "none" and "blur" in (v["drawer"] or ""), f"прокрутка: карточка трат без размытия фона, выезжающая панель — с размытием: {v['blur']} / {v['drawer']}")
    tiles0 = st.evaluate("document.querySelector('.sp-tiles').outerHTML")
    st.click("#sp-more"); st.wait_for_timeout(200)
    v2 = st.evaluate("() => ({ heads: document.querySelectorAll('.sp-dg').length, more: (document.querySelector('#sp-more') || {}).textContent, foc: document.activeElement.id })")
    ok(v2["heads"] == 14 and v2["more"] == "Ещё 3 дня" and v2["foc"] == "sp-more", f"«Ещё» — следующие 7 дней, кнопка — «Ещё 3 дня», фокус на ней: {v2}")
    ok(st.evaluate("document.querySelector('.sp-tiles').outerHTML") == tiles0, "«Ещё» дописывает список, страницу не перестраивает (плитки не мигают)")
    st.click("#sp-more"); st.wait_for_timeout(200)
    ok(st.locator(".sp-dg").count() == 17 and st.locator("#sp-more").count() == 0, "все дни показаны — кнопки «Ещё» нет")
    st.evaluate("() => document.querySelector('.sp-tile[data-cat=\"Транспорт\"]').click()"); st.wait_for_timeout(300)
    ok(st.locator(".sp-dg").count() == 7 and st.locator(".sp-dg li").count() == 7, "другая категория — снова неделя дней, только её траты")
    st.click("#sp-next"); st.wait_for_timeout(900)
    heads = st.evaluate("[...document.querySelectorAll('.sp-dg h4 b')].map(b => b.textContent)")
    ok(heads[:2] == ["Сегодня", "Вчера"] or (today.day == 1 and heads[:1] == ["Сегодня"]), f"этот месяц: «Сегодня», «Вчера»: {heads}")
    st.close()

    # телефон
    www = Path(tempfile.mkdtemp()) / "www"                     # как в приложении: весь набор, со словарём перевода
    subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(www)], check=True, capture_output=True)
    for lang in ("ru", "en"):
        ph = b.new_page(viewport={"width": 390, "height": 844}); ph.clock.set_fixed_time(dt.datetime.combine(today, dt.time(12))); ph.on("pageerror", lambda e: errs.append(str(e)))
        if lang == "en":
            ph.add_init_script("window.DW_SYS_LANG = 'en-US'")
        ph.goto((www / "index.html").as_uri()); ph.wait_for_timeout(1000)
        cur = ph.evaluate("CUR"); ph.evaluate("(m) => { fileSave('money.json', JSON.stringify(m)); }", [dict(x, currency=cur) for x in items])
        ph.evaluate("() => { openDone(); document.querySelector('#day-tabs button[data-t=\"money\"]').click(); }"); ph.wait_for_timeout(600)
        ph.evaluate("() => document.querySelector('#spp-prev').click()"); ph.wait_for_timeout(400)
        r = ph.evaluate("() => ({ heads: document.querySelectorAll('.spp-dh').length, rows: document.querySelectorAll('.spp-it').length, more: (document.querySelector('#spp-more') || {}).textContent, row: document.querySelector('.spp-it small').textContent, side: document.documentElement.scrollWidth <= innerWidth + 1 })")
        if lang == "ru":
            ok(r["heads"] == 7 and r["rows"] == 14 and r["more"] == "Ещё 7 дней" and r["side"], f"телефон: та же неделя дней и «Ещё 7 дней», без прокрутки вбок: {r}")
            ok(re.match(r"^\d\d:\d\d · ", r["row"]), f"телефон: в строке — время и категория: {r['row']!r}")
            ph.evaluate("() => document.querySelector('#spp-more').click()"); ph.wait_for_timeout(300)
            ok(ph.locator(".spp-dh").count() == 14 and ph.inner_text("#spp-more") == "Ещё 3 дня", "телефон: «Ещё» — следующие 7 дней")
            n0 = ph.evaluate("money().length"); ph.evaluate("() => document.querySelector('.spp-it .x').click()"); ph.wait_for_timeout(200)
            ok(ph.evaluate("money().length") == n0 - 1, "телефон: трату по-прежнему можно удалить")
        else:
            ok(r["more"] in ("7 more days",), f"телефон по-английски: «{r['more']}»")
            ph.evaluate("() => document.querySelector('#spp-next').click()"); ph.wait_for_timeout(300)
            sub = ph.evaluate("() => [...document.querySelectorAll('.spp-dh')].slice(0, 2).map(h => h.innerText.replace(/\\s+/g, ' '))")
            ok(sub and not any(re.search(r"[А-Яа-яЁё]", x) for x in sub), f"телефон по-английски: «Сегодня», «Вчера» с датой — без русских слов: {sub}")
        ph.close()
    ok(not errs, f"без ошибок на страницах: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
