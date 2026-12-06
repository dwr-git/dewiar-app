"""Лира 2, глубокая дорожка, первый сценарий (стенд 06.12: «почисти Загрузки от дубликатов» — 0 из 6). Задача о
дубликатах сама берёт навык-сценарий files-dupes (data/skills; владелец 06.12: «готовые планы — это скилы?… навести во всём
порядок, кристально чисто»): готовый план из четырёх шагов, только нужные инструменты (11 вместо 25), подсказка без
«Мастерской», песочницы и помощников. Инструмент file_dupes (одинаковые по СОДЕРЖИМОМУ, а не по имени; список —
outputs/дубликаты.csv; в группе остаётся самый старый) и delete_files (спросит человека, в Корзину), а не пишет свой код.
После удаления задача сама проверяет, что файлов больше нет, — и не верит словам «удалено»."""
import csv, os, time, types
from pathlib import Path
from task_mock import TMP, Host, Mock, done, ok  # noqa: E402
import tasks as TK  # noqa: E402
import skills as SK  # noqa: E402

mock = Mock({})
host = Host(mock)
host.confirm = lambda q, cancel=None: True
host.skills = SK.Skills(types.SimpleNamespace(get=lambda *a: None))
host.skills_prompt = host.skills.prompt
tm = TK.TaskManager(host)
dl = TMP / "Загрузки"
(dl / "фото").mkdir(parents=True, exist_ok=True)
(dl / "отпуск.jpg").write_bytes(b"JPEG" * 5000)
(dl / "фото" / "отпуск (1).jpg").write_bytes(b"JPEG" * 5000)
(dl / "копия отпуск.jpg").write_bytes(b"JPEG" * 5000)
(dl / "договор.pdf").write_bytes(b"%PDF" + b"1" * 3000)
(dl / "договор (2).pdf").write_bytes(b"%PDF" + b"1" * 3000)
(dl / "другой.pdf").write_bytes(b"%PDF" + b"2" * 3000)            # тот же размер, другое содержимое — не дубликат
(dl / "тот же.txt").write_text("разное", encoding="utf-8")
old = time.time() - 86400 * 30
os.utime(dl / "отпуск.jpg", (old, old))
os.utime(dl / "договор.pdf", (old, old))

t = tm.create("Почистить Загрузки", "Найди файлы-дубликаты в Загрузках, покажи список и удали лишние после согласия", start=False, folders=[str(dl)])
names = [x["name"] for x in tm._specs(t)]
ok(t.data.get("skill") == "files-dupes", "задача сама взяла навык-сценарий files-dupes")
ok({"file_dupes", "delete_files", "show", "todo_update", "ask_user", "finish"} <= set(names) and len(names) <= 12
   and not {"run_python", "web_search", "spawn_parts", "write_file"} & set(names), f"только нужные инструменты ({len(names)}): {names}")
ok([x["text"][:20] for x in t.todos()] == ["Найти дубликаты в па", "Показать итог и спис", "Удалить лишние копии", "Итог: сколько удален"],
   "план — из навыка, сразу на карте (4 шага)")
sp = tm._system(t)
ok("НАВЫК ЗАДАЧИ «files-dupes»" in sp and "МАСТЕРСКАЯ" not in sp and "ПЕСОЧНИЦА" not in sp and "ЧАСТИ И РАЗВЕДКА" not in sp
   and "вызови wait" not in sp and "У тебя есть навыки" not in sp and len(sp) < 3600, f"подсказка — только про эту задачу ({len(sp)} знаков)")
ok("set_criteria" not in tm._state(t) and "Критериев готовности ещё нет" not in tm._state(t), "критерии не выдумывать — у навыка проверки кодом")
t2 = tm.create("Обзор", "Сделай обзор ноутбуков до 1500 рублей", start=False)
n2 = [x["name"] for x in tm._specs(t2)]
ok(not t2.data.get("skill") and "file_dupes" not in n2 and "run_python" in n2 and "МАСТЕРСКАЯ" in tm._system(t2) and "У тебя есть навыки" in tm._system(t2),
   "задача без навыка-сценария — как раньше (общий набор и подсказка)")

r = tm._tool(t, "file_dupes", {"path": str(dl)})
ok("групп одинаковых файлов: 2" in r and "лишних копий: 3" in r and "outputs/дубликаты.csv" in r and "delete_files" in r, f"нашла 2 группы, 3 лишних: {r[:160]}")
rows = list(csv.reader(open(t.dir / "outputs" / "дубликаты.csv", encoding="utf-8-sig"), delimiter=";"))
keep = {r_[2] for r_ in rows[1:] if r_[1] == "оставить"}
ok(keep == {str(dl / "отпуск.jpg"), str(dl / "договор.pdf")}, f"в группе остаётся самый старый: {sorted(keep)}")
extra = t.data["dupes"]["extra"]
ok(len(extra) == 3 and str(dl / "другой.pdf") not in extra, "другое содержимое того же размера — не дубликат")
ok(all(Path(x).exists() for x in extra), "сам поиск ничего не удаляет")
ok("Дубликаты: групп 2, лишних копий 3" in (t.dir / "журнал.md").read_text(encoding="utf-8"), "в журнале — итог поиска")
r2 = tm._tool(t, "file_dupes", {"path": str(dl)})
ok("групп одинаковых файлов: 2" in r2, "свой же список в outputs/ не считается дубликатом при повторе")

# проверка после удаления: часть «удалили», часть осталась
os.remove(extra[0]); os.remove(extra[1])
out = tm._check_deleted(t, {"paths": extra}, "Перемещено в корзину: …")
ok("⚠ Проверка: 1 из 3" in out and "Не говори, что удалено всё" in out, f"файл остался — так и сказано: {out[-120:]}")
os.remove(extra[2])
out = tm._check_deleted(t, {"paths": extra}, "Перемещено в корзину: …")
ok("✔ Проверено: всех 3" in out and len(t.data["dupes"]["removed"]) == 3, "все удалены — проверено кодом, счёт в задаче")
done()
