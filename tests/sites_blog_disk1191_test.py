"""№1191 (пакет 30.11, Mac): сайт «Открыть с диска» — пункт меню «Статьи» вёл на /blog/ от корня диска (file:///blog/ —
«Не удалось получить доступ к файлу»). Статьи собирает только сервер dewiar.pro: на диске и в архиве для своего хостинга
«Статьи» ведут на опубликованный сайт; не опубликован — пункта нет; на сервере — /blog/, как было."""
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import sites_render as R  # noqa: E402


def site(pub=True):
    s = {"name": "ИИ-офис", "pages": [{"title": "Главная", "blocks": [{"type": "hero", "title": "ИИ-офис", "nav": "О нас"}]}],
         "blog": {"live": 3}}
    if pub:
        s["published"] = {"name": "ai-hub", "url": "https://ai-hub.dewiar.pro", "status": "live"}
    return s


h = R.page_html(site(), 0, "export", {})
ok('href="https://ai-hub.dewiar.pro/blog/"' in h and 'href="/blog/"' not in h, "с диска: «Статьи» — на опубликованный сайт")
h = R.page_html(site(False), 0, "export", {})
ok(">Статьи<" not in h and 'href="/blog/"' not in h, "с диска, сайт не опубликован: пункта «Статьи» нет")
h = R.page_html(site(), 0, "publish", {})
ok('href="/blog/"' in h, "на сервере dewiar.pro — /blog/, как было")
h = R.page_html(site(), 0, "preview", {})
ok(">Статьи<" not in h, "в предпросмотре студии — нет, как было")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
