"""«Мои слова» — свои короткие команды (№1217, 01.12: «Сказал Лире: запомни, когда я говорю „Включи музыку“, это значит надо
запустить приложение Namida. „Хорошо, запомнила“. Тут же проверяю — запускает радио… И так всегда, и не только с музыкой»).
«Запомнила» уходило в память для модели, а «включи музыку» ловит быстрая команда раньше модели — память не помогала.
Теперь научить можно одной фразой, и это работает до всех быстрых команд:
  «запомни: когда я говорю „включи музыку“, это значит запусти Namida» → дальше «включи музыку» = «запусти Namida»;
  «забудь „включи музыку“» — как было. Хранится в настройках (`my_words`: [{say, do}]), до 40 слов.
Близнец на телефоне — android/www-src/app/11-commands.js (myWords*) — одинаковые правила."""

import re

MAX = 40
_INF = {"запустить": "запусти", "открыть": "открой", "включить": "включи", "выключить": "выключи", "поставить": "поставь",
        "позвонить": "позвони", "показать": "покажи", "найти": "найди", "сделать": "сделай", "напомнить": "напомни",
        "написать": "напиши", "отправить": "отправь", "сказать": "скажи", "рассказать": "расскажи", "прочитать": "прочитай",
        "закрыть": "закрой", "остановить": "останови", "сыграть": "сыграй", "играть": "играй", "проиграть": "проиграй"}
_TEACH = re.compile(r"^(?:[а-яa-z-]+,\s*)?(?:запомни(?:те)?|учти|знай|давай договоримся|договоримся)?\s*[,:]?\s*(?:что\s+|:\s*)?"
                    r"(?:когда|если)\s+я\s+(?:говорю|скажу|пишу|напишу|прошу)\s+(.+)$", re.I)
_FORGET = re.compile(r"^(?:[а-яa-z-]+,\s*)?(?:забудь|удали|отмени|убери)\s+(?:что\s+)?(?:когда\s+я\s+говорю\s+|слова?\s+|команду\s+)?"
                     r"[\"«„“](.+?)[\"»“”]\s*$", re.I)


def norm(t):
    t = str(t or "").lower().replace("ё", "е")
    t = re.sub(r"[\"«»„“”]", "", t)
    t = re.sub(r"[.!?,;:]+$", "", t.strip())
    t = re.sub(r"\s+пожалуйста$", "", re.sub(r"^пожалуйста\s+", "", t))
    return re.sub(r"\s+", " ", t).strip()


def _do(after):
    a = re.sub(r"^[\s,:—–-]+", "", after)
    a = re.sub(r"^(?:то\s+)?(?:это\s+)?(?:значит|означает)\s*[,:]?\s*", "", a, flags=re.I)
    a = re.sub(r"^(?:то|тогда)\s+", "", a, flags=re.I)
    a = re.sub(r"^(?:тебе\s+)?(?:надо|нужно|следует|ты\s+должна|должна|нужно\s+чтобы\s+ты|чтобы\s+ты)\s+", "", a, flags=re.I)
    a = re.sub(r"[.!]+$", "", a).strip()
    w = a.split(" ", 1)
    if w and w[0].lower() in _INF:
        a = _INF[w[0].lower()] + (" " + w[1] if len(w) > 1 else "")
    return a


def teach(text):
    """«запомни, когда я говорю „X“, это значит Y» -> (X, Y) или None."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    m = _TEACH.match(t)
    if not m:
        return None
    rest = m.group(1).strip()
    q = re.match(r"^[\"«„“](.+?)[\"»“”]\s*(.*)$", rest)
    if q:
        say, after = q.group(1), q.group(2)
    else:
        s = re.search(r"\s*(?:,|—|–|\s-\s|\s(?:это\s+)?(?:значит|означает)\s|\sто\s)", rest)
        if not s:
            return None
        say, after = rest[:s.start()], rest[s.start():]
    say, do = norm(say), _do(after)
    if not say or not do or len(say.split()) > 7 or norm(do) == say:
        return None
    # «Когда я говорю с мамой, она обижается» — рассказ, не обучение: без «запомни» нужно повеление («выключи», «расскажи»)
    taught = re.match(r"^(?:[а-яa-z-]+,\s*)?(?:запомни|учти|знай|давай договоримся|договоримся)", t, re.I)
    if not taught and not re.match(r"^[а-яё-]+(?:и|й|ь|те)(?:сь|ся)?(?:\s|$)", do.lower()):
        return None
    return say, do


def forget(text):
    m = _FORGET.match(re.sub(r"\s+", " ", str(text or "")).strip())
    return norm(m.group(1)) if m else None


def apply(text, words):
    """Сказали своё слово — что сделать вместо него (или None)."""
    n = norm(re.sub(r"^[а-яa-z-]+,\s*", "", str(text or ""), flags=re.I))
    for w in words or []:
        if isinstance(w, dict) and w.get("say") and (n == w["say"] or norm(text) == w["say"]):
            return w.get("do") or None
    return None


def add(words, say, do):
    out = [w for w in (words or []) if isinstance(w, dict) and w.get("say") != say]
    return (out + [{"say": say, "do": do}])[-MAX:]
