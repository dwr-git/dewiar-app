"""Идея №549 и №1314 (04.12, телефон): «траты записал после полуночи — записались на сегодня, а не вчера»; в журнале:
«в среду я получил зарплату в Чайной 1300» — calc узнал среду (2026-12-02), а запись легла на сегодня. На компьютере
у money_add и money_fix есть date, на телефоне не было. Теперь есть: запись — тем днём, исправить можно и день."""
import os, shutil, subprocess, sys, tempfile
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
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):                 # словари — как в сборке (www_assemble.sh)
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(800)
    r = pg.evaluate("""async () => { saveMoney([]);
      const add = await runTool('money_add', { kind: 'income', amount: 1300, category: 'Чайная', note: 'зарплата', date: '2026-12-02' });
      const plain = await runTool('money_add', { kind: 'expense', amount: 50, category: 'Кофе' });
      const bad = await runTool('money_add', { kind: 'expense', amount: 5, category: 'x', date: 'в среду' });
      const fut = await runTool('money_add', { kind: 'expense', amount: 5, category: 'x', date: '2099-01-01' });
      const m = money(); const kofe = m.find(x => x.category === 'Кофе');
      const ask = await runTool('money_fix', { ids: [kofe.id], action: 'update', date: '2026-12-03' });
      const fix = await runTool('money_fix', { ids: [kofe.id], action: 'update', date: '2026-12-03', confirmed: true });
      const specs = toolSpecs().filter(t => t.name === 'money_add' || t.name === 'money_fix').map(t => Object.keys(t.parameters.properties));
      return { add, plain, bad, fut, ask, fix, m: money().map(x => [x.category, x.date]), today: isoLocal(new Date()).slice(0, 10), specs }; }""")
    ok(["Чайная", "2026-12-02"] in r["m"] and "2026-12-02" in r["add"], "«в среду получил зарплату» — запись средой: " + r["add"])
    ok(["Кофе", "2026-12-03"] in r["m"], "без date — сегодня, money_fix переносит на другой день")
    ok("день → 2026-12-03" in r["ask"] and r["fix"].startswith("Исправлено"), "исправить день — с вопросом «да?», как и сумму: " + r["ask"][:80])
    ok(r["bad"].startswith("Ошибка") and "ГГГГ-ММ-ДД" in r["bad"] and r["fut"].startswith("Ошибка") and len(r["m"]) == 2,
       "«в среду» вместо дня и будущий день — не записываем, подсказка модели")
    ok(all("date" in s for s in r["specs"]), "у money_add и money_fix на телефоне есть date (как на компьютере)")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
if fails:
    sys.exit(1)
print("ALL OK")
