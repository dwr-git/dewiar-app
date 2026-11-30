"""№1184 (пакет 30.11, GigaChat-2 через свой прокси): 1) после действия модель пересказывает уже сказанную мысль другими
словами — сторож повторов (answer_rules.repeat_head) сравнивал только первые 18 букв дословно; теперь, если дословно
не совпало, ждёт конца первого предложения и сравнивает по словам с каждым сказанным предложением.
2) за один ход — три записи в дневник с разными словами: seen_calls отсекал только одинаковые вызовы; теперь write_diary —
не больше одного за ход."""
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "tests"))
import srctext  # noqa: E402
from answer_rules import repeat_head  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


S = "Запомнила: ты любишь простые блины, а потом кладёшь в них колбасу с сыром и греешь в микроволновке. "
ok(repeat_head(S, "Поняла, ты любишь блины с колбасой и сыром, разогретые в микроволновке.") is True,
   "пересказ той же мысли другими словами — повтор (не говорим)")
ok(repeat_head(S, "Поняла, ты любишь блины с колбасой") is None, "до конца первого предложения — рано судить (придерживаем)")
ok(repeat_head(S, "Кстати, могу подсказать рецепт тонких блинов на молоке.") is False, "новая мысль про то же — не повтор")
R = "Поставила напоминание на завтра в 10:00 — оплатить интернет."
ok(repeat_head(R, "Напоминание оплатить интернет — завтра в 10:00, поставила.") is True, "переставленные слова — повтор")
ok(repeat_head(R, "Ещё добавила дело «купить молоко» на завтра.") is False, "другое дело на тот же день — не повтор")
ok(repeat_head(R, "Готово.", fin=True) is False and repeat_head(R, "Да, всё.", fin=True) is False,
   "короткая фраза в конце (меньше 4 своих слов) — не повтор, не теряется")
ok(repeat_head(R, "Поставила напоминание на завтра в 10") is True, "дословное начало — как раньше, сразу")
long_ = "оплатить интернет и телефон и ещё свет и газ за ноябрь, а потом проверить, пришли ли квитанции за декабрь от всех " * 2
ok(repeat_head(R, long_) is not None, "без точки, но длинно (от 140 знаков) — судим, не держим бесконечно")

from answer_rules import repeat_cut  # noqa: E402
P = "Поняла, ты любишь блины с колбасой и сыром, разогретые в микроволновке. Хочешь рецепт тонких блинов?"
n, v = repeat_cut(S, P)
ok(P[n:] == "Хочешь рецепт тонких блинов?" and v is False, f"срезается только предложение-повтор, новое после него — говорим: {P[n:]!r}")
n, v = repeat_cut(S, "Поняла, ты любишь блины с колбасой и сыром, разогретые в микроволновке. Хочешь ре")
ok(n > 0 and v is None, "после среза — следующее предложение снова ждём целиком")
A = "Записала: расход 3 795 руб, оплата через Alcor (заказ 125672). "
ok(repeat_cut(A, "Записала: расход 3 795 руб, Alcor") == (0, None), "дословный повтор без конца предложения — ждём конца, не глушим весь шаг")

src = srctext.text(ROOT, "core/engine_answer.py")
ok("n_, rep = repeat_cut(turn.full, probe)" in src and "repeat_cut(turn.full, probe, fin=True)" in src,
   "ядро срезает повторы предложениями — и посреди шага, и в его хвосте")
i = src.find('if c.get("name") == "write_diary" and seen_calls.get("write_diary"):')
ok(i > 0 and i < src.find("if key in seen_calls:", i) and 'seen_calls["write_diary"] = True' in src,
   "write_diary — не больше одного за ход (вторая запись получает ответ «уже записано»)")
ok("№1184" in srctext.text(ROOT, "core/answer_rules.py"), "в коде — почему так")

print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
