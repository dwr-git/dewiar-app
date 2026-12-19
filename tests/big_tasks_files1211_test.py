"""План «Стабильно», шаг 4 (1.1.76): крупные «Задачи» и «Файлы» — последние большие направления, где модель выбирала из
россыпи узких действий. Как «Музыка» и «Почта»: вид для модели, исполняют прежние узкие (domains.LOWER) со всеми их
охранами (папки и сеть задачи — с «да» человека, удаление — в корзину с подтверждением). И общий слой: всё, что программа
пишет модели (подсказка, проверки «запусти start_task», итоги действий), — именами крупных, которые у неё есть: Gemini не
может вызвать того, чего нет в списке (engine_answer._viewed)."""
import json
import os
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import domains as D  # noqa: E402
import settings  # noqa: E402
import tools  # noqa: E402

low = lambda n, **a: D.lower({"name": n, "args": a})  # noqa: E731
# «Задачи»
r = low("tasks", op="start", goal="Собери дайджест по ИИ за неделю", title="Дайджест", folders=["/home/a/Документы"], network=False, query="x")
ok(r["name"] == "start_task" and r["args"] == {"goal": "Собери дайджест по ИИ за неделю", "title": "Дайджест", "folders": ["/home/a/Документы"],
                                               "network": False} and r["_as"] == "tasks", f"start → start_task с целью и папками, чужие ключи — прочь: {r}")
ok(low("tasks", op="status")["name"] == "task_status" and low("tasks", op="status")["args"] == {}, "status → task_status")
ok(low("tasks", op="stop", name="дайджест") == dict(low("tasks", op="stop", name="дайджест"), name="stop_task", args={"name": "дайджест"}), "stop → stop_task")
ok(low("tasks", op="resume", name="отчёт")["name"] == "resume_task", "resume → resume_task")
t = low("tasks", op="tell", name="билет", text="номер 123", folders=["/x"])
ok(t["name"] == "tell_task" and t["args"] == {"name": "билет", "text": "номер 123", "folders": ["/x"]}, f"tell → tell_task: {t}")
ok(low("tasks", op="remove", name="старая")["name"] == "remove_task", "remove → remove_task")
# «Файлы»
ok(low("files", op="read", path="Входящие/скан.pdf") == dict(low("files", op="read", path="Входящие/скан.pdf"), name="read_file", args={"path": "Входящие/скан.pdf"}),
   "read → read_file")
f = low("files", op="find", path="договор.docx", text="Иванов", whole_word=True)
ok(f["name"] == "doc_find" and f["args"] == {"path": "договор.docx", "text": "Иванов", "whole_word": True}, f"find → doc_find: {f}")
rp = low("files", op="replace", path="договор.docx", replacements=[{"find": "2025", "replace": "2026"}], save_as="договор 2026.docx")
ok(rp["name"] == "doc_replace" and rp["args"]["replacements"] == [{"find": "2025", "replace": "2026"}] and rp["args"]["save_as"] == "договор 2026.docx",
   "replace → doc_replace с парами и save_as")
ok(low("files", op="unzip", path="a.zip")["name"] == "archive_open" and low("files", op="ocr", path="чек.jpg", pages="1-2")["args"] == {"path": "чек.jpg", "pages": "1-2"},
   "unzip → archive_open, ocr → ocr со страницами")
ok(low("files", op="print", path="x.pdf", copies=2)["args"] == {"path": "x.pdf", "copies": 2}, "print → print_file с копиями")
ok(low("files", op="delete", paths=["/home/a/tmp"])["args"] == {"paths": ["/home/a/tmp"]} and low("files", op="delete", path="/home/a/x")["args"] == {"paths": ["/home/a/x"]},
   "delete → delete_files (paths; один path — списком)")
ok(low("files", op="draw") == {"name": "files", "args": {"op": "draw"}}, "неизвестный op — не опускается (вид честно ответит ошибкой)")
ok("Ничего не сделано" in tools.TOOLS["files"][3]({"op": "draw"}, {}) and "Ничего не сделано" in tools.TOOLS["tasks"][3]({}, {}),
   "неизвестный op дошёл до исполнения — честная ошибка с перечнем op")

# охраны узких — на месте: политика исполнения — у узкого
ok(tools.TOOLS["delete_files"][2] == "confirm", "удаление в корзину — по-прежнему с подтверждением человека (исполняет delete_files)")
ok(set(tools.TOOLS["tasks"][1]["properties"]["op"]["enum"]) == set(D.LOWER["tasks"]) and set(tools.TOOLS["files"][1]["properties"]["op"]["enum"]) == set(D.LOWER["files"]),
   "op в описании для модели — ровно те, что умеет таблица")

# в наборе хода — на месте первого узкого, все шесть / семь — одним
def conf(**kw):
    c = {("llm", "big_all"): True, ("llm", "tasks1"): True, ("llm", "files1"): True}
    c.update({("llm", a): b for a, b in kw.items()})
    return lambda *k: c.get(k)


spec = lambda *ns: [{"name": n} for n in ns]  # noqa: E731
names = lambda sp: [D.spec_name(x) for x in sp]  # noqa: E731
sw = names(D.big_swap(spec("web_search", "start_task", "task_status", "calc", "tell_task", "read_file", "ocr", "delete_files", "open_path"), conf()))
ok(sw == ["web_search", "tasks", "calc", "files", "open_path"], f"шесть действий задач — «Задачи», семь файловых — «Файлы», на месте первого узкого: {sw}")
ok(names(D.big_swap(spec("start_task", "read_file"), conf(tasks1=False))) == ["tasks", "files"], "старое «tasks1: false» не читается")
ok(names(D.big_swap(spec("start_task", "read_file"), conf(), kids=True)) == ["start_task", "read_file"], "детский режим и дела по расписанию — без крупных")
ok("tasks1" not in settings.DEFAULTS["llm"] and "files1" not in settings.DEFAULTS["llm"], "1.2.8: «Задачи», «Файлы» одним — в коде, без переключателей")
ok({"tasks", "files"} <= D.VIEW_ONLY and D.big_on(conf()) >= {"tasks", "files"}, "вид для модели — опускаются всегда; в правилах — их имена")
ok(D.narrow_of_big({"tasks"}) >= D.TASKS_REPLACES and "start_task" in D.call_names([{"name": "tasks", "args": {"op": "start", "goal": "x"}}]),
   "проверки хода видят start_task за «Задачами» (called_n, «просили готовую вещь — задача запущена?»)")

# студия: «Задачи» и «Файлы» — не отдельные переключатели; узкие — в каталоге
src = (ROOT / "core/tools.py").read_text(encoding="utf-8")
ok('if n in ("music", "mail", "tasks", "files", "close"):' in src and '"notes", "music", "mail", "tasks", "files", "close") and self.policy(n)[0]]' in src,
   "в каталоге студии и в общем наборе — только узкие (крупные ставит big_swap)")

# слой «модель видит свои имена» — только в разговоре, по всему, что пишет программа
import engine_answer as EA  # noqa: E402
g = conf(dela=True, notes1=True, money1=True, music1=True, mail1=True)
sys_, msgs = EA._viewed(g, "Просят презентацию — запусти фоновую задачу (start_task). Файл — read_file.",
                        [{"role": "user", "content": "Сделай презентацию"}, {"role": "assistant", "content": "start_task"},
                         EA._prog("СТОП. Запусти фоновую задачу start_task: в goal перенеси просьбу целиком"),
                         {"role": "tool", "content": "обработать много файлов — start_task (навык archive)"},
                         {"role": "user", "content": [{"type": "text", "text": "прочитай read_file"}, {"type": "image_url", "image_url": {"url": "x"}}]}],
                        [{"name": "tasks"}, {"name": "files"}])
ok("tasks (op start)" in sys_ and "files (op read)" in sys_ and "start_task" not in sys_, f"подсказка — именами крупных: {sys_}")
ok("tasks (op start)" in msgs[2]["content"] and msgs[3]["content"] == "обработать много файлов — start_task (навык archive)"
   and msgs[1]["content"] == "start_task" and msgs[4]["content"][0]["text"] == "прочитай read_file" and msgs[4]["content"][1]["type"] == "image_url",
   "проверка программы «запусти start_task» — именами крупных; слова модели, итоги и слова человека — как были")
s2, _ = EA._viewed(lambda *k: None, "start_task", [], [])
ok(s2 == "tasks (op start)", "без переключателя llm.big_all — тексты программы всегда именами крупных")
s3, _ = EA._viewed(g, "запусти start_task", [], [{"name": "start_task"}])
ok(s3 == "запусти start_task", "узкое в наборе хода (детский режим) — его имя остаётся")
s4, _ = EA._viewed(g, "запусти start_task", [], [{"name": "remember"}])
ok(s4 == "запусти tasks (op start)", "в ходе без «Задач» — те же имена, что и с ними: начало подсказки одно (кэш сервера)")
ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok(ea.count("_sev(self.s.get, ") >= 10 and "stream_events(" not in ea.replace("return stream_events(p, system, msgs, **kw)", "").replace('"""stream_events', ""),
   "все запросы хода к модели — через _sev (виды имён)")
ok('"start_task" in __import__("domains").narrow_of_big(spec_names(specs or []))' in ea and
   '_dom_lower(c, self.s.get).get("name") == "start_task"' in ea, "«просили готовую вещь» и «задача запущена — дальше без действий» — и с «Задачами»")
# рецензия 1.1.76: слова человека, вложения и содержимое — как есть; пути и ссылки — не вызовы
s5, m5 = EA._viewed(g, "запусти start_task", [{"role": "user", "content": "прочитай скан\n\nВложения:\nВходящие/ocr.pdf"},
                                             {"role": "user", "content": "почини функцию send_email и read_file в ~/bot"},
                                             {"role": "tool", "content": "def read_file(p):\n    return open(p).read()"},
                                             EA._prog("ПРОВЕРКА: вызови start_task.")], [{"name": "tasks"}])
ok(m5[0]["content"].endswith("Входящие/ocr.pdf") and "send_email и read_file" in m5[1]["content"] and "def read_file(p)" in m5[2]["content"],
   f"слова человека, вложение и содержимое файла — как есть: {[x['content'][-40:] for x in m5[:3]]}")
ok(m5[3]["content"] == "ПРОВЕРКА: вызови tasks (op start)." and all("_prog" not in x for x in m5), "проверка программы — именами крупных; метка снята перед запросом")
for t in ("Входящие/ocr.pdf", "~/ocr/scan.pdf", "ocr-1.png", "github.com/tesseract-ocr/x"):
    ok(D.as_big(t, {"files"}) == t, f"путь и ссылка — не вызов: {t}")
ok(D.as_big("используй ocr, потом read_file.", {"files"}) == "используй files (op ocr), потом files (op read).", "имя в тексте программы — именем крупного")
ok({"read_file", "doc_find", "ocr", "archive_open", "read_email"} <= D.CONTENT_TOOLS, "итоги чтения файла и письма — как есть (не переписываются)")
sw2 = D.big_swap([{"name": "run_command", "description": "Разобрать папки — не командой, а start_task."}, {"name": "start_task", "description": "x"}], conf())
ok(sw2[0]["description"] == "Разобрать папки — не командой, а tasks (op start)." , f"описания других действий — именами крупных: {sw2[0]['description']}")
sw3 = D.big_swap([{"name": "run_command", "description": "Разобрать папки — не командой, а start_task."}], conf())
ok(sw3[0]["description"] == sw2[0]["description"], "и в ходе без «Задач» — то же описание (кэш начала запроса)")
ok("не командами терминала" in tools.TOOLS["files"][0] and "главные папки" in tools.TOOLS["files"][0] and "хватит напоминать" in tools.TOOLS["tasks"][0],
   "в описаниях — важное из узких: удаление не терминалом, главные папки, «хватит напоминать про задачу»")
et = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok("здесь недоступно" in et and "выключен пользователем" in et, "выключено не человеком (сервер без принтера) — «здесь недоступно», а не «выключил пользователь»")

print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
