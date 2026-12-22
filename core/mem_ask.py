"""«Память»: «забудь, что я люблю джаз» и «откуда ты это знаешь?» — без модели (1.2.13, план владельца 16.12, п. 4 и «память —
факты с датой и источником»). Действия «забыть факт» у модели не было вовсе: она отвечала «забыла», а запись оставалась.
Одинаково на компьютере и телефоне — android/assets/www/memask.js (ворота — tests/corpus_memory1224_test.py).

parse(text) -> {"op": "forget", "what", "one"} — забыть (one — «забудь, что …»: ровно один факт; «забудь про …» — всё об этом)
            | {"op": "wipe"} — «забудь всё обо мне»: стирает человек сам, в студии
            | {"op": "source", "what"} — «откуда ты знаешь, что …», «когда я говорил про …» | None (решает модель).
pick(what, facts, one) -> номера фактов, о которых речь."""
import re

_E = r"(?![а-яё])"
FORGET = re.compile(r"^(?:можешь\s+)?(?:забудь(?:те)?|забыть|сотри(?:те)?|удали(?:те)?|убери(?:те)?|вычеркни|выкинь)" + _E + r"\s*(?P<mem>(?:(?:это\s+)?(?:из|в)\s+(?:своей\s+|твоей\s+)?(?:памяти(?!\s+(?:телефона|компьютера|устройства|ноутбука|планшета))|головы)" + _E + r"|(?:из\s+)?(?:того|то),?\s+что\s+(?:ты\s+)?(?:знаешь|помнишь|запомнила?)(?:\s+обо\s+мне)?)?)[\s,:]*"
                    r"(?P<fact>(?:(?:этот\s+|мой\s+|один\s+)?(?:факт|запись)" + _E + r"[\s,:]*)?)(?P<rest>.*)$", re.I | re.S)
TAIL = re.compile(r"[\s,]*(?:(?:из|в)\s+(?:своей\s+|твоей\s+)?(?:памяти|головы)|пожалуйста|больше\s+не\s+(?:помни|вспоминай)|навсегда|совсем)[\s.!]*$", re.I)
ALL = re.compile(r"^(?:вс[её](?:[\s,]+что\s+(?:ты\s+)?(?:обо\s+мне\s+)?(?:знаешь|помнишь|запомнила?|я\s+(?:тебе\s+)?говорила?|рассказывала?)(?:\s+обо\s+мне)?|\s+обо\s+мне|\s+про\s+меня)?|меня|(?:всю\s+)?(?:свою\s+|мою\s+)?память|все\s+факты(?:\s+обо\s+мне)?)$", re.I)
# «забудь выключить», «забудь об этом», «забудь разговор / напоминание / слово» — не факт о человеке
NOT = re.compile(r"^(?:(?!(?:дочь|мать|смерть|кровать|память|речь|болезнь)(?![а-яё]))[а-яё]+(?:ть|ться|чь|сти)(?:\s|$)|(?:об?\s+|про\s+)?(?:этом|это|этого|него|нее|неё|них|всем|том|нем|нём|ней|вопрос|тему)[\s.!]*$|(?:наш\s+|этот\s+|весь\s+)?(?:разговор|диалог|чат|переписк|истори)|"
                 r"(?:напоминани|будильник|таймер|задач|дел[оа]?(?![а-яё])|заметк|список|файл|папк|письм|трат|расход|встреч|событи|песн|радио|музык|слов[оа]|фраз|команд|пароль|сообщени)|[«\"„“])", re.I)
SRC = re.compile(r"^(?:а\s+)?(?:откуда\s+(?:ты\s+|у\s+тебя\s+)?(?:это\s+)?(?:знаешь|помнишь|взял[а]?|узнал[а]?|известно|информация|такая\s+информация|сведения)|"
                 r"(?:когда|в\s+какой\s+день)\s+(?:это\s+)?я\s+(?:тебе\s+)?(?:это\s+|такое\s+|об?\s+этом\s+)?(?:говорил[а]?|сказал[а]?|рассказывал[а]?|рассказал[а]?|упоминал[а]?))" + _E + r"[\s,]*(?P<rest>.*?)[\s?.!]*$", re.I | re.S)
ABOUT = re.compile(r"^(?:что|про(?:\s+то,?\s+что)?|об?|о\s+том,?\s+что|насч[её]т)\s+", re.I)
THAT = re.compile(r"^(?:,\s*)?(?:о\s+том,?\s+|про\s+то,?\s+|то,?\s+)?(?:что|(?=(?:где|как|кем|когда|сколько|кто)\s+))\s*", re.I)


def parse(text):
    from lead import strip
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t or len(t) > 200:
        return None
    t = re.sub(r"^(?:(?:а|и|ну|так|давай|тогда|слушай|ладно)[\s,]+)+", "", strip(t).strip(), flags=re.I)
    if re.match(r"^не\s", t, re.I):
        return None
    m = SRC.match(t)
    if m:
        w = m.group("rest").strip(" ,.?!")
        return {"op": "source", "what": ABOUT.sub("", w).strip()}
    m = FORGET.match(t)
    if re.match(r"^(?:сотри|удали|очисти|забудь)\s+(?:всю\s+)?(?:свою\s+|мою\s+)?память[\s.!]*$", t, re.I):
        return {"op": "wipe"}
    if not m or t.endswith("?"):
        return None
    verb_mem = bool(m.group("mem").strip())
    rest = m.group("rest").strip()
    tail = TAIL.search(rest)
    while tail:
        verb_mem = verb_mem or "памят" in tail.group(0).lower() or "голов" in tail.group(0).lower()
        rest = rest[:tail.start()].strip()
        tail = TAIL.search(rest)
    rest = rest.strip(" ,.!")
    if not re.match(r"^(?:можешь\s+)?забы|^(?:можешь\s+)?забудь", t, re.I) and not verb_mem:
        return None                                        # «удали …», «убери …» без «из памяти» — это не про память
    rest = re.sub(r"^вс[её]\s+(?=(?:про|об?)\s+(?!меня|мне))", "", rest, flags=re.I)        # «забудь всё про маму»
    if ALL.match(rest) or (verb_mem and not rest and re.search(r"вс[её]", t, re.I)):
        return {"op": "wipe"}
    one = bool(THAT.match(rest))
    what = THAT.sub("", rest) if one else ABOUT.sub("", rest)
    if re.match(r"^я\s+(?:тебе\s+|это\s+|только\s+что\s+|сейчас\s+)*(?:сказал|говорил|написал|просил|рассказал|спросил)а?(?![а-яё])", what, re.I):
        return None                                        # «забудь, что я сказал» — о разговоре
    if not one and not verb_mem and not ABOUT.match(rest) and not re.match(r"^(?:мо[йяеёию]|мою|мои)(?![а-яё])", rest, re.I):
        return None                                        # «забудь, проехали», «забудь, не надо» — не про факт
    if not what or len(what) < 3 or (not verb_mem and not one and NOT.match(rest)) or NOT.match(what):
        return None
    return {"op": "forget", "what": what.strip(), "one": one}


STOP = set("""я ты мы вы он она они мне меня мной тебе мой моя мое мои моего моей моему мою моих моим моими наш наша наше наши в во на с со у к ко о об обо по за из от до для про и а но
что это этот эта эти то как где кем когда сколько кто уже еще очень был была было были есть нет не там тут бы же ли раньше теперь сейчас больше давно всегда год года лет зовут пользователь""".split())
SUF = ("ться", "тся", "ить", "ать", "ять", "еть", "ила", "ала", "яла", "или", "али", "яли", "ил", "ал", "ял", "иями", "ями", "ами", "ией", "иям", "ием", "иях", "ого", "его", "ому", "ему", "ыми", "ими", "ой", "ей", "ий", "ый",
       "ая", "яя", "ое", "ее", "ую", "юю", "ом", "ем", "ам", "ям", "ах", "ях", "ов", "ев", "ия", "ие", "ию", "ии", "ет", "ит", "ют", "ут", "ат", "ят", "а", "я", "о", "е", "у", "ю", "ы", "и", "ь", "й")
IRREG = {"мама": "мам", "мамы": "мам", "маме": "мам", "маму": "мам", "мамой": "мам", "мать": "мам", "матери": "мам", "дочь": "доч", "дочка": "доч", "дочки": "доч", "дочери": "доч", "дочку": "доч", "дочкой": "доч", "дочке": "доч", "дочерью": "доч", "отец": "пап", "отца": "пап", "отцу": "пап", "отцом": "пап", "отце": "пап", "папа": "пап", "папу": "пап", "папы": "пап", "папе": "пап", "папой": "пап",
         "профессия": "работа", "профессию": "работа", "профессии": "работа", "учусь": "уч", "учится": "уч", "училась": "уч", "учился": "уч", "пеку": "пек", "печет": "пек",
         "люблю": "люб", "любит": "люб", "ем": "ест", "ест": "ест", "адрес": "жив", "адреса": "жив", "адресе": "жив", "сын": "сын", "сыне": "сын", "сына": "сын", "живу": "жив", "живет": "жив", "пью": "пь", "пьет": "пь", "кот": "кот", "кота": "кот", "коте": "кот",
         "день": "дн", "дня": "дн", "дне": "дн", "дни": "дн", "рождении": "рожд", "рождения": "рожд", "развожусь": "развод", "разводится": "развод", "развод": "развод", "развода": "развод", "разводе": "развод",
         "учу": "уч", "учит": "уч", "учил": "уч", "учила": "уч", "учить": "уч", "еду": "ед", "едет": "ед", "ехать": "ед", "боюсь": "бо", "боится": "бо", "ненавижу": "ненавид", "ненавидит": "ненавид", "хожу": "ход", "ходит": "ход", "вожу": "вод", "водит": "вод",
         "курю": "кур", "курит": "кур", "сплю": "сп", "спит": "сп", "иду": "ид", "идет": "ид", "хочу": "хот", "хочет": "хот", "пишу": "пис", "пишет": "пис", "вижу": "вид", "видит": "вид", "езжу": "езд", "ездит": "езд", "ношу": "нос", "носит": "нос", "плачу": "плат", "платит": "плат", "сижу": "сид", "сидит": "сид",
         "жду": "жд", "ждет": "жд", "еда": "ед", "еды": "ед", "еде": "ед", "бегать": "бега", "бегал": "бега", "бегала": "бега", "развелся": "развод", "развелась": "развод"}


def stems(text):
    out = []
    for w in re.findall(r"[а-яa-z0-9]+", str(text or "").lower().replace("ё", "е")):
        if w in STOP or (len(w) < 2 and not w.isdigit()):
            continue
        s = IRREG.get(w, w)
        if s == w and len(w) > 5 and not w.endswith("ться"):
            w = s = re.sub(r"(?:ся|сь)$", "", w)               # «катаюсь» — «катается»
        if s == w and len(w) > 3:
            for suf in SUF:
                if w.endswith(suf) and len(w) - len(suf) >= 3:
                    s = w[:-len(suf)]
                    break
        out.append(s)
    return out


def _hit(a, b):
    """Одно слово в разных формах: основы равны или длинные и начинаются одинаково."""
    if a == b:
        return True
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return k >= 4 and k >= min(len(a), len(b)) and max(len(a), len(b)) - k <= 2


# о ком факт: «забудь, что я работаю врачом» — не «Жена работает врачом»; «мой адрес» — не мамин
KIN = {"мам": "мам", "мать": "мам", "матер": "мам", "пап": "пап", "отец": "пап", "отц": "пап", "жен": "жен", "супруг": "муж", "муж": "муж", "сын": "сын", "доч": "доч", "брат": "брат", "сест": "сест", "бабу": "баб", "деду": "дед",
       "внук": "внук", "внуч": "внук", "тет": "тет", "дяд": "дяд", "друг": "друг", "подру": "подр", "коллег": "колл", "начальн": "нач", "шеф": "нач", "сосед": "сос", "тещ": "тещ", "свекр": "свек", "ребен": "реб", "дет": "реб",
       "кошк": "кот", "кот": "кот", "собак": "соб", "пес": "соб", "щен": "соб"}
KIN_NO = re.compile(r"^(?:женск|матер[^и]|тетрад|котл|котел|мужск|братск|дружб|дружн|друго|другу[юя]|другие|котор|детал|детект|песн|песк|песо|материал|сестрорец)")


def kin(text):
    """Родные и близкие, о которых речь: «День рождения мамы» -> {"мам"}."""
    out = set()
    for w in re.findall(r"[а-я]+", str(text or "").lower().replace("ё", "е")):
        if not KIN_NO.match(w):
            out |= {v for k, v in KIN.items() if w.startswith(k)}
    return out


# О ком факт. «Забудь, что я живу в Туле» — не «Аня живёт в Туле», «мой телефон» — не «Телефон врача», «про маму» — не «Мама
# Сергея болеет». Одними именами не обойтись — правила: подлежащее («Рамиль живёт…», «Рамиль — врач»), чужое слово с большой буквы
# (кроме мест и улиц), владелец после слова просьбы («телефон врача»). Сомнение — показать и спросить, а не стереть.
NAMES = set("""азамат айгул айдар алевтин алекс александр ален алин алис алишер алл альберт альбин амин ан анастас анатол ангелин андр андрюш анн антон антонин арин арсен арт артур ахмед бор борис булат вадим вал валентин валер ван вар варвар вас васил вер вероник вик виктор вит витал владимир владислав вов всеволод вячеслав гал галин ген геннад георг герман глеб горд гош гузел даниил данил дар дарин даш денис джон диан дим динар дмитр евген егор екатерин елен елизавет есен жанн жен жор зарин захар зин зинаид злат зо иван игнат игор ил ильдар инн ир ирин ислам камил карим карин кат катерин кир кирилл клавд кол константин кост кристин ксен ксюш ларис лев лейл лен леонид лех леш ли лид лиз лук люб любов люд людмил ма магомед макс максим мар марат маргарит марин марк марф марьян матв маш мил милан мирон мит михаил миш мурат над надежд наст натал натах наташ нелл никит никол нин оксан ол олег ольг павел паш пелаг пет петр платон полин прохор равил раис рамил рафаэл регин ренат римм ринат рит родион роз ром роман руслан рустам сабин савел сан саш свет светлан семен серг серег сереж слав снежан сон соф станислав стас степан тагир тамар тан татьян тимоф тимур тол том тон ульян фаин фарид федор филипп шур эдуард эльвир эльдар эмил эмм юл юлиан юр ян ярослав""".split())
MALE = set("""азамат айдар александр алексей алишер альберт анатолий андрей антон арсений артем артур ахмед борис булат вадим валентин валерий василий виктор виталий владимир владислав всеволод вячеслав геннадий георгий герман глеб гордей даниил денис дмитрий евгений егор захар иван игнат игорь ильдар карим кирилл константин лев леонид магомед максим марат марк матвей мирон михаил мурат николай олег павел петр платон прохор равиль рамиль рафаэль ренат ринат родион роман руслан рустам савелий семен сергей станислав степан тагир тимофей тимур фарид федор филипп эдуард эльдар эмиль юрий ярослав""".split())
KIN_NOM = set("мама папа мать отец жена муж сын дочь дочка брат сестра бабушка дедушка друг подруга тетя дядя коллега сосед соседка начальник начальница племянник племянница внук внучка теща свекровь кот кошка собака пес щенок".split())
KIN_F = set("мама мать жена дочь дочка сестра бабушка подруга тетя соседка начальница племянница внучка теща свекровь".split())
STREET = set("дом д кв квартира корпус корп улица улице улицу улицы ул проспект проспекте пр переулок переулке пер шоссе площадь площади набережная набережной бульвар бульваре город городе г поселок поселке деревня деревне село селе станция станции метро район районе область области".split())
PLACE = set("без над перед между при вокруг в во на из под около возле до через за по к от со с у о об про для".split())
HEAD = set("имя зовут фамилия отчество ник".split())
OWN = set("профессия работа возраст рост вес имя фамилия отчество адрес телефон хобби город цвет размер пароль язык страна вера знак любимое любимый любимая бюджет цель мечта диагноз аллергия".split())
PART = set("не уже тоже очень часто редко больше сейчас теперь раньше всегда иногда обычно почти".split())
MONTH = set("января февраля марта апреля мая июня июля августа сентября октября ноября декабря года лет".split())
_CUT = re.compile(r"(?:ем|ом|ой|ей|а|я|у|ю|ы|и|е|й|ь)$")
_VERB3 = re.compile(r"(?:ет|ит|ат|ят|ут|ют)(?:ся)?$")
_WAS = re.compile(r"[аеиоуыя]л[аои]?(?:ся|сь)?$")
_GEN = re.compile(r"(?:а|я|ы|и|ов|ев|ей|ого|его|ой|их|ых)$")
_CAP = re.compile(r"^[А-ЯЁ][а-яё]")


def _key(w):
    w = w.lower().replace("ё", "е")
    while len(w) > 2 and _CUT.search(w) and len(_CUT.sub("", w)) >= 2:
        w = _CUT.sub("", w)
    return w


def _tok(text):
    """-> [(слово как есть, строчными, знаки перед ним)]."""
    return [(m.group(2), m.group(2).lower().replace("ё", "е"), re.sub(r"[\s«\"„]+", "", m.group(1)))
            for m in re.finditer(r"([^А-Яа-яЁёA-Za-z0-9]*)([А-Яа-яЁё]+|[A-Za-z0-9]+)", str(text or ""))]


def _verb(w):
    return len(w) > 3 and bool(_VERB3.search(w) or _WAS.search(w))


def _nom(w):
    """Имя в именительном: «Аня», «Сергей», но не «Ани», «Сергея», «Ивана» (это «мама Сергея» — другой человек)."""
    return w[-1:] not in "ыиуюео" and not (w[-1:] in "ая" and any(w[:-1] + e in MALE for e in ("", "й", "ь")))


def persons(text):
    """Кого назвали по имени в просьбе -> основы имён."""
    return {_key(w) for w, lw, _ in _tok(text) if lw not in STOP and not kin(w) and _key(w) in NAMES and _CAP.match(w)}


def named(fact):
    """Чужие имена в факте -> основы: имя из списка, слово с большой буквы посреди фразы, подлежащее в начале."""
    t, out, street, run = _tok(fact), set(), False, False
    for i, (w, lw, sep) in enumerate(t):
        if lw in STREET:
            street = True
            continue
        if not _CAP.match(w):
            street = street and lw.isdigit()
            continue
        prev = t[i - 1][1] if i and "." not in sep else ""
        if street or kin(w) or prev in HEAD or lw in PART:
            continue
        known = _key(w) in NAMES
        if prev:
            if known:
                ok = not (prev == "из" or prev in ("в", "во", "на") and lw.endswith("е"))
            else:
                run = prev in PLACE and prev not in ("у", "с", "со", "к", "от", "для") or run and bool(_CAP.match(t[i - 1][0])) and not sep     # «в Нижнем Новгороде»
                ok = not run
        else:
            rest = [x for x in t[i + 1:i + 4]]
            while rest and rest[0][1] in PART:
                rest.pop(0)
            nx = rest[0][1] if rest else ""
            v3, was = len(nx) > 3 and bool(_VERB3.search(nx)), len(nx) > 3 and bool(_WAS.search(nx))
            dash = bool(rest and re.search(r"^[—–-]$", rest[0][2]))
            ok = known or lw not in OWN and not lw.endswith("о") and (v3 or was and not _verb(lw) or dash and not _verb(lw))
        if ok:
            out.add(_key(w))
    return out


def _after_kin(fact, ks=None):
    """«Дочь Аня ходит…», «Жену зовут Марина» -> {"ан"}: имя того родного, о ком просят (ks; None — любого)."""
    t, out = _tok(fact), {}
    for i, (w, lw, _) in enumerate(t[:-1]):
        k = kin(w)
        j = i + 2 if t[i + 1][1] == "зовут" else i + 1
        z = j == i + 2
        if k and j < len(t) and (ks is None or k & ks) and (z or lw in KIN_NOM) and _nom(t[j][1]) and _CAP.match(t[j][0]) \
                and (z or k <= {"кот", "соб"} or _key(t[j][0]) in NAMES and (t[j][1][-1:] in "ая" or t[j][1] in MALE) and (lw not in KIN_F or t[j][1][-1:] in "ая")):
            out[_key(t[j][0])] = k
    return out


def _owner(fact, said):
    """После слова просьбы стоит чей-то ещё: «Телефон врача», «Мама жены», «День рождения Василия»."""
    t, own = _tok(fact), _after_kin(fact)
    for i, (w, lw, _) in enumerate(t[:-1]):
        nw, n, sep = t[i + 1]
        if (not i or t[i - 1][1] != "у") and said(w) and not _verb(lw) and not sep and re.match(r"[а-я]{3}", n) and _GEN.search(n) and not said(nw) and not _verb(n) \
                and n not in PLACE | PART | MONTH | STREET and _key(nw) not in own and not (lw in HEAD and _nom(n)):
            return True
    return False


def _other(what, fact, said, one, mine):
    """Факт о другом? «Поссорился с братом Сергеем» — не «Сергей мой брат»; «меня зовут Миша» — не «Миша любит рыбалку»."""
    asked, who = persons(what), kin(what)
    words, own, here = {_key(w) for w, _, _ in _tok(what)}, _after_kin(fact, who), named(fact)
    t = _tok(fact)
    if len(t) > 1 and re.search(r"^[—–:-]$", t[1][2]) and said(t[0][0]) and t[0][1] not in KIN_NOM:
        here = set()                                       # «Машина — Лада Веста»: после тире — ответ, а не хозяин
    if here - words - set(own):
        return True
    if asked - {_key(w) for w, _, _ in _tok(fact) if _CAP.match(w)}:
        return True                                        # «забудь про Рому» — не «Любит ром»
    extra = kin(fact) - who
    for k, ks in _after_kin(fact).items():
        if k in asked:
            extra -= ks                                    # «Дочь Аня…», а просят про Аню
    if t and _key(t[0][0]) in asked and _nom(t[0][1]):
        extra = set()                                      # «Аня — моя коллега»: родство — о ней самой
    if (who and not who <= kin(fact)) or extra:
        return True
    if (one or mine or who or asked) and _owner(fact, said):
        return True
    if one and re.search(r"(?<![а-яё])зовут(?![а-яё])", what, re.I) and not re.search(r"(?<![а-яё])(?:зовут|имя)(?![а-яё])", fact, re.I):
        return True
    first = (_tok(fact) or [("", "", "")])[0][0]
    return bool(one and (asked or who) and _verb(first.lower()) and stems(first) and not said(first))


_ADJ = re.compile(r"(?:ый|ий|ой|ая|яя|ое|ее|ую|юю|ом|ем|ых|их|ым|им|ей|ого|его|ому|ему)$")
_INS = re.compile(r"(?:ом|ем|ой|ей|ью|ами|ями)$")
_OBL = re.compile(r"(?:[аеиоуыюя]|ом|ем|ой|ей|ах|ях|ым|им|ам|ям)$")
COPULA = {"работает", "является", "служит", "есть", "зовут"}
FREE = {"в", "во", "на", "из", "с", "со", "по", "без", "под", "около", "до"}     # место, время, признак; «у», «для», «к», «от», «за» — чей-то или другой смысл


def _plain(what, fact, said, one, mine):
    """Факт целиком сводится к сказанному — можно стереть сразу. Правило — что можно, а не чего нельзя: факт начинается со слова
    просьбы (или это её «адрес», «профессия»), а сверх сказанного — только число, дата, улица, «в Минске», «без сахара», признак."""
    t = [x for x in _tok(fact) if x[1] != "не"]
    while len(t) > 1 and t[0][1] in PART:
        t = t[1:]
    who, asked = kin(what), persons(what)
    if not t:
        return False
    if re.search(r"(?<![а-яё])(?:зовут|имя)(?![а-яё])", what, re.I) and not who:
        return t[0][1] == "имя" and 2 <= len(t) <= 4 and all(_CAP.match(x[0]) for x in t[1:])      # «Имя: Михаил»; не «Имя тестя Андрей»
    own, at = _after_kin(fact), t[0][1] == "у"
    if at:
        if not (len(t) > 1 and (who or asked) and said(t[1][0])):
            return False                                   # «У тестя аллергия» — о ком-то; «У сына астма» — о нём и просят
        t = t[1:]
    elif t[0][1] in OWN and len(t) > 1 and re.match(r"^[—–:-]$", t[1][2]) and not who and not said(t[0][0]):
        t = [(t[1][0], t[1][1], "")] + t[2:]               # «Профессия — врач»: «забудь, что я врач»
    first, second = t[0], t[1][1] if len(t) > 1 else ""
    if any(x[1] in ("у", "их", "ее", "его") for x in t[1:]):
        return False                                       # «Болит голова у тестя», «Мама их болеет»
    if re.search(r"адрес", what, re.I) and _verb(first[1]) and not (len(t) > 2 and second in ("в", "во", "на") and (_CAP.match(t[2][0]) or t[2][1] in STREET)):
        return False                                       # «Живёт на пенсию» — не адрес
    if (who or asked) and not one:                         # о самом человеке — всё, что он делает или кто он
        head = said(first[0]) or _key(t[1][0] if len(t) > 1 else "") in own and (asked and _key(t[1][0]) in asked)
        rest = [x for x in t[1:] if _key(x[0]) not in own and x[1] != "зовут"]
        return bool(head) and (not rest or at or _verb(rest[0][1]) or bool(re.search(r"[—–-]", rest[0][2])))
    topic = not one and not mine and len(first[1]) > 3 and bool(_VERB3.search(first[1]))     # «Планирует отпуск» — «про отпуск»
    if not (said(first[0]) or topic or asked and _key(t[1][0] if len(t) > 1 else "") in own):
        return False
    verb, left, street, raw = _verb(first[1]), 0, False, {x[1] for x in _tok(what)}
    for i in range(1, len(t)):
        (w, lw, sep), (pw, plw, _) = t[i], t[i - 1]
        nx = t[i + 1] if i + 1 < len(t) else None
        if lw in STREET:
            left, street = 0, True
        elif said(w) or lw in raw or lw.isdigit() or lw in MONTH or lw in PART or street and _CAP.match(w) or plw.isdigit() and len(lw) <= 3:
            left = 0
        elif _key(w) in own or lw in COPULA and (one and i < len(t) - 1 or lw == "зовут"):
            pass
        elif lw in FREE and (verb or topic or lw == "на" or lw in ("в", "во") and nx and (nx[1].isdigit() or nx[1] in MONTH)):
            left = 2
        elif left == 2 and plw in FREE and not re.search(r"[^,]", sep):
            left = 1 if _ADJ.search(lw) else 0             # «в Минске»; «в крупной компании»
        elif left == 1 and not sep and _OBL.search(lw) and not _verb(lw):
            left = 0
        elif not sep and nx and not nx[2] and _ADJ.search(lw) and said(nx[0]):
            pass                                           # «Пьёт крепкий кофе»
        elif i == 1 and verb and not sep and _INS.search(lw) and len(stems(what)) == 1:
            pass                                           # «Работает бухгалтером» — «где я работаю»
        else:
            return False                                   # лишнее слово: «Джаз любит тесть», «Телефон: сантехник», «Любит джаз и блюз»
        if lw not in STREET and not (street and (_CAP.match(w) or lw.isdigit())):
            street = False
    return True


def _not(text):
    return len(re.findall(r"(?<![а-яё])не(?:т)?(?![а-яё])", str(text or "").lower())) % 2


def pick(what, facts, one, look=False):
    """facts — тексты фактов. Стереть сразу можно только один факт, где есть КАЖДОЕ слово просьбы, та же «не», тот же человек и ничего
    лишнего (_other, _plain). Похоже, но не то, или таких несколько — отрицательные номера: показать и спросить. look — только
    посмотреть («откуда ты знаешь…»): лишнее в факте не мешает. -> [i] | [-1-i…] | []."""
    q = list(dict.fromkeys(stems(what)))
    if not q:
        return []
    mine = bool(re.search(r"(?<![а-яё])(?:я|мне|меня|мной|мо[йяеёию]|мою|мои|моего|моей|моем|моём|моих)(?![а-яё])", what, re.I))
    no, keys = _not(what), {}                              # основа слова просьбы -> основа имени
    for w, _, _ in _tok(what):
        for a in stems(w):
            keys.setdefault(a, _key(w))
    full, near, unsure = [], [], []

    def said(w):                                           # слово факта есть в просьбе; имя — в любом падеже («про Аню» — «Аня»)
        return any(_hit(a, b) for a in q for b in stems(w)) or bool(_CAP.match(w) and _key(w) in NAMES and _key(w) in keys.values())
    for i, f in enumerate(facts):
        f = re.sub(r"^(?:меня\s+)?зовут\s+", "Имя: ", f, flags=re.I)      # «забудь моё имя» — «Зовут Михаил»
        fs, caps = stems(f), {_key(w) for w, _, _ in _tok(f) if _CAP.match(w)}
        miss = [a for a in q if not any(_hit(a, b) for b in fs) and not (keys.get(a) in NAMES and keys[a] in caps)]
        n = len(q) - len(miss)
        nums = {x for x in q if x.isdigit()} <= set(fs)
        x = (-abs(len(fs) - len(q)), i)
        if n == len(q) and nums and (not one or _not(f) == no) and not (kin(f) and (mine or one) and not kin(what) and not persons(what)) \
                and not _other(what, f, said, one, mine):
            (full if look or _plain(what, f, said, one, mine) else unsure).append(x)
        elif n * 5 >= len(q) * 3 and (n >= 2 or len(q) == 1):
            near.append(x)
    order = lambda x: (-x[0], x[1])                         # noqa: E731
    full.sort(key=order)
    if full and look and (len(full) == 1 or full[0][0] != full[1][0]) or len(full) == 1 and not unsure:
        return [full[0][1]]
    return [-1 - i for _, i in sorted(full + unsure or near, key=order)[:5]]


_YESW = {"да", "ага", "угу", "верно", "именно", "точно", "конечно", "давай"}
_IT = {"его", "ее", "это", "эту", "этот", "запись", "файл", "пожалуйста"}
_WHICH = re.compile(r"^(?:перв(?:ый|ая|ую|ое|ой|ого)|1|один|одну|втор(?:ой|ая|ую|ое|ого)|2|два|трет(?:ий|ья|ью|ье|ьего|ьей)|3|три|четверт(?:ый|ая|ую|ое|ой|ого)|4|четыре|пят(?:ый|ая|ую|ое|ой|ого)|5|пять|последн(?:яя|юю|ий|ее|его|ей))$")
_ALLOF = {"все", "обе", "оба"}
FORGET_V = ("забудь", "сотри", "удали", "убери", "забывай", "стирай", "удаляй")
_FILLER = {"да", "ага", "и", "номер", "запись", "записи", "факт", "вариант", "файл", "пожалуйста", "давай", "их", "сразу", "обои"}


def choice(text, n, verbs=FORGET_V):
    """Ответ на «Какую забыть?» (n похожих): «да», «вторую», «номер 3», «первую и вторую», «все» -> [номера с нуля] или [].
    verbs — какие глаголы здесь уместны («забудь вторую»; у файлов — «открой второй»): с чужим («покажи вторую») — не ответ."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    ws = re.findall(r"[а-я]+|\d+", t.lower().replace("ё", "е"))
    if not ws or len(ws) > 8 or "?" in t or re.search(r"[a-z]", t, re.I):
        return []
    if n == 1 and ws[0] in _YESW | set(verbs) and all(w in _YESW | _IT | set(verbs) for w in ws):
        return [0]
    out = []
    for w in ws:
        if w in _ALLOF:
            out += range(n)
        elif _WHICH.match(w):
            i = n - 1 if w.startswith("последн") else next((k for k, v in enumerate((("перв", "1", "один", "одну"), ("втор", "2", "два"), ("трет", "3", "три"), ("четверт", "4", "четыре"), ("пят", "5", "пять")))
                                                           if w in v or w.startswith(v[0])), -1)
            if not 0 <= i < n:
                return []
            out.append(i)
        elif w not in _FILLER and w not in verbs:
            return []
    return sorted(set(out))


UNDO = re.compile(r"^(?:(?:ой|нет|стой|ошибся|ошиблась|не\s+то|не\s+надо)[\s,.!]+)*(?:undo|верни|верните|отмени|отмена|восстанови)(?:[\s,]+(?:обратно|назад|все|всё|это|её|ее|его|запись|факт|как\s+было|пожалуйста))*[\s.!]*$", re.I)


def undo(text):
    """«Верни», «Лира, отмена, верни всё» — вернуть только что забытое."""
    from lead import strip
    return bool(UNDO.match(strip(re.sub(r"\s+", " ", str(text or "")).strip()).strip()))


def pick_said(answer, facts):
    """«Откуда ты это знаешь?» — о каком факте шла речь в последнем ответе: больше всего его слов прозвучало. -> [i] или []."""
    a = stems(str(answer or "")[:1200])
    best, top = [], 0
    for i, f in enumerate(facts):
        fs = list(dict.fromkeys(stems(f)))
        n = sum(any(_hit(x, y) for y in a) for x in fs)
        c = n / len(fs) if fs else 0
        if c >= 0.6 and (c, n) > (top, best[1] if best else 0):
            best, top = [i, n], c
    return best[:1]
