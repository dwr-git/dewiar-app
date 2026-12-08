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

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
