"""Пакет 15.12: «Задача: шаг завис — инструмент «file_glob» молчит 30 мин» (22 раза, 9 устройств). Задача обходила весь профиль
или диск (AppData, node_modules, .git — сотни тысяч папок), предел был только на число файлов. Теперь обход задачи:
- с пределами на папки (WALK_DIRS) и время (WALK_SEC), а file_grep — и на чтение найденного (GREP_SEC);
- служебные тяжёлые папки (AppData, node_modules, .git, Корзина…) пропускает, если сама папка задачи не в них;
- не дошёл до конца — так и говорит модели («это не всё… path — подпапка поуже»), в журнал задачи — строкой;
- пока обходит — подаёт признаки жизни: долгий обход — не «шаг завис»."""
import os

os.environ["DEWIAR_TASK_TOOL_RETRY_SEC"] = "0.2"
from task_mock import TMP, Host, Mock, done, ok  # noqa: E402
import tasks as TK  # noqa: E402

host = Host(Mock({}))
host.confirm = lambda q, cancel=None: True
tm = TK.TaskManager(host)

home = TMP / "Профиль"
for d in ("Документы", "AppData/Local/Кэш", "проект/node_modules/пакет", "проект/.git/objects", "проект/src"):
    (home / d).mkdir(parents=True, exist_ok=True)
(home / "Документы" / "отчёт.md").write_text("КЛЮЧ отчёт\n", encoding="utf-8")
(home / "AppData/Local/Кэш" / "мусор.md").write_text("КЛЮЧ мусор\n", encoding="utf-8")
(home / "проект/node_modules/пакет" / "readme.md").write_text("КЛЮЧ модуль\n", encoding="utf-8")
(home / "проект/.git/objects" / "x.md").write_text("КЛЮЧ git\n", encoding="utf-8")
(home / "проект/src" / "main.md").write_text("КЛЮЧ код\n", encoding="utf-8")
t = tm.create("Обход", "Проверка обхода папок", start=False, folders=[str(home)])


def run(name, **a):
    return tm._tool(t, name, a)


r = run("file_glob", path=str(home), pattern="**/*.md")
ok("отчёт.md" in r and "main.md" in r, f"нужное найдено: {r[:200]}")
ok("мусор.md" not in r and "readme.md" not in r and "x.md" not in r, f"AppData, node_modules и .git не обходятся: {r[:300]}")
ok("не дошёл" not in r, "обход дошёл до конца — без оговорки")
ok("Служебные папки не смотрела" in r and "AppData" in r and "node_modules" in r, f"ревью 1.1.84: что не смотрели — сказано: {r[-200:]}")
r = run("file_glob", path=str(home / "AppData"), pattern="**/*.md")
ok("мусор.md" in r, f"сама папка задачи в AppData — её обходим: {r[:200]}")
r = run("file_grep", path=str(home), pattern="КЛЮЧ")
ok("отчёт" in r and "модуль" not in r and "мусор" not in r, f"file_grep — те же правила обхода: {r[:300]}")

# предел числа папок
many = TMP / "Много папок"
for i in range(60):
    (many / f"п{i:02d}").mkdir(parents=True, exist_ok=True)
    (many / f"п{i:02d}" / "ф.txt").write_text("x", encoding="utf-8")
t2 = tm.create("Много", "Проверка предела", start=False, folders=[str(many)])
TK.TaskManager.WALK_DIRS = 10
beats = []
orig_beat = TK.TaskManager._beat
TK.TaskManager._beat = staticmethod(lambda tt, tool="": (beats.append(tool), orig_beat(tt, tool))[1])
r = tm._tool(t2, "file_glob", {"path": str(many), "pattern": "**/*.txt"})
ok("Обход не дошёл до конца" in r and "папок больше 10" in r and "path" in r, f"предел папок — модели сказано, что это не всё и как сузить: {r[-200:]}")
ok("остановлен: папок больше 10" in (t2.dir / "журнал.md").read_text(encoding="utf-8"), "в журнале задачи — строка об остановке обхода")
TK.TaskManager.WALK_DIRS = 20000
# предел времени
TK.TaskManager.WALK_SEC = 0
r = tm._tool(t2, "file_glob", {"path": str(many), "pattern": "**/*.txt"})
ok("обход дольше 0 с" in r, f"предел времени: {r[-160:]}")
TK.TaskManager.WALK_SEC = 60
TK.TaskManager.GREP_SEC = -1
r = tm._tool(t2, "file_grep", {"path": str(many), "pattern": "x"})
ok("Просмотрено не всё" in r and "чтение дольше" in r, f"file_grep: предел чтения: {r[-200:]}")
TK.TaskManager.GREP_SEC = 120
ok("file_grep" in beats, "долгое чтение подаёт признаки жизни (не «шаг завис»)")
TK.TaskManager._beat = orig_beat
done()
