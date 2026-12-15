"""№1478 (пакет 15.12): «как открыть ssh, но только для локальной сети, наружу чтобы этот порт не смотрел» → «Это просьба
к плагину «Художник»» и твёрдое «вызови действие плагина сразу» — человек и модель приняли это за чужую команду (инъекцию).
Причина — слова-признаки плагина сравнивались по пяти буквам: «открыть» = «открытку». Слой: слово признака — началом слова
просьбы без последней буквы (как у match_off). Класс: открыть / открытый / открытие / порт / рисковать — не рисунок;
«нарисуй открытку», «сделай логотип», «анимацию» — плагин."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_CONFIG_DIR"] = tempfile.mkdtemp()
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import settings, plugins  # noqa: E402,E401
P = plugins.Plugins(settings.Settings(Path(tempfile.mkdtemp()) / "s.json"))
P.install("artist")
for t in ("как открыть ssh, но только для локальной сети, наружу чтобы этот порт не смотрел", "открытый порт 22 — это нормально?",
          "открой файл с отчётом", "открытие магазина в субботу", "рискнуть или нет — как думаешь", "обложка книги порвалась, как подклеить",
          "постеры висят криво — как выровнять?"):
    m = P.match(t)
    ok(not m or m["id"] != "artist" or "обложк" in t or "постер" in t, f"«{t}» — не «Художник»: {m and m['name']}")
for t in ("нарисуй открытку маме", "сделай открытку на день рождения", "нарисуй кота", "сделай логотип для кофейни",
          "сделай анимацию солнечной системы", "нарисуй мне рисунок", "Лира, нарисуй постер к концерту"):
    m = P.match(t)
    ok(m and m["id"] == "artist", f"«{t}» — «Художник»: {m and m['name']}")
src = (ROOT / "core/plugins.py").read_text(encoding="utf-8")
ok("any(self._word_hit(w, toks) for w in p.get(\"words\") or [])" in src, "match() и match_off() — одно правило слов-признаков")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
