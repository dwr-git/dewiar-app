"""Стенд «Живые просьбы» 16.12 (×5, Qwen): перенос напоминания словами, которые модель «переносила» без действия или с
ошибкой. Слой — общий перенос (acts_quick._rem_move_any / _rem_from_to), класс фраз:
1) без предмета — о только что поставленном: «Нет. Зачем ты поставила на 16? Перенеси обратно на 15:00» (модель: «перенесла»,
   не перенеся); время без дня — тот же день; поставлено давно или назван другой предмет — решает модель;
2) «Не надо мне на 13:48. Посылка должна быть на 13:10, ничего больше не трогай» — поправка без «а»;
3) сдвиг от старого времени: «на час позже», «минут на 20 позже» (стало 12:16), «на полчаса раньше», «на 2 часа позже»."""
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
from acts_quick import QuickMixin as QM  # noqa: E402

D1 = (datetime.now() + timedelta(days=1)).date()
at = lambda h, m=0: datetime.combine(D1, datetime.min.time()).replace(hour=h, minute=m)  # noqa: E731


def run(phrase, items):
    """items — [(время, текст, минут назад поставлено)] -> (сделано, {текст: время}, сказано)."""
    r = TR.Reminders(lambda *a: None)
    r.items = []
    for when, txt, ago in items:
        x = r.add(when, txt)
        next(y for y in r.items if y["id"] == x["id"])["created"] = (datetime.now() - timedelta(minutes=ago)).isoformat(timespec="seconds")
    said = []
    q = types.SimpleNamespace(reminders=r, emit=lambda *a, **k: None, _say_quick=lambda m, *a, **k: said.append(m))
    for n in ("REM_FROM_TO_RX", "REM_MOVE_RX", "REM_CORR_RX", "REM_DAY_CORR_RX", "REM_NOTNEED_RX", "MOVE_VERB_RX", "MOVE_WHEN_RX",
              "MOVE_TIME_RX", "MOVE_GENERIC", "MOVE_REL_RX", "MOVE_FILLER"):
        setattr(q, n, getattr(QM, n))
    for n in ("_rem_from_to", "_rem_day_corr", "_rem_move_any"):
        setattr(q, n, types.MethodType(getattr(QM, n), q))
    done = QM._rem_move_cmd(q, phrase, None)
    return done, {x["text"]: datetime.fromisoformat(x["at"]) for x in r.items}, (said[0] if said else "")


OLD = (at(9), "Полить цветы", 120)                       # давнее напоминание — его не трогаем
# 1) без предмета — только что поставленное
for ph, want in (("Нет. Зачем ты поставила на 16? Перенеси обратно на 15:00.", (15, 0)), ("перенеси его на 15:00", (15, 0)),
                 ("давай перенесём на 15:30", (15, 30)), ("ой, перенеси обратно на 15", (15, 0))):
    done, got, say = run(ph, [OLD, (at(16), "Отправить отчёт бухгалтеру", 1)])
    g = got["Отправить отчёт бухгалтеру"]
    ok(done and g.date() == D1 and (g.hour, g.minute) == want and got["Полить цветы"] == at(9) and "Перенесла" in say,
       f"«{ph}» — только что поставленное, тот же день: {g:%d.%m %H:%M} · {say}")
done, got, _ = run("перенеси обратно на 15:00", [(at(16), "Отправить отчёт бухгалтеру", 90)])
ok(not done and got["Отправить отчёт бухгалтеру"] == at(16), "поставлено полтора часа назад, предмета нет — решает модель")
done, got, _ = run("перенеси встречу с Олегом на 15:00", [(at(16), "Купить хлеб", 1)])
ok(not done and got["Купить хлеб"] == at(16), "назван другой предмет («встречу с Олегом») — только что поставленный хлеб не тронут")

# 2) поправка без «а»
for ph, old, want in (("ой, стоп. Не надо мне на 13:48. Посылка должна быть на 13:10, ничего больше не трогай", (13, 48), (13, 10)),
                      ("не надо на 18, поставь на 20", (18, 0), (20, 0)), ("не ставь на 7, давай на 8", (19, 0), (20, 0))):
    done, got, say = run(ph, [OLD, (at(*old), "Забрать посылку", 1)])
    g = got["Забрать посылку"]
    ok(done and (g.hour, g.minute) == want and g.date() == D1 and got["Полить цветы"] == at(9), f"«{ph}» → {g:%H:%M} · {say}")

# ревью 1.1.90: «не надо на A … на B» — только о только что поставленном и без «7 человек», «7 марта»
for ph in ("мне не нужно к 7 на работу, к 9 пойду", "завтра не надо в 7 вставать, в 9 встану", "не нужно на 7 человек, на 10 человек закажи",
           "не надо мне на 7 марта, на 8 марта", "не надо в 7 звонить маме, в 8 позвони папе"):
    done, got, _ = run(ph, [(at(19), "Позвонить маме", 600)])
    ok(not done and got["Позвонить маме"] == at(19), f"«{ph}» — давнее напоминание не тронуто")
done, got, _ = run("не нужно на 7 человек, на 10 человек закажи", [(at(19), "Позвонить маме", 1)])
ok(not done and got["Позвонить маме"] == at(19), "«на 7 человек … на 10 человек» — не часы, даже у только что поставленного")
# голое число: «отложи на 10», «сдвинь на 20» — минуты или часы? модель; «перенеси на 10», а было 22:00 — тот же час — модель
for ph, old in (("отложи на 10", (16, 0)), ("сдвинь на 20", (16, 0)), ("перенеси на 10", (22, 0))):
    done, got, _ = run(ph, [(at(*old), "Отправить отчёт бухгалтеру", 1)])
    ok(not done and got["Отправить отчёт бухгалтеру"] == at(*old), f"«{ph}» — решает модель")
done, got, _ = run("перенеси на 9", [(at(16), "Отправить отчёт бухгалтеру", 1)])
ok(done and got["Отправить отчёт бухгалтеру"] == at(21), f"«перенеси на 9», было 16:00 — 21:00 (полдня как было): {got['Отправить отчёт бухгалтеру']:%H:%M}")

# 3) сдвиг от старого времени
for ph, old, want in (("передвинь стоматолога на час позже", (11, 0), (12, 0)),
                      ("Лира, а напоминание про стоматолога — можешь сдвинуть минут на 20 позже?", (12, 0), (12, 20)),
                      ("сдвинь стоматолога на полчаса раньше", (12, 0), (11, 30)),
                      ("перенеси стоматолога на 2 часа позже", (11, 0), (13, 0)),
                      ("перенеси стоматолога на двадцать минут позже", (11, 0), (11, 20)),
                      ("стоматолога передвинь на пару часов попозже", (11, 0), (13, 0))):
    done, got, say = run(ph, [OLD, (at(*old), "Записаться к стоматологу", 60)])
    g = got["Записаться к стоматологу"]
    ok(done and (g.hour, g.minute) == want and g.date() == D1 and got["Полить цветы"] == at(9), f"«{ph}» → {g:%H:%M} · {say}")
done, got, _ = run("перенеси на час позже", [(at(11), "Записаться к стоматологу", 60), (at(14), "Позвонить маме", 60)])
ok(not done, "«на час позже» без предмета, а напоминаний два и оба давние — решает модель")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
