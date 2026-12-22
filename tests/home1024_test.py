"""Студия: «Главная» (владелец 24.10: «сделать красивую первичную страничку… иконками, как на айфоне… главное иметь
возможность здесь же включить нужное и убрать ненужное… очень стильные красивые иконки»). На живом ядре:
студия открывается «Главной»; значки ведут в свои разделы; «Настроить главную» — скрыть значок и переставить, выбор
сохраняется в ui.home_apps и переживает перезагрузку; «Сегодня» показывает ближайшее дело; Персонажи — в «Настройке»."""
import json, os, socket, subprocess, sys, tempfile, time
from datetime import datetime, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
PY = os.environ.get("DEWIAR_PY") or sys.executable
SHOTS = os.environ.get("DEWIAR_SHOTS")
REF_TAB = "(() => { const x = document.querySelector('#p-dw > .ntabs button[data-go=ref]'); return !!x && !x.hidden; })()"   # 19.11: «Рефералы» — вкладка «Dewiar.pro»
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def free():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


tmp = Path(tempfile.mkdtemp())
LLM, PORT = free(), free()
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM)])
cfg = tmp / "cfg"; cfg.mkdir()
(cfg / "settings.json").write_text(json.dumps({"persona": "lira", "audio": {"sounds": False}, "ui": {"news_seen": "99.0.0", "welcome": "done", "memory_motion": "off"},
                                               "stt": {"engine": "vosk"}, "tts": {"engine": "off"},
                                               "llm": {"active": "m", "profiles": {"m": {"name": "Мок", "kind": "openai", "base_url": f"http://127.0.0.1:{LLM}/v1", "model": "mock"}}}}))
st = tmp / "st"; st.mkdir()
soon = datetime.now() + timedelta(minutes=50)
if soon.date() != datetime.now().date():
    soon = datetime.now().replace(hour=23, minute=59)
(st / "reminders.json").write_text(json.dumps([{"id": "r1", "text": "позвонить маме", "at": soon.isoformat(timespec="seconds"), "done": False}]), encoding="utf-8")
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(cfg), DEWIAR_STATE_DIR=str(st), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
           DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_FAKE_RAM_GB="16", DEWIAR_FAKE_CORES="8")
core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--wav", str(TESTS / "silence90.wav"), "--null-audio"], env=env,
                        stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
for _ in range(150):
    time.sleep(0.2)
    if (cfg / "token").exists():
        break
time.sleep(2)
tok = (cfg / "token").read_text().strip()
errs = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1400, "height": 1000})
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        url = (ROOT / "ui/settings.html").as_uri() + f"?token={tok}&port={PORT}"
        pg.goto(url); time.sleep(3)
        ok(pg.evaluate("document.querySelector('section.cur') && document.querySelector('section.cur').id") == "p-home",
           "студия открывается «Главной»")
        ok(pg.evaluate("document.querySelector('nav button.cur') && document.querySelector('nav button.cur').dataset.p") == "home", "в меню выделена «Главная»")
        apps = pg.evaluate("[...document.querySelectorAll('#hm-apps .hm-app')].map(a => a.dataset.app)")
        ok(len(apps) == 24 and "insight" in apps and "podcast" in apps and "node" in apps and "sites" in apps and "pbot" in apps and "council" in apps and "ideas" in apps and "docs" in apps and "watch" in apps and "pad" not in apps and "folder" not in apps and "qa" in apps and "music" in apps and "modes" in apps and "kids" not in apps and "chat" in apps and "play" in apps and "ref" in apps and "pay" in apps and "vault" in apps, f"значки приложений — по умолчанию все (с 0.45 — и «Платежи», «Сейф»; с 0.57 — «Документы», с 0.58 — «Дозор», с 0.61 — «Идеи Лиры», с 0.67 — «Совет ИИ», «Бот в Telegram»; 03.11 — «Сайты»; 0.91 — «Радар»): {apps}")
        ok(pg.is_visible("#hm-council") and pg.locator("#hmc-faces i").count() >= 2, "на «Главной» — плашка «Совет ИИ» с лицами персонажей")
        ok(pg.evaluate(REF_TAB) and pg.is_visible("nav button[data-p='memory']"), "по умолчанию в меню всё на месте («Рефералы» — вкладкой «Dewiar.pro»)")
        # 13.11 (владелец: «нужна ли плашка „Совет ИИ“, чтобы всё время смотреть на неё?»): × убирает плашку, значок остаётся
        pg.hover("#hm-council"); pg.click("#hmc-x"); pg.wait_for_timeout(300)
        ok(not pg.is_visible("#hm-council") and pg.evaluate("S.ui.council_plate") is False
           and pg.locator("#hm-apps .hm-app[data-app='council']").count() == 1, "× — плашка «Совет ИИ» ушла с главной, значок в приложениях остался")
        pg.evaluate("loadHome()"); pg.wait_for_timeout(400)
        ok(not pg.is_visible("#hm-council"), "и не возвращается при обновлении главной")
        pg.evaluate("S.ui.council_plate = true; loadHome()"); pg.wait_for_timeout(400)
        ok(pg.evaluate("[...document.querySelectorAll('#hm-apps .hm-ic svg')].length") == len(apps), "у каждого значка — рисунок")
        today = pg.evaluate("document.querySelector('#hm-today').innerText")
        ok("позвонить маме" in today, f"«Сегодня» — ближайшее дело: {today[:120]!r}")
        nav = pg.evaluate("[...document.querySelectorAll('nav > *')].map(x => x.dataset.p || ('#' + x.textContent.trim()))")
        ok(nav.index("personas") > nav.index("#Настройка") and nav.index("brain") > nav.index("#Настройка"), f"Персонажи — в «Настройке»: {nav[:14]}")
        if SHOTS:
            pg.screenshot(path=f"{SHOTS}/home.png")
        # значок ведёт в раздел
        pg.click("#hm-apps .hm-app[data-app='notes'] .hm-ic"); time.sleep(0.6)
        ok(pg.evaluate("document.querySelector('section.cur').id") == "p-notes", "значок «Заметки» открывает заметки")
        pg.click("nav button[data-p='home']"); time.sleep(0.8)
        # настроить: скрыть «Блокнот», показать «Рефералы» (по умолчанию скрыт), переставить «Досуг» в начало
        pg.click("#hm-edit"); time.sleep(0.3)
        ok(pg.evaluate("document.querySelector('#hm-apps').classList.contains('edit')"), "«Настроить главную» — режим правки")
        pg.click("#hm-apps .hm-app[data-app='memory'] .hm-tg"); time.sleep(0.3)
        pg.click("#hm-apps .hm-app[data-app='ref'] .hm-tg"); time.sleep(0.3)
        ok(not pg.evaluate("document.querySelector('[data-tg=ref]').checked") and pg.is_visible("#hm-apps .hm-app[data-app='ref']"),
           "в правке скрытый значок остаётся (выключенным) — можно вернуть")
        ok(not pg.evaluate(REF_TAB), "скрыли «Рефералы» на главной — пропали и из вкладок «Dewiar.pro»")
        pg.drag_and_drop("#hm-apps .hm-app[data-app='play']", "#hm-apps .hm-app[data-app='chat']"); time.sleep(0.3)
        pg.click("#hm-edit"); time.sleep(1.2)
        saved = json.loads((cfg / "settings.json").read_text(encoding="utf-8"))["ui"].get("home_apps")
        ok(isinstance(saved, list) and "memory" not in saved and "ref" not in saved and saved.index("play") < saved.index("chat"),
           f"выбор сохранён в ui.home_apps: {saved}")
        shown = pg.evaluate("[...document.querySelectorAll('#hm-apps .hm-app')].map(a => a.dataset.app)")
        ok("memory" not in shown and "ref" not in shown and shown.index("play") < shown.index("chat"), f"после правки — «Память» и «Рефералы» скрыты, «Досуг» перед «Чатом»: {shown}")
        pg.reload(); time.sleep(3)
        again = pg.evaluate("[...document.querySelectorAll('#hm-apps .hm-app')].map(a => a.dataset.app)")
        ok(again == shown, f"после перезагрузки — так же: {again}")
        ok(pg.evaluate("document.querySelectorAll('#hm-set .hm-pill').length") >= 4, "внизу — ссылки на настройки")
        ok(not pg.evaluate(REF_TAB), "после перезагрузки «Рефералы» всё так же скрыты")
        # спрятали раздел, который открыт, — переходим на «Главную»; спрятали всё в группе — заголовка группы нет
        pg.click("#hm-edit"); time.sleep(0.2); pg.click("#hm-apps .hm-app[data-app='ref'] .hm-tg"); time.sleep(0.3); pg.click("#hm-edit"); time.sleep(0.5)
        ok(pg.evaluate(REF_TAB), "вернули значок — раздел снова на месте")
        pg.evaluate("navGo('ref')"); time.sleep(0.4)
        pg.evaluate("S.ui.home_apps = hmApps().filter(x => x !== 'ref'); hmNav()"); time.sleep(0.4)
        ok(pg.evaluate("document.querySelector('section.cur').id") == "p-home", "открытый раздел спрятали — студия на «Главной»")
        pg.evaluate("S.ui.home_apps = ['chat']; hmNav()"); time.sleep(0.2)
        ok(not pg.is_visible("nav .ng:has(+ button[data-p='calendar'])") if pg.locator("nav .ng").count() else True, "пустая группа меню — без заголовка")
        pg.evaluate("S.features = Object.assign({}, S.features, { prompter: false }); S.ui.home_apps = ['chat', 'prompter']; hmNav(); hmRender()"); time.sleep(0.2)
        ok(not pg.is_visible("nav button[data-p='prompter']") and pg.locator("#hm-apps .hm-app[data-app='prompter']").count() == 0,
           "суфлёр выключен в «Возможностях» — его нет ни на главной, ни в меню")
        # «Компания» — первой в «Работе», как бы ни стояли значки на главной (владелец 30.11, 22:51)
        pg.evaluate("S.features = Object.assign({}, S.features, { team: true, clients: true, sites: true }); S.ui.home_apps = ['chat', 'pbot', 'sites', 'clients', 'team']; hmNav()"); time.sleep(0.3)
        first = pg.evaluate("(() => { let e = [...document.querySelectorAll('nav .ng')].find(g => g.dataset.foldK === 'Работа'); e = e && e.nextElementSibling; while (e && e.tagName === 'BUTTON' && e.hidden) e = e.nextElementSibling; return e ? e.dataset.p : ''; })()")
        ok(first == "team", f"«Компания» — первой в «Работе», хоть на главной она последней: {first!r}")
        # группы меню сворачиваются и запоминают это
        pg.evaluate("S.ui.home_apps = null; S.features = Object.assign({}, S.features, { prompter: true }); hmNav()")
        pg.click("nav .ng:text-is('Настройка')"); time.sleep(0.8)
        ok(not pg.is_visible("nav button[data-p='brain']") and pg.is_visible("nav .ng:text-is('Настройка')"), "«Настройка» свернулась — разделов не видно, заголовок на месте")
        if SHOTS:
            pg.hover("nav .ng:text-is('Знания')"); time.sleep(0.3); pg.screenshot(path=f"{SHOTS}/nav.png", clip={"x": 0, "y": 0, "width": 260, "height": 1000})
        fold = json.loads((cfg / "settings.json").read_text(encoding="utf-8"))["ui"].get("nav_fold")
        ok(fold == ["Настройка"], f"свёрнутое запомнено: {fold}")
        pg.reload(); time.sleep(3)
        ok(not pg.is_visible("nav button[data-p='brain']"), "после перезагрузки — всё ещё свёрнуто")
        pg.evaluate("document.querySelector('nav button[data-p=\"brain\"]').click()"); time.sleep(0.4)
        ok(pg.is_visible("nav button[data-p='brain']") and not pg.is_visible("nav button[data-p='ears']"), "открыли раздел из свёрнутой группы — виден только он")
        pg.press("nav .ng:text-is('Настройка')", "Enter"); time.sleep(0.5)
        ok(pg.is_visible("nav button[data-p='ears']"), "развернули с клавиатуры (Enter)")
        pg.set_viewport_size({"width": 760, "height": 900}); time.sleep(0.4)
        ok(pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "узкое окно — без прокрутки вбок")
        # №1219: окно 2560 — «Главная» посередине, не прижата влево с пустой половиной справа; узкое — как было, слева
        pg.set_viewport_size({"width": 2560, "height": 1300}); pg.evaluate("document.querySelector('nav button[data-p=\"home\"]').click()"); time.sleep(0.4)
        g = pg.evaluate("(() => { const m = document.querySelector('main').getBoundingClientRect(), b = document.getElementById('hm-body').getBoundingClientRect(); return { l: b.left - m.left, r: m.right - b.right, w: b.width }; })()")
        ok(g["w"] >= 1300 and abs(g["l"] - g["r"]) < 40, f"№1219: широкое окно — «Главная» шире и посередине: {g}")
        pg.set_viewport_size({"width": 1400, "height": 1000}); time.sleep(0.3)
        g2 = pg.evaluate("(() => { const m = document.querySelector('main').getBoundingClientRect(), b = document.getElementById('hm-body').getBoundingClientRect(); return b.left - m.left; })()")
        ok(g2 < 60, f"обычное окно — как прежде, от левого края: {g2}")
        # 25.10, владелец: «в блоке „Блокнот · «Главное»“ сырой маркдаун без форматирования с решётками»
        pg.set_viewport_size({"width": 1400, "height": 1000}); pg.evaluate("document.querySelector('nav button[data-p=\"home\"]').click()"); time.sleep(0.4)
        # одним вызовом: под нагрузкой ответ ядра успевал перерисовать «Главную» между показом и чтением
        pv, n_h, n_b, n_t = pg.evaluate("""() => { HM.data.pad = { name: 'Главное', text: '# Главное\\n**Ответы для GitHub** — по одному на обращение, `можно` вставлять\\n## Шаги\\n- [x] поставить vLLM\\n- *спокойно* [ссылка](https://x.y)\\n> Спасибо за точное описание\\n```mermaid\\nflowchart TD\\nA-->B\\n```' }; hmRender(); const b = document.querySelector('#hm-pad'), n = (q) => b.querySelectorAll(q).length; return [b.innerText, n('.pv-h'), n('strong'), n('.pv-t.done')]; }""")
        ok("#" not in pv and "**" not in pv and "`" not in pv and "[x]" not in pv and "](" not in pv and "> " not in pv,
           f"блокнот на «Главной» — без решёток и звёздочек Markdown: {pv[:160]!r}")
        ok(pv.strip() and n_h >= 1 and n_b == 1 and n_t == 1,
           "заголовок, жирное и выполненная задача — с оформлением")
        if SHOTS:
            pg.locator("#hm-pad").screenshot(path=os.path.join(SHOTS, "home-pad.png"))
        b.close()
finally:
    core.terminate(); mock.terminate()
    try:
        core.wait(10)
    except subprocess.TimeoutExpired:
        core.kill()
ok(not errs, f"без ошибок JavaScript: {errs[:3]}")
print("\nИТОГ:", "все проверки прошли" if not fails else f"не прошло {len(fails)}")
sys.exit(1 if fails else 0)
