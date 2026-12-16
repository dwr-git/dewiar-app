"""Стенд «Живые просьбы» 16.12: заметки и списки голосом — классами фраз.
1) «Создай заметку «Проверка моста» с текстом: всё работает» — название и текст раздельно (было: заметка
   «‹«Проверка моста» с текстом›», и удаление её не находило);
2) «и ещё туда же яйца», «добавь туда же хлеб», «и ещё яйца» — в тот список, куда только что добавляли (модель «добавляла»
   словами); давно или списка не было — решает модель; «и ещё 5 минут», «и ещё вопрос» — не список;
3) «Удали заметку «Проверка моста»», «удали заметку про Гродно» — одна подходит по названию — в корзину сразу (модель звала
   delete_files без путей и просила подтвердить); две подходят, «удали все заметки» — решает модель."""
import os
import sys
import tempfile
import time
import types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
os.environ["DEWIAR_WORKSPACE"] = tempfile.mkdtemp()
os.environ.setdefault("DEWIAR_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import capture  # noqa: E402

# 1) название и текст
for ph, title, text in (("Создай заметку «Проверка моста» с текстом: всё работает", "Проверка моста", "Всё работает"),
                        ("Создай заметку«Проверка моста»с текстом всё работает", "Проверка моста", "Всё работает"),
                        ("создай заметку Покупки с текстом молоко", "Покупки", "Молоко"),
                        ("сделай заметку под названием Отпуск: билеты и отель", "Отпуск", "Билеты и отель"),
                        ("создай заметку Работа, в ней: отчёт к пятнице", "Работа", "Отчёт к пятнице"),
                        ("Создай заметку «Идеи»", "Идеи", None)):
    r = capture.parse(ph)
    ok(r and r["op"] == "note" and r["title"] == title and (text is None or r["text"] == text), f"«{ph}» → {r}")
ok(capture.parse("запиши в заметки купить хлеб")["title"] == "Купить хлеб", "«запиши в заметки …» — как было")

# 2) «туда же»
for ph, items, there in (("и ещё туда же яйца", ["яйца"], True), ("добавь туда же хлеб", ["хлеб"], True), ("ещё и туда же яйца", ["яйца"], True),
                         ("и в него ещё сыр и масло", ["сыр", "масло"], True)):
    r = capture.parse(ph)
    ok(r and r["op"] == "list_more" and r["items"] == items and r["there"] == there, f"«{ph}» → {r}")
# ревью 1.1.90: без «туда» — не список (было: «ещё громче» записывалось пунктом и сужало ход до заметок)
import domains  # noqa: E402
for ph in ("и ещё раз", "ещё 5 минут", "и ещё вопрос", "ещё напомни завтра", "и ещё 1250 на кафе", "и ещё яйца", "ещё громче",
           "а ещё расскажи анекдот", "ещё включи радио", "ещё подумай", "и ещё мне грустно", "ещё нет", "а туда можно", "ещё бы", "и ещё туда же"):
    r = capture.parse(ph)
    ok(not r or r["op"] != "list_more", f"«{ph}» — не пункт списка: {r}")
ok("notes" not in domains.layer_of("и ещё туда же яйца"), "«туда же …» — не сужает ход до заметок (смысл — по истории разговора)")
for ph, title in (("создай заметку рецепт борща: свекла", "Рецепт борща"),):
    ok(capture.parse(ph)["title"] == title, f"«{ph}» — название с заглавной")
ok(not capture.parse("создай заметку текст: привет") or capture.parse("создай заметку текст: привет")["title"] != "текст", "«текст» — не название")

import workspace  # noqa: E402
from acts_quick import QuickMixin as QM  # noqa: E402
w = workspace.Workspace(None); w.ensure()


class Host(QM):
    def __init__(self):
        self.workspace, self.said, self.events = w, [], []

    def emit(self, *a, **k):
        self.events.append((a, k))

    def _say_quick(self, m, *a, **k):
        self.said.append(m)

    def _note_folder(self, f):
        return f


h = Host()
ok(h._capture({"op": "list_more", "items": ["яйца"], "there": True}, "и ещё туда же яйца") is False, "списка ещё не было — «туда же» решает модель")
ok(h._capture(capture.parse("Добавь в список покупок молоко"), "Добавь в список покупок молоко"), "«добавь в список покупок молоко»")
ok(h._capture(capture.parse("и ещё туда же яйца"), "и ещё туда же яйца") and w.list_items("Список покупок") == ["молоко", "яйца"],
   f"«и ещё туда же яйца» — в тот же список: {w.list_items('Список покупок')} · {h.said[-1]}")
h._list_last = ("Список покупок", time.time() - 40 * 60)
ok(h._capture(capture.parse("добавь туда же сыр"), "добавь туда же сыр") is False, "«туда же» через 40 минут — какой список, не ясно: модель")
h._list_last = ("Список покупок", time.time() - 10 * 60)
ok(h._capture(capture.parse("добавь туда же хлеб"), "добавь туда же хлеб") and "хлеб" in w.list_items("Список покупок"),
   "«добавь туда же хлеб» через 10 минут — в тот же список")

# 3) удаление по названию
c = capture.parse("Создай заметку «Проверка моста» с текстом: всё работает")
h._capture(c, "создай")
w.save_note("Поездка в Гродно, двадцатого января, гостиница у Немана", "билеты")
w.save_note("Мост через Свислочь", "фото")
n0 = {n["title"] for n in w.notes()}
ok(h._note_del_cmd("Удали заметку«Проверка моста».") and "Проверка моста" not in {n["title"] for n in w.notes()} and "корзин" in h.said[-1],
   f"«Удали заметку«Проверка моста»» — в корзину сразу: {h.said[-1]}")
ok(h._note_del_cmd("удали заметку про Гродно") and not [t for t in (n["title"] for n in w.notes()) if "Гродно" in t], "«удали заметку про Гродно» — одна такая")
w.save_note("Мост на даче", "доски")
ok(not h._note_del_cmd("удали заметку про мост") and len([n for n in w.notes() if "Мост" in n["title"]]) == 2, "две заметки про мост — решает модель")
ok(not h._note_del_cmd("удали все заметки") and not h._note_del_cmd("удали заметку"), "«удали все заметки», «удали заметку» без названия — модели")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
