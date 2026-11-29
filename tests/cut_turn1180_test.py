"""№1180 (29.11): «Раздел „Чат“: Лира не улавливает суть просьб. Должно подразумеваться, что просьба имеет отношение к
предыдущему действию?» — «Сделай картинку…», ответ ещё шёл, человек написал «покажи»: новый вопрос остановил ход, а
остановленный ход в историю не попадал — «покажи» ушло модели без контекста (история 31 токен). Теперь сказанное и
сделанное до остановки остаётся в разговоре с пометкой «(остановлено)»."""
import os, sys, time
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import engine as E  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


e = E.Engine.__new__(E.Engine)
e.history = []
e.s = SimpleNamespace(get=lambda *k, default=None: "lira" if k == ("persona",) else default)
t = SimpleNamespace(full="Картинки как фото пока не поддерживаются, поэтому рисую векторную.", tools_ok=["mcp_artist-main_art_draw"])
E.Engine._turn_cut(e, t, "Сделай картинку как фото: чашка кофе на подоконнике")
ok(len(e.history) == 2 and e.history[0]["content"].startswith("Сделай картинку") and e.history[1]["content"].endswith("(остановлено)")
   and e.history[1].get("acts") == ["mcp_artist-main_art_draw"], f"остановленный ход — в разговоре: {e.history}")
E.Engine._turn_cut(e, SimpleNamespace(full="", tools_ok=[]), "стоп")
ok(len(e.history) == 2, "ничего не сказано и не сделано — в историю не пишем")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._turn_cut(turn, text, images)\n            return" in src, "отменённый ход проходит через _turn_cut")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
