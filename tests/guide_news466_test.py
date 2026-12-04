"""Идея №466 (30.11: «Лира не знает об обновлениях… описание „новая тема каждый день“ слишком коротко; спрашиваю у Лиры — она
тоже не знает»). «Что нового в обновлении?», «что изменилось в версии 1.1.12?», «что за опция „тема каждый день“?» —
Лира отвечает по тому же «Что нового» (data/whatsnew.json), что видит человек: в подсказку модели (guide.hint) и в
руководство (app_help). «Что нового в мире?» — не про приложение, без этого."""
import json, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import guide  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


wn = json.loads((ROOT / "data/whatsnew.json").read_text(encoding="utf-8"))
top = wn[0]
h = guide.hint("что нового в обновлении?")
ok("Что нового" in h and top["pc"] in h and top["items"][0]["title"] in h, f"«что нового в обновлении?» — последние выпуски: {h[:140]!r}")
h = guide.hint(f"что изменилось в версии {top['pc']}")
ok(top["items"][0]["title"] in h, "«что изменилось в версии X» — её пункты")
h = guide.hint("что за новая опция тема каждый день")
import datetime as _dt  # noqa: E402
_old = next((r for r in wn if r.get("date", "") < (_dt.date.today() - _dt.timedelta(days=30)).isoformat() and
             any("каждый день" in it.get("title", "") for it in r.get("items") or [])), None)
if _old is None:
    ok("Тема" in h and "каждый день" in h, f"вопрос о конкретной новинке — её пункт с объяснением: {h[:160]!r}")
# новинка за последние 30 дней, но дальше 40 выпусков от верха — тоже находится (полный прогон 04.12)
_since = (_dt.date.today() - _dt.timedelta(days=30)).isoformat()
_far = next((r for r in wn[40:] if r.get("date", "") >= _since and r.get("items") and r.get("pc")), None)
if _far:
    h2 = guide.news(f"что изменилось в версии {_far['pc']}")
    ok(_far["items"][0]["title"] in h2, f"выпуск месячной давности (дальше 40 от верха) — находится: {_far['pc']}")
ok(guide.hint("Лира, что нового в мире?") == "" and guide.hint("что нового у Маши?") == "", "«что нового в мире» — не про приложение")
a = guide.answer("что нового в обновлении")
ok("ЧТО НОВОГО" in a and top["items"][0]["title"] in a, "app_help — и руководство, и «Что нового»")
ok("что нового в обновлении" in (ROOT / "core/tools.py").read_text(encoding="utf-8"), "описание app_help — и про новое в версиях")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
