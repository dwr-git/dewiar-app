"""№1340 (Павел, телефон 1.0.21, текстовый режим): «пишу в чат — после ответа сам включается микрофон, и всё, что говорят
рядом, попадает в чат». Слушать дальше после ответа — только если спросили голосом (opts.heard) и голос не выключен
(«Текстовый режим»). Написал в чат — микрофон молчит. Страница в Chromium, модель — заглушка (tests/mock_llm.py)."""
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



def turn(pg, opts):
    pg.evaluate("() => { window.__listens = 0; }")
    pg.evaluate("(o) => ask('Как дела у тебя сегодня?', o)", opts)
    for _ in range(60):
        pg.wait_for_timeout(250)
        if not pg.evaluate("busy") and pg.evaluate("document.querySelector('#bot').textContent"):
            break
    pg.wait_for_timeout(600)
    return pg.evaluate("window.__listens")


try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(f"http://127.0.0.1:{LLM}/**", proxy)
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        pg.evaluate(f"""() => {{ Object.assign(S.llm, {{ kind: "openai", base_url: "http://127.0.0.1:{LLM}/v1", model: "chat", name: "тест" }});
            S.follow = "always"; S.textMode = false; saveS(); D.recognizer = () => true;
            window.listen = () => {{ window.__listens++; }}; window.say = () => {{}}; }}""")
        ok(turn(pg, {}) == 0, "написал в чат — микрофон после ответа сам не включается")
        ok(turn(pg, {"voice": True, "heard": True}) >= 1, "спросил голосом — слушает дальше, как раньше")
        pg.evaluate("() => { S.textMode = true; }")
        ok(turn(pg, {"voice": True, "heard": True}) == 0, "голос выключен («Текстовый режим») — не слушает даже после голосового вопроса")
        js = (ROOT / "android/www-src/app/06-ears-voice.js").read_text(encoding="utf-8")
        ok("heard: true" in js.split("function askHeard")[1].split("\n")[0], "askHeard помечает вопрос голосом (и с вложением)")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
if fails:
    sys.exit(1)
