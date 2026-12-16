"""Ревью 1.1.95: окно «Кто чем думает» открывалось пустым — новые function brOpen / brRender в studio/transcribe.js молча
перезаписали одноимённые из studio/brain.js (обычные скрипты студии делят одно глобальное пространство: function того же
имени не даёт ошибки, побеждает загруженная позже; const/let того же имени — ошибка «already been declared» и мёртвый файл).
Класс ошибки: два скрипта студии объявляют одно имя на верхнем уровне. Проверка — по всем скриптам settings.html.
И класс фраз: «выжимка статьи / книги / документа» — не просьба к «Диктофону» (слово «выжимка» не ведёт к расшифровкам)."""
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


html = (ROOT / "ui/settings.html").read_text(encoding="utf-8")
srcs = [s for s in re.findall(r'<script src="([^"]+)"', html) if not s.startswith("http")]
TOP = re.compile(r"^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(|^(?:const|let|var|class)\s+([A-Za-z_$][\w$]*)\b", re.M)
OLD = {"coEsc"}                                  # давнее: council.js и company.js — одна и та же функция экранирования
seen = defaultdict(list)
for s in srcs:
    f = ROOT / "ui" / s
    if not f.exists():
        continue
    text = f.read_text(encoding="utf-8")
    if text.lstrip().startswith(("(function", "(() =>", "(()=>", "!function")) and text.rstrip().endswith(("})();", "})()")):
        continue                                     # весь файл в IIFE — наружу только window.*
    for m in TOP.finditer(text):
        seen[m.group(1) or m.group(2)].append(s)
dups = {k: v for k, v in seen.items() if len(set(v)) > 1 and k not in OLD}
ok(len(srcs) > 40, f"скриптов студии: {len(srcs)}")
ok(not dups, "ни одно имя верхнего уровня не объявлено в двух скриптах студии: " + "; ".join(f"{k} — {', '.join(sorted(set(v)))}" for k, v in sorted(dups.items())))
tr = (ROOT / "ui/studio/transcribe.js").read_text(encoding="utf-8")
ok("function rbOpen(" in tr and "function brOpen(" not in tr and "function brRender(" not in tr,
   "окно выжимки «Диктофона» — rbOpen / rbRender (brOpen / brRender — у «Мозга»)")

import plugins  # noqa: E402

man = json.loads((ROOT / "data/plugins/transcribe/plugin.json").read_text(encoding="utf-8"))
ok("выжимка" not in man["words"], "слово «выжимка» — не примета «Диктофона»")
W = [w.lower() for w in man["words"]]
for q in ["Сделай выжимку этой статьи", "Сделай краткую выжимку книги", "Выжимка из документа, пожалуйста", "дай выжимку новостей"]:
    hit = [w for w in W if w in q.lower()]
    ok(not hit, f"«{q}» — не к «Диктофону» (слова: {hit})")
for q in ["Расшифруй запись созвона", "Включи диктофон"]:
    ok(any(w in q.lower() for w in W), f"«{q}» — к «Диктофону»")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
