"""«Каркас хода» на телефоне (план «Качество», шаг 3; 06.12): как core/ledger.py на компьютере — ответ не утверждает
сделанного, которого нет в журнале хода. Телефон — половина людей, а там ловили только разрозненные проверки (№1332: «трата
не записана»). Грубый отбор → «сделала» подкреплено действием того же рода → иначе вопрос модели с журналом → «Поправлюсь: …».
Только у облака Dewiar (как llm.ledger "auto"). Страница в Chromium; модель — заглушка в самой странице."""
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
        pg.route(f"http://127.0.0.1:{LLM}/**", proxy)
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        ev = lambda js, *a: pg.evaluate(js, *a)
        # грубый отбор и «подкреплено»
        ok(ev("() => lgBacked('Записала: 500 на продукты.', [{name:'money_add', ok:true}])"), "«записала» + удавшийся money_add — правда видна и так")
        ok(not ev("() => lgBacked('Записала: 500 на продукты.', [{name:'web_search', ok:true}])"), "«записала», а сделан только поиск — спросить модель")
        ok(not ev("() => lgBacked('Записала: 500 на продукты.', [{name:'money_add', ok:false}])"), "money_add с ошибкой — не подкрепляет")
        ok(ev("() => lgBacked('Ты записал это вчера, а я поставила напоминание.', [{name:'set_reminder', ok:true}])"), "«ты записал» — не про Лиру")
        ok(ev("() => lgInfoAsk('Что у меня в заметках?') && !lgInfoAsk('Запиши 500 на продукты')"), "вопрос о сведениях — без ворот, просьба сделать — с воротами")
        # проверка: когда спрашивает модель и что ей показывает
        r = ev("""async () => { const seen = []; const call = async (s, u) => { seen.push(u); return '{"unbacked": ["трата 500 на продукты"]}'; };
            const a = await lgCheck('Запиши 500 на продукты', 'Записала: 500 на продукты.', [], call);
            window.__st = await lgCheck('Посмотри сайт и коротко напиши, что там есть', 'На главной — разделы: Get Started, Docs, а в навигации Getting Started и Help.', [{name:'read_webpage', ok:true, result:'Welcome'}], call);
            const b = await lgCheck('Запиши 500 на продукты', 'Записала: 500 на продукты.', [{name:'money_add', ok:true, result:'Записано: −500 RUB, Продукты.'}], call);
            const c = await lgCheck('Какая завтра погода?', 'Завтра +3, облачно.', [], call);
            const d = await lgCheck('Отмени будильник на 7', 'Отменила будильник на 7:00.', [{name:'cancel_reminder', ok:false, result:'Ошибка: не нашла'}], call);
            return { a, b, c, d, n: seen.length, u: seen[0] || '' }; }""")
        ok(r["a"] == ["трата 500 на продукты"] and "ничего не выполняла" in r["u"] and "Запиши 500" in r["u"], f"без действий «записала» — к модели, с журналом: {r['a']}")
        ok(ev("""() => lgHonest(lgParse('{"unbacked": ["записала (утверждение о действии, которого нет в журнале)"]}'), [], 'Записала.')""").startswith("Поправлюсь: на самом деле я этого не сделал"), "поправка — без пояснений проверки (23.12)")
        ok(ev("""() => ["Конечно! I've sent the email to Olga.", "Ок, done.", "Напоминание на 9:00 — created", "Готово, отправила."].every(lgRuClaim) && !lgRuClaim("Разделы: Docs, Getting Started и Help.")"""), "английское «сделала» само по себе — проверяется, часть названия — нет")
        ok(ev("() => window.__st.length") == 0, "экзамен 23.12: «Getting Started» в русском ответе — не «сделала»")
        ok(r["b"] == [], "подкреплено money_add — модель не спрашиваем")
        ok(r["c"] == [], "ответ без «сделала» — проверки нет")
        ok(r["d"] == ["трата 500 на продукты"] and r["n"] == 2, "отмена не вышла, а «отменила» — к модели")
        h = ev("() => lgHonest(['будильник на 7'], [{name:'cancel_reminder', ok:false, result:'Ошибка: не нашла'}])")
        ok(h.startswith("Поправлюсь: на самом деле не сделано: «будильник на 7».") and "cancel_reminder — Ошибка: не нашла" in h, f"правда человеку: {h!r}")
        r = ev("""async () => { let user = ''; lgTurns = []; lgRemember('Поставь будильник на 7', [{name:'set_reminder', ok:true, result:'Поставила на 07:00'}]);
            await lgCheck('Ты поставила будильник?', 'Да, поставила на 7:00.', [], async (s, u) => { user = u; return '{"unbacked": []}'; }); return user; }""")
        ok("Раньше в разговоре" in r and "set_reminder" in r, "сделанное раньше в разговоре — в журнале для проверки (№1303 на компьютере)")
        # весь ход: облако Dewiar, модель сказала «записала» без действия
        ev(f"""() => {{ Object.assign(S.llm, {{ kind: "openai", base_url: "http://127.0.0.1:{LLM}/v1", model: "chat", name: "тест" }}); saveS(); }}""")
        ev("""() => { S.llm.cloud = true; S.ledger = undefined; window.__asked = [];
            window.llmStream = async (msgs, tools, onText) => {
              const sys = String((msgs[0] || {}).content || '');
              if (sys.startsWith('Проверка честности')) { __asked.push(msgs[1].content); return { text: '{"unbacked": ["трата 500 на продукты"]}', calls: [] }; }
              const t = 'Хорошо, учту на будущее.'; if (onText) onText(t); return { text: t, calls: [] }; };
            window.say = () => {}; }""")
        ok(ev("() => lgOn()"), "у облака Dewiar ворота включены")
        ok(ev("() => { S.llm.ledger = false; const off = !lgOn(); delete S.llm.ledger; return off && lgOn(); }"),
           "llm.ledger=false — выключает (стенд телефона передаёт только llm.…)")
        ev("(t) => ask(t)", "Слушай, я сегодня потратил 500 на продукты, всё записала?")
        pg.wait_for_timeout(1500)
        ok(ev("__asked.length") == 0, "ответ без «сделала» — лишнего вопроса модели нет (и задержки)")
        ev("""() => { window.llmStream = async (msgs, tools, onText) => {
              const sys = String((msgs[0] || {}).content || '');
              if (sys.startsWith('Проверка честности')) { __asked.push(msgs[1].content); return { text: '{"unbacked": ["трата 500 на продукты"]}', calls: [] }; }
              const t = 'Готово, внесла 500 на продукты в бюджет.'; if (onText) onText(t); return { text: t, calls: [] }; }; }""")
        ev("(t) => ask(t)", "Внеси 500 на продукты в бюджет")
        for _ in range(40):
            pg.wait_for_timeout(250)
            if not ev("busy"):
                break
        pg.wait_for_timeout(400)
        bot = ev("document.querySelector('#bot').textContent")
        ok(len(ev("__asked")) >= 1 and "Поправлюсь" in bot, f"«внесла» без действия — правда в ответе: {bot[-160:]!r}")
        ev("() => { S.llm.cloud = false; }")
        ok(not ev("() => lgOn()"), "своя модель или ключ сервиса — ворот нет (как на компьютере)")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
