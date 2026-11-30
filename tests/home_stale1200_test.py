"""№1200 (30.11, компьютер 1.1.3): телефон связан «Дома по Wi-Fi», а в «Устройствах» сутки «был 23 ч назад», заметки и
календарь не доходят — и ни слова почему («может, я что-то не так делаю, система не простая»). На телефоне был включён VPN:
через него домашняя сеть не видна. Теперь, если все телефоны «по Wi-Fi» дольше часа не заходили, под переключателем —
что проверить: VPN на телефоне, брандмауэр Windows, одна сеть Wi-Fi. Телефон на связи — подсказки нет."""
import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = int(time.time())
H = {"on": True, "running": True, "ips": ["192.168.0.10"], "ok": True, "at": now - 30, "win": True, "tasks": True,
     "phones": [{"tid": "t1", "name": "Pixel 9", "seen": now - 23 * 3600}]}
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1400, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("window.pywebview = { api: new Proxy({}, { get: () => () => Promise.resolve(true) }) };")
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1000)
    r = pg.evaluate("(h) => { dvHome(h); return document.querySelector('#dv-home-res').textContent; }", H)
    ok("VPN" in r and "брандмауэре Windows" in r and "одной сети Wi-Fi" in r, f"телефон сутки не заходил — сказано, что проверить: {r[-160:]}")
    r = pg.evaluate("(h) => { dvHome(h); return document.querySelector('#dv-home-res').textContent; }",
                    dict(H, win=False, phones=[{"tid": "t1", "name": "Pixel 9", "seen": now - 7200}]))
    ok("VPN" in r and "Windows" not in r, "не Windows — без брандмауэра Windows")
    r = pg.evaluate("(h) => { dvHome(h); return document.querySelector('#dv-home-res').textContent; }",
                    dict(H, phones=[{"tid": "t1", "name": "Pixel 9", "seen": now - 30}, {"tid": "t2", "name": "Старый", "seen": now - 90000}]))
    ok("VPN" not in r and r.startswith("Включено"), "хоть один телефон на связи — подсказки нет")
    r = pg.evaluate("(h) => { dvHome(h); return document.querySelector('#dv-home-res').textContent; }", dict(H, phones=[]))
    ok("VPN" not in r, "телефонов ещё нет — подсказки нет (там своя: «покажите код»)")
    b.close()
ok(not errs, "без ошибок JavaScript" + (f": {errs[:3]}" if errs else ""))
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
