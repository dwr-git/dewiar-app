"""Владелец 05.12: «посмотри мой автобус на корпоратив» — «попробовала сказать, какой автобус у меня сегодня, я проверил —
полная ерунда, просто придумала что-то похожее». Транспорт и расписание — как погода и курс: номер маршрута или время в
ответе без поиска (и не из слов самого человека) — проверка просит найти и ответить по найденному, а фраза с выдумкой не
звучит. Компьютер — quality.invented_numbers (и hold_sentence), телефон — transitInvented. Сценарий remember_trip1205."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import quality as Q  # noqa: E402

q = "Посмотри, на каком автобусе мне ехать на корпоратив от Притыцкого 10 до проспекта Победителей 9"
BAD = ["Садись на автобус 100 в 17:45 на остановке Притыцкого.", "Лучше 57-м автобусом, он ходит часто.", "Автобус №1 отправляется в 18:05."]
for a in BAD:
    ok(Q.invented_numbers(q, a, set(), known="").startswith("ПРОВЕРКА"), f"без поиска — выдумка: {a}")
ok(Q.hold_sentence(q, q, BAD[0], set(), {"web_search"}), "и фраза с выдумкой не звучит, пока не переделана")
ok(not Q.invented_numbers(q, BAD[0], {"web_search"}, known=""), "искала — отвечает по найденному, без проверки")
ok(not Q.invented_numbers(q, "Можно на метро до Немиги, а дальше пешком.", set(), known=""), "без номеров и времени — не выдумка")
ok(not Q.invented_numbers("я выезжаю в 17:30, какой автобус лучше?", "Раз выезжаешь в 17:30 — посмотрю.", set(), known=""), "время самого человека — не выдумка")
ok(not Q.invented_numbers("напомни за 15 минут до автобуса в 18:00", "Напомню в 17:45.", {"set_reminder"}, known=""), "напоминание про автобус — не расписание")
ok(Q.invented_numbers("какая сейчас погода", "Сейчас +5°", set(), known="").startswith("ПРОВЕРКА"), "погода — как раньше")

www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    f = "([q, a, c]) => inventedFacts(q, a, new Set(c))"
    for a in BAD:
        ok(pg.evaluate(f, [q, a, []]).startswith("ПРОВЕРКА"), f"телефон: без поиска — выдумка: {a}")
    ok(pg.evaluate(f, [q, BAD[0], ["web_search"]]) == "", "телефон: искала — без проверки")
    ok(pg.evaluate(f, [q, BAD[0], ["route"]]) == "", "телефон: строила маршрут — без проверки")
    ok(pg.evaluate(f, ["я выезжаю в 17:30, какой автобус лучше?", "Раз выезжаешь в 17:30 — посмотрю.", []]) == "", "телефон: время человека — не выдумка")
    ok(pg.evaluate(f, ["напомни за 15 минут до автобуса в 18:00", "Напомню в 17:45.", []]) == "", "телефон: напоминание — не расписание")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
