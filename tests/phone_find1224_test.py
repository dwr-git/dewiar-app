"""Поиск по функциям на телефоне — вверху «Всё» (1.2.14; 22.12, пользователь: «как активировать суфлёр? Я не нашёл… столько
возможностей, что теряешься»; в студии — с 1.2.12). Находит плитки, «Мой день», «Близкие», настройки и статьи словами людей
и открывает нужное; ничего не нашлось — говорит прямо; у ребёнка — только его разделы."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


w = Path(tempfile.mkdtemp()) / "www"
subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(w)], check=True, capture_output=True)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 390, "height": 780}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.goto((w / "index.html").as_uri()); pg.wait_for_timeout(1200)

    def find(q):
        pg.evaluate("() => { closeSheets(true); openApps(); }"); pg.wait_for_timeout(250); pg.fill("#pf-q", q); pg.wait_for_timeout(60)
        return pg.evaluate("[...document.querySelectorAll('#pf-res [data-pf]')].map(x => x.querySelector('b').textContent)")
    pg.evaluate("openApps()"); pg.wait_for_timeout(400)
    bx = pg.evaluate("(() => { const a = document.querySelector('#pf-q').getBoundingClientRect(), t = document.querySelector('.apps').getBoundingClientRect(); return [a.left >= 0, a.right <= innerWidth, a.bottom <= t.top, a.height >= 36]; })()")
    ok(all(bx) and pg.is_visible(".apps"), f"поле — над плитками, целиком на экране: {bx}")
    if os.environ.get("DEWIAR_SHOTS"):
        pg.screenshot(path=os.environ["DEWIAR_SHOTS"] + "/phone-find-0.png"); find("голос"); pg.screenshot(path=os.environ["DEWIAR_SHOTS"] + "/phone-find-1.png")
    for q, want in (("потратил", "Деньги: расходы и доходы"), ("будильник", "Дела и напоминания"), ("как написать маме", "Близкие"), ("пароль от вайфая", "Сейф"), ("тёмная тема", None), ("скорость голоса", None),
                    ("игры", "Досуг"), ("радио", "Радио"), ("список покупок", "Заметки"), ("синхронизация", None), ("пригласить друга", None)):
        r = find(q); ok(r and (want is None or r[0] == want or want in r[:2]), f"«{q}» — {want or 'настройка'}: {r[:3]}")
    top = pg.evaluate("() => ['голос лиры', 'написать разработчику'].map(q => (pfHits(q)[0] || {}).go)")
    ok(top == ["set:voice", "set:bug"], f"«голос Лиры» — голос, а не «Идеи Лиры»; «написать разработчику» — сообщить о проблеме: {top}")
    bad = [(q, g, w_) for q, w_ in (("трачу", "day:money"), ("тёмный режим", "set:look"), ("темы", "set:look"), ("звонки", "close"), ("чаты", "hist"), ("будильник не звонит", "set:sound"))
           for g in [pg.evaluate("q => pfHits(q).slice(0, 3).map(x => x.go)", q)] if w_ not in g]
    ok(not bad, f"другие формы и слова людей — тоже находят: {bad}")
    r = find("суфлёр"); ok(r and pg.evaluate("t => pfHits('суфлёр')[0].go", None) == "app:pc", f"«суфлёр» — он на компьютере, так и открывается: {r[:2]}")
    find("потратил"); pg.keyboard.press("Enter"); pg.wait_for_timeout(500)
    ok(pg.evaluate("[document.querySelector('#sh-day').classList.contains('on'), dayTab]") == [True, "money"], "Enter — «Мой день» → «Деньги»")
    find("тёмная тема"); pg.click("#pf-res [data-pf]"); pg.wait_for_timeout(500)
    ok(pg.evaluate("[document.querySelector('#sh-set').classList.contains('on'), setTab]") == [True, "look"], "нажали — «Настройки» → «Вид»")
    r = find("ывапрол"); ok(not r and "Ничего не нашлось" in pg.inner_text("#pf-res"), "ничего нет — сказано прямо")
    find(""); ok(pg.is_visible(".apps") and not pg.is_visible("#pf-res"), "поле очистили — снова плитки")
    pg.click("#apps-body [data-app=radio]"); pg.wait_for_timeout(400); ok(pg.evaluate("document.querySelector('#sh-radio').classList.contains('on')"), "плитки открываются как раньше")
    # по-английски — те же слова людей, а не только названия разделов
    c2 = b.new_context(locale="en-US", viewport={"width": 390, "height": 780}); pg = c2.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script("window.DW_SYS_LANG = 'en-US'"); pg.goto((w / "index.html").as_uri()); pg.wait_for_function("!!window.DW_TX", timeout=8000)
    r = pg.evaluate("['spent money', 'teleprompter', 'wifi password', 'grandma pills', 'dark theme'].map(q => (pfHits(q)[0] || {}).go)")
    ok(r == ["day:money", "app:pc", "app:safe", "app:senior", "set:look"], f"по-английски — тоже словами людей: {r}")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
