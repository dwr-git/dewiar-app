"""Значки и награды в «Делах» на телефоне. Отзыв 16.10: карточка «Полсотни · Новое достижение» висела на экране — тогда
сделали ✕ и объяснение. №1437 (11.12, владелец: «салюты и кубки… просто видеть дела»): значки, серии, карточки и конфетти
убраны совсем — отметили дело — короткий тост; в «Мой день» → «Дела» — сколько сделано сегодня и всего, без значков."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 400, "height": 820})
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    pg.evaluate("() => { const l = []; for (let i = 0; i < 49; i++) l.push({ id: 'x' + i, title: 'Дело ' + i, at: Date.now() - (i + 1) * 864e5 / 3 }); saveDone(l); markDone(['Позвонить маме', 'Зарядка', 'Купить хлеб'], 'tap'); }")
    pg.wait_for_timeout(600)
    r = pg.evaluate("() => [!!document.querySelector('#achc'), !!document.querySelector('.confetti'), document.querySelector('#toast').textContent]")
    ok(not r[0] and not r[1] and r[2].startswith("✓ 3 дела — сегодня"), f"пятидесятое и третье за день — без карточки и конфетти, только тост: {r}")
    pg.evaluate("() => { openSheet('#sh-day'); dayTab = 'rem'; renderDay(); }"); pg.wait_for_timeout(300)
    r = pg.evaluate("""() => [document.querySelectorAll('#day-body .ach').length, !!document.querySelector('#done-why'), document.querySelector('.dnum b').textContent,
        document.querySelector('.donehd').textContent, !!document.querySelector('#done-add'), String(doneStats().today)]""")
    ok(r[0] == 0 and not r[1] and r[2] == r[5] and "Серия" not in r[3] and "значк" not in r[3] and "всего отмечено: 52" in r[3] and r[4],
       f"«Дела»: сколько сделано сегодня и всего, без значков, серии и «?», строка «Что уже сделали?» на месте: {r}")
    b.close()
ok(not errs, "без ошибок JavaScript" + (f": {errs}" if errs else ""))
shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
