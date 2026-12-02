"""«Компания» → вкладки «Доска», «Сотрудники», «Как это работает» (владелец 02.12, 16:08: «нажатие на „Как это работает“
и прочее — ничего не меняет на странице… оно где-то внизу меняется… искал поручения, найти не могу»).
Было: вкладки стояли над большой карточкой компании (запуск, пульс, баланс, места), а менялось только то, что под ней, —
за экраном. Теперь вкладки переключают и карточку: «Доска» — запуск, пульс и сразу поручения; «Сотрудники» — баланс,
места, «Пригласить»; «Как это работает» — объяснение и наборы для бизнеса. Поручение видно на первом экране."""
import json, os, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
src = (ROOT / "tests/company_ui1118_test.py").read_text(encoding="utf-8")
H = {"__file__": str(ROOT / "tests/company_ui1118_test.py")}
exec(src.split('SHOT = os.environ.get("DEWIAR_SHOTS")')[0], H)          # тот же стенд: руководитель «Электро Плюс», ядро-заглушка
OWNER, CORE, SS = H["OWNER"], H["CORE"], H["SS"]
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = int(time.time())
TEAM = {"connected": True, "company": "Электро Плюс", "members": [{"id": "m1", "name": "Иван", "joined": True, "color": "#7c8cff"}],
        "tasks": [{"id": "t1", "mid": "m1", "name": "Иван", "color": "#7c8cff", "title": "Обновить прайс", "state": "new", "due_text": "пятницы",
                   "log": [], "created": now - 60}],
        "bots": [{"ch": "app", "connected": True}], "repeats": [], "leads_to": ""}

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1600, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => Promise.resolve(true) }) };")
    pg.add_init_script(CORE % (json.dumps(OWNER, ensure_ascii=False), json.dumps(SS, ensure_ascii=False)))
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('nav button[data-p=\"brain\"]').click()"); pg.wait_for_timeout(300)
    pg.evaluate("(c) => cloudFill(c)", OWNER); pg.wait_for_timeout(300)
    pg.evaluate("(t) => { const c0 = core.call; core.call = async (c, a) => c === 'team_get' ? JSON.parse(JSON.stringify(t)) : c0(c, a); TM = t; core.emit('team', t); }", TEAM)
    pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('nav button[data-p=\"team\"]').click()"); pg.wait_for_timeout(500)
    ok(pg.is_visible("#tm-tabs") and pg.get_attribute("#p-team", "data-tab") == "board", "вкладки видны, открыта «Доска»")
    vis = lambda sel: pg.evaluate(f"(() => {{ const e = document.querySelector('{sel}'); return !!e && e.getClientRects().length > 0; }})()")  # noqa: E731
    ok(vis("#tm-co .co-ov") and not vis("#tm-co .co-staff") and vis("#tm-board"), "«Доска»: запуск и пульс, под ними — поручения; баланса и мест нет")
    y = pg.evaluate("document.querySelector('#tm-board .tm-card').getBoundingClientRect().top")
    ok(pg.locator("#tm-board .tm-card").count() == 1 and y < 1000, f"поручение «Обновить прайс» — на первом экране (верх карточки {y:.0f} из 1000)")
    pg.click('#tm-tabs button[data-t="people"]'); pg.wait_for_timeout(200)
    ok(vis("#tm-co .co-staff") and not vis("#tm-co .co-ov") and not vis("#tm-board") and "Пригласить сотрудника" in pg.inner_text("#tm-co"),
       "«Сотрудники»: баланс, места и «Пригласить»; доски нет")
    pg.click('#tm-tabs button[data-t="how"]'); pg.wait_for_timeout(200)
    ok(not vis("#tm-co") and vis("#tm-howwrap") and not vis("#tm-board"), "«Как это работает»: объяснение сразу под вкладками")
    top = pg.evaluate("document.querySelector('#tm-howwrap').getBoundingClientRect().top - document.querySelector('#tm-tabs').getBoundingClientRect().bottom")
    ok(top < 120, f"…и вплотную к вкладкам, а не за экраном: {top:.0f} px")
    pg.click('#tm-tabs button[data-t="board"]'); pg.wait_for_timeout(200)
    ok(vis("#tm-co .co-ov") and vis("#tm-board"), "назад на «Доску» — всё на месте")
    if os.environ.get("DEWIAR_SHOTS"):
        pg.screenshot(path=str(Path(os.environ["DEWIAR_SHOTS"]) / "company-board.png"))
        pg.click('#tm-tabs button[data-t="people"]'); pg.wait_for_timeout(200); pg.screenshot(path=str(Path(os.environ["DEWIAR_SHOTS"]) / "company-people.png"))
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()

print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
