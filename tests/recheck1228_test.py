"""Последняя перепроверка перед 1.3 (26.12, 44 задания ×5 в двух режимах: 176 и 176 из 220). Общие слои, а не фразы:
напоминание с названным временем ставит программа; отговорка «в реальном времени» — только с отрицанием; ход не кончается на «сейчас поищу»;
запрос поиска — с ближайшим годом; глава закона — по текстам статей; сайт без спроса не создаётся; «следи за сайтом» — «Дозор»; навык мастерской — задача;
сумма и род названы — записать, а не спрашивать; «не сделал» у героини — «не сделала»."""
import datetime as dt, json, os, subprocess, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import answer_rules as A, gender, quality_answer as Q, when  # noqa: E401,E402
NOW = dt.datetime(2026, 12, 26, 12, 0)
yes = {"Прекрасно, всё хорошо. Заказывай. Напомни мне вечером заказать цветы у Насти.": "Заказать цветы у Насти", "Спасибо! И напомни завтра в 10 полить цветы": "Полить цветы",
       "Ладно, напомни через 20 минут выключить духовку": "Выключить духовку", "Понял тебя. Поставь будильник на 7": "Будильник",
       "Хороший фильм. Напомни в понедельник в 9 позвонить врачу, хорошо? Спасибо.": "Позвонить врачу"}
for q, w in yes.items():
    r = when.reminder_in(q, NOW)
    ok(bool(r) and r["text"] == w and r["at"] > NOW, f"«{q[:60]}» — время считает программа: {r and (r['text'], str(r['at']))}")
no = ["Ты не напомнила мне вчера.", "Скажи, а напомни мне, как звали её мужа?", "Ну хорошо, напомни мне про молоко", "Мама сказала: напомни вечером про торт",
      "Если будет дождь, напомни взять зонт завтра", "Когда приду, напомни завтра в 9 про отчёт", "Отлично. Напомни, что мы решили", "Не надо, отмени. Напомнишь потом",
      "Напиши письмо Ивану. Напомни ему завтра в 9 про договор.", "Составь сообщение маме: «Привет! Напомни мне завтра в 9 про лекарства»", "Нет, забудь. Напомни мне завтра в 9 уже неактуально",
      "Я передумала. Напомни мне завтра в 9 не нужно", "Удали старое. Напомни завтра в 9 про врача убери", "Напомни завтра в 9 позвонить врачу"]
bad = [q for q in no if when.reminder_in(q, NOW)]
ok(not bad, f"времени нет, условие, вопрос, отказ, другому; чистое «напомни…» берёт быстрая команда; задето: {bad}")
ok(when.reminder_in("Приехали. Напомни мне в 18:30 позвонить", NOW)["at"].strftime("%H:%M") == "18:30", "время с двоеточием")
ask = ["Во сколько напомнить?", "Вечером — это примерно в 18:00?", "Уточни, пожалуйста, на какое время вечером напомнить?", "Поставлю. Когда именно?", "На 19:00?"]
say = ["Напомню сегодня в 19:00.", "Поставила на вечер. Что-то ещё?", "Поправляйтесь! Как вы себя чувствуете?", "Заказать сама не могу. Подсказать магазин?"]
ok(all(when.asks_time(x) for x in ask) and not any(when.asks_time(x) for x in say), "переспрос времени узнаём, обычный вопрос — нет")
ok(when.every_minutes("каждые полчаса") == 30 and when.every_minutes("раз в 15 минут") == 15 and when.every_minutes("раз в час") == 60 and when.every_minutes("каждый день") is None,
   "«каждые полчаса», «раз в 15 минут» — минуты; дни — не сюда")
ok(not Q.looks_like_refusal("Счётчик завершённых дел: виден в реальном времени.") and not Q.looks_like_refusal("Не только считает, но и показывает в реальном времени.")
   and Q.looks_like_refusal("Я не вижу курс в реальном времени.") and Q.looks_like_refusal("У меня нет доступа к интернету."), "«в реальном времени» — отговорка только с отрицанием")
for t, w in (("Записала адрес. Сейчас поищу маршрут.", True), ("Сначала запомню адреса, потом поищу маршрут.", True), ("Смотрю конкретные варианты с ванной, чтобы не попасть на хостел.", True),
             ("Теперь загляну на второй сайт.", True), ("Открываю страницу с ценами.", True),
             ("Самый дешёвый билет — 5 400 ₽. Скажите дату, и я уточню цену.", False), ("Курс — 92 рубля. Хотите, я найду обменник поблизости.", False),
             ("Ответ: 42. Найду подтверждение, если важно.", False), ("Лучший вариант — отель у парка. Проверю отзывы.", False), ("Советую первый вариант, он тише. Сейчас сравню отзывы.", False),
             ("Нашла две гостиницы рядом с вокзалом. Посмотрю ещё.", False), ("Загружаю страницу музея.", True), ("Нашла сайт. Сейчас прочитаю условия.", True),
             ("Нашла несколько вариантов. Сейчас сравню.", True), ("Билетов нет. Посмотрю другие даты.", False),
             ("Дешевле всего Astra — 3671 рубль за ночь.", False), ("Маршрут такой: автобус 100 до площади Победы.", False), ("Поискать ещё?", False)):
    ok(Q.stalled(t) == w, f"{'обрыв' if w else 'итог'}: «{t[:50]}»")
ok("2027" in A.search_year("номер в Праге с 1 по 14 января", "гостиница Прага 2026", NOW) and "2026" in A.search_year("что было в январе", "новости январь 2026", NOW)
   and "2026" in A.search_year("отель в Праге на 30 декабря", "отель Прага 2026", NOW) and "2026" in A.search_year("отель, январь 2026", "отель 2026", NOW)
   and A.search_year("", "курс 2026", NOW) == "курс 2026", "год поиска: прошедший месяц и будущая поездка — следующий; прошлое, названный год, этот месяц — как есть")
ok(A.law_unsourced("Поясни про главу 39 ГК РФ.", "Глоссарий: «ГК РФ» — Гражданский кодекс.", ()) and not A.law_unsourced("Поясни про главу 39 ГК РФ.", "Какой именно вопрос?", ()),
   "короткий ответ о главе закона без поиска — тоже искать")
M = "Лира, запиши в доход (зарплата) 54788,89 руб., а в расход - 40000 руб."
ok(Q.money_unwritten(M, "На что был расход?", ["app_help"]) and Q.money_unwritten(M, "А расход на что?", ["money_add"]) and not Q.money_unwritten(M, "Записала. Ещё что-то?", ["money_add"] * 2)
   and not Q.money_unwritten("Запиши в расходы такси 300, оплатил картой 4276", "Записала 300. Всё?", ["money_add"])
   and not Q.money_unwritten("Запиши в расходы 1 500, 25.12", "Записала. Всё верно?", ["money_add"]) and not Q.money_unwritten("Запиши расход 900 руб, получил чек 14", "Записала. Верно?", ["money_add"])
   and not Q.money_unwritten("Отметь в файле расходов строку 5, пожалуйста", "Какой файл открыть?", []) and not Q.money_unwritten("Запиши в расходы кофе", "Сколько стоил?", []) and not Q.money_unwritten("Сколько я внёс в расходы 5 мая?", "За какой год?", []), "сумма и род названы — записать; суммы нет или вопрос — спросить можно")
ok(gender.feminine("Поправлюсь: на самом деле я этого не сделал. Скажите ещё раз — сделаю.").count("сделала") == 1 and "ещё не сделала" in gender.feminine("Поправлюсь: ещё не сделал — жду ответа.")
   and gender.feminine("Он ещё не сделал.") == "Он ещё не сделал." and gender.feminine("Пётр — пока не сделал отчёт. Муж: ещё не купил хлеб.") == "Пётр — пока не сделал отчёт. Муж: ещё не купил хлеб.", "у героини — «не сделала»; о других — как есть")

past = ("Какая погода была в январе", "Сколько стоил билет в марте", "Прошлым летом в июле был концерт", "номер журнала за март", "Квартиры в сентябре подешевели?", "Почему рейс задержали в июле",
        "Кто выступал на фестивале в августе", "Какой концерт прошёл в апреле", "Подорожало ли жильё в марте", "Отзывы о гостинице, писали в феврале")
bad = [q for q in past if "2027" in A.search_year(q, "запрос 2026", NOW)]
ok(not bad, f"о прошлом — год как есть; задето: {bad}")
ahead = ("Мы были в Казани, теперь хочу в Питер в мае, найди билеты", "Найди в Праге самый дешёвый номер в гостинице с ванной на два дня где-то с 1 по 14 января.", "Забронируй отель в Сочи в июле",
         "Какие концерты будут в марте", "Летим в Стамбул в феврале, какая там погода?")
bad = [q for q in ahead if "2026" in A.search_year(q, "запрос 2026", NOW)]
ok(not bad, f"о поездке впереди — ближайший год; мимо: {bad}")

# страница-оглавление: тексты статей — с того же сайта
import tools_web as W  # noqa: E402
TOC = "<h1>Глава 39</h1>" + "".join(f"<p><a href='/a{i}'>Статья {i}. Заголовок {i}</a></p>" for i in range(779, 784))
real = W.httpx.get
W.httpx.get = lambda u, **k: types.SimpleNamespace(text=f"<p>Меню</p><h1>Статья {u[-3:]}. Заголовок {u[-3:]}</h1><p>Подлинный текст статьи {u[-3:]}: исполнитель оказывает услуги лично, заказчик платит.</p>",
                                                   raise_for_status=lambda: None, url=u if u[-3:] != "782" else "https://evil.ru/782", content=b"x", headers={"content-type": "text/html"}) if u[-3:] != "783" else (_ for _ in ()).throw(OSError("нет"))
out = W.toc_texts(TOC, "https://x.ru/toc", "Поясни про главу 39 ГК РФ")
ok("Подлинный текст статьи 779" in out and "Меню" not in out and "не додумывай: Статья 782. Заголовок 782; Статья 783" in out, "оглавление главы: тексты статей прочитаны, об остальных — только названия")
ok(W.toc_texts(TOC, "https://x.ru/toc", "Что на этом сайте?") == "" and W.toc_texts("<p>" + "текст " * 100 + "</p>" + TOC, "https://x.ru/toc", "глава 39") == "", "не о главе или текст уже на странице — без лишних чтений")
W.httpx.get = real

import skills as S  # noqa: E402
sk = S.Skills(types.SimpleNamespace(get=lambda *a: None))
note, body = sk.use("slides", in_task=False), sk.use("slides")
ok(S.is_task_note(note) and "Папка не названа" not in note and not S.is_task_note(body) and "slides.html" in body, "навык мастерской: в разговоре — указание поставить задачу, в задаче — шаги")

alone = sk.use("slides", in_task=False, tasks=False)
ok(not S.is_task_note(alone) and "запусти start_task" not in alone and "slides.html" in alone, "задачи выключены — навык отдаёт шаги, а не отсылает в никуда")
import tools_sites as TS, tools_tasks as TT, tools_remind as TR  # noqa: E401,E402
from tools_base import ToolError  # noqa: E402


def err(fn, *a):
    try:
        fn(*a)
    except ToolError as e:
        return str(e)
    return ""


made = []
sites = types.SimpleNamespace(list=lambda: [], create=lambda *a, **k: made.append(a))
TS._sites = lambda ctx: sites
ctx = {"turn_text": lambda: "Напиши статью для моего сайта про кофе"}
ok("не создаётся" in err(TS.t_site_article, {"action": "write", "topic": "кофе"}, ctx) and "не создаётся" in err(TS.t_site_create, {"describe": "Кофейня"}, ctx) and not made,
   "просили статью, сайта нет — сайт без спроса не создаётся")
for said in ("Создай статью на мой сайт", "Хочу статью на сайт про чай"):
    c2 = {"turn_text": lambda s=said: s}
    ok("не создаётся" in err(TS.t_site_article, {"action": "write", "topic": "чай"}, c2) and "не создаётся" in err(TS.t_site_create, {"describe": "чай"}, c2), f"«{said}» — просят статью, не сайт")
both = {"turn_text": lambda: "Сделай сайт кофейни и напиши статью про кофе"}
ok("сначала site_create" in err(TS.t_site_article, {"action": "write", "topic": "кофе"}, both) and getattr(sites, "asked_article", "") != both["turn_text"](), "просили и сайт, и статью — сайт создать можно")
got = []
w = types.SimpleNamespace(watch_add=lambda a: got.append(a) or {"title": "x", "every": 1800, "kind": "page", "until": 7200, "created": 0})
for said, n in (("Следи за сайтом https://example.com каждые полчаса и скажи, если там что-то изменится.", 1), ("Проверяй https://a.ru раз в 15 минут — появится ли новое", 2),
                ("Сделай отчёт по https://a.ru", 2), ("Проанализируй сайт https://a.ru: проверяй обновления плагинов и составь план", 2),
                ("Отслеживай https://a.ru, собери все новые вакансии в файл", 2), ("Следи за новостями на https://a.ru и сделай таблицу изменений", 2), ("Следи за https://a.ru и каждое утро присылай, что нового", 2), ("Следи за https://a.ru и переводи новые статьи", 2),
                ("Проверяй https://a.ru и пришли мне выжимку нового в Word", 2), ("Последи за https://a.ru раз в 2 часа: обновится ли файл прайса", 3),
                ("Следи за записью к врачу на https://a.ru, появятся ли новые места", 4),
                ("Следи за https://a.ru и пришли мне сообщение, если цена поменяется", 5)):
    try:
        TT.t_start_task({"goal": "x"}, {"turn_text": lambda s=said: s, "watch": w})
    except Exception:  # noqa: BLE001 — дальше настоящая задача: здесь её нет
        pass
    ok_n = len(got) == n
    ok(ok_n, f"дозоров {len(got)} из {n}: «{said[:60]}»")
ok([x["every_minutes"] for x in got] == [30, 15, 120, 30, 30] and got[0]["url"] == "https://example.com", "дозор: адрес и частота — из слов человека")
src = (ROOT / "core/tools_remind.py").read_text(encoding="utf-8")
ok("время он не назвал. Сам время не выдумывай" in src, "«Кошку покормить» с when «сейчас» — спросить, когда")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
import time  # noqa: E402
t0 = time.monotonic()
for x in ("." * 30000, "... " * 8000, " " * 30000, "напомни " * 4000, "да, " * 9000, "сейчас " * 5000, "не " * 9000):
    when.parse(x), when.reminder_in(x), Q.stalled(x), Q.looks_like_refusal(x), A.search_year(x, "2026", NOW), Q.money_unwritten(x, x + "?", []), when.every_minutes(x)
ok(time.monotonic() - t0 < 3, f"точки, пробелы и повторы на 30 000 знаков ход не вешают: {time.monotonic() - t0:.2f} с")
ok("if asks_time(step_text):\n                        time_asked = True" in ea and "молчит" not in ea.split("if asks_time(")[1][:200], "переспрос — только на вопрос о часе; хвост «не поставлено» от него не зависит")
ok("ctx.append(self._remind_hint(text, turn, images))" in ea and "stalled(step_text or turn.full, text)" in ea and "money_unwritten(ask0" in ea,
   "в ходе: время напоминания — справкой, итог после обрыва, деньги")

JS = "const fs=require('fs');const s=fs.readFileSync(process.argv[1],'utf8');" \
     "const a=s.indexOf('const REFUSAL_RX ='),b=s.indexOf('\\n',a);eval(s.slice(a,b).replace('const REFUSAL_RX','globalThis.R'));" \
     "const c=s.indexOf('const FEM_LEAD ='),d=s.indexOf('\\n',c);eval(s.slice(c,d).replace('const FEM_LEAD','globalThis.F'));" \
     "console.log(JSON.stringify([R.test('счётчик виден в реальном времени'),R.test('я не вижу курс в реальном времени'),F.test('на самом деле я этого не '),F.test('Поправлюсь: ещё не '),F.test('Он ещё не ')]))"
r = subprocess.run(["node", "-e", JS, str(ROOT / "android/assets/www/app.js")], capture_output=True, text=True)
ok(r.stdout.strip() == "[false,true,true,true,false]", f"телефон: то же — отговорка и род: {r.stdout.strip() or r.stderr[-200:]}")
sc = {x["id"]: x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]}
ok("Сохранен" in sc["save_link_video"]["expect"]["any"], "экзамен: «Сохранено.» — тоже ответ")
print("ИТОГ:", "всё прошло" if not fails else f"не пройдено {len(fails)}")
sys.exit(1 if fails else 0)
