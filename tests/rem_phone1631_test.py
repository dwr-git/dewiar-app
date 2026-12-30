"""№1631 вживую: страница телефона, настоящее хранилище напоминаний и модель, которая врёт («Перенесла напоминание на 20:47.» без единого действия и
с пометкой истории, кусочками по три знака). Разговор владельца — слово в слово; затем поправка, которую слой не понимает, — «перенесла» не звучит."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js", "i18n.data.js", "i18n.tx.js", "i18n.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
shutil.copytree(ROOT / "ui/assets/arcade", www / "arcade", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)], capture_output=True, text=True, check=True).stdout, encoding="utf-8")
TAG = "\n[ответила программа сама, без модели: сказанное здесь уже сделано — не повторяй это действие]"
reply, seen, errs = {"t": [f"Перенесла напоминание на 20:47.{TAG} Напоминание уже перенесено на 20:47.{TAG}"]}, [], []


def llm(route):
    q = route.request
    H = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"}
    if q.method == "OPTIONS":
        return route.fulfill(status=204, headers=H)
    if "messages" not in (q.post_data or ""):                      # прогрев соединения — не вопрос модели
        return route.fulfill(status=200, body="{}", headers=H)
    seen.append(json.loads(q.post_data or "{}"))
    n = len(seen) - 1; t = reply["t"][min(n, len(reply["t"]) - 1)]
    if isinstance(t, dict):
        ev = [{"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": t["name"], "arguments": json.dumps(t["args"], ensure_ascii=False)}}]}}]}]
    else:
        ev = [{"choices": [{"delta": {"content": t[i:i + 3]}}]} for i in range(0, len(t), 3)]
    route.fulfill(status=200, body="".join(f"data: {json.dumps(e, ensure_ascii=False)}\n\n" for e in ev) + "data: [DONE]\n\n", headers={**H, "Content-Type": "text/event-stream"})


with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 400, "height": 820}, timezone_id="Europe/Minsk")
    pg = ctx.new_page(); pg.on("pageerror", lambda x: errs.append(str(x))); pg.route("http://127.0.0.1:9/**", llm)
    pg.clock.install(time="2026-12-30T19:17:00+03:00")
    pg.goto((www / "index.html").as_uri()); pg.clock.run_for(1500); pg.wait_for_timeout(300)
    pg.evaluate("() => { S.llm = { base_url: 'http://127.0.0.1:9/v1', model: 'm', name: 'm', cloud: true, api_key: 'x' }; S.voice_on = false; window.__voice = []; }")

    def say(t):
        n = len(seen); seen.clear()
        pg.evaluate("t => { window.__done = 0; ask(t).catch(e => String(e)).then(() => { window.__done = 1; }); }", t)
        for _ in range(60):
            pg.clock.run_for(500); pg.wait_for_timeout(40)
            if pg.evaluate("window.__done") == 1:
                break
        return pg.evaluate("saidLast()")

    def at(t):
        x = {a["title"]: a for a in json.loads(pg.evaluate("D.alarms()"))}
        return {k: pg.evaluate("t => { const d = new Date(t); return `${d.getDate()}.${d.getMonth() + 1} ${d.getHours()}:${pad(d.getMinutes())}`; }", v["at"]) for k, v in x.items()}.get(t), len(x)

    r = say("Напомни мне через 2 1/2 часа делать такое же как в контуре Интек")
    ok(at("Делать такое же как в контуре интек") == ("30.12 21:47", 1), f"«через 2 1/2 часа» — на 21:47 и дело без «1/2 часа»: {r} {pg.evaluate('D.alarms()')[:200]}")
    r = say("через полтора часа а не в 21:47")
    ok(at("Делать такое же как в контуре интек") == ("30.12 20:47", 1) and not seen and "20:47" in r, f"поправка — сразу и без модели: {r} {at('Делать такое же как в контуре интек')} {len(seen)}")
    for t, w in (("я же сказал в 9 вечера", "21:00"), ("неправильно, завтра в 10", "10:00"), ("нет, не завтра, а сегодня в 22:15", "22:15")):
        r = say(t); a = at("Делать такое же как в контуре интек")
        ok(a[0].endswith(" " + w) and a[1] == 1 and not seen, f"«{t}» → {a}: {r}")
    pg.clock.run_for(60000); say("Напомни мне в 23:15 полить цветы")
    r = say("попозже"); ok("На когда" in r and not seen, f"«попозже» — вопрос без модели: {r}")
    r = say("на час раньше"); ok(at("Полить цветы")[0] == "30.12 22:15" and not seen, f"ответ на него — перенесено: {r}")
    r = say("удали это событие"); ok(at("Полить цветы") == (None, 1) and not seen, f"«удали это событие» — снято только что поставленное: {r}")
    pg.clock.run_for(60000); r = say("Напомни мне в 22:15 делать такое же как в контуре интек")
    # слово, которого слой не знает, — решает модель; модель врёт дважды: ни «перенесла», ни пометки человек не видит
    r = say("через полтора часа сделай, балда ивановна, а не в 22:15")
    ok(len(seen) >= 2 and "еренес" not in r and "ответила программа" not in r and "этого я пока не сдела" in r and r.count("Не получилось") == 1 and "Поправлюсь" not in r, f"модель соврала дважды — правда один раз: {r!r} ({len(seen)} запросов)")
    ok("ответила программа" not in pg.evaluate("document.querySelector('#answer, .answer, body').innerText"), "служебной пометки на экране нет")
    # со второго раза модель делает — человек слышит только итог
    say("Напомни мне в 23:00 проверить двери")
    reply["t"] = ["Перенесла на 23:30.", {"name": "dela", "args": {"op": "move", "find": "двери", "when": "в 23:30"}}, "Перенесла: «Проверить двери» — сегодня в 23:30."]
    r = say("на 23:30 его сделай, балда ивановна")
    ok(at("Проверить двери")[0] == "30.12 23:30" and r.count("еренесла") == 1, f"сделала со второго раза — сказано один раз: {r}")
    # обычный разговор сразу после напоминания: чужие «готово» и «перенесли» — не ложь, ответ модели — целиком (ревью 1.4.6)
    for i, (t, m) in enumerate((("в 9 вечера футбол, кто играет", "Играют Динамо и Спартак. Матч перенесли на 21:30."), ("завтра в 10 экзамен у Кати", "Готово! Желаю удачи."),
                                ("в 9 вечера футбол", "Приятного просмотра! Я перенесла бы ужин пораньше."))):
        pg.clock.run_for(60000); say(f"Напомни мне в 23:{40 + i} проверить окно {i}"); reply["t"] = [m]; r = say(t)
        ok(" ".join(r.split()) == m, f"«{t}» — ответ целиком: {r!r}")
    for m in ("Время изменено на 23:30.", "Сделано, теперь стоит на 23:30.", "Готово."):
        pg.clock.run_for(60000); say("Напомни мне в 23:50 проверить газ"); reply["t"] = [m]; r = say("на 23:30 его сделай, балда ивановна")
        ok("этого я пока не" in r and "23:30" not in r and "Готово" not in r, f"«{m}» без действия — правда: {r!r}")
    # пометка внутри правды вычищается, скобки обычного ответа остаются
    reply["t"] = [f"Вот список [3 пункта] и ссылка [тут].{TAG} Всё [от"]
    r = say("расскажи про космос подробнее")
    ok(" ".join(r.split()) == "Вот список [3 пункта] и ссылка [тут]. Всё [от", f"обычные скобки целы: {r!r}")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:2]}")
print("ИТОГ:", "всё прошло" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
