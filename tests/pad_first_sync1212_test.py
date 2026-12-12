"""Владелец 12.12 (Mac + Ubuntu): вошёл на Mac в синхронизацию — Пульт на Mac открылся с пустой «Главное», и на Ubuntu
«Главное» тоже стала пустой; потом копии «(конфликт…)», долгая путаница, порядок вкладок разный. Причина: новый компьютер
сам заводит пустую «Главное.md»; id заметки, которой ещё не было в обмене, — по пути, тот же, что у настоящей «Главное»,
и пустая (новее) затирала её. Теперь: 1) пустая, ещё не бывшая в обмене, в синхронизацию не уходит; 2) пришедшая
настоящая ложится в пустую заготовку, а не рядом «Главное (2)»; 3) порядок вкладок — общий для своих компьютеров
(«mind:padorder», встречные перестановки сходятся к последней)."""
import os, sys, tempfile, time, types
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


import workspace as W  # noqa: E402


class FakeS:
    def __init__(self):
        self.d = {}

    def get(self, *k, default=None):
        if k == ("workspace", "path"):
            return str(tmp / "ws")
        v = self.d
        for x in k:
            v = (v or {}).get(x)
        return default if v is None else v

    def update(self, patch):
        for k, v in patch.items():
            self.d.setdefault(k, {}).update(v)


s = FakeS()
ws = W.Workspace(s); ws.ensure()
import pad as PD  # noqa: E402
import sync as SY  # noqa: E402
events = []
sy = SY.Sync.__new__(SY.Sync)
sy.host = types.SimpleNamespace(workspace=ws, s=s, emit=lambda *a, **k: events.append((a, k)),
                                reminders=types.SimpleNamespace(items=[], acks=lambda: {}), money=types.SimpleNamespace(items=[]))
sy.state, sy.status = {"map": {}}, {}
sy._snap_extra = lambda out: None
sy._dev_name = lambda d: "Ubuntu"
pad = PD.Pad(ws, s)
pad.tabs()                                                 # новый компьютер: «Главное» — пустая заготовка
blank = pad.root() / "Главное.md"
ok(blank.is_file() and not blank.stat().st_size, "новый компьютер завёл пустую «Главное»")
snap = sy.snapshot()
ok(not any(k.startswith("note:") and not k.endswith(("#t", "#h")) for k in snap), f"пустая, не бывшая в обмене, не уходит: {[k for k in snap if k.startswith('note:')][:3]}")
ok("Блокнот/Главное.md" not in sy.state["map"].values(), "и не занимает id по пути")
import hashlib  # noqa: E402
sid = "f" + hashlib.sha1("Блокнот/Главное.md".encode("utf-8")).hexdigest()[:12]
sy._apply_note(sid, {"title": "Главное", "folder": "Блокнот", "text": "Купить хлеб\nПозвонить Ире\n"}, False, upd=int(time.time() * 1000) - 60000)
ok("Купить хлеб" in blank.read_text(encoding="utf-8"), "настоящая «Главное» с другого компьютера легла в пустую заготовку")
ok(not list(pad.root().glob("Главное (*")), f"без «Главное (2)» и копий-конфликтов: {[p.name for p in pad.root().glob('Главное*')]}")
ok(sy.state["map"].get(sid) == "Блокнот/Главное.md", "и дальше это одна заметка")
pad.write("Главное", "")                                   # очистили сами — уже бывшая в обмене пустая уходит как правка
snap = sy.snapshot()
ok(("note:" + sid) in snap, "очищенная своими руками (уже в обмене) — уходит, как обычная правка")

# порядок вкладок: общий, встречные сходятся к последней
pad.new("Работа"); pad.new("Ссылки")
pad.order(["Ссылки", "Главное", "Работа"])
at0 = s.get("ui", "pad")["order_at"]
ok(at0 > 0, "перестановка — со временем")
src = (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
ok('out["mind:padorder"]' in src and '"order_at"' in src, "порядок уходит своим компьютерам (mind:padorder)")
sy._apply_padorder({"order": ["Работа", "Ссылки"], "at": at0 - 10})
ok(s.get("ui", "pad")["order"] == ["Ссылки", "Главное", "Работа"], "пришёл старее здешнего — не берём")
sy._apply_padorder({"order": ["Работа", "Ссылки"], "at": at0 + 10})
ok([t["name"] for t in pad.tabs()["tabs"]] == ["Работа", "Ссылки", "Главное"], f"пришёл новее — как там, здешние вкладки, которых там нет, — после: {[t['name'] for t in pad.tabs()['tabs']]}")
ok(any(a == ("pad_changed",) and k.get("deleted") for a, k in events), "открытый Пульт перечитывает вкладки")
sy._apply_padorder({"order": ["Работа", "Ссылки"], "at": at0 + 10})
ok(s.get("ui", "pad")["order_at"] == at0 + 10, "та же — второй раз ничего не меняет (без бесконечного обмена)")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
