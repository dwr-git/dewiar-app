"""№1352 (06.12, macOS 1.1.45): «задача поиска в интернете — Лира постоянно спрашивает подтверждение на чтение страницы,
жму „Всегда“ и снова спрашивает, по кругу». Большая задача делится на части и повторы, и у каждой был свой «Всегда».
Теперь «Всегда» — на всю ветку от главной задачи: части, повторы и сама главная больше не спрашивают; другая задача —
спрашивает, как раньше; отказ — по-прежнему своей задаче."""
import os, sys, threading
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT), str(ROOT / "core")]
import tasks as TS  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class Host:
    def __init__(self, answers): self.answers, self.calls = list(answers), []

    def confirm(self, question, timeout=120, cancel=None, always=False, quiet=False):
        self.calls.append(question)
        return self.answers.pop(0)


class T:
    def __init__(self, tid, parent=""):
        self.id, self.cancel, self.data, self.log = tid, threading.Event(), ({"parent": parent} if parent else {}), []

    def journal(self, x): self.log.append(x)


tm = TS.TaskManager.__new__(TS.TaskManager)
main, part1, retry, other = T("main"), T("p1", "main"), T("p2", "main"), T("other")
tm.tasks = {x.id: x for x in (main, part1, retry, other)}
tm.host = Host(["always", True, True])
ok(tm._permit(part1, "read_webpage", "Прочитать страницу?")[0], "часть задачи спросила — нажали «Всегда»")
ok("всех её частях" in part1.log[-1], f"в журнале — на всю задачу: {part1.log[-1]}")
ok(tm._permit(retry, "read_webpage", "Прочитать страницу?")[0] and tm._permit(main, "read_webpage", "?")[0] and len(tm.host.calls) == 1,
   f"повтор части и главная задача больше не спрашивают (вопросов {len(tm.host.calls)})")
ok(tm._permit(retry, "web_search", "Поиск?")[0] and len(tm.host.calls) == 2, "другое действие — спрашивает, как раньше")
ok(tm._permit(other, "read_webpage", "Прочитать страницу?")[0] and len(tm.host.calls) == 3, "другая задача — спрашивает, как раньше")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
