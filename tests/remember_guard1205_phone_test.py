"""Телефон, владелец 05.12 (поездка на корпоратив): «Посмотри автобус… Запомни: я живу на …, а корпоратив — на …» —
«запомни» посреди фразы, быстрый путь (только с начала) не взял, модель ответила без remember — в памяти ничего. Теперь
явная просьба запомнить — гарантия программы (rememberAsked, как core quality.remember_asked): за ход ни одной записи —
факт в память кладёт приложение и говорит, что записано. Страница в Chromium, модель — заглушка (tests/mock_llm.py)."""
import os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def free():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


LLM = free()
tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM)])
time.sleep(1)


def proxy(route):
    req = route.request
    if req.method == "OPTIONS":
        return route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"})
    try:
        r = urllib.request.urlopen(urllib.request.Request(req.url, data=req.post_data_buffer, method=req.method,
                                                          headers={"Content-Type": "application/json"}), timeout=20)
        body, status, ctype = r.read(), r.status, r.headers.get("Content-Type", "application/json")
    except urllib.error.HTTPError as e:
        body, status, ctype = e.read(), e.code, "application/json"
    route.fulfill(status=status, body=body, headers={"Access-Control-Allow-Origin": "*", "Content-Type": ctype})


TRIP = "Посмотри, на каком автобусе мне ехать на корпоратив. Запомни: я живу на улице Притыцкого, 10, а корпоратив — на проспекте Победителей, 9."
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(f"http://127.0.0.1:{LLM}/**", proxy)
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        f = pg.evaluate("(t) => rememberAsked(t, new Set())", TRIP)
        ok("Притыцкого, 10" in f and "Победителей, 9" in f and "Запомни" not in f and f.startswith("Со слов пользователя:"), f"факт целиком: {f!r}")
        ok(pg.evaluate("(t) => rememberAsked(t, new Set(['remember']))", TRIP) == "", "модель сама записала — гарантия не нужна")
        for no in ("Ты запомнила мой адрес?", "не запоминай это, просто к слову: живу на Притыцкого", "Запомни: напомни завтра купить хлеб",
                   "Лира, ты запомнишь, где я живу", "Запомни для разговора: мою собаку зовут Бублик"):
            ok(pg.evaluate("(t) => rememberAsked(t, new Set())", no) == "", f"не просьба запомнить факт — {no!r}")
        ok(pg.evaluate("(t) => rememberAsked(t, new Set())", "Мой адрес Притыцкого 10. Запомни его.") == "Со слов пользователя: Мой адрес Притыцкого 10.",
           "«запомни его» — без «его»")
        pg.evaluate(f"""() => {{ Object.assign(S.llm, {{ kind: "openai", base_url: "http://127.0.0.1:{LLM}/v1", model: "chat", name: "тест" }}); S.memory = []; saveS(); }}""")
        pg.evaluate("(t) => ask(t)", TRIP)
        for _ in range(60):
            pg.wait_for_timeout(250)
            if pg.evaluate("state") == "idle" and pg.evaluate("document.querySelector('#bot').textContent"):
                break
        mem = pg.evaluate("memArr()")
        bot = pg.evaluate("document.querySelector('#bot').textContent")
        ok(any("Притыцкого" in m for m in mem), f"ход без remember — адрес в памяти: {mem[-1:] if mem else mem}")
        ok("Записано в память" in bot, f"и человек видит, что записано: {bot[-120:]!r}")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
