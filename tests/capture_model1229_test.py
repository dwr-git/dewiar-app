"""№1607 (28.12): сказанное после значка «Записать» — что это, решает модель: мысль → «Идеи», дело → отметка, просьба → ответ;
модель не ответила — мысль всё равно в «Идеях». Страница телефона в Chromium, llmStream — заглушка."""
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



try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        r = pg.evaluate("""async (base) => {
          S.llm = Object.assign({}, S.llm, { kind: "openai", base_url: base, model: "m", api_key: "", name: "Проба", cloud: false }); saveS();
          const out = {}, sent = []; let plan = [];
          const wait = async () => { for (let i = 0; i < 100 && busy; i++) await new Promise(r => setTimeout(r, 100)); };
          llmStream = async (msgs, tools, onText) => { sent.push(JSON.stringify(msgs)); const x = plan.shift() || { text: "Хорошо." };
            if (x.fail) throw Object.assign(new Error("503"), { human: true }); if (x.text) onText(x.text); return { text: x.text || "", calls: x.calls || [], finish: "stop" }; };
          const run = async (text, p) => { plan = p; sent.length = 0; const n = notes().length; captureAt = Date.now(); await ask(text); await wait(); clearTimeout(captureHome);
            return { ideas: notes().slice(n).filter(x => x.folder === "Идеи").map(x => x.text), asked: sent.length, note: (sent[0] || "").includes("значок «Записать»") }; };
          out.stop = await run("Не надо в идеи всё подряд писать", [{ text: "Поняла, не буду." }]);
          out.done = await run("Отдал наклейки и зашёл в днс", [{ text: "Отметила." }]);
          out.idea = await run("Новый логотип в зелёных тонах", [{ calls: [{ id: "1", name: "save_note", args: JSON.stringify({ title: "Логотип", text: "Новый логотип в зелёных тонах", folder: "Идеи" }) }] }, { text: "Записала." }]);
          out.fail = await run("Книга про мальчика и маяк", [{ fail: 1 }, { fail: 1 }, { fail: 1 }]);
          S.llm.base_url = ""; out.none = await run("Сходить посмотреть на снег", []);
          return out; }""", f"http://127.0.0.1:{LLM}/v1")
        ok(r["stop"]["ideas"] == [] and r["stop"]["note"], "«не надо в идеи всё подряд писать» — ответ, а не «Идея»; модель знает о значке")
        ok(r["done"]["ideas"] == [], "«отдал наклейки» — не в «Идеи»")
        ok(r["idea"]["ideas"] == ["Новый логотип в зелёных тонах"], "мысль — в «Идеи», один раз")
        ok(r["fail"]["ideas"] == ["Книга про мальчика и маяк"], "модель не ответила — мысль не потерялась")
        ok(r["none"]["ideas"] == ["Сходить посмотреть на снег"] and r["none"]["asked"] == 0, "мозга нет — сразу в «Идеи», как раньше")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print("—" * 40)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
