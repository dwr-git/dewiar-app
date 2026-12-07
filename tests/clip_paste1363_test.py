"""№1363 (07.12, Windows): «После каждого перезапуска Лиры при вставке через правую кнопку мыши появляется запрос
разрешения на доступ к буферу обмена. При Ctrl+V такого запроса нет». WebView2 спрашивает про navigator.clipboard каждый
запуск — «Вставить» своего меню теперь читает буфер через мост окна (программе разрешение не нужно); в браузере и без
моста — как раньше."""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok('"clip_read"' in src.split("JS_API = (")[1].split(")")[0], "мост окна знает clip_read (только своим страницам, с ключом окна)")
ok("def clip_read(self):" in src and "def _win_clip_get():" in src and "GetClipboardData(13)" in src, "Windows — текст прямо из буфера (CF_UNICODETEXT)")
js = (ROOT / "ui/assets/ctxmenu.js").read_text(encoding="utf-8")
PAGE = lambda pre: "<html><body><input id='f' value=''><script>" + pre + "</script><script>" + js + "</script></body></html>"  # noqa: E731
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for bridge, want, read in (("window.api = () => ({ clip_read: async () => 'привет из буфера' });", "привет из буфера", 0),
                               ("window.api = () => null;", "из браузера", 1)):
        pg = b.new_page()
        pg.set_content(PAGE("window.READS = 0; Object.defineProperty(navigator, 'clipboard', { value: { readText: async () => { READS++; return 'из браузера'; },"
                               " writeText: async () => {} } });" + bridge))
        pg.click("#f", button="right"); pg.wait_for_selector(".dwcm")
        pg.click(".dwcm button:has-text('Вставить')"); pg.wait_for_timeout(200)
        val, reads = pg.input_value("#f"), pg.evaluate("READS")
        ok(val == want and reads == read, f"{'в окне программы — без вопроса WebView2' if read == 0 else 'без моста — как раньше'}: {val!r}, readText ×{reads}")
        pg.close()
    b.close()
sys.exit(1 if fails else 0)
