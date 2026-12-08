"""Идея №589 (08.12): «в „Близких“ при прокрутке переписки вниз шторка закрывается вместо того, чтобы пролистывать
сообщения». Жест вниз закрывал лист, если сам лист стоял в начале, — а прокручивается список сообщений внутри него. Класс:
любой лист телефона со своим списком внутри (переписка «Близких», история разговора) — пока под пальцем есть что листать
вверх, жест листает; лист закрывается жестом, только когда и он, и список под пальцем — в самом верху."""
import os, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
subprocess.run(["bash", str(ROOT / "android/tools/www_assemble.sh"), str(www)], check=True, capture_output=True)
SWIPE = """([sel, dy]) => { const el = document.querySelector(sel), r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + 20;
  const t = (yy) => new Touch({ identifier: 1, target: el, clientX: x, clientY: yy });
  el.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, touches: [t(y)], changedTouches: [t(y)] }));
  el.dispatchEvent(new TouchEvent('touchend', { bubbles: true, touches: [], changedTouches: [t(y + dy)] }));
  return document.querySelector('.sheet.on') ? document.querySelector('.sheet.on').id : ''; }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1000)
    for sheet in ("sh-close", "sh-hist"):
        # список с перепиской внутри листа — как .clmsgs у «Близких»
        pg.evaluate("""(id) => { closeSheets(); const s = document.getElementById(id); s.classList.add('on'); document.querySelector('#dim').classList.add('on');
          s.scrollTop = 0; let l = document.getElementById('t-list'); if (l) l.remove(); l = document.createElement('div'); l.id = 't-list';
          l.style.cssText = 'height:300px; overflow-y:auto'; l.innerHTML = Array.from({ length: 60 }, (_, i) => `<p>сообщение ${i}</p>`).join('');
          s.appendChild(l); l.scrollTop = 400; }""", sheet)
        ok(pg.evaluate(SWIPE, ["#t-list p:nth-child(30)", 150]) == sheet, f"{sheet}: список прокручен — жест вниз листает, лист открыт")
        pg.evaluate("() => { document.getElementById('t-list').scrollTop = 0; }")
        ok(pg.evaluate(SWIPE, ["#t-list p", 150]) == "", f"{sheet}: список в самом верху — жест вниз закрывает лист, как раньше")
        pg.evaluate("(id) => { const s = document.getElementById(id); s.classList.add('on'); document.getElementById('t-list').scrollTop = 0; }", sheet)
        ok(pg.evaluate(SWIPE, ["#t-list p", 40]) == sheet, f"{sheet}: короткий жест — не закрывает")
        pg.evaluate("(id) => { const s = document.getElementById(id); s.classList.add('on'); }", sheet)
        ok(pg.evaluate(SWIPE, [f"#{sheet} h2", 150]) == "", f"{sheet}: жест по заголовку — закрывает")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
