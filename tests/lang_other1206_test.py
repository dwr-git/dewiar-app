"""Владелец 06.12 (письмо из Израиля: «насколько сложно сделать иврит?»): интерфейс на иврите и арабском — не сейчас (14 тысяч
строк и письмо справа налево), а ответ на языке вопроса — сразу. Раньше на чужой язык Лира переходила только для английского,
а польский или немецкий без английских слов принимала за английский. Теперь: иврит, арабский, украинский, белорусский,
польский, немецкий… — подсказка модели «ответь на том же языке»; английский — как раньше; русский — без подсказки.
Компьютер (core/lang2.py) и телефон (05-talk.js, ключи talk.lang.*)."""
import json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import lang2 as L  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


CASES = [("שלום, מה מזג האוויר היום?", "other"), ("مرحبا، كيف حالك؟", "other"), ("Привіт, як справи? Що нового?", "other"),
         ("Прывітанне, як справы ў цябе?", "other"), ("Cześć, jaka będzie pogoda jutro?", "other"), ("Jaka jest pogoda dzisiaj", "other"),
         ("Wie wird das Wetter morgen", "other"), ("¿Qué tal, cómo estás?", "other"), ("Bugün hava nasıl olacak?", "other"),
         ("What is the weather today?", "en"), ("Set a timer for five minutes", "en"), ("play Linkin Park", "en"),
         ("Привет, как дела?", ""), ("Открой Discord", ""), ("ok", ""), ("Поставь будильник на 7", "")]


def core_kind(t):
    h = L.en_hint(t)
    return "other" if h == L.OTHER_HINT else "en" if h == L.EN_HINT else ""


for t, want in CASES:
    ok(core_kind(t) == want, f"компьютер: «{t}» → {want or 'русский, без подсказки'} ({core_kind(t)})")

js = (ROOT / "android/www-src/app/05-talk.js").read_text(encoding="utf-8")
m1 = re.search(r"const EN_COMMON = new Set\(`.*?`\.split\(/\\s\+/\)\);", js, re.S)
m2 = re.search(r"function otherLang\(text\) \{.*?\n\}", js, re.S)
m3 = re.search(r"function isEnglish\(text\) \{.*?\n\}", js, re.S)
ok(bool(m1 and m2 and m3), "на телефоне есть otherLang и isEnglish")
if m1 and m2 and m3:
    code = (m1.group(0) + "\n" + m2.group(0) + "\n" + m3.group(0) +
            f"\nconsole.log(JSON.stringify({json.dumps([c[0] for c in CASES], ensure_ascii=False)}.map(t => otherLang(t) ? 'other' : isEnglish(t) ? 'en' : '')));")
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    got = json.loads(out.stdout or "[]")
    for (t, want), g in zip(CASES, got):
        ok(g == want, f"телефон: «{t}» → {want or 'русский'} ({g})")
ok('window.t("talk.lang.other")' in js and 'window.t("talk.lang.en")' in js, "телефон: подсказки — ключами talk.lang.*")
for lang in ("ru", "en"):
    d = json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8"))
    ok(d.get("talk.lang.other") and d.get("talk.lang.en"), f"ключи talk.lang.* есть в {lang}.json")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
