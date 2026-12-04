"""№1306 (04.12, Дмитрий: «висят 2 задачи, которые не взял компьютер!!! он включён!!!»). Вопрос «по моим документам» с
телефона (pc_documents) уходил с адресом-именем компьютера («LIRA_DOM»), а компьютер сверял адрес со своим номером
(«pc-…») — и не брал; обычные задачи (номер) доходили. Компьютер принимает и своё имя; телефон шлёт номер."""
import os
import sys
import types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import sync_apply  # noqa: E402

me = types.SimpleNamespace(state={"device": "pc-fb141f55d8"}, host=types.SimpleNamespace(device_name=lambda: "LIRA_DOM"))
f = sync_apply.ApplyMixin._for_me
ok(f(me, "") and f(me, None), "без адреса — любому компьютеру")
ok(f(me, "pc-fb141f55d8"), "адрес — номер этого компьютера")
ok(f(me, "LIRA_DOM") and f(me, "lira_dom "), "адрес — имя этого компьютера (телефоны 1.0.19)")
ok(not f(me, "pc-0000000000") and not f(me, "Рабочий"), "другому компьютеру — не берём")
broken = types.SimpleNamespace(state={"device": "pc-1"}, host=types.SimpleNamespace(device_name=None))
ok(not f(broken, "LIRA_DOM"), "нет имени — не падает")

src = (ROOT / "core/sync_apply.py").read_text(encoding="utf-8")
ok('if not self._for_me(d.get("to")) and not self.HOME:' in src, "облачный обмен сверяет адрес через _for_me")
ok("if self._for_me(to):" in (ROOT / "core/sync.py").read_text(encoding="utf-8"), "обмен по Wi-Fi — тоже")
js = (ROOT / "android/www-src/app/12-tools.js").read_text(encoding="utf-8")
ok('(syncStatus.all || []).find(x => x.app === "pc" && x.name === pcs[0].name) || {}).id' in js, "телефон: документы — по номеру компьютера")
ok("x.app === \"pc\" && x.name === pcs[0].name" in (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8"), "app.js собран")

if fails:
    sys.exit(1)
