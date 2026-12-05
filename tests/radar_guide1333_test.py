"""№1333 (05.12, телефон 1.0.21, McDuck): «что у меня в радаре?» — Лира искала «Рядом» в «Близких», выдумала действие
view_radar и поставила задачу компьютеру. Кроме быстрого ответа (tests/radar_quick1327_test.py): в руководстве, по которому
модель отвечает «как…» (app_help), на телефоне слово «радар» было только у «Рядом» («близкие на радаре»), а самого Радара
там не было. Теперь Радар — и в руководстве телефона, а «Рядом» называется без «радара»."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


g = json.loads((ROOT / "data/guide.json").read_text(encoding="utf-8"))
topics = g if isinstance(g, list) else g["topics"]
by = {t["id"]: t for t in topics}
ok("phone" in by["radar"]["where"] and any("что у меня в радаре" in h for h in by["radar"]["how"]), "Радар — в руководстве телефона, с вопросом, который работает")
phone_titles = [t["title"] for t in topics if "phone" in t.get("where", []) and t["id"] != "radar"]
ok(not any(re.search(r"(?i)радар", t) for t in phone_titles), "в заголовках других тем телефона «радара» нет — модель не спутает с «Рядом»")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
