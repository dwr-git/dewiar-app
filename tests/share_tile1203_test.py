"""03.12 (люди через владельца): «Добавьте кнопочку „Поделиться“ — знаю, что где-то есть реферальные ссылки, но слёту не
нашёл». Плитка «Поделиться» в «Всё»: облако подключено — ссылка с кодом приглашения (refShare), нет — ссылка на загрузку."""
import json
import os
import re
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "android/www-src/app/15-leisure-settings.js").read_text(encoding="utf-8")
ok('t.push(["share", window.t("apps.share"), window.t("apps.share_d")])' in src, "плитка «Поделиться» в «Всё»")
ok("share: '<" in src, "у плитки свой значок")
ok("share: () => appShare()" in src, "нажатие — appShare")
m = re.search(r"async function appShare\(\) \{([\s\S]*?)\n\}", src)
body = m.group(1) if m else ""
ok("refShare()" in body and "S.llm.cloud" in body, "облако подключено — ссылка с кодом приглашения")
ok('"download.php"' in body and "CLOUD_URL" in body, "без облака — ссылка на страницу загрузки, не на свой сервер модели")
for lang in ("ru", "en"):
    d = json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8"))
    ok(all(d.get(k) for k in ("apps.share", "apps.share_d", "apps.share_text")) and "{link}" in d["apps.share_text"], f"тексты на {lang}")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("async function appShare()" in app, "app.js собран из частей")

if fails:
    sys.exit(1)
