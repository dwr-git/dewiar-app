"""Скорость (владелец 02.12: «Лира тормознутая» — пакет: ответ с действием 15,3 с против 5,6 с без него). Простое
действие подтверждает программа по НАСТОЯЩЕМУ результату — без второго круга модели (core/fast_confirm.py,
переключатель llm.fast_confirm). Проверяем: настоящие результаты инструментов (напоминание, отмена, трата) дают
короткую фразу; оговорки («время прошло — на завтра»), длинные и составные просьбы, незнакомые инструменты — ""
(говорит модель, как раньше); крючок в engine_answer стоит только на первом шаге и за переключателем."""
import os, re, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import fast_confirm as F  # noqa: E402
import tools_remind as TR  # noqa: E402
import tools_money as TM  # noqa: E402
from money import Money  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
rem = TR.Reminders(lambda it: None); rem.path = tmp / "r.json"; rem.items = []
at = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
r1 = TR.t_reminder({"text": "Позвонить маме", "at": at.strftime("%Y-%m-%d %H:%M")}, {"reminders": rem})
s = F.confirm("напомни завтра в 9 позвонить маме", [{"name": "set_reminder", "args": {}}], [r1])
ok(s.startswith("Напомню ") and "позвонить маме" in s and "9:00" in s, f"напоминание — по настоящему результату: «{s}» (из «{r1[:60]}…»)")
r2 = TR.t_reminder({"text": "Будильник", "at": at.replace(hour=6, minute=41).strftime("%Y-%m-%d %H:%M")}, {"reminders": rem})
s = F.confirm("разбуди меня завтра в 6:41", [{"name": "set_reminder"}], [r2])
ok(s.startswith("Будильник — ") and "6:41" in s, f"будильник: «{s}»")
past = datetime.now() - timedelta(hours=1) if datetime.now().hour else datetime.now().replace(minute=0)      # в первый час ночи «час назад» — ещё вчера
past = past.strftime("%Y-%m-%d %H:%M")
r3 = TR.t_reminder({"text": "Выпить таблетку", "at": past}, {"reminders": rem})
ok(F.confirm("напомни выпить таблетку", [{"name": "set_reminder"}], [r3]).startswith("Сегодня это время уже прошло — напомню завтра"), "время сегодня уже прошло — программа так и говорит (1.2.10, по данным действия)")
ok(F.confirm("напомни позвонить маме и расскажи про погоду", [{"name": "set_reminder"}], [r1]) == "", "составная просьба — модель")
ok(F.confirm("напомни завтра в 9 позвонить маме?", [{"name": "set_reminder"}], [r1]) == "", "вопрос — модель")
ok(F.confirm(" ".join(["слово"] * 20), [{"name": "set_reminder"}], [r1]) != "" and F.confirm(" ".join(["слово"] * 41), [{"name": "set_reminder"}], [r1]) == "", "очень длинная просьба (больше 40 слов) — модель")
ok(F.confirm("найди погоду", [{"name": "web_search"}], ["…"]) == "", "незнакомый инструмент — модель")
ok(F.confirm("отмени будильник", [{"name": "cancel_reminder"}], ["Отменил."]) == "Отменил.", "отмена")
ok(F.confirm("сделай громкость 40", [{"name": "set_volume"}], ["Громкость 40%"]) == "Громкость 40 %.", "громкость")
ok(F.confirm("громкость 40", [{"name": "set_volume"}], ["Ошибка: нет звука"]) == "", "ошибка действия — модель")
m = Money(tmp / "money.json")
r4 = TM.t_money_add({"kind": "expense", "amount": 25, "category": "Продукты", "note": ""}, {"money": m, "turn_text": lambda: "запиши 25 рублей продукты"})
s = F.confirm("запиши 25 рублей продукты", [{"name": "money_add"}], [r4])
ok(s.startswith("Записал расход 25") and s.endswith("продукты."), f"трата: «{s}» (из «{r4[:50]}…»)")

src = (ROOT / "core" / "engine_answer.py").read_text(encoding="utf-8")
hook = src[src.find("_fast_confirm(") - 300: src.find("_fast_confirm(") + 50]
ok("step == 0" in hook and '"fast_confirm") is not False' in hook, "крючок: только первый шаг и за переключателем llm.fast_confirm")
eng = (ROOT / "core" / "engine.py").read_text(encoding="utf-8")
ok(re.search(r"def _fast_confirm\(self.*?\n(?:.*\n){0,6}.*(?:lang|ru)", eng) is not None, "в движке: только для русского интерфейса")
sys.exit(1 if fails else 0)
