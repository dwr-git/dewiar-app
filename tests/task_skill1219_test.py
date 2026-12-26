"""Стенд 19.12 (pc_dupes1204, 0 из 3 прогонов): «Почисти мне папку Загрузки от файлов-дубликатов» — модель в разговоре
читала навык files-dupes (use_skill) и выполняла его шаги сама: run_command, удаление без списка и «да». Навык-сценарий
(поле task в SKILL.md: files-dupes, digest, docs-table) рассчитан на фоновую задачу — там план, проверка кодом и «да» перед
удалением, и задача сама берёт навык по цели (Tasks.create → for_task).

Слой, а не фраза: 1) в разговоре use_skill навыка-сценария возвращает указание программы — «поставь фоновую задачу
(start_task), папку — в folders», а не шаги; в задаче — текст навыка как раньше; 2) во всех списках навыков (полная, короткая,
«справка к вопросу») такой навык помечен «фоновой задачей: start_task». Класс — все навыки с полем task, не одна фраза."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_CONFIG_DIR", tempfile.mkdtemp())
import skills  # noqa: E402
import tools as T  # noqa: E402
import tools_base  # noqa: E402
import prompt_short  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class FS:
    def get(self, a, b=None):
        return [] if b else {}


sk = skills.Skills(FS())
task_skills = [x for x in sk.enabled() if x.get("task")]
names = {x["name"] for x in task_skills}
ok({"files-dupes", "digest", "docs-table"} <= names, f"навыки-сценарии на месте: {sorted(names)}")

# 1. use_skill: в разговоре — указание поставить задачу, в задаче — сам навык
for x in task_skills:
    chat = sk.use(x["name"], in_task=False)
    ok("start_task" in chat and "## План" not in chat and "фоновой задачей" in chat.lower(),
       f"{x['name']}: в разговоре — «поставь фоновую задачу», а не шаги навыка")
    full = sk.use(x["name"])
    ok("## План" in full and "Папка навыка" in full, f"{x['name']}: в задаче — текст навыка, как раньше")
plain = next(x for x in sk.enabled() if not x.get("task") and not skills.WORKSHOP_RX.search(x.get("body") or ""))   # мастерская — тоже задачей (1.2.28)
ok(sk.use(plain["name"], in_task=False) == sk.use(plain["name"]), f"обычный навык ({plain['name']}) в разговоре — как раньше")
ok("folders" in sk.use("files-dupes", in_task=False), "указание называет folders — куда папку")


# 2. через «Руки»: разговор и задача различаются флагом CALL.task (его ставит Tasks._call)
class S:
    def get(self, *k):
        return {} if k[0] == "tools" else None


tb = T.Toolbox(S(), None, skills=sk)
out = tb.run("use_skill", {"name": "files-dupes"})
ok(isinstance(out, str) and "start_task" in out and "## План" not in out, f"разговор: use_skill files-dupes → задача ({str(out)[:80]!r})")
tools_base.CALL.task = True
try:
    out = tb.run("use_skill", {"name": "files-dupes"})
finally:
    tools_base.CALL.task = False
ok("## План" in out, "задача: use_skill files-dupes → план навыка")

# ревью 1.2.8: дело по расписанию («выполни сам») — шаги навыка, а не «поставь задачу» (CALL.job ставит _use_tool)
tools_base.CALL.job = True
try:
    out = tb.run("use_skill", {"name": "digest"})
finally:
    tools_base.CALL.job = False
ok("## План" in out, "дело по расписанию: use_skill digest → шаги навыка")
et = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok('tools_base.CALL.job = bool(getattr(turn, "via_job", False) or getattr(turn, "raw", False))' in et, "ход дела ставит CALL.job на время действия")
ok("use_skill и его шаги" in (ROOT / "core/engine_music.py").read_text(encoding="utf-8"), "поручение дела: навык-сценарий — сам, без start_task")
note = sk.use("digest", in_task=False)
ok(skills.is_task_note(note) and not skills.is_task_note(sk.use("digest")) and not skills.is_task_note(sk.use("letters", in_task=False)),
   "is_task_note узнаёт указание и только его")
import domains  # noqa: E402
big = domains.as_big(note, domains.big_on(lambda *k: None))
ok("start_task" not in big and "tasks (op start)" in big, f"указание — словами крупного «Задачи»: {big[big.find('вызови'):][:60]!r}")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('__import__("skills").is_task_note(r) for c, r in zip(calls, results)' in ea and 'more.append("tasks")' in ea,
   "ход: указание навыка-сценария добавляет «Задачи» в набор, если их нет")

# 3. списки навыков помечают сценарии
full = sk.prompt()
ok("files-dupes:" in full and "(фоновой задачей: start_task)" in full and "сразу start_task" in full.replace("\n", " "),
   "полная подсказка: сценарий помечен и сказано, что с ним делать")
lean = sk.prompt_lean()
ok("files-dupes (фоновой задачей: start_task)" in lean and "сразу start_task" in lean, "короткий список: сценарий помечен")
ok("letters (" not in lean, "обычный навык — без пометки")
short = prompt_short.skills([sk.label(x) for x in sk.enabled()])
ok("files-dupes (фоновой задачей: start_task)" in short and "start_task" in short, "«Короткая подсказка»: сценарий помечен")
task_p = sk.prompt(chat=False)
ok("files-dupes:" in task_p and "start_task" not in task_p and "фоновой задачей" not in task_p,
   "подсказка самой задачи (skills_prompt) — без пометки и без «сразу start_task» (ревью 1.2.8)")
ok("self.skills.prompt(chat=False)" in (ROOT / "core/answer_prompt.py").read_text(encoding="utf-8")
   and "skills().prompt(chat=False)" in (ROOT / "core/cloudrunner.py").read_text(encoding="utf-8"), "задача (своя и облачная) берёт её")
hint = sk.hint_for("Почисти мне папку Загрузки от файлов-дубликатов, одинаковые файлы")
ok("files-dupes (фоновой задачей" in hint, f"справка к вопросу: сценарий с пометкой ({hint[:120]!r})")

# 4. задача по-прежнему находит навык по цели (класс фраз — не одна)
for q in ("Почисти мне папку Загрузки от файлов-дубликатов", "найди одинаковые фото в Изображениях", "собери дайджест про ИИ за неделю",
          "сведи договоры в одну таблицу"):
    ok(sk.for_task(q) is not None, f"задача берёт навык по цели: «{q}»")

print("\nИТОГ:", "всё хорошо" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
