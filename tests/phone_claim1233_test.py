"""№1232, №1233, №1234 (01.12, телефон 1.0.4): «Не вызвав программу, сообщает, что сделано — это сильно раздражает. Это БАГ»;
«Систематическая ошибка… сообщать как статус исполненного без проверки действиями». Ответ «Голограмма „Lumpen PLAZmA“
на экране, сохранена в „Мой день“ → „Сделанное“» — за ход ни одного действия: на «покажи метафору» модель описала итог.
Теперь «… на экране» и «сохранена в „Сделанное“» без make_app / start_task / open_made — это «сказала, а не сделала»
(claimedAction): модель переспрашивается сделать или сказать честно. Подсказки «кнопка на экране», «что у тебя на
экране?» — не утверждения о сделанном."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f in ("entities.js", "skins.css", "skins.js", "privacy.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
CASES = [
    ("Голограмма «Lumpen PLAZmA» на экране, сохранена в «Мой день» → «Сделанное».", [], "Покажи метафору", True),
    ("Голограмма «Lumpen PLAZmA» на экране, сохранена в «Мой день» → «Сделанное».", ["make_app"], "Покажи метафору", False),
    ("Готово — калькулятор на экране и в «Сделанном».", [], "сделай калькулятор", True),
    ("Задача передана — ход в «Мой день» → «Сделанное».", ["start_task"], "подготовь отчёт", False),
    ("Сейчас я вызываю make_app. Результат будет виден в «Сделанное».", [], "покажи метафору", True),   # №1234
    ("Сейчас я создам голограмму через make_app и сразу скажу тебе, что сделано.", [], "покажи", True),
    ("Сейчас я вызываю make_app.", ["make_app"], "покажи метафору", False),
    ("Нажми кнопку на экране, чтобы начать.", [], "как начать?", False),
    ("Что ты видишь на экране?", [], "помоги", False),
    ("Открой настройки: кнопка справа на экране, и всё.", [], "где настройки?", False),
    ("Посмотри, что у тебя на экране — там ошибка?", [], "не работает", False),
]
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 393, "height": 820}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://**", lambda r: r.abort())
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    for text, called, asked, want in CASES:
        got = pg.evaluate("([t, c, a]) => { const r = claimedAction(t, new Set(c), a); return r ? r.tool : ''; }", [text, called, asked])
        ok(bool(got) == want, f"{'ловится' if want else 'не ловится'}: «{text[:60]}» ({', '.join(called) or 'без действий'}) → {got or '—'}")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «на экране» и «в Сделанном» без действия — не принимается за сделанное")
