"""№1469 (13.12, телефон): «в переписке не хватает даты — иногда нужно пролистать историю, и тяжело найти день беседы».
Перед первым сообщением дня — плашка «Сегодня», «Вчера», «12 декабря» (другой год — с годом); одинаково на телефоне и
компьютере. Внутри одного дня плашки не повторяются."""
import json, os, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = time.time() * 1000
day = 86400000
HIST = [{"ts": now - 400 * day, "t": "давно"}, {"ts": now - 3 * day, "t": "a"}, {"ts": now - 3 * day + 60000, "t": "b", "out": True},
        {"ts": now - day, "t": "вчера"}, {"ts": now - 60000, "t": "сегодня"}, {"ts": now - 30000, "t": "ещё", "out": True}]
JS = "(h) => h.map((m, i) => clDaySep(h, i).replace(/<[^>]+>/g, '')).filter(Boolean)"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.goto((ROOT / "android/assets/www/index.html").as_uri()); pg.wait_for_timeout(800)
    ph = pg.evaluate(JS, HIST)
    pg2 = b.new_page(); pg2.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg2.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    pg2.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg2.wait_for_timeout(800)
    pc = pg2.evaluate(JS, HIST)
    b.close()
ok(len(ph) == 4 and ph[-2:] == ["Вчера", "Сегодня"] and re.search(r"\d{4}", ph[0]) and bool(re.search(r"\d{4}", ph[1])) == (time.localtime(HIST[1]["ts"] / 1000).tm_year != time.localtime().tm_year),   # в январе декабрь — с годом
   f"телефон: плашка у первого сообщения каждого дня, давнее — с годом: {ph}")
ok(len(pc) == 4 and pc[-2:] == ["Вчера", "Сегодня"] and re.search(r"\d{4}", pc[0]), f"компьютер: то же: {pc}")
ok(ph[1].split()[0] == pc[1].split()[0], f"телефон и компьютер называют день одинаково: {ph[1]} / {pc[1]}")
errs = [e for e in errs if "DewiarEntity" not in e]          # страница телефона вне Android — моста нет, это не ошибка проверки
ok(not errs, f"без ошибок на странице: {errs[:2]}")
ok(ph[0] == pc[0], f"давнее — одинаково, с годом: {ph[0]} / {pc[0]}")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
