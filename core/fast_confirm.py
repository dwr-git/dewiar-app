"""Подтверждение простого действия без второго круга модели (владелец 02.12: «Лира тормознутая» — пакет: ответ с
действием 15,3 с против 5,6 с без него). Было: модель вызывает действие (напоминание, громкость, пауза, трата), программа
его делает, а потом модель зовут ещё раз — только чтобы сказать «Поставила на 6:41». Второй круг — та же длинная
подсказка и ещё 6–8 секунд. Теперь итог простого действия говорит сама программа — по НАСТОЯЩЕМУ результату действия
(это и честнее: сказано ровно то, что сделано).

Только когда безопасно: первый шаг хода, просьба короткая и одна (без «и потом…», без вопроса), все вызовы — из списка
ниже и закончились успехом в знакомом виде; результат с оговорками («время прошло — на завтра», «утро или вечер?») —
решает модель, как раньше. Переключатель — llm.fast_confirm (по умолчанию включено)."""
import re
from datetime import date

# просьба «не одна»: связки, вопрос, «а ещё»
MULTI_RX = re.compile(r"(?i)\?|(?<![а-яё])(?:а потом|потом|затем|а также|также|ещё|еще|а заодно|заодно|после этого|и расскажи|и скажи|и найди|"
                      r"и покажи|и открой|и включи|и поставь|и напомни|и запиши|и узнай|и посмотри|и проверь)(?![а-яё])")
REM_RX = re.compile(r"^Напоминание «(?P<what>.+?)» поставлено: (?P<when>[^()]+?)(?:, (?P<rep>[^()]+?))? \(id [^)]+\)\.\s*"
                    r"(?:Прозвенит и на других устройствах человека: [^—.]+(?: — где он будет, там и напомнит; если человек спросит, так и скажи)?\.)?"
                    r"\s*Подтверди коротко одной фразой\.\s*$")
MONEY_RX = re.compile(r"^Записано: (?P<kind>доход|расход) (?P<sum>[^,]+), (?P<cat>[^,]+), (?P<date>\d{4}-\d\d-\d\d)\. Если человек спросит")
MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def _low(s):
    s = str(s or "").strip()
    return s[:1].lower() + s[1:] if len(s) > 1 and not s[1:2].isupper() else s


def _one(name, result):
    """Один вызов -> фраза подтверждения или None (не знаем, как сказать, — пусть скажет модель)."""
    r = str(result or "").strip()
    if not r or r.startswith(("Ошибка", "Инструмент", "Не ")):
        return None
    if name == "set_reminder":
        m = REM_RX.match(r)
        if not m:
            return None
        what, when = m.group("what").strip(), m.group("when").strip()
        rep = f", {m.group('rep').strip()}" if m.group("rep") else ""
        rings = ""                                   # где ещё прозвенит — модели «если спросят»; вслух не говорим
        if what.lower() in ("будильник", "напоминание", "таймер"):
            return f"{what} — {when}{rep}." + rings
        return f"Напомню {when}{rep}: {_low(what)}." + rings
    if name == "cancel_reminder":                     # №1312: вслух — что именно отменено
        m = re.match(r"^Отменено: «([^»]{1,80})» \(([^)]*)\)\. Скажи человеку", r)
        if m:
            return f"Отменил: «{m.group(1)}»."
        return "Отменил." if r == "Отменил." else None
    if name == "change_reminder":                     # 1.1.48 («Дела» move): что и на когда — из настоящего результата
        m = re.match(r"^Изменено: «([^»]{1,80})» — ([^()]+?) \(id [^)]+\)\. Подтверди коротко\.\s*$", r)
        return f"Перенёс: «{m.group(1)}» — {m.group(2).strip()}." if m else None
    if name == "play_radio":
        m = re.match(r"^Играет радио «(?P<st>[^»]+)»\.", r)
        return f"Включил радио «{m.group('st')}»." if m else None
    if name == "set_volume":
        m = re.match(r"^Громкость (\d{1,3})%$", r)
        if m:
            return f"Громкость {m.group(1)} %."
        return r + "." if r in ("Звук выключен", "Звук включён") else None
    if name == "media_control":
        if re.match(r"^(?:На паузе: «[^»]*»|Снова играет «[^»]+»|Следующая станция: «[^»]+»|Включил воспроизведение|Поставил на паузу|"
                    r"Нажал «играть/пауза»|Следующий трек|Предыдущий трек|Остановил)(?:: «[^»]{1,120}»)?(?: — [^.]{1,60})?$", r):
            return r.replace("На паузе: «»", "На паузе") + "."
        return None
    if name == "money_add":
        m = MONEY_RX.match(r)
        if not m:
            return None
        d = date.fromisoformat(m.group("date"))
        day = "" if d == date.today() else f" за {d.day} {MON[d.month - 1]}"
        return f"Записал {m.group('kind')} {m.group('sum').strip()}{day} — {_low(m.group('cat'))}."
    return None


FAST = {"set_reminder", "cancel_reminder", "change_reminder", "set_volume", "media_control", "play_radio", "money_add"}
DELA_AS = {"add": "set_reminder", "cancel": "cancel_reminder", "move": "change_reminder"}
MONEY_TAIL = re.compile(r"\s*За этот месяц: .*$", re.S)
DELA_TAIL = re.compile(r"\s*(?:Теперь впереди: .*|Впереди дел нет\.)\s*$", re.S)


# 1.1.53 «Журнал хода» (llm.turnlog): итог говорит программа по данным действия (outcome.Done.say) — без разбора текста.
# Несколько действий в одной просьбе («поставь будильник на 7 и запиши кофе 6 рублей») — каждое своей фразой; модель зовём,
# только если в просьбе есть вопрос или «и расскажи / найди / покажи…» — то, на что отвечают словами, а не действием
INFO_RX = re.compile(r"(?i)\?|(?<![а-яё])(?:и расскажи|и скажи|и найди|и покажи|и открой|и узнай|и посмотри|и проверь|и объясни|"
                     r"и прочитай|и перескажи|расскажи|объясни|почему|зачем)(?![а-яё])")


def confirm_log(ask, calls, results):
    """llm.turnlog: фразы о сделанном — из данных действий (say). -> фраза или "" (у какого-то действия данных нет,
    ошибка, или просьба ждёт ещё и слов — говорит модель, как раньше)."""
    from outcome import say_of
    ask = str(ask or "").split("\n\nВложения:")[0].strip()
    if not calls or len(calls) > 4 or len(calls) != len(results or []) or not ask or len(ask.split()) > 40 or INFO_RX.search(ask):
        return ""
    out = []
    for r in results:
        s = say_of(r)
        if not s:
            return ""
        if s not in out:
            out.append(s)
    return " ".join(out)


def confirm(ask, calls, results, said="", turnlog=False):
    """Просьба человека, вызовы шага (имя, параметры), результаты -> фраза или "" (звать модель, как раньше).
    said — что модель уже сказала на этом шаге (до вызова): не повторяем «Ставлю…» второй раз, но и не мешает.
    turnlog — итог по данным действий (confirm_log); не вышло — прежний разбор текста."""
    if turnlog:
        fc = confirm_log(ask, calls, results)
        if fc:
            return fc
    ask = str(ask or "").split("\n\nВложения:")[0].strip()
    if not calls or len(calls) > 2 or len(calls) != len(results or []):
        return ""
    if not ask or len(ask.split()) > 18 or MULTI_RX.search(ask):
        return ""
    out = []
    for c, r in zip(calls, results):
        n = c.get("name")
        if c.get("_as") == "dela":                    # шаг 4: «Дела» исполнили узким — «что впереди» вслух не говорим
            r = DELA_TAIL.sub("", str(r or ""))
        if c.get("_as") == "money":                   # и итог месяца после записи
            r = MONEY_TAIL.sub("", str(r or ""))
        if n == "dela":                               # «Дела» (CORE2, шаг 3): то же, что узкие, плюс «что впереди» — его не говорим
            n = DELA_AS.get(str((c.get("args") or c.get("arguments") or {}).get("op") or ""), "")
            r = DELA_TAIL.sub("", str(r or ""))
        if n == "money":                              # «Деньги» (CORE2, шаг 4): запись — как money_add; итог месяца вслух не говорим
            if str((c.get("args") or c.get("arguments") or {}).get("op") or "") != "add":
                return ""
            n, r = "money_add", MONEY_TAIL.sub("", str(r or ""))
        if n not in FAST:
            return ""
        s = _one(n, r)
        if not s:
            return ""
        out.append(s)
    return " ".join(out)
