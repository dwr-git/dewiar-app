"""№1310 (04.12): видео перетащили в виджет, чтобы расшифровать речь, — виджет ответил «смотреть видео Лира пока не умеет»
ошибкой с кнопкой «Отправить отчёт разработчику» (так и пришла жалоба). Речь из видео Лира расшифровывает (навык
media-transcribe, задача с папкой): вместо ошибки — подсказка, как попросить."""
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


hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
line = next((ln for ln in hud.splitlines() if re.search(r"mp4\|mov\|mkv", ln) and "else if" in ln), "")
ok(bool(line), "ветка для видео на месте")
ok("showErr" not in line and "showCap(null" in line, "видео — подсказка, а не ошибка с отчётом разработчику")
ok("Расшифровать из него речь Лира может" in line and "расшифруй видео из Загрузок" in line, "подсказка говорит, как попросить расшифровку")
ok("не умеет" not in line, "без «не умеет»")
ok((ROOT / "data/skills/media-transcribe/SKILL.md").is_file(), "навык расшифровки на месте")

if fails:
    sys.exit(1)
