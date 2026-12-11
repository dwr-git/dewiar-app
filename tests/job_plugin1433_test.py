"""№1433 (пакет 11.12): «если у неё не получилось выполнить задачу — она её зацикливает и начинает сжигать токены». Дело по
расписанию «Найди новые заказы и тендеры (действие плагина «Заказы и тендеры» tenders_scan)» каждый раз гоняло два круга
модели (~18 тыс. токенов каждый), чтобы вызвать одно действие без аргументов и сказать «нового нет» — а площадка ещё и не
отдавала список. Теперь дело-действие плагина выполняет программа: нового нет — модель не зовём (0 токенов), площадки не
отвечают — строкой в виджете раз в сутки; новое есть — модель только пересказывает уже готовый итог."""
import json, os, sys, tempfile, threading
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_WORKSPACE=str(tmp / "ws"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine as E  # noqa: E402
from engine_music import PLUGIN_JOB_RX  # noqa: E402

TEXT = ("Найди новые заказы и тендеры (действие плагина «Заказы и тендеры» tenders_scan). Если есть подходящие — коротко "
        "назови до пяти лучших")


class Srv:
    cfg = {"plugin": "tenders"}


class MCP:
    def __init__(self, data):
        self.data, self.calls = data, []

    def _index(self):
        return {"mcp_tenders-main_tenders_scan": (Srv(), {"name": "tenders_scan"})}

    def plugin_call(self, pid, tool, args, wait=20, timeout=90):
        self.calls.append((pid, tool, args))
        txt = self.data if isinstance(self.data, str) else json.dumps(self.data, ensure_ascii=False)
        return {"content": [{"type": "text", "text": txt}], "isError": False}


class TB:
    def __init__(self):
        self.pol = (True, False)

    def policy(self, name):
        return self.pol


class Rem:
    def __init__(self):
        self.up = []

    def update(self, iid, patch):
        self.up.append((iid, patch))


def stub(data):
    e = E.Engine.__new__(E.Engine)
    pl = {"id": "tenders", "name": "Заказы и тендеры", "mcp": {"main": {}}}
    e.plugins = type("P", (), {"items": {"tenders": pl}, "installed": lambda self: [pl]})()
    e.toolbox = TB()
    e.mcp, e.reminders, e.notes, e.asked = MCP(data), Rem(), [], []
    e.turn, e.state, e.alarm = None, "idle", None
    e.stopping = threading.Event()
    e.note = lambda m, ttl=0: e.notes.append(m)
    def ask(*a, **k):
        e.asked.append((a, k))
        if k.get("report"):
            k["report"](True, "ТИШИНА")              # модель «ответила»: нового нет
    e.ask = ask
    e.announce = lambda *a, **k: None
    e._eve_done_today = lambda item: False
    e._bot_for = lambda d: None
    e._job_prompt = lambda item: "поручение"
    e.health_problem = lambda *a, **k: None
    e.emit = lambda *a, **k: None
    return e


m = PLUGIN_JOB_RX.search(TEXT)
ok(m and m.group(1) == "Заказы и тендеры" and m.group(2) == "tenders_scan", "в поручении узнаётся плагин и его действие")

# нового нет — модели нет
nothing = {"new": 0, "new_good": [], "below_score": 0, "sources": [{"source": "zakupki.gov.ru · лента", "found": 0, "problem": "на странице не нашлось списка"}]}
e = stub(nothing)
item = {"id": "j1", "kind": "job", "text": TEXT}
E.Engine._run_job(e, item)
ok(e.mcp.calls == [("tenders", "tenders_scan", {})], f"действие вызвала программа, без аргументов: {e.mcp.calls}")
ok(not e.asked, "нового нет — модель не позвали ни разу (0 токенов)")
ok(any(p.get("last_ok") is True for _, p in e.reminders.up), "дело отмечено выполненным")
ok(len(e.notes) == 1 and "площадки не отдали список" in e.notes[0] and "zakupki" in e.notes[0], f"все площадки с ошибкой — строкой в виджете: {e.notes}")
E.Engine._run_job(e, item)
ok(len(e.notes) == 1 and not e.asked, "второй раз за день о той же беде — молча (раз в сутки)")

# одна площадка ответила, нового нет — тихо, без строки
e = stub({"new": 0, "new_good": [], "sources": [{"source": "a", "found": 3}, {"source": "b", "problem": "капча"}]})
E.Engine._run_job(e, {"id": "j2", "kind": "job", "text": TEXT})
ok(not e.asked and not e.notes, "часть площадок ответила, нового нет — тихо")

# новое есть — модель, но с готовым итогом (второй раз действие не нужно)
e = stub({"new": 2, "new_good": [{"title": "Поставка", "customer": "ООО Ромашка", "score": 0.9}]})
E.Engine._run_job(e, {"id": "j3", "kind": "job", "text": TEXT})
ok(len(e.asked) == 1 and "уже выполнила" in e.asked[0][0][0] and "Ромашка" in e.asked[0][0][0], "новое есть — модель пересказывает готовый итог")

# обычное дело (не действие плагина) — как раньше, через модель
e = stub(nothing)
E.Engine._run_job(e, {"id": "j4", "kind": "job", "text": "Проверь курс доллара"})
ok(not e.mcp.calls and len(e.asked) == 1, "обычное дело — как раньше")

# ревью 1.1.73: действие с аргументами — через модель (она подставит what=…, when: …)
e = stub(nothing)
E.Engine._run_job(e, {"id": "j6", "kind": "job", "text": "Сводка (действие плагина «Заказы и тендеры» tenders_scan, what=changes, days=1)"})
ok(not e.mcp.calls and len(e.asked) == 1, "действие с аргументами — как раньше, через модель")
# требует «Выполнить?» (не только читает, серверу не доверяют) или предохранитель — через модель с вопросом
e = stub(nothing)
e.toolbox.pol = (True, True)
E.Engine._run_job(e, {"id": "j7", "kind": "job", "text": TEXT})
ok(not e.mcp.calls and len(e.asked) == 1, "действие с подтверждением — программа сама не вызывает")
e = stub(nothing)
e.toolbox.pol = (False, False)
E.Engine._run_job(e, {"id": "j8", "kind": "job", "text": TEXT})
ok(not e.mcp.calls, "выключено или на паузе предохранителя — не вызываем")
# ответ текстом (не JSON) — модель получает сам текст, а не «None»
e = stub("Найдено 2 заказа: поставка бумаги, ремонт крыши")
E.Engine._run_job(e, {"id": "j9", "kind": "job", "text": TEXT})
ok(len(e.asked) == 1 and "поставка бумаги" in e.asked[0][0][0], "ответ текстом — модели сам текст")
# повтор после сбоя модели — с тем же итогом, действие второй раз не зовём (оно могло пометить найденное как виденное)
e = stub({"new": 1, "new_good": [{"title": "Поставка"}]})
it = {"id": "j10", "kind": "job", "text": TEXT}
E.Engine._job_direct(e, it, 0)
again = E.Engine._job_direct(e, it, 1)
ok(len(e.mcp.calls) == 1 and again and again[0]["new"] == 1, "повтор дела — без второго вызова действия, с прежним итогом")

# плагин не установлен — как раньше, через модель
e = stub(nothing)
e.plugins.installed = lambda: []
E.Engine._run_job(e, {"id": "j5", "kind": "job", "text": TEXT})
ok(len(e.asked) == 1, "плагин не найден — как раньше, через модель")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
