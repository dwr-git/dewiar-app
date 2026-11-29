"""№1183 (29.11, снимок): «Мозг»: «раньше мог вручную подключить Ollama, а сейчас только скачать; не могу проверить, какая
модель подключена» — на снимке список моделей пуст, «Найти Ollama» — «Cannot read properties of null», внизу «нет связи с
ядром»: студия так и не связалась с ядром и молча показывала пустые разделы. Теперь через 12 с без связи — плашка, что
делать; «Найти Ollama» без связи — понятная строка, а не ошибка JavaScript."""
import os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1300, "height": 900})
    pg.add_init_script("window.setTimeout = ((st) => (f, ms, ...a) => st(f, ms === 12000 ? 400 : ms, ...a))(window.setTimeout);")
    pg.route(re.compile(r"^https?://"), lambda r: r.abort())
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1&token=x")      # ядра нет — hello не придёт
    pg.wait_for_timeout(1500)
    t = pg.evaluate("(document.getElementById('studio-nocore') || {}).textContent || ''")
    ok("Студия не связалась с Лирой" in t and "Выйти из Dewiar" in t, f"без связи — плашка, что делать: {t[:80]}")
    pg.evaluate("document.querySelector('nav button[data-p=\"brain\"]') && document.querySelector('nav button[data-p=\"brain\"]').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('discover').click()")
    pg.wait_for_timeout(300)
    r = pg.evaluate("document.getElementById('discres').textContent")
    ok("не связана с Лирой" in r and "Cannot read" not in r, f"«Найти Ollama» без связи — понятная строка: {r}")
    pg.evaluate("core.emit('hello', {settings: {}, status: {}})") if pg.evaluate("!!(window.core && core.emit)") else None
    pg.wait_for_timeout(200)
    ok(pg.evaluate("!document.getElementById('studio-nocore')"), "связь появилась — плашка ушла")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
