"""№1248 (01.12): лента RSS в windows-1251 (сервер отдаёт text/html; charset=cp1251) — «Радар» находил 0 материалов
и молчал: строку перекодировали в UTF-8, а шапка говорила encoding="windows-1251", и парсер падал на заглавной «И»."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import insight as I  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


XML = ('<?xml version="1.0" encoding="windows-1251"?>\n<rss version="2.0"><channel><title>Война и мир</title>'
       '<item><title>Итоги дня</title><link>https://example.ru/1</link><pubDate>Tue, 01 Dec 2026 10:00:00 +0300</pubDate>'
       '<description>Иван Иванович</description></item>'
       '<item><title>Ещё</title><link>https://example.ru/2</link></item></channel></rss>')
got = I.parse_feed(XML, "https://example.ru/rss/")
ok(len(got) == 2 and got[0]["title"] == "Итоги дня", f"строка из cp1251 (как отдаёт httpx) — 2 материала: {[g.get('title') for g in got]}")
ok(len(I.parse_feed(XML.encode("cp1251"))) == 2, "байты в cp1251 — тоже 2")
ok(len(I.parse_feed("﻿" + XML.replace("windows-1251", "utf-8"))) == 2, "UTF-8 с BOM — 2")
ok(I.parse_feed("<html><body>не лента</body></html>") == [] and I.parse_feed("") == [] and I.parse_feed(None) == [], "не лента — пусто, без ошибок")
if fails:
    print(f"\nИТОГ: провалов {len(fails)}"); sys.exit(1)
print("\nИТОГ: всё прошло")
