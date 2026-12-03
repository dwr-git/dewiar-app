"""№1294 / №1296 / №1297 (03.12, владелец): траты живыми фразами. «запиши 8,19 за столовую сегодня» уходило в заметки;
«Запиши в мои расходы постригся в парикмахерской за 24 руб» считалось вопросом «сколько потратил»; на телефоне «столовой
покушал на 8 руб 19 коп» — «Записала: 8.19 BYN», а записи не было и после просьбы модели (повтор «Записала» был скрыт)."""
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


import capture  # noqa: E402
import money  # noqa: E402

CASES = [
    ("запиши 8,19 за столовую сегодня", 8.19, "Кафе и рестораны"),
    ("столовой Покушал Покушал на 8 руб 19 коп", 8.19, "Кафе и рестораны"),
    ("Запиши в расходы и купил подушечки сладкие 3 руб 24 коп", 3.24, "Продукты"),
    ("Запиши в мои расходы постригся в парикмахерской за 24 руб", 24.0, "Красота и спорт"),
    ("Запиши в расходы 986 столовая 9 руб 86 коп", 9.86, "Кафе и рестораны"),
    ("пообедал в столовой на 12,75", 12.75, "Кафе и рестораны"),
    ("купил хлеб за 2 рубля", 2.0, "Продукты"),
]
for text, amount, cat in CASES:
    c = money.parse(text) or {}
    ok(c.get("op") == "add" and c.get("kind") == "expense" and c.get("amount") == amount and c.get("category") == cat,
       f"«{text}» → трата {amount}, {cat} ({c.get('op')}, {c.get('amount')}, {c.get('category')})")
ok("купил" not in (money.parse("Запиши в расходы и купил подушечки сладкие 3 руб 24 коп") or {}).get("note", "x"),
   "«купил» — не в описание траты")
# не трата
for text in ("запиши 5 за неделю что сделать", "сколько я потратил за неделю", "поел вкусно", "запиши купить хлеба"):
    c = money.parse(text) or {}
    ok(c.get("op") != "add", f"«{text}» — не запись траты")
ok((money.parse("сколько я потратил за неделю") or {}).get("op") == "query", "«сколько я потратил за неделю» — по-прежнему вопрос")
ok(money._category("пообедал", "expense") != "Продукты", "«пообЕДАл» — не «еда» внутри слова")
# заметкой не становится
ok(capture.parse("запиши 8,19 за столовую сегодня") is None, "«запиши 8,19 за столовую» — не заметка")
ok((capture.parse("запиши купить хлеба") or {}).get("op") == "note", "«запиши купить хлеба» — заметка, как прежде")
# телефон: «Записала» без money_add и после просьбы — честно
src = (ROOT / "android/www-src/app/09-brain-ask.js").read_text(encoding="utf-8")
ok('again.tool === "money_add"' in src and 'window.t("ask.money_unsaved")' in src, "телефон: трата так и не записана — говорит честно")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok('window.t("ask.money_unsaved")' in app, "app.js собран из частей")
import json  # noqa: E402
for lang in ("ru", "en"):
    ok(bool(json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8")).get("ask.money_unsaved")), f"текст на {lang}")

if fails:
    sys.exit(1)
