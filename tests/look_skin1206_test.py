"""Образ «Колосок» (владелец 06.12: «белое лицо и волосы, но жёлтая шея и уши… как будто пудрой обмазалась… шея и уши
должны быть под цвет»). Исходники design/looks/lira-kolos*.png перекрашены (тёплая кожа шеи и ушей — к тону лица, медь и
золото не тронуты), слои пересобраны tools/live_looks.py lira-kolos. Проверка: в живом портрете шея и уши по тону (b* в Lab —
желтизна) не дальше от щёк, чем на 5 единиц, а медные детали на плечах остались медными."""
import os, sys
from pathlib import Path
import numpy as np
from PIL import Image
from skimage import color
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


a = np.asarray(Image.open(ROOT / "ui/assets/live/lira-kolos.webp").convert("RGBA")).astype(float) / 255
lab = color.rgb2lab(a[..., :3])
b = lambda x0, y0, x1, y1: float(lab[y0:y1, x0:x1, 2].mean())
cheek = (b(130, 180, 150, 200) + b(200, 180, 220, 200)) / 2
for name, v in (("шея", b(160, 260, 200, 290)), ("ухо слева", b(100, 150, 112, 185)), ("ухо справа", b(250, 150, 262, 185))):
    ok(v - cheek < 5, f"{name} под цвет лица: желтизна {v:.1f} при щеках {cheek:.1f}")
C = np.hypot(lab[300:, :, 1], lab[300:, :, 2])
ok((C > 25).sum() > 150, f"медь на плечах осталась медной: {(C > 25).sum()} насыщенных точек")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
