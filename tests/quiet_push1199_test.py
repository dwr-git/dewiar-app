"""№1199 (пакет 30.11): «пишу Лире через MAX, на компьютере открыта студия — вопрос вызвал окно с лицом Лиры, хотя она была
скрыта». По журналу — в ту же секунду ушла весточка «Компьютеру не хватает памяти», а громкая весточка поднимает виджет из
трея (hud.html: push → popUp). Служебные весточки (память, лёгкий режим) — тихие: строкой в виджете и студии, без окна."""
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


import engine_brain as EB  # noqa: E402

got = []
me = types.SimpleNamespace(push=lambda t, x="", **kw: got.append((t, kw)))
cls = next(v for v in vars(EB).values() if isinstance(v, type) and hasattr(v, "_push_quiet"))
cls._push_quiet(me, "Компьютеру не хватает памяти", "Свободно 1,3 ГБ")
ok(got and got[0][1].get("quiet") is True and got[0][1].get("telegram") is False, f"служебная весточка — тихая, без окна и без Telegram: {got}")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok('.on("push", e => { if (e && e.quiet) return; popUp();' in hud, "виджет: тихая весточка из трея не поднимает")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
