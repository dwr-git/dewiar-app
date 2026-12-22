"""22.12, владелец: «ставлю напоминание, а потом лезу проверять, точно ли оно установилось… переносы — хаос… кнопочка „просмотреть“».
Живая страница телефона, настоящее хранилище напоминаний: поставить — карточка «Посмотреть / Отменить», «Посмотреть» открывает саму
запись; переносы словами — было → стало, запись одна и та же (id, текст, повтор); вопрос «Какое?» и ответ; «верни»; «отмени» после
переноса не снимает напоминание; действие модели «перенести» (dela move) и «поставить» при просьбе перенести; правка заметки (№1562)."""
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
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
shutil.copytree(ROOT / "ui/assets/arcade", www / "arcade", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
errs, SHOT = [], os.environ.get("DEWIAR_SHOTS")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 400, "height": 820}, timezone_id="Europe/Minsk", device_scale_factor=2)
    pg = ctx.new_page(); pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.clock.install(time="2026-12-22T15:20:00+03:00")
    pg.goto((www / "index.html").as_uri()); pg.clock.run_for(1500); pg.wait_for_timeout(300)

    def say(t):
        """Сказать — как человек: через ask(); ответ, карточка и что стоит в хранилище."""
        pg.evaluate("t => { window.__p = ask(t).catch(e => String(e)); }", t); pg.clock.run_for(900); pg.wait_for_timeout(120)
        return pg.evaluate("() => ({ say: saidLast(), card: document.querySelector('#card').innerText })")

    def store():
        return {x["title"]: x for x in json.loads(pg.evaluate("D.alarms()"))}

    def at(t):
        x = store().get(t)
        return pg.evaluate("t => { const d = new Date(t); return `${d.getDate()}.${d.getMonth() + 1} ${d.getHours()}:${pad(d.getMinutes())}`; }", x["at"]) if x else None

    r = say("Напомни мне завтра в 9 позвонить врачу")
    ok(at("Позвонить врачу") == "23.12 9:00" and "Посмотреть" in r["card"] and "Отменить" in r["card"], f"поставлено, в карточке — «Посмотреть» и «Отменить»: {r}")
    if SHOT: pg.screenshot(path=str(Path(SHOT) / "rem-set1222.png"))
    pg.click("#card button:has-text('Посмотреть')"); pg.clock.run_for(500); pg.wait_for_timeout(200)
    ok(pg.input_value("#rm-text") == "Позвонить врачу" and pg.input_value("#rm-date") == "2026-12-23" and pg.input_value("#rm-time") == "09:00",
       "«Посмотреть» — сама запись: текст, дата, время")
    if SHOT: pg.screenshot(path=str(Path(SHOT) / "rem-see1222.png"))
    pg.evaluate("closeSheets()"); pg.clock.run_for(600)
    rid = store()["Позвонить врачу"]["id"]
    r = say("перенеси его на пятницу")
    ok(at("Позвонить врачу") == "25.12 9:00" and "было завтра в 09:00" in r["say"] and "стало" in r["say"] and "Вернуть" in r["card"], f"«его» — оно, день новый, час прежний, видно было → стало: {r['say']}")
    ok("завтра, 9:00" in r["card"] and "25" in r["card"] and "пятница, 9:00" in r["card"], f"в карточке — листок с новым днём и прежнее время: {r['card']!r}")
    if SHOT:
        for sk in ("neusky", "neon", "jade", "neu"):
            pg.evaluate("s => { S.skin_auto = false; S.skin = s; applyLook(); }", sk); pg.clock.run_for(300); pg.wait_for_timeout(150)
            pg.screenshot(path=str(Path(SHOT) / f"rem-move-{sk}.png")); pg.evaluate(f"remEdit('{rid}')"); pg.clock.run_for(500); pg.wait_for_timeout(200)
            pg.screenshot(path=str(Path(SHOT) / f"rem-see-{sk}.png")); pg.evaluate("closeSheets()"); pg.clock.run_for(500)
    r = say("нет, лучше в 11")
    ok(at("Позвонить врачу") == "25.12 11:00", f"поправка следом — тот же день: {r['say']}")
    r = say("верни")
    ok(at("Позвонить врачу") == "25.12 9:00" and "Вернул" in r["say"], f"«верни» — прежнее время: {r['say']}")
    say("передвинь звонок врачу на час позже"); pg.click("#card button:has-text('Вернуть')"); pg.clock.run_for(200)
    ok(at("Позвонить врачу") == "25.12 9:00", "кнопка «Вернуть» — то же")
    say("перенеси врача на 28 декабря"); r = say("отмени")
    ok(store().get("Позвонить врачу") and store()["Позвонить врачу"]["id"] == rid and at("Позвонить врачу") == "25.12 9:00", f"«отмени» после переноса — вернуть, а не снять: {r['say']}")
    say("Напомни 24 декабря в 19 поздравить маму"); say("напоминай каждый день в 8 выпить таблетки")
    r = say("перенеси напоминание на субботу")
    ok("Какое перенести" in r["say"] and "1)" in r["say"] and at("Поздравить маму") == "24.12 19:00", f"неясно какое — вопрос: {r['say']}")
    r = say("маму")
    ok(at("Поздравить маму") == "26.12 19:00" and at("Позвонить врачу") == "25.12 9:00", f"ответ «маму» — она: {r['say']}")
    r = say("перенеси врача"); r2 = say("на понедельник в 10:30")
    ok("На когда" in r["say"] and at("Позвонить врачу") == "28.12 10:30", f"«На когда?» — ответ временем: {r2['say']}")
    r = say("передвинь таблетки на 9 утра")
    x = store()["Выпить таблетки"]
    ok(x["repeat"] == "daily" and at("Выпить таблетки") == "23.12 9:00" and "каждый день" in r["say"], f"повтор остаётся, время новое: {r['say']}")
    ok(len(store()) == 3 and store()["Позвонить врачу"]["id"] == rid, f"напоминаний столько же, id тот же: {list(store())}")

    # действие модели
    run = lambda n, a: pg.evaluate("async ([n, a]) => { const l = bigLower(n, a); return await runTool(l ? l.name : n, l ? l.args : a); }", [n, a])  # noqa: E731
    out = run("dela", {"op": "move", "find": "звонок врачу", "when": "на 30 декабря"})
    ok(at("Позвонить врачу") == "30.12 10:30" and "было" in out, f"dela move: день — новый, час — прежний: {out}")
    out = run("dela", {"op": "move", "find": rid, "when": "2026-12-31T08:15", "new_text": "Позвонить врачу Петровой"})
    ok(at("Позвонить врачу Петровой") == "31.12 8:15" and len(store()) == 3, f"по id, ISO, новый текст: {out}")
    out = run("dela", {"op": "move", "find": "таблетки", "when": "в пятницу"})
    ok(out.startswith("Не перенесено") and "повторяется" in out and store()["Выпить таблетки"]["repeat"] == "daily", f"повтор на другой день — спросить: {out}")
    out = run("dela", {"op": "move", "find": "стоматолог", "when": "завтра"})
    ok(out.startswith("Ошибка") and len(store()) == 3, f"нет такого — честно: {out}")
    pg.evaluate("turnAsk = 'перенеси маму на воскресенье, пожалуйста'")
    out = run("set_reminder", {"text": "Поздравить маму", "when": "в воскресенье в 19:00"})
    ok(at("Поздравить маму") == "27.12 19:00" and len(store()) == 3, f"просили перенести, а модель «ставит» — переносится имеющееся: {out}")
    pg.evaluate("turnAsk = ''")
    out = run("dela", {"op": "move", "find": "Позвонить в банк", "when": "на пятницу"})
    ok(out.startswith("Не изменено") and "похоже" in out and at("Позвонить врачу Петровой") == "31.12 8:15", f"«Позвонить в банк» — не «Позвонить врачу»: {out}")
    pg.evaluate("turnAsk = 'перенеси событие собрание в календаре на завтра и поставь напоминание позвонить в банк'")
    run("set_reminder", {"text": "Позвонить в банк", "when": "завтра в 14:00"}); pg.evaluate("turnAsk = ''")
    ok(at("Позвонить в банк") == "23.12 14:00" and len(store()) == 4, "другое дело — ставится новое, чужое не уезжает")
    pg.evaluate("D.alarmCancel(JSON.parse(D.alarms()).find(x => x.title === 'Позвонить в банк').id)")
    # другой вопрос Лиры — «давай в 10» уже не о напоминании; вопрос «Какое?» чужая фраза не закрывает переносом
    before = store(); pg.evaluate("addAlarm('Полить цветы', new Date(2026, 11, 24, 9), 'reminder', ''); history.push({ role: 'user', content: 'напиши Оле', t: Date.now() }, { role: 'assistant', content: 'Во сколько удобно созвониться с Олей?', t: Date.now() })")
    ok(pg.evaluate("remMoveQuick('давай в 10')") is None and at("Полить цветы") == "24.12 9:00", "после чужого вопроса «давай в 10» ничего не переносит")
    pg.evaluate("D.alarmCancel(JSON.parse(D.alarms()).find(x => x.title === 'Полить цветы').id)")
    ops = pg.evaluate("bigSpecs().filter(x => ['dela', 'notes'].includes(x.name)).map(x => x.parameters.properties.op.enum)")
    ok("move" in ops[0] and "edit" in ops[1] and "add" in ops[1], f"модель видит «перенести» и «поправить»: {ops}")

    # №1562: правка заметки
    pg.evaluate("saveNotes([{ id: 'n1', title: 'Склад', text: '# Склад\\nГвозди — 5 коробок\\nКраска — 2 банки', time: 1 }, { id: 'n2', title: 'Секрет', text: '---\\nlocked: true\\n---\\nтайна', time: 1 }])")
    out = run("notes", {"op": "edit", "note": "склад", "old": "гвозди — 5 коробок", "text": "Гвозди — 3 коробки"})
    t = pg.evaluate("notes().find(n => n.id === 'n1').text")
    ok(t == "# Склад\nГвозди — 3 коробки\nКраска — 2 банки" and out.startswith("Готово"), f"правка — только названного куска: {t!r} {out}")
    run("notes", {"op": "add", "note": "Склад", "text": "Лак — 1 банка"})
    ok(pg.evaluate("notes().find(n => n.id === 'n1').text").endswith("Краска — 2 банки\nЛак — 1 банка") and pg.evaluate("notes().length") == 2, "дописать — в ту же заметку, вторая не заводится")
    out = run("notes", {"op": "edit", "note": "Склад", "old": "шурупы", "text": "x"})
    ok(out.startswith("Не изменено") and "Лак" in out, f"нет такого куска — честно, с текстом заметки: {out[:80]}")
    ok("заперта" in run("notes", {"op": "add", "note": "Секрет", "text": "x"}) and "тайна" == pg.evaluate("noteBody(notes().find(n => n.id === 'n2').text)"), "запертую не трогаем")
    # №1561: «Не хватает все вне блокнота» — «Все» без Блокнота, как в студии; Блокнот — своей кнопкой
    pg.evaluate("saveNotes([{ id: 'n1', title: 'Склад', text: 'x', time: 2 }, { id: 'n3', title: 'Главное', text: 'y', time: 3, folder: 'Блокнот' }]); ntFolder = ''; dayTab = 'notes'; renderDay()")
    names = lambda: pg.evaluate("[...document.querySelectorAll('#day-body .it.note')].map(x => x.dataset.id)")  # noqa: E731
    a = names(); pg.evaluate("ntFolder = 'Блокнот'; renderDay()"); b2 = names()
    ok(a == ["n1"] and b2 == ["n3"], f"«Все» — без Блокнота, «Блокнот» — он один: {a} {b2}")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
print("ИТОГ:", "всё прошло" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
