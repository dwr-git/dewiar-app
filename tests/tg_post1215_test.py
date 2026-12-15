"""Идея №623 (14.12): «изучи идеи из поста t.me/bezsmuzi/20241» — Лира не могла прочитать пост: страница Telegram
подгружает текст скриптом. У публичного поста есть открытая версия без скриптов (?embed=1), у канала — лента t.me/s/канал.
Чтение страницы (компьютер — tools_web.read_webpage, телефон — readPage) идёт туда; служебные ссылки (joinchat, proxy,
addstickers…) и не-Telegram — как были. Текст поста из открытой версии достаётся обычным разбором страницы."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import tools_web as W  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CASES = [
    ("https://t.me/bezsmuzi/20241", "https://t.me/bezsmuzi/20241?embed=1&mode=tme"),
    ("http://t.me/bezsmuzi/20241/", "https://t.me/bezsmuzi/20241?embed=1&mode=tme"),
    ("https://t.me/s/bezsmuzi/20241", "https://t.me/bezsmuzi/20241?embed=1&mode=tme"),
    ("https://telegram.me/durov/42?single", "https://t.me/durov/42?embed=1&mode=tme"),
    ("https://t.me/bezsmuzi", "https://t.me/s/bezsmuzi"),
    ("https://t.me/joinchat/AAAAAE", "https://t.me/joinchat/AAAAAE"),
    ("https://t.me/proxy?server=1.2.3.4", "https://t.me/proxy?server=1.2.3.4"),
    ("https://t.me/addstickers/Cats", "https://t.me/addstickers/Cats"),
    ("https://example.com/t.me/x/1", "https://example.com/t.me/x/1"),
    ("https://t.me/+AbCdEf", "https://t.me/+AbCdEf"),
]
bad = [(u, W.tg_public_url(u)) for u, want in CASES if W.tg_public_url(u) != want]
ok(not bad, f"компьютер: ссылки Telegram → открытая версия ({len(CASES)} случаев): {bad}")
src = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
m = re.search(r"const TG_NOT_CHAN = .*?\nfunction tgPublicUrl\(url\) \{.*?\n\}\n", src, re.S)
ok(m is not None, "телефон: tgPublicUrl в app.js")
js = (m.group(0) if m else "function tgPublicUrl(u){return u}") + \
    "process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(tgPublicUrl)));"
r = subprocess.run(["node", "-e", js, json.dumps([u for u, _ in CASES])], capture_output=True, text=True, timeout=60)
got = json.loads(r.stdout or "[]")
bad = [(u, g) for (u, want), g in zip(CASES, got) if g != want]
ok(r.returncode == 0 and len(got) == len(CASES) and not bad, f"телефон: так же: {bad} {r.stderr[:200]}")
ok("url = tgPublicUrl(url);" in src, "телефон: readPage читает открытую версию")
web = (ROOT / "core/tools_web.py").read_text(encoding="utf-8")
ok("url = tg_public_url(url)" in web, "компьютер: read_webpage читает открытую версию")
# текст поста из открытой версии — обычным разбором страницы
EMBED = ('<html><head><title>Telegram Widget</title><script>var x=1;</script></head><body><div class="tgme_widget_message_wrap">'
         '<div class="tgme_widget_message_author"><a href="https://t.me/bezsmuzi"><span>Без смузи</span></a></div>'
         '<div class="tgme_widget_message_text js-message_text" dir="auto">Пять идей для утра:<br/>1. Вода<br/>2. Свет</div>'
         '<div class="tgme_widget_message_footer"><span class="tgme_widget_message_views">12K</span></div></div></body></html>')
txt = W.html_to_text(EMBED)
ok("Пять идей для утра" in txt and "Вода" in txt and "var x" not in txt, f"текст поста достаётся из открытой версии: {txt[:120]!r}")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
