"""Стенд 17.12 (live_cancel_weekly, 2 провала из 5): «Напоминай каждую пятницу в 18:00 проверять расходы» поставила программа без
модели; в истории для модели остались одни слова «Хорошо, буду напоминать…», и на следующее «Привет, как дела?» модель ставила
напоминание ещё раз (а потом снимала дубль вместо настоящего). Слой: ответ программы без модели (не вопрос) помечается в
истории «уже сделано — не повторяй»; вопрос программы («Какую сумму записать?») — без пометки."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import answer_rules as A  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


h = [{"role": "user", "content": "Напоминай каждую пятницу в 18:00 проверять расходы"},
     {"role": "assistant", "content": "Хорошо, буду напоминать по пт в 18:00: Проверять расходы.", "quick": True, "who": "lira"},
     {"role": "user", "content": "Запиши в расходы"}, {"role": "assistant", "content": "Какую сумму записать?", "quick": True, "who": "lira"},
     {"role": "user", "content": "как дела?"}, {"role": "assistant", "content": "Отлично!", "who": "lira"}]
out = A.team_window(h, "lira", lambda x: x)
ok("уже сделано — не повторяй" in out[1]["content"], "сделанное программой — с пометкой «уже сделано»")
ok("уже сделано" not in out[3]["content"], "вопрос программы — без пометки")
ok("уже сделано" not in out[5]["content"], "ответ модели — без пометки")
src = (ROOT / "core/acts_quick.py").read_text(encoding="utf-8")
ok('"quick": True' in src, "быстрый ответ пишется в историю с отметкой quick")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("t: Date.now(), quick: 1 }" in app and "m.role === \"assistant\" && m.quick && QUICK_DONE_RX.test(" in app
   and "piece.replace(/\\s*\\[ответила программа сама" in app, "телефон — так же (chatHistory); повторённую моделью пометку не показываем")
import answer_rules as AR  # noqa: E402
ok(not AR.QUICK_DONE_RX.match("Не вижу на фото итога чека — назовите сумму, и я запишу.") and AR.QUICK_DONE_RX.match("Записала расход 14,50 руб.")
   and "ответила программа сама" in AR.ACTS_RX.pattern, "ревью 1.1.99: пометка — только к сделанному; повторённая моделью — вычищается")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
