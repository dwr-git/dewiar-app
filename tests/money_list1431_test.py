"""№1431, №1432 (пакет 11.12, телефон): «доход в виде аванса не вижу, как будто не записала»; «по доходам и долларовым тратам
непонятно, не видно, где смотреть». Аванс был записан, но список «Денег» на телефоне показывал только траты в своей валюте, а
доллары — строкой «ещё 20 USD, 5 USD, 20 USD» без записей. Теперь, как в студии на компьютере: в списке периода — и доходы
(«+», зелёным), и траты в другой валюте (в своей валюте); сумма дня и «Потрачено» — только траты в своей валюте; другие
валюты — одной суммой на валюту; доход можно удалить так же, как трату."""
import datetime as dt, os, re, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


today = dt.date.today()
T = lambda h: dt.datetime.combine(today, dt.time(h, 0)).timestamp()  # noqa: E731
www = Path(tempfile.mkdtemp()) / "www"
subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(www)], check=True, capture_output=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    ph = b.new_page(viewport={"width": 390, "height": 844}); ph.on("pageerror", lambda e: errs.append(str(e)))
    ph.goto((www / "index.html").as_uri()); ph.wait_for_timeout(1000)
    cur = ph.evaluate("CUR")
    items = [{"id": "t1", "kind": "expense", "amount": 6, "currency": cur, "category": "Транспорт", "note": "такси", "date": today.isoformat(), "created": T(10)},
             {"id": "i1", "kind": "income", "amount": 3683, "currency": cur, "category": "Зарплата", "note": "аванс", "date": today.isoformat(), "created": T(11)},
             {"id": "u1", "kind": "expense", "amount": 20, "currency": "USD", "category": "Другое", "note": "Google", "date": today.isoformat(), "created": T(12)},
             {"id": "u2", "kind": "expense", "amount": 5, "currency": "USD", "category": "Другое", "note": "подписка", "date": today.isoformat(), "created": T(13)}]
    ph.evaluate("(m) => { fileSave('money.json', JSON.stringify(m)); }", items)
    ph.evaluate("() => { openDone(); document.querySelector('#day-tabs button[data-t=\"money\"]').click(); }"); ph.wait_for_timeout(600)
    ph.evaluate("() => document.querySelector('.spp-per button[data-per=\"day\"]').click()"); ph.wait_for_timeout(400)
    r = ph.evaluate("""() => ({ rows: [...document.querySelectorAll('.spp-it')].map(x => ({ t: x.querySelector('.bd b').textContent, am: x.querySelector('.spp-am').textContent,
        inc: x.classList.contains('inc'), col: getComputedStyle(x.querySelector('.spp-am')).color })),
      hero: document.querySelector('.spp-hero').innerText.replace(/\\s+/g, ' '), day: (document.querySelector('.spp-dh i') || {}).textContent || "",
      k: (document.querySelector('.spp-k') || {}).textContent || "" })""")
    am = {x["t"]: x for x in r["rows"]}
    ok(set(am) == {"такси", "аванс", "Google", "подписка"}, f"в списке дня — все четыре записи: {sorted(am)}")
    ok(am.get("аванс", {}).get("inc") and am["аванс"]["am"].startswith("+") and "3" in am["аванс"]["am"] and am["аванс"]["col"] == "rgb(75, 227, 161)",
       f"доход — с «+» и зелёным: {am.get('аванс')}")
    ok(am.get("Google", {}).get("am", "").replace(" ", " ") == "−20 USD" and am.get("подписка", {}).get("am") == "−5 USD",
       f"трата в долларах — в долларах: {am.get('Google', {}).get('am')!r} {am.get('подписка', {}).get('am')!r}")
    ok(am.get("такси", {}).get("am", "").startswith("−6"), f"трата в своей валюте — как была: {am.get('такси')}")
    ok(re.search(r"Потрачено 6 ", r["hero"]) and "+3" in r["hero"] and "и ещё 25 USD" in r["hero"], f"«Потрачено» — только своя валюта; доходы; доллары одной суммой: {r['hero']!r}")
    ok(r["day"].startswith("−6"), f"сумма дня — траты в своей валюте: {r['day']!r}")
    ok("4 записи" in r["k"], f"записей — все: {r['k']!r}")
    ph.screenshot(path=str(Path(os.environ.get("DEWIAR_SHOTS", tempfile.gettempdir())) / "money_list1431.png"))
    n0 = ph.evaluate("money().length")
    ph.evaluate("() => [...document.querySelectorAll('.spp-it')].find(x => x.classList.contains('inc')).querySelector('.x').click()"); ph.wait_for_timeout(200)
    ok(ph.evaluate("money().length") == n0 - 1 and not ph.evaluate("money().some(x => x.id === 'i1')"), "доход удаляется из списка, как трата")
    # категория — только её траты (доходы и другие категории — нет)
    ph.evaluate("() => document.querySelector('.sp-tile[data-cat=\"Транспорт\"]').click()"); ph.wait_for_timeout(300)
    ok(ph.evaluate("[...document.querySelectorAll('.spp-it .bd b')].map(b => b.textContent)") == ["такси"], "выбрана категория — только её траты")
    ph.close()
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
