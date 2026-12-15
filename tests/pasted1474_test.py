"""№1474 (14.12): человек вставил в чат кусок переписки — «Копировать 12 декабря «каждое утро в 9 собирай сводку…» 21:08
Лира Хорошо, беру это на себя: каждый день в 9:00 — «Собирай сводку…» … Где результат?» — и быстрый путь «дело по
расписанию» завёл ещё одно дело из текста самой Лиры, вместо ответа «где результат». Слой: вставленная переписка (кнопки
«Копировать», «Прослушать», «21:08 Лира») и мои же слова из недавних ответов — не команда: быстрые пути пропускаем, отвечает
модель. Компьютер и телефон — одно правило. Обычные команды — как были."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from engine_base import pasted_input  # noqa: E402

LIRA = ("Хорошо, беру это на себя: каждый день в 9:00 — «Собирай сводку по моим темам и сохраняй в папку „сводки». Что получится — "
        "скажу голосом и покажу в виджете. Первый раз — завтра в 9:00. Отменить — в студии, «Напоминания».")
H = [{"role": "user", "content": "каждое утро в 9 собирай сводку по моим темам и сохраняй в папку Сводки"}, {"role": "assistant", "content": LIRA}]
PASTED = (LIRA + "Где результат?",
          "Копировать 12 декабря «каждое утро в 9 собирай сводку по моим темам и сохраняй в папку „Сводки“» 21:08 Лира " + LIRA + " 21:08 Прослушать Копировать Рентген Сегодня Где результат?",
          "Вот что ты мне ответила: «" + LIRA[:120] + "» — и где сводка?",
          "21:08 Лира: беру это на себя, каждый день в 9:00. 21:09 Вы: спасибо")
CMDS = ("каждое утро в 9 собирай сводку по моим темам и сохраняй в папку Сводки", "напомни завтра в 10 позвонить маме",
        "запиши: купить молоко, хлеб и яйца в магазине у дома до вечера", "Запланируй на сегодня: в 13 позвонить в банк, в 16 тренировка",
        "Измени напоминание про врача на 15:00", "скопируй файл отчёта в папку Работа")
for t in PASTED:
    ok(pasted_input(t, H), f"вставленная переписка / мои слова — не команда: «{t[:70]}…»")
for t in CMDS:
    ok(not pasted_input(t, H), f"обычная команда — быстрым путём, как была: «{t[:60]}»")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
body = src[src.index("    def _ask("):src.index("handoff = None if quiet or images or raw or K else self._route(text)")]
ok("fast = not raw and not pasted_input(" in body and "if not raw and not quiet" not in body,
   f"компьютер: все быстрые пути — за этим правилом (без исключений): {body.count('if fast and not quiet')}")

from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.goto((ROOT / "android/assets/www/index.html").as_uri()); pg.wait_for_timeout(800)
    got = pg.evaluate("([h, a, c]) => { history = h; return [a.map(pastedInput), c.map(pastedInput)]; }", [H, list(PASTED), list(CMDS)])
    q = pg.evaluate("async (t) => await quick(t)", PASTED[0])
    b.close()
ok(all(got[0]) and not any(got[1]), f"телефон: то же правило: {got}")
ok(q is None, f"телефон: вставленное — без быстрых путей (модели): {q}")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
