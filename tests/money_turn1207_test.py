"""Трата на телефоне — ход целиком (1.1.53; владелец 07.12, №1374–1375: «с затратами просто позорище»):
— №1375 «купил два за 2 руб 10 коп минералку» — без модели, тем же разбором, что на компьютере: одна запись 2,10, «что» —
  «минералку», одна фраза программы (не «Записала… Готово, записала…»);
— модель сказала «Записала…» до записи и потом вызвала money_add — «записала» до записи не показано, итог говорит программа
  по настоящему результату, второго круга модели нет;
— №1374 модель дважды «Записала: продукты в Евроопте — 21,00 руб.», а money_add так и не вызвала — запись делает
  программа (сумма — из её же слов), без «Поправлюсь: …» с цитатой неправды;
— «Записала трату.» без суммы и без записи — честно: «трата не записалась — скажите сумму»;
— «я не говорил две штуки» — пометка поправлена сразу, без «Подтверди — и внесу»; удаление и смена суммы — с вопросом;
— «Поправлюсь» не цитирует сказанную неправду (ledger.fix_short)."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f in ("entities.js", "spend.js", "i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
STUB = """(script) => { window.__calls = 0; window.__checks = 0; window.__script = script; S.llm.cloud = true;
  Object.assign(S.llm, { kind: "openai", base_url: "http://127.0.0.1:9/v1", model: "chat", name: "тест" });
  window.llmStream = async (msgs, tools, onText) => {
    const sys = String((msgs[0] || {}).content || '');
    if (sys.startsWith('Проверка честности')) { __checks++; return { text: '{"unbacked": ["Записала трату"]}', calls: [] }; }
    const step = __script[Math.min(__calls, __script.length - 1)]; __calls++;
    if (onText && step.text) onText(step.text);
    return { text: step.text || '', calls: (step.calls || []).map((c, i) => ({ id: 'c' + __calls + i, name: c[0], args: JSON.stringify(c[1]) })), finish: 'stop' };
  };
  window.say = () => {}; saveMoney([]); }"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    ev = pg.evaluate

    def turn(text, script, before=None):
        ev(STUB, script)
        if before:                                # прошлый обмен (модель прочитала чек) — сумма названа там (1.1.65)
            ev("(b) => { history.push({ role: 'user', content: b[0] }, { role: 'assistant', content: b[1], t: Date.now() }); }", before)
        ev("(t) => { ask(t); }", text)
        for _ in range(60):
            pg.wait_for_timeout(150)
            if not ev("busy"):
                break
        pg.wait_for_timeout(300)
        return {"bot": ev("document.querySelector('#bot').textContent"), "m": ev("money()"), "calls": ev("__calls"), "checks": ev("__checks")}

    ok(ev("!!window.DewiarMoney"), "общий разбор трат подключён на телефоне")
    # №1375 — без модели
    r = turn("купил два за 2 руб 10 коп минералку", [{"text": "Записала: минералка, 2 штуки — 2,10 руб."}])
    m = r["m"]
    ok(r["calls"] == 0 and len(m) == 1 and abs(m[0]["amount"] - 2.1) < 0.001 and m[0]["note"] == "минералку" and m[0]["category"] == "Продукты",
       f"№1375: без модели, одна запись 2,10 «минералку»: {m} · модель звали {r['calls']} раз")
    ok(r["bot"].count("Записала") == 1 and "2 штуки" not in r["bot"] and "2,10 руб." in r["bot"], f"одна фраза программы: {r['bot']!r}")
    # модель: «Записала…» до записи, потом money_add — итог говорит программа
    CHECK = ["что на чеке?", "Чек из Евроопта, итого 21 руб."]
    r = turn("отлично, добавь в мои расходы", [{"text": "Записала: продукты в Евроопте — 21 руб.", "calls": [["money_add", {"kind": "expense", "amount": 21, "category": "Продукты", "note": "Евроопт"}]]},
                                              {"text": "Готово, записала: продукты — 21 руб."}], CHECK)
    ok(len(r["m"]) == 1 and r["m"][0]["amount"] == 21 and r["calls"] == 1, f"запись одна, второго круга модели нет: {r['m']} · кругов {r['calls']}")
    ok(r["bot"].count("Записала") == 1 and "Готово" not in r["bot"] and "21 руб." in r["bot"] and "евроопт" in r["bot"].lower(),
       f"«записала» до записи не показано, итог — программа: {r['bot']!r}")
    # №1374: модель так и не вызвала money_add — запись делает программа
    r = turn("отлично, добавь в мои расходы", [{"text": "Записала: продукты в Евроопте — 21,00 руб."}, {"text": "Записала трату: −21,00 руб., «Продукты», с пометкой «Евроопт»."}], CHECK)
    ok(len(r["m"]) == 1 and abs(r["m"][0]["amount"] - 21) < 0.001 and r["m"][0]["category"] == "Продукты",
       f"№1374: «записала» без записи — записала программа: {r['m']}")
    ok("Поправлюсь" not in r["bot"] and r["bot"].count("Записала") == 1, f"без «Поправлюсь» и цитаты неправды: {r['bot']!r}")
    # без суммы — честно
    ev("() => { history.splice(0); }")             # новый разговор: суммы в прошлом обмене нет (с ней — решает модель, №1374)
    r = turn("добавь в мои расходы", [{"text": "Записала трату."}, {"text": "Готово, трата записана."}])
    ok(not r["m"] and "Какую сумму записать" in r["bot"] and r["calls"] == 0 and "Записала" not in r["bot"],
       f"без суммы — спросить сумму (1.1.65, №1401): {r['bot']!r}")
    ev("() => { mqWait = 0; }")
    # 1.1.65 (№1401): модель записывает трату, которой человек не называл (13,71 из разговора 7-часовой давности) — не записано,
    # и «записала» не звучит: отказ — ошибка действия, журнал хода поправляет правдой
    r = turn("а почему в заметки, это же расход", [{"text": "Записала: столовая — 13,71 руб.", "calls": [["money_add", {"kind": "expense", "amount": 13.71, "category": "Кафе и рестораны", "note": "столовая"}]]},
                                                   {"text": "Готово, записала: столовая — 13,71 руб."}])
    ok(not r["m"] and "Поправлюсь: трату я не записала" in r["bot"] and "Какую сумму" in r["bot"],
       f"№1401: трата не из слов человека — не записана, и «записала» модели поправлено правдой: {r['bot']!r}")
    # поправить пометку — сразу; удалить — с вопросом
    ev("() => saveMoney([{ id: 'm1', date: isoLocal(new Date()).slice(0, 10), kind: 'expense', amount: 2.1, currency: CUR, category: 'Продукты', note: 'Минералка, 2 штуки' }])")
    fix = ev("async () => { const r = await runTool('money_fix', { ids: ['m1'], action: 'edit', note: 'Минералка' }); return [String(r), toolSay(), money()[0].note]; }")
    ok(fix[0].startswith("Исправлено") and fix[2] == "Минералка" and "Исправила" in fix[1], f"«я не говорил две штуки» — поправлено сразу: {fix}")
    dl = ev("async () => String(await runTool('money_fix', { ids: ['m1'], action: 'delete' }))")
    ok(dl.startswith("Спроси пользователя") and ev("money().length") == 1, "удалить — только после «да»")
    am = ev("async () => String(await runTool('money_fix', { ids: ['m1'], action: 'edit', amount: 5 }))")
    ok(am.startswith("Спроси пользователя"), "сменить сумму — только после «да»")
    # «Поправлюсь» — без цитаты сказанного
    h = ev("() => lgHonest(['Записала: продукты в Евроопте — 21,00 руб.'], [], 'Записала: продукты в Евроопте — 21,00 руб.')")
    ok(h.startswith("Поправлюсь: на самом деле я этого не сделал") and "Евроопт" not in h, f"«Поправлюсь» не повторяет неправду: {h!r}")
    h2 = ev("() => lgHonest(['будильник на 7'], [], 'Отменила.')")
    ok("будильник на 7" in h2, "утверждения нет в ответе дословно — называем, что не сделано")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
