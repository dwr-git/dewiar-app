"""«Дела» одним инструментом (CORE2, шаг 3; владелец 06.12: «Лира — лучшая в мире: умная и надёжная» — ~15 крупных
инструментов с честным результатом вместо 110 узких). dela(op=add|move|cancel|done|list) делает то же, что шесть узких
(set_reminder, change_reminder, cancel_reminder, mark_done, list_reminders, done_report), и в ответ добавляет «что
впереди» — модель видит настоящее состояние, а не угадывает его. Проверяем: каждая операция — настоящий результат и
состояние; «не нашёл» — без состояния; в общий список инструментов dela не попадает (только эксперту «напоминания» за
переключателем llm.dela, по умолчанию выключено); у эксперта dela заменяет узкие; быстрое подтверждение понимает dela
и не говорит вслух «что впереди»."""
import os, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tools_remind as TR  # noqa: E402
import fast_confirm as F  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
rem = TR.Reminders(lambda it: None); rem.path = tmp / "r.json"; rem.items = []
ctx = {"reminders": rem}
tm = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)

try:
    TR.t_dela({"op": "fly"}, ctx)
    ok(False, "незнакомая операция — ошибка с подсказкой")
except Exception as e:
    ok("add" in str(e) and "move" in str(e), f"незнакомая операция — ошибка с подсказкой: {str(e)[:60]}")

r = TR.t_dela({"op": "add", "text": "Позвонить маме", "at": tm.strftime("%Y-%m-%d %H:%M")}, ctx)
ok(r.startswith("Напоминание «Позвонить маме» поставлено") and "Теперь впереди: " in r and "Позвонить маме" in r.split("Теперь впереди:")[1],
   f"add: настоящий результат и что впереди — «{r[-90:]}»")
s = F.confirm("напомни завтра в 9 позвонить маме", [{"name": "dela", "args": {"op": "add"}}], [r])
ok(s.startswith("Напомню ") and "9:00" in s and "впереди" not in s.lower(), f"быстрое подтверждение add — без «что впереди»: «{s}»")

r = TR.t_dela({"op": "add", "text": "Купить хлеб", "at": tm.replace(hour=18).strftime("%Y-%m-%d %H:%M")}, ctx)
r = TR.t_dela({"op": "move", "find": "Позвонить маме", "when": "завтра в 10:30"}, ctx)
ok(r.startswith("Изменено: «Позвонить маме»") and "10:30" in r and "Теперь впереди: " in r, f"move: «{r[:70]}…»")
s = F.confirm("перенеси звонок маме на 10:30", [{"name": "dela", "args": {"op": "move"}}], [r])
ok(s.startswith("Перенёс: «Позвонить маме»") and "10:30" in s, f"быстрое подтверждение move: «{s}»")

r = TR.t_dela({"op": "move", "find": "Слон в посудной лавке", "when": "завтра в 11"}, ctx)
ok(r.startswith(("Не нашёл", "Подходит")) and "впереди" not in r and "list_reminders" not in r, f"move не нашёл — без состояния: «{r[:60]}»")

r = TR.t_dela({"op": "list"}, ctx)
ok("Позвонить маме" in r and "Купить хлеб" in r, "list — показывает дела")

r = TR.t_dela({"op": "cancel", "find": "Купить хлеб"}, ctx)
ok("Купить хлеб" in r and ("Теперь впереди: " in r) and "Купить хлеб" not in r.split("Теперь впереди:")[1],
   f"cancel: отменённого нет во «впереди» — «{r[-80:]}»")
s = F.confirm("отмени хлеб", [{"name": "dela", "args": {"op": "cancel"}}], [r])
ok(s == "Отменил: «Купить хлеб»." or s == "Отменил.", f"быстрое подтверждение cancel: «{s}»")
r = TR.t_dela({"op": "cancel", "find": "Позвонить маме"}, ctx)
ok(r.endswith("Впереди дел нет."), f"всё отменено — «Впереди дел нет.»: «{r[-40:]}»")
ok(F.confirm("отметь сделанным", [{"name": "dela", "args": {"op": "done"}}], ["Отмечено."]) == "", "done/list — говорит модель (как раньше)")

import tools as T  # noqa: E402
ok("dela" in T.TOOLS, "dela есть среди инструментов")
src = (ROOT / "core" / "tools.py").read_text(encoding="utf-8")
ok('"more_tools", "dela"' in src, "в общий список dela не попадает (только эксперту)")
import domains as D  # noqa: E402
spec = {"name": "dela", "description": "d", "parameters": {}}
sub = [{"name": n} for n in ("set_reminder", "change_reminder", "cancel_reminder", "mark_done", "list_reminders", "done_report", "recall")]
out = [x.get("name") for x in D.with_dela(sub, spec)]
ok("dela" in out and not set(out) & set(D.DELA_REPLACES) and "recall" in out, f"у эксперта dela заменяет узкие: {out}")
import settings as S  # noqa: E402
ok(S.DEFAULTS["llm"].get("dela") is True and S.DEFAULTS["llm"].get("core2_v") == 1, "переключатель llm.dela — всем с 1.1.50 (стенд владельца 07.12 ×5 не хуже)")
ea = (ROOT / "core" / "engine_answer.py").read_text(encoding="utf-8")
ok('ex_ == "reminders" and self.s.get("llm", "dela") is True' in ea, "в движке: только эксперт «напоминания» и только с llm.dela")
sys.exit(1 if fails else 0)
