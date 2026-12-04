"""Идея-ошибка №532 (03.12): «громкость плеера Dewiar залипает на 10%: ставлю 5% — ползунок возвращается на 10». Голосом
«тише» — по-прежнему не ниже 10 % (дальше неслышно); руками ползунком — и 5 %, и 1 %: при громкой системе 10 % — громко."""
import os
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import radio as R  # noqa: E402
r = R.Radio.__new__(R.Radio)
ok(r.set_volume(0.05, floor=0.01) == 0.05 and r.set_volume(0.01, floor=0.01) == 0.01, "ползунок руками: 5 % и 1 % — как выбрали")
ok(r.set_volume(0.05) == 0.1, "голосом «тише» — по-прежнему не ниже 10 %")
ok(r.set_volume(0, floor=0.01) == 0.0, "0 — без звука")
em = (ROOT / "core/engine_mymusic.py").read_text(encoding="utf-8")
ok('float(a.get("v")), floor=0.01)' in em, "ползунок в «Музыке» — без порога 10 %")
ok("set_volume(max(0.01, min(1.0, x)), floor=0.01)" in em, "ползунок в «Образах» — тоже")
ok('radio_volume", default=0.8), floor=0.01)' in (ROOT / "core/engine.py").read_text(encoding="utf-8"), "после перезапуска — сохранённые 5 %, а не 10")

if fails:
    sys.exit(1)
