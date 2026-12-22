"""Большой набор «Задач» (больших, в фоне) — уровень 1 «понимание без модели» (план владельца 16.12, п. 4; ворота — цифра не
падает). Как идёт, продолжить, остановить, удалить — data/task_phrases.json × tools/corpus_tasks.py. Было (1.2.12): 444 из
1024 — «как там задача?» и «продолжи задачу» всегда шли модели, а «будь добра, останови задачу» не останавливала. «Задачи на
сегодня» — дела дня, «реши задачу по математике» — не сюда. Дальше — не ниже data/corpus/tasks.base.json."""
import json, os, subprocess, sys, tempfile, time, types
from datetime import datetime
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_tasks.py"), "--out", str(tmp / "p.json")], check=True, capture_output=True)
ok((tmp / "p.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/tasks.json").read_text(encoding="utf-8"),
   "data/corpus/tasks.json — ровно то, что собирает tools/corpus_tasks.py из data/task_phrases.json")
r = subprocess.run([sys.executable, str(ROOT / "tools/corpus_tasks.py"), "--measure", "--json", str(tmp / "m.json")],
                   capture_output=True, text=True, timeout=600)
print(r.stdout[-1300:], r.stderr[-500:])
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/tasks.base.json").read_text(encoding="utf-8"))
ok(m.get("n") == base["n"] and m.get("pc", 0) >= base["pc"], f"набор: {m.get('pc')} из {m.get('n')} (ворота — {base['pc']}): {[x['say'] for x in m.get('bad', [])][:3]}")
import task_ask  # noqa: E402
t0 = time.time()
for q in ("как там задача " + "про фильмы " * 13, "что с " + "моя " * 35, "продолжи задачу " + "а " * 60, "покажи " * 20):
    task_ask.parse(q)
ok(time.time() - t0 < 1, f"длинное и странное разбирается быстро: {time.time() - t0:.2f} с")
F = task_ask.find
T3 = [("a", "Подбор фильмов на вечер", ""), ("b", "Анализ кода проекта", ""), ("c", "Отпуск", "Найти билеты в Стамбул")]
ok(F(T3, "фильмы") == ["a"] and F(T3, "анализ кода") == ["b"] and F(T3, "билетам") == ["c"] and F(T3, "отпуску") == ["c"] and not F(T3, "менеджера"),
   "задача находится по названию в любом падеже, а нет в названии — по цели")

ok(task_ask.parse("Закончи делать задачу") is None and task_ask.parse("Начни заново задачу") is None, "«закончи делать» и «начни заново» — не «продолжи»")
import tasks as TK  # noqa: E402
tm = types.SimpleNamespace(tasks={"a": types.SimpleNamespace(id="a", title="Анализ рынка", status="done", data={"goal": "Подготовь отчёт о рынке кофе"})})
try:
    TK.TaskManager.get(tm, "отчёт"); got = "нашлась"
except KeyError:
    got = "нет"
ok(got == "нет" and TK.TaskManager.get(tm, "анализу рынка").id == "a", "задача по имени — по названию, а не по цели: иначе удалили бы не ту")
import engine_tools as ET  # noqa: E402
NOW = datetime.now().strftime("%Y-%m-%dT%H:%M")


def task(i, title, status, ru, **k):
    return dict({"id": i, "title": title, "status": status, "status_ru": ru, "updated": NOW, "created": NOW}, **k)


def go(q, *items):
    said, started = [], []

    class TM:
        def list(self): return list(items)

        def start(self, i):
            started.append(i)
            return types.SimpleNamespace(title=next(x["title"] for x in items if x["id"] == i))
    e = types.SimpleNamespace(tasks=TM(), emit=lambda *a, **k: None, _say_quick=lambda t, *a, **k: said.append(t))
    return ET.ToolsMixin._task_talk_cmd(e, q), (said or [""])[0], started


A = task("a", "Подбор фильмов", "running", "выполняется", progress=[3, 7])
B = task("b", "Анализ кода", "waiting", "ждёт ответа", question="Дать доступ к папке?")
C = task("c", "Отпуск", "paused", "на паузе")
D = task("d", "Цены на ноутбуки", "done", "готово", result="## Итог\nСамый **выгодный** — модель X.")
ok(go("Как там задача?", A)[1] == "«Подбор фильмов» — выполняется, 3 из 7 по плану.", f"одна задача: {go('Как там задача?', A)[1]}")
s = go("Что с задачами?", A, B)[1]
ok(s.startswith("В работе «Подбор фильмов» — 3 из 7 по плану") and "ждёт вашего ответа «Анализ кода»" in s and s.endswith("Вопрос: Дать доступ к папке?"), f"несколько: {s}")
s = go("Готова ли задача про ноутбуки?", A, D)[1]
ok(s == "«Цены на ноутбуки» — готово. Итог Самый выгодный — модель X.", f"названная готова — с итогом: {s}")
ok(go("Продолжи задачу", A, C) == (True, "Продолжаю задачу «Отпуск».", ["c"]), "«продолжи задачу» — та, что на паузе")
ok(go("Продолжи задачу", A)[1:] == ("Задача «Подбор фильмов» и так идёт.", []), "идёт — так и сказано")
ok(go("Продолжи задачу про ноутбуки", A, C, D)[0] is False and go("Продолжи задачу", C, task("e", "Ещё одна", "stopped", "остановлена"))[0] is False,
   "готовая или две стоящих — какую, спросит модель")
ok(go("Как там задача?")[0] is False and go("Как там задача про Марс?", A)[0] is False and go("Какие у меня задачи на сегодня?", A)[0] is False,
   "больших задач нет, нет такой, дела дня — решает модель")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
