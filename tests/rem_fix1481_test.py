"""№1481 (владелец 14.12, чат): «Напомни не в 18 часов а лучше в 22» — программа «без модели» записала план дня из двух
дел: «18:00 — не» и «22:00 — а лучше», вместо того чтобы перенести только что поставленное напоминание. Два слоя:
1) дело плана — это дело: из одних служебных слов («не», «а лучше», «давай») оно не бывает — такой «план» не план;
2) поправка «не в X, а (лучше) в Y» — тот же перенос, что «перенеси с X на Y»: одно напоминание в X — переносим на Y,
   часы без «утра/вечера» понимаются в обе стороны (7 — это и 7:00, и 19:00); нет такого или их несколько — решает модель.
Класс фраз, а не одна."""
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


import dayplan  # noqa: E402
import tools_remind as TR  # noqa: E402
from acts_quick import QuickMixin as QM  # noqa: E402

for ph in ("Напомни не в 18 часов а лучше в 22", "напомни не в 18, а в 22", "Напомни не на 18 а на 22",
           "напомни давай не в 7 а в 8", "Напомни не в 18 часов, а лучше в 22 часа"):
    ok(dayplan.parse_plan(ph) is None, f"«{ph}» — не план дня из «не» и «а лучше»")
for ph, n in (("Напомни в 13 позвонить в банк, в 16 тренировка", 2), ("Запланируй на сегодня: в 13 позвонить в банк, в 16 тренировка", 2),
              ("Напомни в 9 таблетки, а в 21 не забыть полить цветы", 2)):
    p = dayplan.parse_plan(ph)
    ok(p and len(p["items"]) == n, f"настоящий план — как был: «{ph}» → {p and [x['text'] for x in p['items']]}")


def run(phrase, ats):
    """Напоминания на ats (первое — «Забросить задачу в большую модель») -> (сделано, время первого, сказано)."""
    r = TR.Reminders(lambda *a: None)
    r.items = []
    first = r.add(ats[0], "Забросить задачу в большую модель")
    for i, t in enumerate(ats[1:]):
        r.add(t, f"Другое дело {i}")
    said = []
    q = types.SimpleNamespace(reminders=r, emit=lambda *a, **k: None, _say_quick=lambda m, *a, **k: said.append(m),
                              REM_FROM_TO_RX=QM.REM_FROM_TO_RX, REM_MOVE_RX=QM.REM_MOVE_RX, REM_CORR_RX=QM.REM_CORR_RX,
                              REM_DAY_CORR_RX=QM.REM_DAY_CORR_RX)
    q._rem_from_to = types.MethodType(QM._rem_from_to, q)
    q._rem_day_corr = types.MethodType(QM._rem_day_corr, q)
    for _n in ("MOVE_VERB_RX", "MOVE_WHEN_RX", "MOVE_TIME_RX", "MOVE_GENERIC", "MOVE_REL_RX", "MOVE_FILLER", "REM_NOTNEED_RX"):
        setattr(q, _n, getattr(QM, _n))
    q._rem_move_any = types.MethodType(QM._rem_move_any, q)
    done = QM._rem_move_cmd(q, phrase, None)
    y = next(x for x in r.items if x["id"] == first["id"])
    return done, datetime.fromisoformat(y["at"]), (said[0] if said else "")


now = datetime.now()
# завтра — чтобы прогон в любое время дня видел время впереди; «завтра» — как его понимает when (№1253: ночью, до 4 утра,
# «завтра» — наступающий день, то есть сегодняшняя дата), иначе прогон после полуночи ждал не тот день (16.12, 00:30)
import acts_quick as _AQ  # noqa: E402
d0 = _AQ._day_of_ask("завтра", now)[0]
at18, at7 = datetime.combine(d0, datetime.min.time()).replace(hour=18), datetime.combine(d0, datetime.min.time()).replace(hour=19)
for ph, want in (("Напомни не в 18 часов а лучше в 22", 22), ("не в 18, а в 22", 22), ("Лира, не на 18 а на 22", 22),
                 ("напомни про задачу не в 18 а в 22", 22), ("давай не в 18 а в 21:30", (21, 30)), ("Не в 18 часов, а в 9 вечера", 21)):
    done, at, say = run(ph, [at18])
    w = want if isinstance(want, tuple) else (want, 0)
    ok(done and (at.hour, at.minute) == w and at.date() == d0 and "Перенесла" in say, f"«{ph}» — перенесено на {w[0]}:{w[1]:02d}: {at:%d.%m %H:%M} · {say}")
done, at, _ = run("давай не в 7 а в 8", [at7])
ok(done and (at.hour, at.minute) == (20, 0), f"«не в 7, а в 8» — 7 это и 19:00: напоминание в 19 — на 20:00: {at:%H:%M}")
done, at, _ = run("не в 18 а в 9 утра", [at18])
ok(done and (at.hour, at.minute) == (9, 0), f"«…а в 9 утра» — утро того же дня: {at:%d.%m %H:%M}")
done, at, _ = run("не в 18 а в 22", [at18 + timedelta(hours=1)])
ok(not done, "в 18 ничего нет — решает модель (у неё список дел)")
done, at, _ = run("не в 18 а в 22", [at18, at18 + timedelta(days=1)])
ok(not done, "в 18 — два напоминания, какое — не ясно: решает модель")

# 15.12: поправка ДНЯ — «не завтра, а в пятницу»: то же напоминание (только что поставленное) — на другой день, время то же
import acts_quick as AQ  # noqa: E402
fri = AQ._day_of_ask("в пятницу", now)[0]
tmr9 = datetime.combine(d0, datetime.min.time()).replace(hour=9)
# в саму пятницу после 9:00 «в пятницу» — сегодня, уже прошло: перенос в прошлое программа не делает (проверка по дате, 18.12)
for ph in ("не завтра, а в пятницу", "Напомни не завтра а в пятницу", "нет, не завтра, а лучше в пятницу") \
        if fri != d0 and datetime.combine(fri, datetime.min.time()).replace(hour=9) > now else ():
    done, at, say = run(ph, [tmr9])
    want = fri
    ok(done and at.date() == want and (at.hour, at.minute) == (9, 0) and "Перенесла" in say, f"«{ph}» — на пятницу в 9:00: {at:%d.%m %H:%M} · {say}")
done, at, _ = run("не сегодня, а завтра", [tmr9])
ok(not done and at == tmr9, "«не сегодня…», а напоминание на завтра — не о нём: решает модель")
done, at, _ = run("не в 9 а в 10", [tmr9])
ok(done and at.hour == 10, f"«не в 9, а в 10» — по-прежнему поправка часов: {at:%H:%M}")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
