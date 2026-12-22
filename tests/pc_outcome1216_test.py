"""1.2.16 (веха 1.3, признак 3: «ответ о сделанном строит программа для всего ядра»): программы, папки, сайты, снимок, корзина, умный
дом и задачи — итог данными (outcome.Done), фразу говорит программа. Ответили не все устройства — говорит модель, а не «готово»;
действие — только шаг дела («почисти от дубликатов», «сделай уютно») — ход не закрывается."""
import os, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(tmp), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_WORKSPACE_DIR=str(tmp / "ws"))
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import fast_confirm as F  # noqa: E402
import tools_base as TB  # noqa: E402
import tools_pc as P  # noqa: E402
import tools_tasks as K  # noqa: E402
import tools_web as W  # noqa: E402
from outcome import out_of, say_of  # noqa: E402
TB.launch = P.base.launch = W.base.launch = lambda *a, **k: None
say = lambda ask, name, r: F.confirm(ask, [{"name": name, "args": {}}], [r])     # noqa: E731

(tmp / "Отчёты").mkdir(); (tmp / "Отчёты/план.txt").write_text("x")
r = P.t_open_path({"path": str(tmp / "Отчёты")}, {})
ok(say("Открой папку отчёты", "open_path", r) == "Открыл папку «Отчёты»." and str(r).startswith("Открыл "), f"папка: {say_of(r)}")
r = P.t_open_path({"path": str(tmp / "Отчёты/план.txt")}, {})
ok(say("Открой план", "open_path", r) == "Открыл «план.txt».", f"файл: {say_of(r)}")
ok(not say("Открой план и найди в нём срок", "open_path", r) and not say("Что у меня в плане?", "open_path", r), "просили ещё и ответ — продолжает модель")
r = W.t_open_url({"url": "www.youtube.com/watch?v=1"}, {})
ok(say("Открой ютуб", "open_url", r) == "Открыл youtube.com в браузере.", f"сайт — именем, а не адресом: {say_of(r)}")

import guard  # noqa: E402
guard.plan_delete, guard.trash = lambda ps: [{"path": p} for p in ps], lambda plan: [x["path"] for x in plan]
P._del_paths = lambda a, ctx: a["paths"]
f = [str(tmp / "Отчёты" / n) for n in ("a.txt", "б.txt", "в.txt", "г.txt", "д.txt")]
r1, r5 = P.t_delete_files({"paths": f[:1]}, {}), P.t_delete_files({"paths": f}, {})
ok(say("Удали файл a.txt", "delete_files", r1) == "Убрал в корзину: «a.txt». Вернуть можно оттуда.", f"корзина: {say_of(r1)}")
ok("5 файлов — «a.txt», «б.txt» и другие" in say("Удали эти файлы", "delete_files", r5), f"много — числом: {say_of(r5)}")
ok(not say("Почисти загрузки от дубликатов", "delete_files", r5), "удаление — только шаг дела: ход продолжает модель")


class Home:
    n = 2
    def connected(self): return True
    def match(self, t): return [{"name": "Люстра"}, {"name": "Бра"}]
    def act(self, devs, act, v): return self.n
    def scenario(self, t): return "s"
    def run_scenario(self, s): return "Кино"


h = Home()
r = P.t_smart_home({"action": "on", "target": "свет в зале"}, {"home": h})
ok(say("Включи свет в зале", "smart_home", r) == "Включил: Люстра, Бра." and out_of(r)["state"] == {"ok": 2, "of": 2}, f"дом: {say_of(r)}")
ok(not say("Сделай уютно", "smart_home", r), "«сделай уютно» — на много действий: одно — не конец")
h.n = 1; r = P.t_smart_home({"action": "off", "target": "свет"}, {"home": h})
ok(not say("Выключи свет", "smart_home", r) and "1 из 2" in str(r), "ответили не все — «готово» программа не говорит")
r = P.t_smart_home({"action": "scenario", "target": "кино"}, {"home": h})
ok(say("Запусти сценарий кино", "smart_home", r) == "Запустил сценарий «Кино».", f"сценарий: {say_of(r)}")

t = types.SimpleNamespace(title="Дайджест", id=1)
tm = types.SimpleNamespace(get=lambda n: t, delete=lambda i: None, stop=lambda n: t, start=lambda n: t, list=lambda: [])
K._tm = lambda ctx: tm
for fn, ask, want in ((K.t_stop_task, "Останови задачу дайджест", "Задача «Дайджест» остановлена."), (K.t_resume_task, "Продолжи задачу дайджест", "Продолжаю задачу «Дайджест»."),
                      (K.t_remove_task, "Удали задачу дайджест", "Задача «Дайджест» удалена — напоминаний о ней больше не будет.")):
    r = fn({"name": "дайджест"}, {}); ok(say(ask, "stop_task", r) == want, f"«{ask}»: {say_of(r)}")
# второй круг: одно действие с одним предметом — программа; остальное — модель, ничего не теряется молча
d = lambda cap, op, w="Сделал.": __import__("outcome").Done("x", cap=cap, op=op, say=w)     # noqa: E731
MORE = [("pc", "open", ["Открой папку Загрузки и разложи файлы по типам", "Открой отчёт и перечисли расходы", "Открой папку загрузки и почисти её", "Открой отчёт, о чём он", "Покажи, что в отчёте", "Покажи фотографии с отпуска"]),
        ("pc", "url", ["Открой сайт example.com и дай краткое содержание", "Открой сайт банка и войди", "Открой ютуб и почту"]),
        ("pc", "app", ["Открой блокнот и напечатай привет", "Запусти хром и перейди на вики", "Открой калькулятор, сколько будет 25 на 4", "Включи джаз", "Включи фильм Матрица"]),
        ("pc", "shot", ["Сделай скриншот и опиши, что на нём", "Сделай скриншот, что тут не так", "Сделай скриншот и вставь в документ"]),
        ("home", "off", ["Погаси свет и включи телевизор", "Выключи свет и телевизор", "Выключи свет в зале и на кухне", "Выключи свет и пожелай мне спокойной ночи", "Выключи весь свет", "Выключи везде свет", "Включи свет, опусти шторы", "Сделай уютно"]),
        ("files", "trash", ["Удали дубликаты и отсортируй остальное", "Удали старые скриншоты и пустые папки", "Удали все временные файлы", "Почисти загрузки"]),
        ("tasks", "stop", ["Останови все задачи", "Останови задачу дайджест и запусти новую"]), ("tasks", "remove", ["Удали все задачи", "Удали задачу дайджест и подготовь вместо неё новую"])]
bad = [q for cap, op, qs in MORE for q in qs if say(q, "x", d(cap, op))]
ok(not bad, f"просьба шире одного действия — ход не закрыт: {bad}")
ONE = [("pc", "open", ["Открой папку Загрузки", "Лира, открой, пожалуйста, папку «Война и мир»", "Открой план."]), ("pc", "url", ["Открой ютуб", "Зайди на сайт банка"]), ("pc", "app", ["Запусти калькулятор", "Открой хром"]),
       ("pc", "shot", ["Сделай скриншот", "Сделай снимок экрана"]), ("home", "on", ["Включи свет в зале", "Погаси свет на кухне", "Сделай свет ярче"]), ("files", "trash", ["Удали файл смета", "Убери старые скриншоты"]),
       ("tasks", "stop", ["Останови задачу дайджест"])]
bad = [q for cap, op, qs in ONE for q in qs if not say(q, "x", d(cap, op))]
ok(not bad, f"одно действие с одним предметом — говорит программа сразу: {bad}")
h.n = 3; h.match = lambda t: [{"name": "Лампа"}] * 3
ok(say_of(P.t_smart_home({"action": "on", "target": "свет"}, {"home": h})) == "Включил: Лампа (3).", "три лампы с одним именем — числом")
ok(say_of(P.t_smart_home({"action": "brightness", "target": "свет", "value": 30}, {"home": h})) == "Готово: Лампа (3) — 30 %.", "яркость — со значением")
(tmp / "Desktop").mkdir(); ok(say_of(P.t_open_path({"path": str(tmp / "Desktop")}, {})) == "Открыл рабочий стол.", "Desktop — «рабочий стол»")
ok(say_of(W.t_open_url({"url": "https://xn--d1abbgf6aiiy.xn--p1ai/"}, {})) == "Открыл президент.рф в браузере." and say_of(W.t_open_url({"url": "https://m.youtube.com/x"}, {})) == "Открыл youtube.com в браузере.", "адрес — как его знают люди")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
