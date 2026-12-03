"""№1295 (03.12, Роман: «баланс буквально тает на глазах», свой ключ GigaChat): утренняя сводка по расписанию сама
запустила фоновую задачу «Вечерний дайджест» — десятки шагов к модели по 20–40 тыс. токенов (0,5–2,5 млн за раз), каждое
утро. Дело по расписанию отвечает коротко; фоновую задачу запускает, только если о ней просит само поручение."""
import os
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_NO_WHERE", "1")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine_tools as ET  # noqa: E402


class Fuse:
    def tripped(self, _m):
        return False


class Box:
    fuse = Fuse()

    def policy(self, _n):
        return True, False

    def title(self, n):
        return n


class Turn:
    def __init__(self, asked, job=True):
        self.asked, self.via_job = asked, job


class Eng:
    toolbox = Box()

    def emit(self, *a, **k):
        pass


def run(asked, job=True):
    e = Eng()
    try:
        return str(ET.ToolsMixin._use_tool(e, Turn(asked, job), {"name": "start_task", "args": {"goal": "Вечерний дайджест"}}, []))
    except Exception as x:  # noqa: BLE001 — дальше запуск задачи: в заглушке его нет, значит до него дошли
        return "дошло до запуска: " + type(x).__name__


brief = "Сегодня 03.12.2026, четверг…\n\n[Утро с Лирой] Составь по этим данным короткую утреннюю сводку…"
r = run(brief)
ok(r.startswith("Не запущено"), "утренняя сводка: фоновую задачу не запускает — " + r[:60])
r = run("[Дело по расписанию] Поручение пользователя: «Собери дайджест по темам: ИИ, игры — 7 новостей». Выполни его сам…")
ok(r.startswith("Не запущено"), "дайджест по расписанию: отвечает сам, без задачи")
r = run("[Дело по расписанию] Поручение пользователя: «Итог дня: что сделано из дел и задачи на завтра». Выполни…")
ok(r.startswith("Не запущено"), "«задачи» в итоге дня — не просьба о фоновой задаче")
r = run("[Дело по расписанию] Поручение пользователя: «Запусти задачу: собери отчёт по продажам за неделю». Выполни…")
ok(not r.startswith("Не запущено"), "поручение само просит задачу — запускается, как прежде")
r = run("Собери вечерний дайджест", job=False)
ok(not r.startswith("Не запущено"), "в обычном разговоре start_task как прежде")

if fails:
    sys.exit(1)
