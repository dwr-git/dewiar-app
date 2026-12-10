"""№1410 (10.12, компьютер): задача работала (РСВ: проверка требовала настоящий xlsx, запускать код человек не разрешал), человек
написал «завершим» — фраза ушла «просто разговором» без действий, задача продолжила «и постоянно обращалась к серверу».
Теперь «завершим / заверши задачу / останови задачу / хватит работать» при одной задаче в работе (идёт, ждёт ответа, спит) —
программа останавливает её сама, и в чате, и голосом, и когда задача ждёт ответа («завершим» — не ответ ей). Голое «стоп /
хватит» — не сюда (музыка и речь); задач нет или их несколько — решает модель."""
import os, sys, threading, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from acts_quick import QuickMixin as Q  # noqa: E402


import time  # noqa: E402


class T:
    def __init__(self, tid, status, title="Исправить РСВ", told=True):
        self.id, self.status, self.title = tid, status, title
        self.data = {"progress_told_at": time.time() - 30} if told else {}


class TM:
    def __init__(self, *ts):
        self.tasks = {t.id: t for t in ts}
        self.stopped = []

    def stop(self, tid):
        t = self.tasks[tid]
        t.status = "stopped"
        self.stopped.append(tid)
        return t


def run(phrase, *ts):
    said, ev = [], []
    q = types.SimpleNamespace(tasks=TM(*ts), TASK_STOP_RX=Q.TASK_STOP_RX, emit=lambda *a, **k: ev.append(k),
                              _say_quick=lambda m, *a, **k: said.append(m))
    return Q._task_stop_cmd(q, phrase, None), q.tasks.stopped, said


for ph in ("завершим", "Завершим.", "давай завершим", "ну всё, заканчивай", "закончим на этом", "заверши задачу", "Лира, заверши задачу",
           "останови задачу", "прекрати работу, пожалуйста", "хватит работать", "отмени задачу", "завершай, спасибо", "заканчиваем"):
    done, st, said = run(ph, T("a", "running"))
    ok(done and st == ["a"] and said and "Остановила задачу «Исправить РСВ»" in said[0], f"«{ph}» при идущей задаче — остановлена")
done, st, _ = run("завершим", T("a", "waiting", told=False))
ok(done and st == ["a"], "задача ждёт ответа — «завершим» про неё")
for ph in ("давай закончим, спасибо", "закончим на этом", "завершим"):
    done, st, _ = run(ph, T("a", "running", told=False))
    ok(not done and not st, f"«{ph}», а задача давно молчит (прощание) — не трогаем")
    done, st, _ = run(ph, T("a", "sleeping"))
    ok(not done and not st, f"«{ph}» — задачу по расписанию (спит) не останавливаем")
done, st, _ = run("останови задачу", T("a", "sleeping", told=False))
ok(done and st == ["a"], "«останови задачу» — и спящую")
for ph in ("стоп", "хватит", "останови", "завершим разговор о погоде, расскажи анекдот", "заверши предложение: мама мыла…", "давай закончим квартиру в Sweet Home"):
    done, st, _ = run(ph, T("a", "running"))
    ok(not done and not st, f"«{ph}» — не про задачу: не трогаем")
done, st, _ = run("завершим", T("a", "done"))
ok(not done, "задач в работе нет — решает модель")
done, st, _ = run("завершим", T("a", "running"), T("b", "running", "Презентация"))
ok(not done and not st, "в работе две — какую, спросит модель")
ch = T("c", "running", "Часть")
ch.data["parent"] = "a"
done, st, _ = run("завершим", T("a", "running"), ch)
ok(done and st == ["a"], "часть задачи не считаем отдельной — останавливаем главную (с частями)")

src = {f: (ROOT / f"core/{f}").read_text(encoding="utf-8") for f in ("engine_answer.py", "acts_confirm.py", "engine_audio.py", "ears_listen.py")}
ok("self._task_stop_cmd(text, via)" in src["engine_answer.py"], "чат и голос без вопроса задачи — быстрая команда")
ok("if self._task_stop_cmd(text, how):" in src["acts_confirm.py"], "задача ждёт ответа, а набрали «завершим» — остановить, а не ответить ей")
ok(all('self._task_stop_cmd(text, "voice")' in src[f] for f in ("engine_audio.py", "ears_listen.py")), "и голосом в окне ответа задаче")
# и сам круг в задаче: имя функции пришло целым вызовом текстом — «нет такого инструмента «{"name": "ask_user", …}»»
import llm_sse  # noqa: E402
col = llm_sse._Collector()
col.calls[0] = {"id": "c1", "name": '{"name": "ask_user", "arguments": {"question": "Как поступаем?"}}</arg_value>', "args": ""}
col.calls[1] = {"id": "c2", "name": "file_glob", "args": '{"pattern": "**/*.xlsx"}'}
got = col.tool_calls()
ok(got and got[0]["name"] == "ask_user" and got[0]["args"] == {"question": "Как поступаем?"} and got[1]["name"] == "file_glob",
   f"вызов целиком в имени — разобран: {[(c['name'], c['args']) for c in got]}")
col = llm_sse._Collector()
col.calls[0] = {"id": "c1", "name": "какой-то текст без вызова", "args": ""}
ok([c["name"] for c in col.tool_calls()] == ["какой-то текст без вызова"], "не разобрать — как было (ошибка «нет такого инструмента» с подсказкой)")
if fails:
    sys.exit(1)
print("ALL OK")
