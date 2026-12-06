"""№1342 (06.12, Windows, «Escape from Tarkov»): «второй раз за сутки уведомление о новой версии вылетает именно во время
запущенной игры». В журнале за минуты игры — всплывающие «Думают модели Dewiar…» и «Подарок месяца». Теперь игра, фильм
или презентация на весь экран: не срочное — только строкой в виджете и студии (без окна системы и без подъёма виджета),
а «Доступна версия… Обновить?» и обновление само ждут, пока из полного экрана выйдут. Будильники — как были (срочное)."""
import os, re, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine_remote  # noqa: E402
import liranode  # noqa: E402
toasts, events = [], []
engine_remote.desktop_notify = lambda text, critical=False: toasts.append((text, critical))
FULL = [True]
liranode.SYS.fullscreen = lambda: FULL[0]


class Eng(engine_remote.RemoteMixin):
    def __init__(self):
        self.chat = types.SimpleNamespace(notify_on=lambda: False)

    def emit(self, ev, **kw):
        events.append((ev, kw))


e = Eng()
e.push("Подарок месяца", "0,25 талера на ответы Лиры")
ok(not toasts and events[-1][1].get("quiet"), "игра на весь экран — подарок месяца тихо: без окна системы, виджет не поднимается")
e.push("Будильник", "Пора", critical=True)
ok(len(toasts) == 1 and toasts[0][1] and not events[-1][1].get("quiet"), "срочное (critical) — как раньше, окном")
FULL[0] = False
e.push("Подарок месяца", "0,25 талера")
ok(len(toasts) == 2 and not events[-1][1].get("quiet"), "вышли из полного экрана — обычное уведомление")
FULL[0] = None                                           # не узнать — как раньше
e.push("Готово", "задача")
ok(len(toasts) == 3, "полный экран не узнать — уведомляем как раньше")

app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok("def busy_screen(self)" in app and "liranode.SYS.fullscreen()" in app, "интерфейс знает, что на весь экран игра (busy_screen)")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
m = re.search(r"function updAsk\(a\) \{.*?\n\}", hud, re.S)
ok(bool(m) and "await updBusy()" in m.group(0) and "setTimeout(() => updAsk(a), 120000)" in m.group(0),
   "«Доступна версия… Обновить?» — не поверх игры: ждём и спрашиваем позже")
m2 = re.search(r'core\.on\("update_auto", async d => \{.*?\n\}\);', hud, re.S)
ok(bool(m2) and "await updBusy()" in m2.group(0), "обновление само — не во время игры")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
