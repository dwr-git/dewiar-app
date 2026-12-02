"""№1272 (02.12): плагин «Художник», сделанный Лирой («сделай на жёлтом фоне»), — «в тёмных темах надписи на холсте
в углу слева вверху не видно». Холст стал жёлтым, а надписи на нём остались var(--ink) — в тёмной теме светлые.
Теперь в правилах для плагинов: свой постоянный фон — можно, но всё, что на нём, — контрастным к нему цветом."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import plugin_maker as PM  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


S = " ".join(PM.SYSTEM.split())
ok("Свой постоянный фон" in S and "контрастным к этому фону, а не var(--ink)" in S and "в тёмной теме светлый текст пропадёт" in S,
   "правило для плагинов: на своём фоне (холст, лист) — свой контрастный цвет текста")
ok("Цвета — только переменные студии" in S, "и прежнее правило на месте: остальное — переменными студии")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
