"""«Журнал хода» (1.1.53, главное правило владельца 07.12: «ответ о сделанном строит программа по журналу хода — модель не
говорит „готово“ за программу»; шаг 1 — итог действия данными):
— «Дела» (поставить, перенести, отменить, отметить сделанным, снять отметку) и «Деньги» (записать) возвращают Done:
  текст для модели — как раньше, плюс данные (cap, op, state) и say — фраза человеку из настоящего результата;
  оговорка («час без утра/вечера») — без say: решает модель;
— dela и money дописывают к итогу «что впереди» / «за месяц» — данные не теряются;
— fast_confirm.confirm_log (llm.turnlog): итог — из say, без разбора текста; несколько действий — каждое своей фразой;
  в просьбе вопрос или «и расскажи / найди…» — говорит модель; у действия нет данных или ошибка — модель;
— класс просьб: одно и то же действие, сказанное по-разному (вежливо, с именем, с огрехом распознавания), — одна и та же
  фраза итога (она строится из результата, а не из слов просьбы);
— журнал хода (рентген): у действия — out; у ответа, сказанного программой, — said_by = program;
— переключатель llm.turnlog по умолчанию выключен (включаем по стенду ×5)."""
import os, re, sys, tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
import fast_confirm as F  # noqa: E402
import outcome as O  # noqa: E402
import tools_remind as TR  # noqa: E402
import tools_money as TM  # noqa: E402
from money import Money  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


rem = TR.Reminders(lambda it: None); rem.path = tmp / "r.json"; rem.items = []
ctx = {"reminders": rem}
at = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
r1 = TR.t_reminder({"text": "Позвонить маме", "at": at.strftime("%Y-%m-%d %H:%M")}, ctx)
o = O.out_of(r1)
ok(isinstance(r1, str) and r1.startswith("Напоминание «Позвонить маме» поставлено") and o and o["cap"] == "dela" and o["op"] == "add"
   and o["say"].startswith("Напомню завтра") and "9:00" in o["say"] and o["say"].endswith("позвонить маме.") and o["state"]["id"],
   f"«Дела» → поставить: текст для модели как раньше, а данные и фраза — из результата: {o}")
r2 = TR.t_reminder({"text": "Будильник", "at": at.replace(hour=6, minute=41).strftime("%Y-%m-%d %H:%M")}, ctx)
ok(O.say_of(r2).startswith("Будильник — ") and "6:41" in O.say_of(r2), f"будильник: {O.say_of(r2)}")
now_ = datetime.now()   # сразу после полуночи «час назад» — вчера, и следующее такое время — сегодня (прогон 12.12, 00:47)
past = max(now_ - timedelta(hours=1), now_.replace(hour=0, minute=0)).strftime("%Y-%m-%d %H:%M")
r3 = TR.t_reminder({"text": "Выпить таблетку", "at": past}, ctx)
ok(O.say_of(r3).startswith("Сегодня это время уже прошло — напомню завтра") and "выпить таблетку" in O.say_of(r3),
   f"время прошло — программа говорит это сама, а не молчит: {O.say_of(r3)}")
r4 = TR.t_reminder({"text": "Прогноз погоды", "at": at.strftime("%Y-%m-%d %H:%M"), "_guessed": ("5:30", "17:30")}, ctx)
ok(O.say_of(r4) == "" and "без «утра» или «вечера»" in r4, "час без утра/вечера — без фразы программы: решает модель")
r5 = TR.t_change_reminder({"id": O.out_of(r1)["state"]["id"], "when": "послезавтра в 10:00"}, ctx)
ok(O.say_of(r5).startswith("Перенёс: «Позвонить маме» — ") and "10:00" in O.say_of(r5), f"перенести: {O.say_of(r5)}")
r6 = TR.t_cancel_reminder({"id": O.out_of(r2)["state"]["id"]}, ctx)
ok(O.say_of(r6) == "Отменил: «Будильник».", f"отменить: {O.say_of(r6)}")
r7 = TR.t_dela({"op": "add", "text": "Купить хлеб", "at": at.replace(hour=18).strftime("%Y-%m-%d %H:%M")}, ctx)
ok(O.say_of(r7).startswith("Напомню завтра") and ("Впереди" in r7 or "впереди" in r7), "dela дописывает «что впереди» — данные итога не теряются")

# отметить сделанным
import done as D  # noqa: E402
dn = D.Done(tmp / "done.json") if hasattr(D, "Done") else None
if dn is not None:
    r8 = TR.t_mark_done({"items": ["Тренировка"]}, {"reminders": rem, "done": dn, "turn_text": lambda: "я сделал тренировку"})
    ok(O.say_of(r8).startswith("Отлично! Отметил: «Тренировка». Сегодня уже 1") and "Подтверди коротко" in r8 and "серия" not in O.say_of(r8).lower(),
       f"отметить сделанным — тёплая фраза программы, к ней ничего не приклеивается: {O.say_of(r8)}")
    r9 = TR.t_mark_done({"items": ["Тренировка"], "undo": True}, {"reminders": rem, "done": dn})
    ok(O.say_of(r9) == "Снял отметку: «Тренировка».", f"снять отметку: {O.say_of(r9)}")
else:
    ok(False, "нет журнала дел done.Done")

# деньги
m = Money(tmp / "money.json")
mctx = {"money": m, "turn_text": lambda: "потратил 7,80 в столовой"}
r10 = TM.t_money({"op": "add", "kind": "expense", "amount": 7.8, "category": "Еда", "note": "Столовая"}, mctx)
ok(O.say_of(r10).startswith("Записал расход 7") and O.say_of(r10).endswith("— кафе и рестораны.") and "«Платежи» → «Траты»" in r10,
   f"трата: категория — как в «Тратах», а где смотреть — новое место: {O.say_of(r10)}")
yd = (date.today() - timedelta(days=1)).isoformat()
r11 = TM.t_money_add({"kind": "expense", "amount": 3, "category": "Продукты", "date": yd}, {"money": m, "turn_text": lambda: "вчера хлеб за 3"})
ok(" за " in O.say_of(r11) and O.say_of(r11).endswith("— продукты."), f"вчерашняя трата — с датой: {O.say_of(r11)}")

# итог по журналу: несколько действий, вопрос, ошибка
C = lambda n: {"name": n, "args": {}}  # noqa: E731
s = F.confirm_log("поставь будильник на 6:41 и запиши кофе 6 рублей", [C("dela"), C("money")], [r2, r10])
ok(O.say_of(r2) in s and O.say_of(r10) in s, f"два действия — две фразы программы (раньше — второй круг модели): {s}")
ok(F.confirm("поставь будильник на 6:41 и запиши кофе 6 рублей", [C("dela"), C("money")], [r2, r10]) == s, "с журналом — программа")
ok(F.confirm_log("напомни завтра позвонить маме и расскажи про погоду", [C("dela")], [r1]) == "", "просьба ждёт ещё и слов — модель")
ok(F.confirm_log("напомни позвонить маме?", [C("dela")], [r1]) == "", "вопрос — модель")
ok(F.confirm_log("напомни позвонить маме", [C("dela")], ["Ошибка: нет связи"]) == "", "ошибка действия — модель (честно о сбое)")
ok(F.confirm_log("какая погода", [C("weather")], ["Минск: +3"]) == "", "действие без данных итога — модель")
ok(F.confirm_log("напомни утром про прогноз", [C("dela")], [r4]) == "", "итог с оговоркой — модель")
# рецензия 1.2.10: просьб больше, чем вызовов, — ход не закрываем: второе дело сделает модель следующим шагом
for a in ("напомни в три про духовку и включи радио", "сделай громкость 30 и поставь джаз", "запиши заметку x, а потом поставь таймер на 5 минут",
          "запиши в заметки x и отправь Оле письмо", "запиши x в заметки и переведи на английский", "напомни завтра в 9 позвонить маме и выключи свет",
          "напомни завтра в 9 позвонить маме и напиши стих", "напомни завтра в 9 позвонить маме и какая завтра погода", "Лира, поставь будильник на 7, затем найди рецепт борща"):
    ok(F.confirm(a, [C("dela")], [r1]) == "", f"два дела, вызов один — продолжает модель: «{a[:50]}»")
for a in ("напомни завтра в 9 позвонить маме и купить хлеб", "напомни завтра в 9 позвонить маме, и папе тоже", "Лира, будь добра, напомни завтра в 9 позвонить маме",
          "запиши заметку «напиши Оле и отправь отчёт»", "напомни, напомни завтра в 9 позвонить маме"):
    ok(F.confirm(a, [C("dela")], [r1]) == O.say_of(r1), f"дело одно — итог говорит программа: «{a[:50]}»")
# класс просьб: фраза итога не зависит от того, КАК попросили
asks = ["напомни завтра в 9 позвонить маме", "Лира, напомни, пожалуйста, завтра в девять позвонить маме",
        "напомни завтра в 9 позвонить маме, спасибо", "лира напомнии завтра в 9 позвонить маме", "Поставь напоминание: позвонить маме завтра в 9"]
outs = {F.confirm_log(a, [C("dela")], [r1]) for a in asks}
ok(len(outs) == 1 and next(iter(outs)) == O.say_of(r1), f"класс просьб (вежливо, с именем, с огрехом распознавания) — одна фраза: {outs}")

# переключатель и журнал хода
import settings as ST  # noqa: E402
ok("turnlog" not in ST.DEFAULTS["llm"] and "gate_only" not in ST.DEFAULTS["llm"], "1.2.10: журнал хода и одни ворота — в коде, без переключателей (стенд 22.12 у ключа)")
ok(F.confirm(asks[0], [C("dela")], [r1]) == O.say_of(r1), "итог по данным действия — у любого мозга")
import xray as X  # noqa: E402
X.setup(tmp / "xr", True)
xr = X.begin("напомни завтра в 9 позвонить маме")
X.event("tool", {"name": "dela", "status": "done", "result": str(r1), "outcome": O.out_of(r1)})
ok(xr["acts"] and xr["acts"][-1].get("out", {}).get("say") == O.say_of(r1), "журнал хода (рентген): у действия — данные итога")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('xr_fc["said_by"] = "program"' in ea, "рентген: ответ, сказанный программой, помечен said_by = program")
et = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok("outcome=out_of(res)" in et, "данные итога уходят в журнал из одного места — обёртки действий")
eng = (ROOT / "core/engine.py").read_text(encoding="utf-8")
ok("out = confirm(ask, calls, results, said)" in eng, "быстрый итог — по данным действий, без переключателя")
import ledger as LG  # noqa: E402
h = LG.honest(["Записала: продукты в Евроопте — 21,00 руб."], [], "Записала: продукты в Евроопте — 21,00 руб.")
ok("Евроопт" not in h and h.startswith("Поправлюсь: на самом деле я этого не сделал"), f"№1374: «Поправлюсь» не повторяет неправду дословно: {h}")
ok("будильник на 7" in LG.honest(["будильник на 7"], [], "Отменила."), "утверждения нет в ответе дословно — называем, что не сделано")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
