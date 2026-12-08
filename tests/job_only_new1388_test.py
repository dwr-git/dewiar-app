"""№1388, итог четырёх кругов проверки 1.1.55: «молчать, если нового нет» — свойство дела по расписанию (only_new), его ставят
при заведении (schedule_job) или меняют потом (change_reminder, dela move) — модель по словам человека; голосом при заведении
— узкое ONLY_NEW_RX, и Лира говорит «если нового нет — промолчу». Программа держится за свойство, а не угадывает по тексту."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as T  # noqa: E402
from tools import TOOLS  # noqa: E402

R = T.Reminders(on_fire=lambda it: None)
ctx = {"reminders": R}
out = T.t_schedule_job({"task": "Проверять почту и сообщать о новых письмах", "when": "каждый час", "only_new": True}, ctx)
job = next(x for x in R.items if x.get("kind") == "job")
ok(job.get("only_new") is True and "промолчит" in out and "промолчишь" in out, "schedule_job only_new=true — в деле и в подтверждении")
T.t_schedule_job({"task": "Присылать курс доллара", "when": "каждый день в 9"}, ctx)
job2 = [x for x in R.items if x.get("kind") == "job"][-1]
ok(not job2.get("only_new"), "без only_new — сообщает каждый раз, как раньше")

r = T.t_change_reminder({"id": job["id"], "only_new": False}, ctx)
ok(R.get(job["id"]).get("only_new") is False and "каждый раз" in str(r), "change_reminder only_new=false — сообщать каждый раз")
r = T.t_dela({"op": "move", "find": job["id"], "only_new": True}, ctx)
ok(R.get(job["id"]).get("only_new") is True and "промолчу" in str(r), "dela move only_new=true — «если нового нет — промолчу»")
T.t_reminder({"text": "выпить витамины", "when": "завтра в 9"}, ctx)
rem = [x for x in R.items if x.get("kind") != "job"][-1]
ok("только для дел" in str(T.t_change_reminder({"id": rem["id"], "only_new": True}, ctx)) and "only_new" not in R.get(rem["id"]),
   "напоминанию человеку only_new не ставится")

for name in ("schedule_job", "change_reminder", "dela"):
    props = TOOLS[name][1]["properties"]
    ok(props.get("only_new", {}).get("type") == "boolean" and "only_new" in TOOLS[name][0], f"{name}: only_new описан в действии")

src = (ROOT / "core/engine_music.py").read_text(encoding="utf-8")
ok("job_watch.only_new_said(text)" in src and "если нового нет — промолчу" in src, "голосом: «только если новое» — свойство дела и вслух")
ok('item.get("only_new") is True)' in src, "_run_job молчит только у дела с only_new")
ok('out.pop("seen", None)' in (ROOT / "core/acts_alarm.py").read_text(encoding="utf-8"), "память дела окну не отдаётся")

# стенд 08.12 (облако, ×5): «Не говори ничего, если новых писем нет.» про уже заведённое дело — 1/5: модель писала это в память
# («Поняла, буду молчать») или «добавила в условие», а дело не менялось. Теперь — программа, без модели (engine_music._job_only_new)
import types  # noqa: E402
import engine_music  # noqa: E402
said = []


def fresh():
    rs = T.Reminders(on_fire=lambda it: None)
    for x in list(rs.items):
        rs.remove(x["id"])
    return rs


def eng(rs):
    e = types.SimpleNamespace(reminders=rs, emit=lambda *a, **k: None, _reminder_public=lambda x: x,
                              _say_quick=lambda msg, text, via=None: said.append(msg))
    e.run = lambda t: engine_music.MusicMixin._job_only_new(e, t)
    return e


YES = ["Не говори ничего, если новых писем нет.", "не говори мне, если нет новых писем", "Молчи, если новых писем нет",
       "Если новых писем нет — молчи.", "Лира, сообщай только о новых письмах", "говори только если пришло новое письмо",
       "Не беспокой, если в почте ничего нового нет"]
NO = ["не молчи, если писем нет", "скажи, есть ли новые письма", "напомни мне, когда приду домой", "прочитай новые письма"]
for ph in YES:
    R2 = fresh()
    T.t_schedule_job({"task": "Проверять почту и сообщать о важном", "when": "каждый час"}, {"reminders": R2})
    T.t_schedule_job({"task": "Присылать курс доллара", "when": "каждый день в 9"}, {"reminders": R2})
    e = eng(R2); said.clear()
    hit = e.run(ph)
    jb = [x for x in R2.items if x.get("kind") == "job"]
    ok(hit and jb[0].get("only_new") is True and not jb[1].get("only_new") and said and "промолчу" in said[-1],
       f"«{ph}» — дело проверки почты молчит без нового, курс доллара — как был; Лира: {said[-1] if said else '—'}")
for ph in NO:
    R2 = fresh()
    T.t_schedule_job({"task": "Проверять почту", "when": "каждый час"}, {"reminders": R2})
    e = eng(R2)
    ok(not e.run(ph) and not R2.items[0].get("only_new"), f"«{ph}» — не про тишину дела: модели, дело не меняется")
R2 = fresh()
T.t_schedule_job({"task": "Присылать курс доллара", "when": "каждый день в 9"}, {"reminders": R2})
T.t_schedule_job({"task": "Искать новости о Dewiar", "when": "каждый день в 10"}, {"reminders": R2})
ok(not eng(R2).run("Не говори ничего, если ничего нового нет"), "два дела не про почту, не сказано какое — решает модель (спросит)")
R2 = fresh()
T.t_schedule_job({"task": "Искать новости о Dewiar", "when": "каждый день в 10"}, {"reminders": R2})
ok(not eng(R2).run("Не говори ничего, если ничего нового нет") and not R2.items[0].get("only_new"),
   "одно дело не про почту — модели: тишину без нового программа держит только у проверки почты, «промолчу» не обещаем")
R2 = fresh()
T.t_schedule_job({"task": "Проверять почту", "when": "каждый час"}, {"reminders": R2})
ok(eng(R2).run("Не говори ничего, если ничего нового нет") and R2.items[0].get("only_new") is True, "одно дело — проверка почты: ему")
# проверяющий 1.1.57: не про тишину дела — вопросы, диктовка, другие просьбы, «молчишь» вместо «молчи»
for ph in ("почему ты молчишь, если писем нет?", "а почему ты не говоришь, когда писем нет", "Напиши Маше: не пиши мне, если тебя нет на работе",
           "Отправь письмо Пете: если меня нет, молчи", "напомни завтра в 9: молчи, если новых писем нет",
           "запиши в заметку: не говори ничего, если новых писем нет", "удали дело про почту, не говори ничего, если писем нет",
           "молчи, если меня нет дома", "не сообщай мне, если ничего не нашёл", "скажи только когда придёт посылка"):
    R2 = fresh()
    T.t_schedule_job({"task": "Проверять почту", "when": "каждый час"}, {"reminders": R2})
    ok(not eng(R2).run(ph) and not R2.items[0].get("only_new"), f"«{ph}» — не про тишину дела: модели, дело не меняется")
for ph in ("Не говорите ничего, если новых писем нет", "Молчите, если новых писем нет"):
    R2 = fresh()
    T.t_schedule_job({"task": "Проверять почту", "when": "каждый час"}, {"reminders": R2})
    ok(eng(R2).run(ph) and R2.items[0].get("only_new") is True, f"«{ph}» — на «вы» тоже")
R2 = fresh()
ok(not eng(R2).run("Не говори ничего, если новых писем нет"), "дел нет — модели (скажет правду или заведёт)")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
