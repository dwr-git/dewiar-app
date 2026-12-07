"""Владелец 07.12 (1.1.52): «„День Неделя Месяц“ чуть нечёткий — чётче и структурнее»; «кнопки „Дела, Заметки, Деньги,
Сделанное“ — в иконки»; затем «иконки не посередине кнопок, а чуть левее центра» (скрытое имя оставляло зазор 8px):
— телефон, «Мой день»: разделы значками; у невыбранных значок ровно по центру кнопки, у выбранного — значок и имя;
  имя остаётся в тексте кнопки и в aria-label (чтение с экрана, проверки по тексту);
— «Деньги»: период — одна плашка: выбор дня/недели/месяца и под ним стрелки с названием и точными датами;
— студия, «Платежи» → «Траты»: то же — под названием периода точные даты."""
import os, re, shutil, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "spend.js", "privacy.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 390, "height": 844}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1200)
    pg.evaluate("() => openDone()"); pg.wait_for_timeout(500)
    for t in ("rem", "notes", "money", "made"):
        pg.evaluate(f"() => document.querySelector('#day-tabs button[data-t=\"{t}\"]').click()"); pg.wait_for_timeout(450)
        g = pg.evaluate("""() => [...document.querySelectorAll('#day-tabs button')].map(b => { const r = b.getBoundingClientRect(), s = b.querySelector('svg').getBoundingClientRect(),
            sp = b.querySelector('span').getBoundingClientRect(); return { t: b.dataset.t, on: b.classList.contains('on'), off: Math.abs((s.left + s.width / 2) - (r.left + r.width / 2)),
            label: sp.width, text: b.textContent, aria: b.getAttribute('aria-label') }; })""")
        idle = [x for x in g if not x["on"]]
        on = [x for x in g if x["on"]]
        ok(len(on) == 1 and on[0]["t"] == t and on[0]["label"] > 20 and all(x["off"] < 0.6 and x["label"] < 1 for x in idle),
           f"«{t}»: у невыбранных значок по центру (смещение {[round(x['off'], 1) for x in idle]}), у выбранного — имя ({round(on[0]['label']) if on else 0}px)")
    names = pg.evaluate("[...document.querySelectorAll('#day-tabs button')].map(b => [b.textContent, b.getAttribute('aria-label')])")
    ok(names == [["Дела", "Дела"], ["Заметки", "Заметки"], ["Деньги", "Деньги"], ["Сделанное", "Сделанное"]], f"имя — в тексте и для чтения с экрана: {names}")
    pg.evaluate("() => document.querySelector('#day-tabs button[data-t=\"money\"]').click()"); pg.wait_for_timeout(500)
    per = pg.evaluate("""() => ({ inPanel: !!document.querySelector('.spp-period .spp-per') && !!document.querySelector('.spp-period .spp-nav'),
        title: document.querySelector('.spp-when b').textContent, sub: (document.querySelector('.spp-when small') || {}).textContent || '' })""")
    ok(per["inPanel"] and re.fullmatch(r"1 — (28|29|30|31) [а-я]+", per["sub"]), f"телефон: период одной плашкой, под месяцем — даты: {per}")
    pg.evaluate("() => document.querySelector('.spp-per button[data-per=\"week\"]').click()"); pg.wait_for_timeout(400)
    sub = pg.evaluate("(document.querySelector('.spp-when small') || {}).textContent || ''")
    ok(re.fullmatch(r"\d{1,2}( [а-я]+)? — \d{1,2} [а-я]+", sub) is not None, f"неделя — точные даты: {sub!r}")
    pg.evaluate("() => document.querySelector('.spp-per button[data-per=\"day\"]').click()"); pg.wait_for_timeout(400)
    sub = pg.evaluate("(document.querySelector('.spp-when small') || {}).textContent || ''")
    ok(re.fullmatch(r"(понедельник|вторник|среда|четверг|пятница|суббота|воскресенье), \d{1,2} [а-я]+", sub) is not None, f"день — день недели и дата: {sub!r}")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
src = (ROOT / "ui/studio/pay.js").read_text(encoding="utf-8")
ok('class="sp-when"' in src and "DewiarSpend.sub(" in src, "студия: под названием периода — те же точные даты (DewiarSpend.sub)")
sys.exit(1 if fails else 0)
