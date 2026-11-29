"""№1181 (29.11): «попытался установить Piper и голос через задачи — показала, что всё установилось, а по факту нет: Dewiar
ищет голоса в …\\Dewiar\\voices, а модели легли в …\\Dewiar\\Piper\\voices». Задача взяла путь из справки (dewiar-help), а
там его не было — придумала. Теперь справка говорит прямо: Piper встроен, голос скачивает студия сама, а папка — voices
в папке данных Dewiar (как VOICES_DIR в core/settings.py), не Piper\\voices."""
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import settings  # noqa: E402
skill = (ROOT / "data/skills/dewiar-help/SKILL.md").read_text(encoding="utf-8")
ok1 = settings.VOICES_DIR.name == "voices" and settings.VOICES_DIR.parent == settings.STATE_DIR
ok2 = "%LOCALAPPDATA%\\Dewiar\\voices" in skill and "~/.local/share/dewiar/voices" in skill and "не в `Piper\\voices`" in skill
ok3 = "Piper уже встроен" in skill and "скачается сам" in skill
for c, m in ((ok1, "голоса Dewiar — STATE_DIR/voices"), (ok2, "справка называет ту же папку и предупреждает про Piper\\voices"),
             (ok3, "справка: Piper встроен, голос скачивает студия")):
    print(("✅ " if c else "❌ ") + m)
sys.exit(0 if ok1 and ok2 and ok3 else 1)
