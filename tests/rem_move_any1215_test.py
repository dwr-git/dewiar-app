"""Владелец 15.12 (1.1.84, живой тест): «Там я оставлял напоминание про столик на 23 декабря, нужно перенести на 23 января» —
модель ответила «Перенесла…», не вызвав действия (проверка честно поправила: «на самом деле не сделано»). Перенос понимал
только «перенеси …» в начале фразы. Слой: глагол переноса где угодно и в любой форме, новое время — после него, какое
напоминание — по словам и по старой дате, если её назвали; названа только дата — время прежнее. Неясно (два подходящих,
файлы, календарь, время прошло) — решает модель. Класс фраз, а не одна."""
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

MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
now = datetime.now()
A = (now + timedelta(days=8)).replace(hour=9, minute=0, second=0, microsecond=0)      # «столик» — через 8 дней в 9:00
B = (now + timedelta(days=12)).replace(hour=9, minute=0, second=0, microsecond=0)     # «диван» — через 12 дней в 9:00
T = (now + timedelta(days=39)).replace(hour=0, minute=0, second=0, microsecond=0)      # куда переносим
ds = lambda d: f"{d.day} {MON[d.month - 1]}"  # noqa: E731


def run(phrase, items=None):
    r = TR.Reminders(lambda *a: None)
    r.items = []
    made = [r.add(at, txt) for at, txt in (items or [(A, "Сегодня привезут столик"), (B, "Сегодня привезут диван")])]
    said = []
    q = types.SimpleNamespace(reminders=r, emit=lambda *a, **k: None, _say_quick=lambda m, *a, **k: said.append(m),
                              REM_FROM_TO_RX=QM.REM_FROM_TO_RX, REM_MOVE_RX=QM.REM_MOVE_RX, REM_CORR_RX=QM.REM_CORR_RX,
                              REM_DAY_CORR_RX=QM.REM_DAY_CORR_RX, MOVE_VERB_RX=QM.MOVE_VERB_RX, MOVE_WHEN_RX=QM.MOVE_WHEN_RX,
                              MOVE_TIME_RX=QM.MOVE_TIME_RX, MOVE_GENERIC=QM.MOVE_GENERIC,
                              MOVE_REL_RX=QM.MOVE_REL_RX, MOVE_FILLER=QM.MOVE_FILLER, REM_NOTNEED_RX=QM.REM_NOTNEED_RX)
    for n in ("_rem_from_to", "_rem_day_corr", "_rem_move_any"):
        setattr(q, n, types.MethodType(getattr(QM, n), q))
    done = QM._rem_move_cmd(q, phrase, None)
    at = {x["text"]: datetime.fromisoformat(x["at"]) for x in r.items}
    return done, at, (said[0] if said else "")


# класс фраз: тот же перенос разными словами
for ph in (f"Там я оставлял напоминание про столик на {ds(A)}, нужно перенести на {ds(T)}",
           f"нужно перенести столик на {ds(T)}",
           f"Лира, давай перенесём напоминание про столик на {ds(T)}",
           f"столик надо перенести на {ds(T)}, пожалуйста",
           f"Напоминание на {ds(A)} перенеси на {ds(T)}",
           f"можешь передвинуть напоминание про столик на {ds(T)}?",
           f"отложи столик на {ds(T)}"):
    done, at, say = run(ph)
    st = at["Сегодня привезут столик"]
    ok(done and st.date() == T.date() and (st.hour, st.minute) == (9, 0) and at["Сегодня привезут диван"] == B and "Перенесла" in say,
       f"«{ph}» → столик {st:%d.%m %H:%M}, диван не тронут · {say}")
# время названо — новое время; только дата — прежнее
done, at, _ = run(f"перенеси напоминание про диван на {ds(T)} в 18:30")
ok(done and (at["Сегодня привезут диван"].hour, at["Сегодня привезут диван"].minute) == (18, 30), "время названо — новое время")
# старая дата сама говорит, какое (слов нет)
done, at, _ = run(f"напоминание на {ds(B)} нужно перенести на {ds(T)}")
ok(done and at["Сегодня привезут диван"].date() == T.date() and at["Сегодня привезут столик"] == A, "какое — по старой дате")
# неясно — решает модель
for ph in (f"нужно перенести на {ds(T)}",                                # какое — не сказано
           f"перенеси файл столик в папку Архив",                         # файлы
           f"перенести встречу в календаре на {ds(T)}",                    # календарь
           "сегодня привезут — перенеси, пожалуйста"):                     # куда — не сказано
    done, at, _ = run(ph)
    ok(not done and at["Сегодня привезут столик"] == A and at["Сегодня привезут диван"] == B, f"неясно — модели: «{ph}»")
done, at, _ = run(f"перенеси столик на {ds(T)}", [(A, "Сегодня привезут столик"), (B, "Забрать столик из мастерской")])
ok(not done, "два «столика» — спросит модель")
if fails:
    sys.exit(1)
print("ALL OK")
