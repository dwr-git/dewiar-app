"""Руководство Dewiar для самой помощницы: «как добавить маму в близкие?», «где поменять фон?» — ответ из data/guide.json,
того же текста, что на странице руководства (server/dwrapp/guide) и на телефоне (android: guide.js, тот же поиск).
Поиск без словаря: слова запроса по основе (без окончания) сверяются с началом слов раздела; ключевые слова и заголовок
весят больше. -> разделы целиком (что это, как, фразы, советы) и ссылка на раздел на сайте."""
import json
import re

from settings import DATA_DIR

URL = "https://dewiar.pro/dwrapp/guide"
STOP = set("как мне мой моя мои что где это для или при на в с и а не по из у о к ли же бы то можно хочу надо нужно сделать чтобы про над под без "
           "dewiar девиар лира приложение".split())
_cache = None


def load():
    global _cache
    if _cache is None:
        try:
            _cache = json.loads((DATA_DIR / "guide.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache = []
    return _cache


def _norm(t):
    return str(t or "").lower().replace("ё", "е")


def _stem(w):
    return w[:-2] if len(w) >= 6 else w[:-1] if len(w) >= 4 else w


def _words(t):
    return [w for w in re.split(r"[^a-zа-я0-9]+", _norm(t)) if w]


def search(query, where="", n=2):
    q = [_stem(w) for w in _words(query) if len(w) > 1 and w not in STOP]
    if not q:
        return []
    out = []
    for s in load():
        if where and where not in (s.get("where") or []):
            continue
        kw = _words(" ".join(s.get("keywords") or []) + " " + s.get("title", ""))
        tx = _words(" ".join([s.get("lead", "")] + list(s.get("how") or []) + list(s.get("say") or []) + list(s.get("tips") or [])))
        score = hit = 0
        for w in q:
            a = any(x.startswith(w) for x in kw)
            b = a or any(x.startswith(w) for x in tx)
            hit += b
            score += 3 if a else 1 if b else 0
        if hit:
            out.append((score + hit * 2, s))
    out.sort(key=lambda x: -x[0])
    return [s for _, s in out[:n]]


# «Ум Лиры», шаг 2 — ворота внимания (экзамен владельца 20.11): раздел руководства прикладывался почти к каждому вопросу —
# «два варианта ужина» → «Если что-то не работает», «15 процентов от 2400» → «Календарь и деньги», «прививка собаке» →
# «Напоминания» (два случайных совпадения слов). Шум в справке к вопросу и лишние сотни токенов. Теперь — только если в
# вопросе есть приметы самого приложения: его слова, «у тебя / с тобой», название раздела в кавычках.
HINT_GATE = re.compile(r"приложени|программ|dewiar|девиар|дэвиар|лир[аеуы]\b|у\s+тебя|с\s+тобой|ты\s+(?:умеешь|можешь)|настройк|"
                       r"раздел|кнопк|вкладк|меню|студи|виджет|персонаж|сейф|облак|синхрон|данные|приватн|ключ|мозг|подписк|тариф|"
                       r"талер|пополн|значк|экзамен|радар|суфл|поручени|близк|устройств|облик|уведомлени|микрофон|обновлени", re.I)


HINT_QUOTED = re.compile(r"«[А-ЯЁA-Z][а-яёa-z]+»")      # «Делах», «Радар» — название раздела с большой буквы
QUOTE_LONG = re.compile(r"«[^»]*\s[^»]*\s[^»]*»|\"[^\"]*\s[^\"]*\s[^\"]*\"")   # цитата в три слова и больше — чужие слова, не раздел


# «создай заметку «тест моста», текст в ней — проверка синхронизации», «запиши на завтра дела: настрой персонажа», «запиши в доход…» — просьба о деле:
# «синхронизация», «персонаж» в ней — содержание. С разделом руководства модель отвечала «сохранила», ничего не сделав (замер 26.12: 3 из 5)
# только когда предмет назван сразу за глаголом: «поставь синхронизацию дел», «добавь кнопку будильника», «удали данные за сегодня» — о самой программе
_DATA_DEED = re.compile(r"(?i)(?<![а-яё])(?:создай|запиши|добавь|внеси|занеси|напомни)(?:те)?(?:[\s,]+(?:мне|себе|новую|новое|ещ[её]|пожалуйста|в|на|мою?|мои|сюда|туда)){0,4}[\s,]+"
                        r"(?:заметк[уи]|блокнот|спис(?:ок|ки)|расход[ы]?|доход[ы]?|трат[уы]|напоминание|завтра|сегодня|послезавтра|понедельник|вторник|сред[уа]|четверг|пятницу|субботу|"
                        r"воскресенье)(?![а-яё])")


def data_deed(query):
    """Просьба записать или напомнить — руководство к ней не прикладываем. «Как …?», вопросы и «не работает» — прикладываем."""
    q = str(query or "").strip()
    return bool(_DATA_DEED.search(q)) and not q.endswith("?") and not re.search(
        r"(?i)(?<![а-яё])(?:как|где|почему|можно\s+ли|что\s+такое|не\s+работает|не\s+получается|не\s+могу|ошибка|в\s+приложении|в\s+программе|на\s+виджет\w*)(?![а-яё])", q)


def hint(query, where=""):
    """Вопрос явно про само приложение («как защищены мои данные?», «что за значки у меня в „Делах“?») — раздел
    руководства сразу в подсказку модели, без вызова app_help (экзамен 25.10: модель не спросила руководство и выдумала).
    Только уверенное попадание: два слова вопроса совпали с ключевыми словами или заголовком раздела, и в вопросе есть
    приметы приложения (HINT_GATE). -> текст или ""."""
    # экзамен владельца 21.11 (sit_goal): «На первый я отвечу так: «Я вёл проект запуска приложения…». Нормально?» — чужая
    # фраза в кавычках про ЕГО приложение приложила раздел руководства, и модель сбилась с разговора. Цитата с пробелами —
    # не название раздела: при выборе раздела её не читаем
    query = QUOTE_LONG.sub(" ", str(query or ""))
    if NEWS_ASK.search(query):                         # идея №466: «что нового в обновлении?» — из «Что нового»
        nw = news(query)
        if nw:
            return ("Спрашивают о новом в самом приложении — вот «Что нового» (отвечай по нему своими словами, коротко, с тем, "
                    "как попробовать; не выдумывай того, чего тут нет):\n" + nw)
    if not (HINT_GATE.search(query) or HINT_QUOTED.search(query)) or data_deed(query):
        return ""
    q = [_stem(w) for w in _words(query) if len(w) > 2 and w not in STOP]
    best, top = 0, None
    for s in load():
        if where and where not in (s.get("where") or []):
            continue
        kw = _words(" ".join(s.get("keywords") or []) + " " + s.get("title", ""))
        k = sum(1 for w in set(q) if any(x.startswith(w) for x in kw))
        if k > best:
            best, top = k, s
    if best < 2 or top is None:
        return ""
    return ("Вопрос про само приложение — вот раздел руководства (отвечай по нему своими словами, коротко, и назови, где это открыть; не выдумывай "
            "того, чего тут нет):\n" + text(top))


# Экзамен ПК 0.81.1 (как appAsk на телефоне, экзамен 0.9.18): «как сделать, чтобы сын мог разговаривать с тобой безопасно?»,
# «есть у тебя видеоуроки?», «как добавить маму?», «как давать задания сотрудникам через Телеграм?» — модель не звала
# app_help и выдумывала («роликов со мной нет», «Рефералы», «заведите общий чат»). Вопрос о самом приложении — руководство
# прикладываем к вопросу сами (engine_answer), а «такого нет» без руководства — переспрос (quality.feature_deny).
def _app_ask_rx():
    """Шаблоны «вопрос о приложении» — общие с телефоном (data/app_ask.json; 1.1.94: раньше — две разные копии)."""
    try:
        d = json.loads((DATA_DIR / "app_ask.json").read_text(encoding="utf-8"))
        return re.compile(d["q"], re.I), re.compile(d["about"], re.I)
    except (OSError, ValueError, KeyError, re.error):
        never = re.compile(r"(?!x)x")
        return never, never


APP_Q, APP_ABOUT = _app_ask_rx()


def app_ask(query):
    """Вопрос о самом приложении («как …», «есть у тебя …», «так можно?» + про Dewiar)?"""
    q = str(query or "")
    return bool(APP_Q.search(q) and APP_ABOUT.search(q))


def attach(query, where=""):
    """Вопрос о приложении и в руководстве есть подходящее -> справка к вопросу (до двух разделов) или ""."""
    if not app_ask(query):
        return ""
    found = search(query, where)
    q = {(w, _stem(w)) for w in _words(query) if len(w) > 2 and w not in STOP}
    kw = _words(" ".join(found[0].get("keywords") or []) + " " + found[0].get("title", "")) if found else []
    # короткая основа («брат» → «бра») — только целым словом, иначе «браузер» отвечал бы на «у тебя есть брат?»
    if not found or not any(any(x == w or x == st or (len(st) >= 4 and x.startswith(st)) for x in kw) for w, st in q):
        return ""                                  # совпало только где-то в тексте — не уверены, что это про Dewiar
    return ("Из руководства Dewiar (вопрос о самом приложении — отвечай по нему, своими словами, с точными названиями разделов и "
            "кнопок; не говори «такого нет», если это есть здесь, и не выдумывай того, чего тут нет):\n"
            + "\n\n".join(text(s) for s in found))


def text(s):
    parts = [f"«{s['title']}» ({', '.join({'pc': 'компьютер', 'phone': 'телефон'}.get(w, w) for w in s.get('where') or [])})", s.get("lead", "")]
    parts += ["— " + h for h in s.get("how") or []]
    if s.get("say"):
        parts.append("Фразы: " + "; ".join(f"«{x}»" for x in s["say"][:6]))
    parts += ["Совет: " + t for t in (s.get("tips") or [])[:3]]
    parts.append(f"Подробнее: {URL}#{s['id']}")
    return "\n".join(p for p in parts if p)


NEWS_ASK = re.compile(r"что\s+(?:нового|изменилось|добавили|появилось)\s+(?:в\s+|у\s+)?(?:последн\w+\s+|нов\w+\s+|этом\s+)?"
                      r"(?:обновлени|верси|приложени|тебя|тебе|dewiar|девиар|лир)|(?:в|из|после)\s+(?:последн\w+\s+|нов\w+\s+|этом\s+)?"
                      r"обновлени|в\s+верси[ияю]\s*\d|что\s+(?:за|это)\s+(?:нов\w+\s+)?(?:функци|опци|настройк)", re.I)
NEWS_RX = re.compile(r"обновлени|нов(?:ая|ое|ые|ого|ых)\s+(?:верси|функци|возможност|в\s+верси)|что\s+(?:нового|изменилось|добавили|появилось)|"
                     r"верси[июя]\s*\d|в\s+\d+\.\d+", re.I)


def news(query, n=3):
    """Идея №466 (30.11, «Лира не знает об обновлениях… описание слишком коротко, спрашиваю у Лиры — она тоже не знает»):
    «что нового?», «что в обновлении?», «что за „новая тема каждый день“?» — из того же «Что нового» (data/whatsnew.json),
    что видит человек: пункты, похожие на вопрос, а на общий вопрос — последние выпуски. -> текст или ""."""
    try:
        rel = json.loads((DATA_DIR / "whatsnew.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    # последние 30 дней (не меньше 40 выпусков): выпусков бывает несколько в день — «Тема каждый день» (29.11) через неделю
    # уже не входила в 40 последних, и Лира её «не знала» (полный прогон 04.12)
    import datetime as _dt
    since = (_dt.date.today() - _dt.timedelta(days=30)).isoformat()
    rel = rel[:40] + [r for r in rel[40:300] if str(r.get("date") or "") >= since]
    q = [_stem(w) for w in _words(query) if len(w) > 2 and w not in STOP and not w.isdigit()
         and not re.match(r"(?:нов|обнов|верс|измен|добав|появ|функц|опци|настрой|случ|прил|тебя|тебе|лир)", w)]   # слова самого вопроса «что нового» — не тема
    v = re.search(r"\d+\.\d+(?:\.\d+)?", str(query or ""))
    picked = []
    for r in rel:
        for it in r.get("items") or []:
            words = _words(f"{it.get('title', '')} {it.get('text', '')}")
            hit = sum(any(x.startswith(w) for x in words) for w in q)
            # «версия 1.1.1» — это 1.1.1, а не 1.1.10–1.1.19 (те новее и вытесняли её из ответа); «1.1» — все 1.1.x
            pc = str(r.get("pc", ""))
            if (v and (pc == v.group(0) or pc.startswith(v.group(0) + "."))) or hit >= max(2, (len(q) + 1) // 2):
                picked.append((hit + (100 if v and pc == v.group(0) else 0), r, it))
    if picked:
        picked = sorted(picked, key=lambda x: -x[0])[:5]
    elif NEWS_RX.search(str(query or "")):
        picked = [(0, r, it) for r in rel[:n] for it in (r.get("items") or [])[:4]]
    return "\n".join(f"- {r.get('pc', '')}{' · телефон ' + r['phone'] if r.get('phone') else ''} ({r.get('date', '')}): {it.get('title', '')} — "
                     f"{it.get('text', '')}{' Как попробовать: ' + r['try'] if r.get('try') and it is (r.get('items') or [None])[0] else ''}"
                     for _, r, it in picked)


def answer(query, where=""):
    found = search(query, where)
    nw = news(query)
    if not found and not nw:
        return f"В руководстве такого нет. Не выдумывай кнопки и меню: скажи честно и предложи посмотреть руководство — {URL}"
    return ("\n\n".join(text(s) for s in found) + (("\n\n" if found else "") + "ЧТО НОВОГО (из «Что нового» в студии):\n" + nw if nw else "")
            + "\n\nОтветь своими словами, коротко, с точными названиями разделов и кнопок; ссылку назови, если просят подробнее.")
