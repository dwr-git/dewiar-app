"""Стенд «Живые просьбы» ×5 на 1.1.90 (16.12, 09:16–12:45): до 94 %, после «первый шаг — действием» 90 % — пользы нет,
отмены хуже; и найденное классами:
1) «Купил молоко» → человеку ушло «Не вышло: Деньги: записать — не записано — суммы None нет в с…» с подсказками модели:
   человеку — только первая фраза причины, без «None» и «Не говори… / Спроси…»; без суммы — своя понятная причина;
2) llm.force_first по умолчанию выключен (переключатель для стенда остаётся)."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import ledger  # noqa: E402
raw = ("не записано — суммы None нет в словах человека, трату по памяти о прошлом не записываю. Не говори «записала». "
       "Спроси человека, какую сумму и за что записать")
r = ledger._reason(raw)
ok("None" not in r and "Не говори" not in r and "Спроси" not in r and r.startswith("не записано"), f"причина для человека: «{r}»")
t = ledger.honest(["записала"], [{"name": "money_add", "title": "Деньги: записать", "ok": False, "result": raw}], "Записала.")
ok("None" not in t and "Не говори" not in t and "Спроси человека" not in t, f"поправка правдой — без служебного: «{t}»")
ok(ledger._reason("не записано — сумма не названа. Спроси человека, сколько стоило и за что.") == "не записано — сумма не названа",
   "без суммы — «сумма не названа»")
# ревью 1.1.91: двоеточие в конце, «None» в пути, точка внутри кавычек
ok(ledger._reason("Ошибка: None") == "Ошибка" and ledger._reason("нет файла /home/u/None.txt. Скажи") == "нет файла /home/u/None.txt"
   and ledger._reason("не поставлено «Позвонить в 15.30» — время прошло. Спроси") == "не поставлено «Позвонить в 15.30» — время прошло",
   "причина: без висящего двоеточия, «None» в пути цел, точка в кавычках не рвёт")
src = (ROOT / "core/tools_money.py").read_text(encoding="utf-8")
ok('if a.get("amount") in (None, "", 0, "0"):' in src and "сумма не названа" in src, "money_add без суммы — своя причина, а не «суммы None»")
st = (ROOT / "core/settings.py").read_text(encoding="utf-8")
ok('"force_first"' not in st, "первый шаг — действием на компьютере: стенд 94 % → 90 %, с 1.2.15 убран")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
