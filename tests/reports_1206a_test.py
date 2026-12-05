"""Пакет 06.12 (первая пачка).
№1337 (компьютер 1.1.41): плагин «Тендеры» — «Свои площадки… по одному в строке», а поле однострочное: вторую строку не
добавить, только через запятую (а запятую сервер не разбирал). Теперь поле — список («+ Добавить», «×»), как у Jira,
а «a, b» через запятую тоже понимается. И общее правило: ни одно поле плагина не просит «по строке», будучи однострочным.
№1335 (компьютер 1.1.41): в ответе осталось «Поняла, я не вызвала инструменты.» — отклик модели на ПРОВЕРКУ программы;
теперь такие фразы убираются, как «проверка ошибочна» (quality_answer.strip_meta)."""
import importlib.util, json, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


pj = json.loads((ROOT / "data/plugins/tenders/plugin.json").read_text(encoding="utf-8"))
own = next(s for s in pj["settings"] if s["key"] == "own_url")
ok(own["type"] == "list", "№1337: «Свои площадки» — поле-список (строка на площадку, «+ Добавить»)")
for f in sorted((ROOT / "data/plugins").glob("*/plugin.json")):
    for s in json.loads(f.read_text(encoding="utf-8")).get("settings", []):
        lab = s.get("label", "") + " " + s.get("hint", "")
        if s.get("type", "text") == "text" and ("в строке" in lab or "по строке" in lab):
            ok(False, f"{f.parent.name}.{s['key']}: просит «по строке», а поле однострочное")
spec = importlib.util.spec_from_file_location("tenders_srv", ROOT / "data/plugins/tenders/server.py")
srv = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(ROOT / "data/plugins/tenders"))
spec.loader.exec_module(srv)
for raw in ("https://www.fl.ru/projects/\nhttps://kwork.ru/projects", "https://www.fl.ru/projects/, https://kwork.ru/projects",
            "https://www.fl.ru/projects/;https://kwork.ru/projects"):
    got = [x["url"] for x in srv.own_sites({"own_url": raw})]
    ok(got == ["https://www.fl.ru/projects/", "https://kwork.ru/projects"], f"две площадки из {raw!r}: {got}")
ui = (ROOT / "ui/studio/plugins.js").read_text(encoding="utf-8")
ok('s.type === "list"' in ui and "+ Добавить" in ui, "студия рисует поле-список у плагинов")
sys.path.insert(0, str(ROOT / "core"))
from quality_answer import strip_meta
t = "Хочешь опубликовать на dewiar.pro? Поняла, я не вызвала инструменты. Сейчас сохраню в память, что сайт сделан 4 декабря."
ok("не вызвала инструменты" not in strip_meta(t) and "Хочешь опубликовать" in strip_meta(t) and "4 декабря" in strip_meta(t),
   f"№1335: отклик на проверку убран, остальное на месте: {strip_meta(t)!r}")
for keep in ("Будильник я не ставила, потому что ты не просил.", "Это действие я не вызвала: нет доступа к календарю."):
    ok(strip_meta(keep) == keep, f"обычная фраза не тронута: {keep!r}")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
