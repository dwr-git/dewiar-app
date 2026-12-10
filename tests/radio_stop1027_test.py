"""№315 (пакет 27.10): «много раз просил выключить радио — Джарвис отвечает „отключил“, а оно играет». «Выключить
радио», «выключи, пожалуйста, радио» не узнавались быстрой командой, модель включала новую станцию. Теперь — стоп без
модели; «включи радио» по-прежнему включает."""
import srctext  # noqa: E402 — текст исходника вместе с частями (tests/srctext.py)
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import music  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


for t in ("выключить радио", "выключи пожалуйста радио", "выключи радио", "хватит музыку", "выключи это радио пожалуйста",
          "отключи музыку", "ну выключи уже радио", "выруби музыку"):
    ok(music.parse(t, active=True) == {"op": "stop"}, f"«{t}» — стоп без модели")
ok(music.parse("включи радио", active=True) != {"op": "stop"}, "«включи радио» — не стоп")
ok(music.parse("выключи свет", active=True) is None, "«выключи свет» — не про радио")
import tools   # описание умения — data/skills.json (1.1.70): проверяем то, что модель увидит, а не исходник
_pr = tools.TOOLS["play_radio"][0]
ok("media_control с action stop" in _pr and "не этот инструмент" in _pr, "модели сказано: выключать — media_control, а не play_radio")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
