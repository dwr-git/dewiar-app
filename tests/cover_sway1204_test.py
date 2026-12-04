"""Владелец 04.12: «очень нравятся анимации обложки… только в круглых версиях она крутится, часто переворачивая обложку
вверх ногами — может, просто лёгкое покачивание». Круглая обложка не вращается по кругу, а покачивается: не больше ±6°."""
import math
import os
import re
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8")
calls = re.findall(r'drawArt\("circle",[^;]*\);', src)
ok(len(calls) >= 4, f"круглых обложек — {len(calls)}")
ok(all("sway(T," in c for c in calls), "у каждой круглой обложки — покачивание, а не вращение T * k")
m = re.search(r"const sway = \(t, f\) => Math\.sin\(t \* f\) \* ([\d.]+);", src)
amp = float(m.group(1)) if m else 9
ok(amp <= math.radians(6), f"размах покачивания ±{math.degrees(amp):.1f}° — обложка всегда смотрит прямо")
ok(not re.search(r'drawArt\("[a-z]+",[^;]*,\s*T \* 0\.\d+\)', src), "ни одна обложка не крутится непрерывно")

if fails:
    sys.exit(1)
