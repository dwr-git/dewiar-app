"""Стенд 25.12 (sit_goal — «держит цель разговора», 5 провалов из 6): Патрик назвал три вопроса к собеседованию, слово вернулось к Лире, а в её справку
о разговоре попадали первые 300 знаков его ответа — только первый вопрос; второй и третий она выдумывала. Теперь от каждой части остаётся начало."""
import os, sys, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import answer_rules as A  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


ANS = ("Среда, 30 декабря — хорошо, что есть пять дней. Три вопроса, которые спросят почти наверняка:\n\n"
       "Первый: «Расскажи про проект, который пошёл не по плану». " + "Отвечай по схеме: что случилось, что сделал ты лично, какой результат. " * 5 + "\n\n"
       "Второй: «Как ты работаешь с конфликтом в команде». " + "Пример с людьми, словами и результатом. " * 7 + "\n\n"
       "Третий: «Почему именно эта роль и именно к нам». " + "Нужна конкретика про их продукт. " * 7 + "\n\n"
       "И неудобное: есть ли у тебя такой пример? Если нет — закрой до среды.")
now = time.time()
hist = [{"role": "user", "content": "В среду собеседование. Какие три вопроса зададут?", "t": now - 300}, {"role": "assistant", "who": "patrik", "relay": ["lira"], "content": ANS, "t": now - 290},
        {"role": "user", "content": "На первый отвечу так… Нормально?", "t": now - 200}, {"role": "assistant", "who": "patrik", "relay": ["lira"], "content": "Нет, это не ответ: он спрашивает про сбой.", "t": now - 190},
        {"role": "user", "content": "Какой сегодня день?", "t": now - 100}, {"role": "assistant", "who": "lira", "content": "Пятница.", "t": now - 95}, {"role": "user", "content": "Что мне ещё осталось подготовить?", "t": now}]
w = A.team_window(hist, "lira", lambda pid: {"patrik": "Патрик", "lira": "Лира"}[pid])
note = "\n".join(m["content"] for m in w if m.get("team"))
for x in ("не по плану", "с конфликтом в команде", "Почему именно эта роль", "закрой до среды", "про сбой"):
    ok(x in note, f"в справке есть «{x}»")
ok(len(note) <= A.RELAY_MAX and len(A.gist(ANS, A.RELAY_NEAR)) <= A.RELAY_NEAR, f"и она короткая: справка {len(note)}, ответ {len(ANS)} → {len(A.gist(ANS, A.RELAY_NEAR))}")
ok(A.gist("коротко\n\nи ясно", 100) == "коротко и ясно", "короткое — целиком")
ls = "Список:\n" + "\n".join(f"{i}. пункт номер {i} " + "слово " * 30 for i in range(1, 9)); g = A.gist(ls, 900)
ok(all(f"пункт номер {i}" in g for i in range(1, 9)) and len(g) <= 900, f"список из восьми пунктов — все на месте ({len(g)})")
ok(A.gist("а" * 5000, 300).endswith("…") and len(A.gist("а" * 5000, 300)) <= 301 and A.gist("", 5) == "" and A.gist(None, 5) == "", "сплошной текст, пустое — без сбоев")
print("Провалов:", len(fails)); sys.exit(1 if fails else 0)
