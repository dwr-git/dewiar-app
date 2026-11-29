"""№1170 (29.11): «названия группы тоже нужно произносить на английском, если написано на английском. Сейчас
произносится „Скорионс“ вместо „Скорпионс“». Исполнитель, песня, альбом и подборка из «Моей музыки» — английским голосом
(tts.split_lang → "en"), даже одно слово с большой буквы; прочие слова с большой буквы (Linux, Telegram) — как раньше."""
import os, random, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import mymusic, speechnorm, tts
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


s = mymusic.intro({"artist": "Scorpions", "title": "House Of Cards"}, first=True, what="«Scorpions» из вашей папки", rnd=random.Random(2))
parts = tts.split_lang(s)
en = [x for lang, x in parts if lang == "en"]
ok(en.count("Scorpions") == 2 and "House Of Cards" in en, f"группа и песня — английским голосом: {parts}")
ok(all("Scorpions" not in x for lang, x in parts if lang == "ru"), "по-русски «Scorpions» не читается")
ok(tts.split_lang("Запусти Linux и открой Telegram") == [("ru", "Запусти Linux и открой Telegram")], "имена программ — как раньше, по-русски")
mymusic.label({"artist": "Chet Baker", "title": "Almost Blue", "album": "Chet Baker Sings"})
parts = tts.split_lang("Сейчас играет Chet Baker — «Almost Blue», альбом «Chet Baker Sings».")
en = [x for lang, x in parts if lang == "en"]
ok("Chet Baker Sings" in en and "Almost Blue" in en, f"альбом целиком, не по кускам: {parts}")
speechnorm.en_names("Telegram", "ab", "Кино", "AC/DC")
ok("Telegram" not in speechnorm.EN_NAMES and "Кино" not in speechnorm.EN_NAMES and "AC/DC" in speechnorm.EN_NAMES, "русские и известные программы — не в списке")
for i in range(260):
    speechnorm.en_names(f"Band Number {i}")
ok(len(speechnorm.EN_NAMES) == 200, "помним последние 200 имён")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
