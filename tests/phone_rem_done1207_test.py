"""Телефон, «Мой день» → «Дела» (человек 07.12, через владельца): «Патрик отмечает как выполненное по просьбе, а если
вручную войти в задачу — изменить можно, а отметить, что выполнена, — этого нет. А если даёшь отсрочку — происходит
дублирование, в итоге 5 дел сдублировалось»:
— в правке напоминания — «✓ Выполнено»: дело — в «Сделанное», разовое закрывается вместе с отложенной копией,
  повторяющееся остаётся в расписании;
— «Отложить» больше не заводит новое напоминание с новым id на каждое нажатие: разовое переезжает под тем же id,
  у повторяющегося — одна копия <id>-s (следующее «Отложить» двигает её же)."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# «Отложить» (Java): тот же id у разового, одна копия у повторяющегося
java = (ROOT / "android/src/pro/dewiar/app/AlarmActivity.java").read_text(encoding="utf-8")
body = java.split("static void snoozeLater(")[1].split("\n    }\n")[0]
ok('String nid = repeating ? base + "-s" : base;' in body and '.put("id", nid)' in body and "currentTimeMillis() / 1000" not in body,
   "«Отложить»: разовое — тот же id, повторяющееся — одна копия <id>-s (без нового id на каждое нажатие)")
ok('replaceAll("-s\\\\d*$", "")' in body, "отложенное ещё раз — двигается та же копия")

tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "privacy.js", "closecrypto.js", "qrcode.js", "call.js", "codes.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 400, "height": 820}, timezone_id="Europe/Minsk")
    pg = ctx.new_page(); pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    one = pg.evaluate("() => addAlarm('Купить хлеб', new Date(Date.now() + 2 * 3600e3), 'reminder', '').id")
    rep = pg.evaluate("() => addAlarm('Выпить витамины', new Date(Date.now() + 4 * 3600e3), 'reminder', 'daily').id")
    # копия от прежнего «Отложить» (старые версии) — закрывается вместе с делом
    pg.evaluate(f"() => D.alarmSet(JSON.stringify({{ id: '{one}-s1765000000', title: 'Купить хлеб', at: Date.now() + 600000, kind: 'reminder', repeat: '' }}))")
    pg.evaluate(f"remEdit('{one}')"); pg.wait_for_timeout(300)
    ok(pg.is_visible("#rm-done") and "Выполнено" in pg.inner_text("#rm-done"), "в правке напоминания — «✓ Выполнено»")
    pg.evaluate("() => document.getElementById('rm-done').click()"); pg.wait_for_timeout(300)
    left = pg.evaluate("() => JSON.parse(D.alarms()).map(a => a.id)")
    done = pg.evaluate("() => doneList().map(x => [x.title, x.rid])")
    ok(one not in left and not any(x.startswith(one) for x in left) and rep in left, f"разовое закрыто вместе с отложенной копией, повторяющееся — на месте: {left}")
    ok(["Купить хлеб", one] in [list(x) for x in done], f"дело — в «Сделанном»: {done}")
    pg.evaluate(f"remEdit('{rep}')"); pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('rm-done').click()"); pg.wait_for_timeout(300)
    left = pg.evaluate("() => JSON.parse(D.alarms()).map(a => a.id)")
    ok(rep in left and pg.evaluate("doneList().length") == 2, "повторяющееся отмечено сделанным сегодня, но из расписания не пропало")
    pg.evaluate("() => addAlarm('Таймер', new Date(Date.now() + 60000), 'timer', '')")
    tid = pg.evaluate("() => JSON.parse(D.alarms()).find(a => a.kind === 'timer').id")
    pg.evaluate(f"remEdit('{tid}')"); pg.wait_for_timeout(200)
    ok(pg.locator("#rm-done").count() == 0, "у таймера «Выполнено» нет")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
sys.exit(1 if fails else 0)
