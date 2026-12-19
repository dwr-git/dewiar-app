"""№1524 (19.12, компьютер 1.2.0, снимок): 1) «плашка о выключенном голосе смещает остальные кнопки» — жук, обновление и
лампочка уезжали вправо под пластинку: метка теперь строкой ниже значков; 2) «кнопку паузы/стоп на пластинку» — пока играет
музыка, на пластинке под курсором «■» (radio_stop), нажатие не включает микрофон. Настоящий ui/hud.html в Chromium."""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 340, "height": 470}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("window.__calls = [];")
    pg.goto((ROOT / "ui/hud.html").as_uri()); pg.wait_for_timeout(1500)
    pos = lambda: pg.evaluate("""() => ['b-bug', 'b-upd', 'b-idea'].map(id => Math.round(document.getElementById(id).getBoundingClientRect().left))""")
    before = pos()
    pg.evaluate("""() => { const t = document.getElementById('b-tm'); t.hidden = false; document.getElementById('corner-l').classList.add('tm'); }""")
    pg.wait_for_timeout(200)
    after = pos()
    tm = pg.evaluate("(() => { const r = document.getElementById('b-tm').getBoundingClientRect(); const g = document.getElementById('b-bug').getBoundingClientRect(); return [r.top >= g.bottom - 1, r.width > 60]; })()")
    ok(before == after, f"метка «голос выключен» не сдвигает значки: {before} → {after}")
    ok(tm == [True, True], "метка — строкой ниже значков и читается целиком")
    pg.evaluate("""() => { core.call = async (c, a) => { __calls.push(c); return c === 'radio_stop' ? { playing: false } : {}; };
      setRadio({ playing: true, station: 'Jazz FM' }); }""")
    pg.wait_for_timeout(200)
    ok(pg.evaluate("!document.getElementById('vstop').hidden"), "играет музыка — на пластинке есть «■»")
    pg.hover("#orb"); pg.wait_for_timeout(300)
    ok(pg.evaluate("getComputedStyle(document.getElementById('vstop')).opacity") == "1", "под курсором — видна")
    pg.click("#vstop"); pg.wait_for_timeout(300)
    ok(pg.evaluate("__calls") == ["radio_stop"], f"нажатие — только «выключить музыку», микрофон не включается: {pg.evaluate('__calls')}")
    ok(pg.evaluate("document.getElementById('vstop').hidden"), "музыка выключена — кнопки нет")
    # 19.12 (владелец, Ubuntu, снимок): поле ввода вставало «высоко», под плашкой, а меню скрепки — поверх плашки «Лира»
    pg.set_viewport_size({"width": 330, "height": 580}); pg.click("#b-type"); pg.wait_for_timeout(300)
    gap = pg.evaluate("document.getElementById('bar').getBoundingClientRect().top - document.getElementById('ask').getBoundingClientRect().bottom")
    ok(0 <= gap <= 24, f"поле ввода прижато к панели внизу: зазор {gap:.0f}px")
    pg.click("#a-att"); pg.wait_for_timeout(200)
    ok(pg.evaluate("getComputedStyle(document.getElementById('bubble')).visibility") == "hidden"
       and pg.evaluate("getComputedStyle(document.getElementById('ask')).zIndex") == "12", "меню скрепки открыто — плашки нет, меню поверх всего")
    pg.keyboard.press("Escape"); pg.mouse.click(160, 60); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.getElementById('att-menu').hidden && getComputedStyle(document.getElementById('bubble')).visibility === 'visible'"),
       "меню закрыто — плашка на месте")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
