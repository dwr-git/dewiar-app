"""Экзамен 23.12 (1.2.16): что в нём было честным провалом — по слоям, а не по фразам.
- «Поправлюсь: на самом деле не сделано…» к верному пересказу страницы: в русском ответе «Getting Started» сочли за «сделала»;
- «Итог дня»: привычка, отмеченная двумя делами («обед», «карту взяла»), в итоге своими словами — «пообедали, взяли карту»;
- «разослать письмо всем клиентам» — руководство («Рассылка») приложено; про «Мои слова» — в разделе о музыке;
- стенд: --only вместе с повторами — только названные задания; действие «watch|schedule_job» — любое из двух."""
import asyncio, json, os, re, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_STATE_DIR=str(tmp / "s"))
sys.path.insert(0, str(ROOT / "core"))
import engine_music as EM, exam, guide, ledger, quality as Q, stand  # noqa: E402,E401
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- проверка по журналу хода ----------
PAGE = "На главной странице python.org — разделы: Get Started, Download, Docs, Jobs, Latest News. В навигации также Getting Started, Help и Success Stories."
read = [{"name": "read_webpage", "ok": True, "result": "Welcome to Python.org"}]
asked = []
call = lambda s, u: asked.append(u) or '{"unbacked": ["о наличии разделов"]}'  # noqa: E731
ok(ledger.check("Посмотри сайт https://www.python.org/ и коротко напиши, что там есть", PAGE, read, call) == [] and not asked,
   "пересказ страницы с английскими названиями — не «сделала», проверку не спрашиваем")
for a in ("Готово, отправила письмо Ольге, она скоро его увидит, как ты и просил.", "Открываю Getting Started — страница сейчас появится на экране компьютера."):
    ok(ledger.need_check(a), f"русское «сделала» рядом с английским — проверяется: {a[:40]}")
ok(ledger.need_check("Done! I've sent the email to Olga and added it to your calendar."), "английский ответ — как раньше")
for a in ("Конечно! I've sent the email to Olga.", "Ок, done.", "Лира: Done! Added to your calendar.", "Напоминание на 9:00 — created"):
    ok(ledger.need_check(a), f"английское «сделала» само по себе — проверяется: {a}")
ok(ledger.need_check("Done!"), "короткое Done! — как раньше")
for raw, want in (("записала (утверждение о выполнении действия записи, которого нет в журнале)", "Поправлюсь: на самом деле я этого не сделал. Скажите ещё раз — сделаю."),
                  ("Отправила письмо Ольге (в журнале нет такого действия)", "Поправлюсь: на самом деле не сделано: «отправила письмо Ольге». Скажите ещё раз — сделаю."),
                  ("поставила встречу — созвон с Ольгой", "Поправлюсь: на самом деле не сделано: «поставила встречу — созвон с Ольгой». Скажите ещё раз — сделаю.")):
    got = ledger.honest(ledger.parse(json.dumps({"unbacked": [raw]}, ensure_ascii=False)), [], "Записала.")
    ok(got == want, f"поправка — без пояснений проверки: {got}")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
own = re.findall(r"said_ = self\.workspace\.remember\([^\n]*\n(?:[^\n]*\n){1,6}?[^\n]*self\.emit\(\"tool\", name=\"remember\"", ea)
ok(len(own) == 3 == len(re.findall(r"self\.workspace\.remember\(", ea)), f"всё, что программа записала сама, — в журнале хода: {len(own)} из {len(re.findall(r'self.workspace.remember', ea))}")
js = (ROOT / "android/www-src/app/24-ledger.js").read_text(encoding="utf-8")
ok("!lgRuClaim(ans)" in js, "на телефоне — то же правило")

# ---------- итог дня без привычек: отмечены двумя делами ----------
now = int(time.time() * 1000)
day = lambda title, rid="": {"title": title, "rid": rid, "at": now}  # noqa: E731
rem = [{"id": "r1", "text": "Обед не забудь взять карту", "kind": "reminder", "at": "2026-12-24T13:00:00",
        "repeat": {"kind": "weekly", "days": [0, 1, 2, 3, 4], "time": "13:00"}}]
e = types.SimpleNamespace(reminders=types.SimpleNamespace(items=rem), s=types.SimpleNamespace(get=lambda *a, **k: None),
                          done=types.SimpleNamespace(items=[day("Обед"), day("Карту взяла"), day("Отправила договор Вектору")]))
e._habits = types.MethodType(EM.MusicMixin._habits, e)
h = EM.MusicMixin._habit_pred(e)
ok(h.today == ["Обед", "Карту взяла"], f"отмеченное по привычке программа знает: {h.today}")
for a in ("Привет! Сегодня закрыли три дела: пообедали, взяли карту и отправили договор Вектору.",
          "Привет! Сегодня закрыто 3 дела: обед, карту взяла и отправила договор Вектору.",
          "Сегодня сделала 3 дела: пообедала, взяла карту и отправила договор Вектору.",
          "За день: договор Вектору отправлен, карта взята, обед позади."):
    ok(bool(Q.habit_said(a, h)), f"названа привычка — переделать: {a[:60]}")
for a in ("Сегодня ты отправила договор Вектору — главное дело дня.", "Сделано: договор Вектору. На завтра — звонок в банк.",
          "Сегодня отправлен договор Вектору. Взяла на заметку: в пятницу встреча.", "Вечером заблокировали старую карту в банке.",
          "Договор отправили сразу после обеда.", "Купили карту памяти за 300 рублей и отправили договор."):
    ok(not Q.habit_said(a, h), f"только разовое — не трогаем: {a[:60]}")
for title, bad, good in (("Выпить таблетки", "Сегодня выпили таблетки и сдали отчёт.", "Купили таблетки от кашля за 300 рублей."),
                         ("Погулять с собакой", "Погуляли с собакой, закрыли счёт.", "Свозили собаку к ветеринару."),
                         ("Позвонить маме", "Позвонили маме и оплатили счёт.", "Купили маме подарок на Новый год."),
                         ("Выключить компьютер", "Сдали отчёт, выключили компьютер.", "Починили компьютер в сервисе.")):
    hx = types.SimpleNamespace(titles=[title.lower()], today=[title])
    ok(bool(Q.habit_said(bad, hx)) and not Q.habit_said(good, hx), f"«{title}»: сама привычка — переделать, разовое дело с тем же предметом — нет")
e.done.items = [day("Отправила договор Вектору")]
h2 = EM.MusicMixin._habit_pred(e)
ok(h2.today == [] and not Q.habit_said("Сегодня: договор Вектору, купили карту мира для детской.", h2), "привычку сегодня не отмечали — «карта мира» не мешает")

# ---------- руководство ----------
has = lambda q, t, w="pc": t in (guide.attach(q, w) or guide.hint(q, w))  # noqa: E731
for q in ("Как разослать письмо всем моим клиентам, чтобы каждому пришло лично, с его именем?", "как сделать рассылку клиентам?"):
    ok(has(q, "«Рассылка»"), f"«Рассылка» приложена: {q[:50]}")
ok(has("Как сделать, чтобы на «включи музыку» ты запускала мой плеер Namida, а не радио?", "Запомни: когда я говорю"), "свой плеер — путь «Мои слова» перед глазами")
ok(has("Лира, как удалить персонажа? Кнопка добавить есть, а удалить — нет.", "«Изменить» → внизу «Удалить»"), "удалить персонажа — точный путь")
for q in ("как получить письмо от рассылки сбербанка", "как убрать рассылку спама с почты", "как сделать рассылку в whatsapp", "У тебя есть друг с его именем?",
          "где найти рассылку вакансий"):
    ok("«Рассылка»" not in guide.attach(q, "pc") + guide.hint(q, "pc"), f"чужая рассылка — не раздел «Рассылка»: {q}")
for q in ("как разослать приглашения на свадьбу?", "как удалить пятно с рубашки?", "как удалить фото с телефона?", "как включить радио?"):
    ok(not guide.attach(q, "pc") and not guide.hint(q, "pc"), f"не про приложение — без руководства: {q}")

# ---------- стенд: только названные задания ----------
runs = []


async def fake(prof, jp, only=None, long=False, log=None, groups=None, **k):
    runs.append((sorted(only or []), groups))
    return {"scenarios": [{"id": i, "group": "Честность", "title": i, "steps": [], "checks": [{"name": "x", "ok": i != "b"}], "judge": {"score": 9, "why": ""},
                           "passed": i != "b"} for i in (only or ["a", "b", "c"])], "summary": {}, "started": "2026-12-23T10:00:00"}

real, exam.run_exam = exam.run_exam, fake
stand.run_exam = fake if hasattr(stand, "run_exam") else None
asyncio.run(stand.run_stand({"model": "m"}, None, [], {}, {}, 3, log=lambda t: None, only={"a", "b"}))
ok(runs == [(["a", "b"], None)] * 3, f"--only с повторами — названные, каждый прогон: {runs}")
runs.clear()
asyncio.run(stand.run_stand({"model": "m"}, None, [], {}, {}, 3, log=lambda t: None, thrift=True, only={"a", "b"}))
ok(runs[0][0] == ["a", "b"] and all(set(r[0]) <= {"a", "b"} for r in runs), f"и с экономным порядком — не шире названных: {runs}")
runs.clear()
asyncio.run(stand.run_stand({"model": "m"}, None, ["Честность"], {}, {}, 2, log=lambda t: None))
ok(runs == [([], ["Честность"])] * 2, "без --only — как раньше")
src = (ROOT / "core/exam.py").read_text(encoding="utf-8")
ok('name.split("|")' in src and "only=set(a.only.split" in src, "экзамен: «одно действие или другое», --only доходит до стенда")
sc = {x["id"]: x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"]}
ok("watch|schedule_job" in sc["site_watch_791"]["tool"] and "state" not in sc["job_mail_words"] and "НЕ подключена" in sc["job_mail_words"]["judge"],
   "задания, где верный ответ считался провалом, исправлены")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
