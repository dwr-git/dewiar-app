"""Стенд 10.12 (малая модель, «Напоминания»: rem_move1205 5/5 -> 2/5). Два слоя:
1) «перенеси выход на автобус ЗАВТРА с 14:55 на 14:45», сказанное больше чем за сутки, — окно «сутки вперёд» напоминания не
   видело, и переносила модель (а та иногда только говорила «перенесла»). Теперь день в просьбе — тот самый день, без дня —
   ближайшее за неделю; вежливость и обращение по имени не мешают. Класс фраз, а не одна.
2) Модель перенесла через «Дела» (dela, op move), а в конце ответа программа дописала «Напоминание при этом не
   поставлено…» — перенос не считался поставленным. Теперь remind_placed: set_reminder / change_reminder / dela add|move."""
import os, sys, tempfile, types
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_STATE_DIR"] = tempfile.mkdtemp()
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as TR  # noqa: E402
import quality as Q  # noqa: E402
from acts_quick import QuickMixin as QM  # noqa: E402

WD = ["понедельник", "вторник", "среду", "четверг", "пятницу", "субботу", "воскресенье"]


def run(phrase, at, extra=()):
    """Одно напоминание «Выйти на автобус» на at (+ лишние) -> (сделано, новое время, сказано)."""
    r = TR.Reminders(lambda *a: None)
    r.items = []
    bus = r.add(at, "Выйти на автобус")
    for t, txt in extra:
        r.add(t, txt)
    said = []
    q = types.SimpleNamespace(reminders=r, emit=lambda *a, **k: None, _say_quick=lambda m, *a, **k: said.append(m),
                              REM_FROM_TO_RX=QM.REM_FROM_TO_RX, REM_MOVE_RX=QM.REM_MOVE_RX)
    q._rem_from_to = types.MethodType(QM._rem_from_to, q)
    done = QM._rem_move_cmd(q, phrase, None)
    y = next(x for x in r.items if x["id"] == bus["id"])
    return done, y["at"], (said[0] if said else ""), r


now = datetime.now()
if now.hour >= 4:                                    # ночью «завтра» — наступающий день (№1253): проверяем днём
    base = (now + timedelta(days=1, hours=1)).replace(second=0, microsecond=0)        # больше суток вперёд
    if base.date() != (now + timedelta(days=1)).date():   # прогон около полуночи: +25 ч — уже послезавтра, а фраза — «завтра»
        base = base.replace(year=(now + timedelta(days=1)).year, month=(now + timedelta(days=1)).month, day=(now + timedelta(days=1)).day, hour=23, minute=59)
    a, b = base.strftime("%H:%M"), (base - timedelta(minutes=10)).strftime("%H:%M")
    for ph in (f"Перенеси выход на автобус завтра с {a} на {b}",
               f"Лира, перенеси выход на автобус завтра с {a} на {b}",
               f"перенеси, пожалуйста, выход на автобус завтра с {a} на {b}",
               f"Пожалуйста, перенеси завтрашний выход на автобус с {a} на {b}",
               f"Перенеси завтра выход на автобус с {a} на {b}.",
               f"Сдвинь напоминание про автобус на завтра с {a} на {b}",
               f"Перенеси выход на автобус с {a} на {b}"):
        done, at_, say, _ = run(ph, base)
        ok(done and at_.startswith((base - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")) and "Перенесла" in say,
           f"«{ph}» — перенесено без модели: {at_}")
    # день назван, а напоминание на это время в другой день — не трогаем (решает модель)
    far = base + timedelta(days=2)
    done, at_, _, _ = run(f"Перенеси выход на автобус завтра с {a} на {b}", far)
    ok(not done, "«завтра», а напоминание послезавтра — не наше, решает модель")
    # день недели
    d5 = (now + timedelta(days=5)).replace(hour=base.hour, minute=base.minute, second=0, microsecond=0)
    done, at_, _, _ = run(f"Перенеси выход на автобус в {WD[d5.weekday()]} с {a} на {b}", d5)
    ok(done and at_.startswith((d5 - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M")), f"«в {WD[d5.weekday()]}» — тот день: {at_}")
    # два напоминания в одно время в разные дни — без дня берём, только если по словам одно
    done, at_, _, r = run(f"Перенеси выход на автобус с {a} на {b}", base, [(base + timedelta(days=1), "Выйти на автобус")])
    ok(not done and at_.startswith(base.strftime("%Y-%m-%dT%H:%M")), "два одинаковых «автобуса» в одно время в разные дни, день не назван — спросит модель (и общее «на …» не перехватывает)")
    # больше недели — не наше
    done, _, _, _ = run(f"Перенеси выход на автобус с {a} на {b}", base + timedelta(days=9))
    ok(not done, "через 9 дней, день не назван — решает модель")

# 2) перенос — тоже «напоминание стоит»
ok(Q.remind_placed(set(), [{"name": "dela", "args": {"op": "move", "find": "автобус", "when": "завтра в 14:45"}, "result": "Перенёс: «Выйти на автобус» — завтра в 14:45."}]),
   "dela move удался — напоминание стоит")
ok(Q.remind_placed(set(), [{"name": "dela", "args": {"op": "add", "text": "x", "when": "в 9"}, "result": "Поставлено"}]), "dela add — стоит")
ok(not Q.remind_placed(set(), [{"name": "dela", "args": {"op": "cancel", "find": "x"}, "result": "Отменено"}]), "dela cancel — ещё не поставлено")
ok(not Q.remind_placed(set(), [{"name": "dela", "args": {"op": "move"}, "result": "Ошибка: не нашла такое дело"}]), "dela move с ошибкой — не стоит")
ok(not Q.remind_placed({"dela"}, [{"name": "dela", "args": {"op": "move"}, "result": "Не нашёл такого напоминания — посмотри list_reminders и возьми id."}])
   and not Q.remind_placed({"change_reminder"}, [{"name": "change_reminder", "args": {}, "result": "Подходит несколько: 1: a; 2: b. Укажи id."}]),
   "перенос не вышел («Не нашёл…», «Подходит несколько…») — не стоит (ревью 1.1.68)")
ok(Q.remind_placed({"change_reminder"}) and Q.remind_placed({"set_reminder"}) and not Q.remind_placed({"cancel_reminder"}), "change_reminder / set_reminder — стоит; cancel — нет")
said = "Хорошо, перенесла: теперь напомню завтра в 14:45 выйти на автобус."
ok(Q.remind_claim(said, {"dela"}, (), [{"name": "dela", "args": {"op": "move"}, "result": "Перенёс"}]) == "", "«напомню в 14:45» после переноса — не просим ставить")
ok(Q.remind_claim(said, set(), ()) != "", "без действия — как раньше, просим")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("if remind_asked and not remind_placed(called, done_calls)" in src, "в ходе: «не поставлено» дописываем, только если ничего не поставлено и не перенесено")
if fails:
    sys.exit(1)
print("ALL OK")
