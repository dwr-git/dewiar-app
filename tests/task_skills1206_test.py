"""Навыки-сценарии для задач (владелец 06.12: «готовые планы — это скилы?… навести во всём порядок, кристально чисто»).
Задача по словам цели сама берёт свой навык (поле task в SKILL.md): «дубликаты» — files-dupes, «дайджест» — digest,
«документы в таблицу» — docs-table; другое — без навыка, как раньше. У навыка — свой план (сразу на карте), свои
инструменты (allowed-tools) и подсказка только про них."""
import types
from task_mock import TMP, Host, Mock, done, ok  # noqa: E402
import skills as SK  # noqa: E402
import tasks as TK  # noqa: E402

S = SK.Skills(types.SimpleNamespace(get=lambda *a: None))
CASES = {"Почисти мне Загрузки от дубликатов": "files-dupes", "найди одинаковые фото в Изображениях": "files-dupes",
         "Собери дайджест новостей про нейросети за неделю": "digest", "что нового в электромобилях за неделю": "digest",
         "Сведи договоры из папки в одну таблицу": "docs-table", "сделай реестр счетов из папки Счета": "docs-table",
         "вытащи из PDF в таблицу суммы": "docs-table",
         "Сделай презентацию о погоде": None, "сравни 5 ноутбуков до 1500 рублей": None, "Напиши письмо клиенту": None,
         "сделай таблицу расходов на месяц": None, "проанализируй рынок кофеен": None, "разбери документы": None}
bad = [(q, (S.for_task(q) or {}).get("name")) for q, want in CASES.items() if (S.for_task(q) or {}).get("name") != want]
ok(not bad, f"навык — по словам цели, лишнего не цепляет: {bad}")
for n in ("files-dupes", "digest", "docs-table"):
    sk = S.items[n]
    ok(sk["tools"] and 3 <= len(sk["plan"]) <= 6, f"{n}: инструменты {sk['tools']}, план из {len(sk['plan'])} шагов")
# порядок в каталоге (06.12): дубли слиты, многословная шапка «Навык мастерской» — одной строкой
names_all = set(S.items)
ok(not names_all & {"coder", "git-helper", "write-tests", "research-report", "etalon"} and {"coding", "git", "testing", "research"} <= names_all,
   f"дубли навыков слиты в один, узкий «etalon» убран ({len(names_all)} навыков)")
heavy = [n for n, x in S.items.items() if "Инструменты задачи: write_file (файл в папке задачи" in x["body"]]
ok(not heavy, f"длинная шапка про инструменты убрана: {heavy}")
off = SK.Skills(types.SimpleNamespace(get=lambda *a: ["digest"] if a == ("skills", "disabled") else None))
ok(off.for_task("Собери дайджест новостей про нейросети") is None, "выключенный навык задача не берёт")

host = Host(Mock({}))
host.skills = S
host.skills_prompt = S.prompt
tm = TK.TaskManager(host)
t = tm.create("Дайджест ИИ", "Собери дайджест новостей про нейросети за неделю", start=False)
names = [x["name"] for x in tm._specs(t)]
sp = tm._system(t)
ok(t.data.get("skill") == "digest" and {"web_search", "read_webpage", "save_note"} <= set(names) and "run_python" not in names
   and "МАСТЕРСКАЯ" not in sp and "ПЕСОЧНИЦА" not in sp and "spawn_parts" not in sp and "РАЗВЕДЧИК" in sp, f"дайджест: веб и заметка, без мастерской и песочницы ({names})")
d = TMP / "Договоры"
d.mkdir(exist_ok=True)
t = tm.create("Реестр договоров", "Сведи договоры из папки в одну таблицу: номер, дата, сумма", start=False, folders=[str(d)])
names = [x["name"] for x in tm._specs(t)]
sp = tm._system(t)
ok(t.data.get("skill") == "docs-table" and {"file_glob", "run_python", "write_file", "show"} <= set(names) and "web_search" not in names
   and "МАСТЕРСКАЯ" in sp and "use_skill" not in sp and len(t.todos()) == 5, "документы в таблицу: файлы и сборка, план из 5 шагов")
t = tm.create("Код", "Почини тесты", start=False, project=str(d))
ok(not t.data.get("skill"), "задача с проектом (код) — без навыка-сценария")
done()
