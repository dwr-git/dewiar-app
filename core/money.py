"""Личные деньги голосом: «купил кофе за 8 рублей», «получил зарплату 3000», «сколько я потратил за неделю?».

Разбор фраз без модели: parse() -> запись/отмена/вопрос; суммы словами или цифрами («восемь пятьдесят», «полторы
тысячи», «3к», «1 200,50»), категория — по ключевым словам (EXPENSE_CATS, INCOME_CATS).
Money хранит записи в money.json рядом с настройками — это единственный источник правды; «Финансы/ГГГГ-ММ.md» в папке
ассистента (для человека и Obsidian) только перезаписывается из него. Записи синхронизируются с телефоном (upsert по id,
on_change будит синхронизацию — см. engine.py), поэтому id и поля записи менять согласованно с обеими сторонами."""
import datetime as dt
import json
import logging
import re
import threading
import time
import uuid
from pathlib import Path

CURRENCIES = {"BYN": ("руб.", r"бел(?:орусск\w*)?\s*руб\w*|byn|br"), "RUB": ("₽", r"российск\w*\s*руб\w*|rub|₽"),
              # «условных единиц» — доллары (владелец 11.12); «у.е.» — только сразу после числа (UE ниже)
              "USD": ("$", r"доллар\w*|бакс\w*|usd|\$|условн\w*\s+единиц\w*"), "EUR": ("€", r"евро(?![а-яё])|eur|€"), "PLN": ("zł", r"злот\w*|pln"),
              "CNY": ("¥", r"юан\w*|cny"),
              # 30.10 (№422, пользователь из Украины: «валюту на ПК не переопределяет и нет возможности самому выбрать»)
              "UAH": ("₴", r"гривн\w*|гривен\w*|грн|uah|₴"), "KZT": ("₸", r"тенге|kzt|₸"), "UZS": ("сум", r"узбекск\w*\s*сум\w*|uzs"),
              "KGS": ("сом", r"киргизск\w*\s*сом\w*|кыргызск\w*\s*сом\w*|kgs"), "AMD": ("֏", r"драм\w*|amd|֏"),
              "GEL": ("₾", r"лари\b|gel|₾"), "AZN": ("₼", r"манат\w*|azn|₼"), "MDL": ("лей", r"молдавск\w*\s*ле\w*|mdl"),
              "GBP": ("£", r"фунт\w*\s*стерлинг\w*|фунт\w*|gbp|£"), "ILS": ("₪", r"шекел\w*|ils|₪"), "CZK": ("Kč", r"чешск\w*\s*крон\w*|czk"),
              "TRY": ("₺", r"турецк\w*\s*лир\w*|₺")}       # просто «лира» — имя помощницы, не валюта
_EURO = "DE FR IT ES PT NL BE AT FI IE GR SK SI EE LV LT LU MT CY HR".split()
COUNTRY_CUR = dict({"BY": "BYN", "RU": "RUB", "UA": "UAH", "KZ": "KZT", "UZ": "UZS", "KG": "KGS", "AM": "AMD", "GE": "GEL",
                    "AZ": "AZN", "MD": "MDL", "PL": "PLN", "US": "USD", "GB": "GBP", "IL": "ILS", "CZ": "CZK", "TR": "TRY",
                    "CN": "CNY"}, **{c: "EUR" for c in _EURO})
# часовой пояс → страна (последняя догадка: регион системы надёжнее)
_TZ_COUNTRY = (("Minsk", "BY"), ("Kiev", "UA"), ("Kyiv", "UA"), ("Zaporozh", "UA"), ("Uzhgorod", "UA"), ("Almaty", "KZ"),
               ("Astana", "KZ"), ("Qostanay", "KZ"), ("Aqtau", "KZ"), ("Aqtobe", "KZ"), ("Atyrau", "KZ"), ("Oral", "KZ"),
               ("Qyzylorda", "KZ"), ("Tashkent", "UZ"), ("Samarkand", "UZ"), ("Bishkek", "KG"), ("Yerevan", "AM"),
               ("Tbilisi", "GE"), ("Baku", "AZ"), ("Chisinau", "MD"), ("Warsaw", "PL"),
               # владелец 13.12: Mac с поясом Израиля и русским языком считался Россией (язык — не страна)
               ("Jerusalem", "IL"), ("Tel_Aviv", "IL"), ("Israel Standard Time", "IL"), ("Prague", "CZ"), ("Istanbul", "TR"),
               ("London", "GB"), ("Shanghai", "CN"),
               # Windows: имя пояса из реестра
               ("Belarus Standard Time", "BY"), ("Russian Standard Time", "RU"), ("Russia Time Zone", "RU"),
               ("Ekaterinburg Standard", "RU"), ("Volgograd Standard", "RU"), ("Kaliningrad Standard", "RU"),
               ("Caucasus Standard Time", "AM"), ("Georgian Standard Time", "GE"), ("Azerbaijan Standard Time", "AZ"))


def _country_of_locale(name):
    """«uk_UA.UTF-8», «ru-BY», «Ukrainian_Ukraine» → «UA» | ""."""
    import re as _re
    n = str(name or "")
    m = _re.search(r"[_-]([A-Z]{2})(?:[.@]|$)", n)
    if m:
        return m.group(1)
    for word, cc in (("Ukrain", "UA"), ("Belarus", "BY"), ("Kazakh", "KZ"), ("Russia", "RU")):
        if word in n.split("_")[-1]:
            return cc
    return ""


def region_country():
    """Страна из настроек системы: Windows — «Регион» (GetUserDefaultGeoName), иначе язык и формат (uk-UA);
    Linux — LC_MONETARY/LC_ALL/LANG; потом часовой пояс. DEWIAR_REGION — подменить (проверки). -> «UA» | ""."""
    import os, sys
    env = os.environ.get("DEWIAR_REGION")
    if env is not None:
        return env.strip().upper()[:2]
    if sys.platform == "win32":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            buf = ctypes.create_unicode_buffer(16)
            if getattr(k, "GetUserDefaultGeoName", None) and k.GetUserDefaultGeoName(buf, 16) and buf.value.isalpha() and len(buf.value) == 2:
                return buf.value.upper()
            buf = ctypes.create_unicode_buffer(85)
            if k.GetUserDefaultLocaleName(buf, 85):
                cc = _country_of_locale(buf.value)
                if cc:
                    return cc
        except Exception:  # noqa: BLE001
            pass
    tz = ""
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation") as key:
                tz = str(winreg.QueryValueEx(key, "TimeZoneKeyName")[0])
        elif Path("/etc/timezone").exists():
            tz = Path("/etc/timezone").read_text().strip()
        else:
            tz = os.path.realpath("/etc/localtime")
    except Exception:  # noqa: BLE001
        tz = ""
    tz = tz or os.environ.get("TZ", "")
    for part, cc in _TZ_COUNTRY:
        if part in tz:
            return cc
    if sys.platform != "win32":
        for var in ("LC_ALL", "LC_MONETARY", "LANG"):
            cc = _country_of_locale(os.environ.get(var, ""))
            if cc and cc != "US":                         # en_US.UTF-8 — чаще просто язык по умолчанию, не страна
                return cc
    return ""


def region_currency(default="RUB"):
    """Валюта страны из настроек системы (region_country), не узнали — default."""
    return COUNTRY_CUR.get(region_country(), default)
RUB_WORD = r"руб\w*|р\b"              # просто «рубли» не задают валюту: берётся валюта по умолчанию (настройки или пояс)

EXPENSE_CATS = [
    # №1257 (02.12): «купил трубочку с кремом» — модель записала в «Красоту»: сладкое и выпечка — тоже еда
    ("Продукты", r"продукт|магазин|(?<![а-яё])ед[ау](?![а-яё])|хлеб|молок|овощ|фрукт|мяс|рыб|сыр|яйц|гипермаркет|евроопт|соседи|гиппо|корзин|"
                 r"трубочк|пирожн|пирож|торт|эклер|булоч|булк|выпечк|конфет|шоколад|сладост|сладк|подушечк|мороженое|печень|вафл|круассан|пончик|"
                 r"йогурт|творог|кефир|колбас|сосиск|макарон|круп|сок\b|вод[уы] питьев|чипс|минералк"),
    ("Кафе и рестораны", r"кофе|кафе|ресторан|столов(?:ая|ой|ую|ку)|обед|ужин|завтрак|покушал|перекус|пицц|суши|бургер|шаурм|доставк\w* еды|бар\b|пиво"),
    ("Транспорт", r"такси|бензин|топлив|заправк|проезд|автобус|метро|маршрутк|парковк|поезд|билет на поезд|самолет|авиа|машин|шиномонтаж|ремонт машин"),
    ("Дом и связь", r"коммуналк|квартир|аренд|интернет|связ|телефон|мобильн|электричеств|газ\b|вод[аеу]\b|свет\b|жкх|ремонт"),
    ("Здоровье", r"аптек|лекарств|врач|клиник|анализ|стоматолог|зуб|таблетк|витамин"),
    ("Одежда", r"одежд|обув|куртк|джинс|кроссовк|футболк|плать|рубашк"),
    ("Развлечения", r"кино|концерт|театр|подписк|игр[ауы]|netflix|spotify|музе|боулинг|отдых|отпуск|путешеств|отел"),
    ("Подарки", r"подар|цвет[ыо]|букет"),
    ("Техника", r"телефон новый|смартфон|ноутбук|компьютер|наушник|техник|гаджет|(?<![а-яё])устройств(?:о|а|ом)(?![а-яё])|xiaomi|сяоми|самсунг|samsung|видеокарт|монитор|телевизор|холодильник|пылесос|стиральн|микроволнов"),
    ("Учёба", r"курс[ыа]?\b|книг|учеб|обучен|репетитор|школ"),
    ("Красота и спорт", r"спортзал|фитнес|абонемент|парикмахер|стрижк|салон|маникюр|бассейн"),
    ("Дети", r"детск|ребенк|ребёнк|садик|игрушк|памперс"),
    ("Животные", r"корм|ветеринар|кошк|кот[ау]?\b|собак"),
]
INCOME_CATS = [("Зарплата", r"зарплат|зп\b|оклад|получк"), ("Аванс", r"аванс"), ("Премия", r"преми|бонус"),
               ("Подработка", r"фриланс|подработк|проект|заказ|халтур"), ("Подарок", r"подарил|подарок|подарили"),
               ("Возврат", r"вернул|возврат|кэшбэк|кешбек|cashback"), ("Проценты", r"процент|дивиденд|вклад"),
               ("Клиенты", r"клиент\w*:|оплатил\w* сч[её]т|по сделке")]                # оплата сделки («Клиенты» → «Сделки»)

UNITS = {"ноль": 0, "один": 1, "одна": 1, "одну": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6,
         "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,
         "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18,
         "девятнадцать": 19, "двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50, "шестьдесят": 60,
         "семьдесят": 70, "восемьдесят": 80, "девяносто": 90, "сто": 100, "двести": 200, "триста": 300,
         "четыреста": 400, "пятьсот": 500, "шестьсот": 600, "семьсот": 700, "восемьсот": 800, "девятьсот": 900}
SCALES = {"тысяча": 1000, "тысячи": 1000, "тысяч": 1000, "тыс": 1000, "тыщ": 1000, "тыщи": 1000, "тысячу": 1000,
          "миллион": 1_000_000, "миллиона": 1_000_000, "миллионов": 1_000_000, "млн": 1_000_000}

EXP_RX = re.compile(r"^(?:(?:а|и|ну|так|запиши|слушай)\s+)*(?:я\s+)?(?:сегодня\s+|вчера\s+)?"
                    r"(?P<verb>купил[аи]?|покупк[аи]|потратил[аи]?|потраченн\w*|трата|траты|трату|расход|заплатил[аи]?|оплатил[аи]?|"
                    r"отдал[аи]?|скинул[аи]?\s+на|задонатил|спустил[аи]?)\b(?P<rest>.*)$")
INC_RX = re.compile(r"^(?:(?:а|и|ну|так|запиши|слушай)\s+)*(?:мне\s+|я\s+)?(?:сегодня\s+|вчера\s+)?"
                    r"(?P<verb>получил[аи]?|пришл[аои]|пришел|пришёл|заработал[аи]?|доход|начислил[аи]|перевели\s+мне|"
                    r"мне\s+перевели|вернули|поступил[аои]?|поступлени[ея]|выплатил[аи]|дали|подарили)\b(?P<rest>.*)$")
UNDO_RX = re.compile(r"^(?:отмени|удали|убери|сотри)\s+(?:последн\w+\s+)?(?:трату|расход|покупку|запись\s+о\s+(?:трате|"
                     r"расходе|доходе)|доход|операцию|запись\s+в\s+расходах)$")
CONVO_RX = re.compile(r"\bменял|\bменяли|\bпоменял|сколько\s+раз|\bговорил|\bобсуждал|\bостановил|\bзакладыва|\bзаложил|\bпланир")
QUERY_RX = re.compile(r"(?:сколько|какие|покажи|какой|что\s+с|каков|мои|расскажи\s+про)\b.*\b(?:потратил\w*|трат\w*|расход\w*|"
                      r"доход\w*|заработал\w*|получил(?:а|и)?\b|деньг\w*|бюджет\w*|баланс\w*|финанс\w*|ушло)")   # «получилось» — не деньги (№854)


def _thousands(t):
    """№405 / экзамен ПК 0.81.1: «2.000 руб» — две тысячи (точка — разделитель тысяч), а не 2,00."""
    return re.sub(r"(?<![\d.,])(\d{1,3})((?:\.\d{3})+)(?![\d.,])", lambda m: m.group(1) + m.group(2).replace(".", ""), t or "")


def words_to_number(text):
    """Первое число в тексте -> (число, (начало, конец)) или (None, None).

    «полторы тысячи двести» → 1700, «восемь пятьдесят» → 8.5 (рубли и копейки), «сто двадцать рублей пятьдесят
    копеек» → 120.5, «3к» → 3000, «1 200,50» → 1200.5. Цифры важнее слов. Для числа словами позиция — только начало
    первого слова (начало и конец совпадают)."""
    t = (text or "").lower().replace("ё", "е")
    t = _thousands(t)
    m = re.search(r"(\d[\d\s]*(?:[.,]\d{1,2})?)\s*(к(?![а-яё])|k(?![a-z])|тыс\w*|тыщ\w*|млн|миллион\w*)?(?![\d])", t)   # «2 кофе» — не 2000
    if m:
        n = float(re.sub(r"\s", "", m.group(1)).replace(",", "."))
        if m.group(2):
            n *= 1_000_000 if m.group(2).startswith(("млн", "миллион")) else 1000
        return n, m.span()
    words = re.findall(r"[а-я]+", t)
    total, cur, used = 0, 0, []
    frac = None
    i = 0
    while i < len(words):
        w = words[i]
        if w in ("полторы", "полтора"):
            cur += 1.5
            used.append(w)
        elif w in UNITS:
            if cur and UNITS[w] < 100 and cur % 100 == 0 or cur >= 20 and cur % 10 == 0 and UNITS[w] < 10:
                cur += UNITS[w]
            elif cur and total == 0 and not used[-1:] == ["и"] and UNITS[w] < 100 and len(used) >= 1 and cur < 1000:
                frac = UNITS[w]                       # «восемь пятьдесят» — 8,50: второе число до ста — копейки
                if i + 1 < len(words) and words[i + 1] in UNITS and UNITS[words[i + 1]] < 10 and frac >= 20:
                    frac += UNITS[words[i + 1]]
                    i += 1
                used.append(w)
                break
            else:
                cur += UNITS[w]
            used.append(w)
        elif w in SCALES:
            total += (cur or 1) * SCALES[w]
            cur = 0
            used.append(w)
        elif used and w in ("рублей", "рубля", "рубль", "долларов", "доллара", "евро"):
            j = i + 1
            kop = 0
            while j < len(words) and words[j] in UNITS and UNITS[words[j]] < 100:
                kop += UNITS[words[j]]
                j += 1
            if kop and j < len(words) and words[j].startswith(("копе", "цент")):
                frac = kop
            break
        elif used:
            break
        i += 1
    if not used:
        return None, None
    n = total + cur
    if frac is not None:
        n += frac / 100
    first = re.search(r"\b" + re.escape(used[0]) + r"\b", t)
    return n, ((first.start() if first else 0), (first.start() if first else 0))


NUM_START = r"(?:\d|" + "|".join(list(UNITS) + ["полторы", "полтора", "тысячу"]) + r")"
# «20 у.е.», «20уе», «20 у. е.» — доллары (владелец 11.12: записывалось в рублях). Только сразу после числа: «у Е. Петровой»,
# «у е-маркета» — не валюта (ревью 1.1.73)
UE = r"у\.?\s?е\.?(?![а-яё])"                # в CUR_ANY оно всегда после числа (\d…\s*) — без границы слова
UE_NUM = r"\d\s*" + UE                       # само по себе — только сразу после цифры
CUR_ANY = RUB_WORD + "|" + "|".join(rx for _, rx in CURRENCIES.values()) + "|" + UE      # после числа
CUR_IN = RUB_WORD + "|" + "|".join(rx for _, rx in CURRENCIES.values()) + "|" + UE_NUM   # «в тексте названа валюта»


def amount_of(rest):
    """Сумма во фразе: число после последнего «за/на/всего/по», иначе число с валютой, иначе первое число.
    «купил 2 билета за 30» → 30."""
    rest = _thousands(rest)
    for m in reversed(list(re.finditer(r"\b(?:за|на|всего|в\s+сумме|по)\s+(?=" + NUM_START + ")", rest))):
        n, _ = words_to_number(rest[m.end():])
        if n:
            return n
    m = re.search(r"(\d[\d\s]*(?:[.,]\d{1,2})?\s*(?:к|тыс\w*)?)\s*(?:" + CUR_ANY + ")", rest)
    if m:
        return words_to_number(m.group(1))[0]
    return words_to_number(rest)[0]


def _currency(text, default):
    """Код валюты, названной в тексте, иначе default (просто «рубли» — тоже default)."""
    t = text.lower()
    if re.search(UE_NUM, t):
        return "USD"
    for code, (_, rx) in CURRENCIES.items():
        if code in ("BYN", "RUB") and not re.search(rx, t):
            continue
        # №1101 (26.11, Беларусь): распознавание речи пишет «12 рублей» как «12 ₽» — у кого по умолчанию белорусские рубли,
        # знак ₽ без «российских» — это просто «рубли», то есть валюта по умолчанию
        if code == "RUB" and default == "BYN" and not re.search(r"российск\w*\s*руб\w*|\brub\b", t):
            continue
        if re.search(rx, t):
            return code
    return default


def sure_category(text, kind="expense"):
    """Категория по словам человека, если она однозначна (ключевые слова), иначе "" (№1257: модель назвала «Красоту»
    трубочке с кремом — слова человека главнее её догадки)."""
    c = _category(text or "", kind)
    return "" if c == "Другое" else c


def _category(text, kind):
    t = text.lower().replace("ё", "е")
    for name, rx in (EXPENSE_CATS if kind == "expense" else INCOME_CATS):
        if re.search(rx, t):
            return name
    return "Другое"


# Рецензия 0.82: к списку приводим только другие названия самих категорий («Кафе», «Рестораны» — «Кафе и рестораны»),
# а не слова трат: своя категория из одного слова («Бензин», «Такси», «Аптека», «Ремонт балкона») остаётся, как написана
CAT_SYNONYMS = {
    "expense": {"Продукты": ("продукты", "продукт", "продуктовые", "продукты питания", "еда и продукты"),
                "Кафе и рестораны": ("кафе", "ресторан", "рестораны", "кафе и ресторан", "рестораны и кафе", "кафе/рестораны",
                                     "кафе, рестораны", "кафе рестораны", "общепит"),
                "Транспорт": ("транспорт", "транспортные расходы"),
                "Дом и связь": ("связь", "дом/связь", "дом, связь", "дом и связь"),
                "Здоровье": ("здоровье", "медицина"),
                "Одежда": ("одежда", "одежда и обувь"),
                "Развлечения": ("развлечения", "развлечение", "досуг"),
                "Подарки": ("подарки", "подарок"),
                "Техника": ("техника", "электроника"),
                "Учёба": ("учеба", "обучение", "образование"),
                "Красота и спорт": ("красота", "спорт", "красота и спорт", "красота, спорт"),
                "Дети": ("дети", "детское", "детям"),
                "Животные": ("животные", "питомцы", "питомец", "домашние животные")},
    "income": {"Зарплата": ("зарплата", "зп", "заработная плата"), "Аванс": ("аванс",), "Премия": ("премия", "премии", "бонус", "бонусы"),
               "Подработка": ("подработка", "подработки", "фриланс"), "Подарок": ("подарок", "подарки"),
               "Возврат": ("возврат", "возвраты", "кэшбэк", "кешбэк", "кешбек"), "Проценты": ("проценты",),
               "Клиенты": ("клиенты", "клиент", "сделки", "сделка")},
}


# 1.1.52 (владелец 07.12: «„Еда“ как будто должна соотноситься с продуктами»; на экране «Еда», «Питание», «Кофе» рядом с
# «Продукты» и «Кафе и рестораны»): одна категория — одно имя. Что модель назвала едой вообще, решает запись: столовая, кофе,
# обед — «Кафе и рестораны», иначе — «Продукты» (магазин, домой). Данные не переписываем: так показываем и считаем
CAFE_NOTE = re.compile(r"кофе|кафе|ресторан|столов|обед|ужин|завтрак|перекус|пицц|суши|бургер|шаурм|доставк|бар\b|кофейн|фастфуд|макдон|kfc", re.I)
FOOD_WORDS = ("еда", "питание", "пища", "продукты и еда", "еда и напитки", "напитки")
CAFE_WORDS = ("кофе", "кофейня", "столовая", "обед", "обеды", "ужин", "завтрак", "питание вне дома", "фастфуд", "перекус", "доставка еды")


def show_category(category, kind="expense", note=""):
    """Категория для показа и итогов: синонимы — к одному имени (canon_category), «Еда»/«Питание» — по записи:
    столовая и кофе — «Кафе и рестораны», остальное — «Продукты»."""
    c = canon_category(category, kind)
    if kind != "expense":
        return c or "Другое"
    low = c.lower().replace("ё", "е")
    if low in CAFE_WORDS:
        return "Кафе и рестораны"
    if low in FOOD_WORDS:
        return "Кафе и рестораны" if CAFE_NOTE.search(note or "") else "Продукты"
    # 1.1.54 (владелец 08.12: «в „Транспорте“ такси, и тут же отдельно „Такси“ — с другим такси»): своя категория, которую
    # назвала модель («Такси», «Парикмахер», «Сладости», «Связь и сервисы»), в итогах — внутри общей, по тем же словам, что
    # и запись (EXPENSE_CATS). Данные не переписываются; не узнали («Работа») — остаётся своей. Так же в spend.js (show)
    if c and c not in {n for n, _ in EXPENSE_CATS}:
        g = _category(c, "expense")
        if g != "Другое":
            return g
    return c or "Другое"


def canon_category(category, kind="expense"):
    """Категория, которую назвала модель («Кафе», «рестораны»), — к своей из списка («Кафе и рестораны»): иначе одна и та
    же трата лежит в двух категориях и «сколько на кафе?» считает половину (экзамен ПК 0.81.1: 890 вместо 2140).
    Только другие названия самих категорий; своя категория («Мебель», «Бензин», «Такси», «Ремонт балкона») остаётся как есть."""
    c = " ".join(str(category or "").split()).strip(" .")
    if not c:
        return ""
    low = c.lower().replace("ё", "е")
    syn = CAT_SYNONYMS["expense" if kind == "expense" else "income"]
    for n in syn:
        if low == n.lower().replace("ё", "е") or low in syn[n]:
            return n
    return c


def same_category(name, want, kind="expense"):
    """Запись категории name относится к спрошенной want? («Кафе» — к «Кафе и рестораны»)."""
    return bool(name) and (name == want or canon_category(name, kind) == want or canon_category(name, "income") == want)


def _clean_note(rest):
    """Описание операции: фраза без суммы, валюты и служебных слов («кофе за 8 рублей» → «кофе»)."""
    # №1419 (10.12): «купил устройство xiaomi, запиши расходы, купил устройство xiaomi 338» — в записи стояло «устройство xiaomi
    # запиши расходы устройство xiaomi»: просьба записать в середине фразы и повтор — не описание
    rest = re.sub(r"(?i)(?<![а-яё])(?:запиш|занес|внес|внёс|добав|отмет)\w*\s+(?:мне\s+)?(?:в\s+|на\s+)?(?:мои\s+|мой\s+)?"
                  r"(?:расход\w*|трат\w*|доход\w*|деньг\w*)", " ", rest)
    t =re.sub(r"\b(?:за|на|в|по|всего|около|примерно|целых|аж)\b\s*$", "", rest.strip())
    t = re.sub(r"(\d[\d\s]*(?:[.,]\d{1,2})?)\s*(?:к(?![а-яё])|k(?![a-z])|тыс\w*|тыщ\w*)?\s*(?:" + RUB_WORD + r"|копе\w*|"
               + "|".join(rx for _, rx in CURRENCIES.values()) + "|" + UE + r")?", " ", t)
    t = re.sub(r"\b(?:" + "|".join(list(UNITS) + list(SCALES) + ["полторы", "полтора"]) + r")\b", " ", t)
    # 1.1.65 (№1401): «потратил на магазин» → «магазин», а не «потратил магазин»; «до магазина» (огрех распознавания «в»)
    t = re.sub(r"\b(?:рубл\w*|копе\w*|доллар\w*|евро|за|на|в|по|всего|около|примерно|сегодня|вчера|мне|я|до|из|у|это|не|нет|"
               r"потратил[аи]?|купил[аи]?|покупал[аи]?|заплатил[аи]?|оплатил[аи]?)\b", " ", t)
    t = re.sub(r"[^\w\s-]", " ", t)
    t = " ".join(t.split()).strip(" -")
    return re.sub(r"(?i)\b(\w.{2,}?)\s+\1\b", r"\1", t)        # «устройство xiaomi устройство xiaomi» → один раз


def parse(text, default_currency="BYN"):
    """Обращение и вежливость перед тратой («Лира, будь добра, запиши…», «…, пожалуйста») — общий слой core/lead.py
    (1.1.97, набор «Денег»: было 39 % с такими вариантами); дальше — _parse."""
    return __import__("lead").parse_with(lambda x: _parse(x, default_currency), (text or "").strip())


def _parse(text, default_currency="BYN"):
    """Фраза -> {"op": "add", "kind", "amount", "currency", "category", "note", "date"} | {"op": "undo"}
    | {"op": "query", "period", "kind", "category"} | None (не про деньги — пусть отвечает модель).
    Суммы больше 50 млн отбрасываются как ошибка распознавания."""
    if "\n" in (text or "").strip() or len((text or "").split()) > 30:
        return None     # №854–856: длинное письмо в несколько строк («какой инструмент… получилось») — не запись и не вопрос о деньгах
    t = re.sub(r"[«»\"“”!?]", " ", (text or "").lower().replace("ё", "е"))
    t = " ".join(t.split()).strip(" .")
    if not t:
        return None
    if UNDO_RX.match(t):
        return {"op": "undo"}
    fx = fix_of(t, default_currency)
    if fx:
        return fx
    m = TAIL_LOG_RX.match(t)                     # «вафлю сегодня покупал за 2 рубля, добавь в мои расходы» — запись (15.12)
    if m and amount_of(m.group("rest")):
        t = ("запиши в доход " if (m.group("book") or "").startswith("доход") else "запиши в расходы ") + m.group("rest")
    t = KOP_RX.sub(lambda m: f"{m.group(1)},{int(m.group(2)):02d} руб", t)      # «8 руб 19 коп» → «8,19 руб»
    t = _spoken(t)
    if ASK_RX.match(" ".join(t.replace(",", " ").split())):                          # «запиши в расходы» без суммы — спросить сумму или прочитать чек (1.1.65)
        return {"op": "ask"}
    # №1294/№1297 (03.12, владелец): «Запиши в мои расходы постригся в парикмахерской за 24 руб» считалось вопросом «сколько
    # потратил», «запиши 8,19 за столовую сегодня» уходило в заметки, «столовой покушал на 8 руб 19 коп» — модели, а та
    # сказала «Записала» без записи. Эти фразы — трата: записываем сразу, без модели
    if OTHER_DAY_RX.search(t) and (LOG_RX.match(t) or INC_LOG_RX.match(t) or EXP_RX.match(t) or INC_RX.match(t)
                                   or FOR_RX.match(t) or EAT_RX.search(t) or _bare_for(t)):
        return None                              # «в среду получил зарплату», «5 декабря купил…» — день считает модель (№1314)
    m = INC_LOG_RX.match(t)                      # «запиши в доход 200 рублей» (из живой речи: 5 раз уходило модели)
    # сумма — с валютой или одно число («запиши в доход 200»); «добавь доходы за 3 месяца» — не доход 3 (ревью 1.1.66)
    if m and amount_of(m.group("rest")) and (AMT_CUR_RX.search(_thousands(m.group("rest"))) or re.fullmatch(r"[\s—-]*\d[\d\s.,]*", m.group("rest"))):
        return _add_of("income", "", m.group("rest"), t, default_currency)
    m = LOG_RX.match(t) or FOR_RX.match(t) or _bare_for(t)
    if m:
        rest = m.group("rest")
        if not amount_of(rest):                  # «запиши в расходы чек / покупки» — суммы нет: спросить, а не молчать
            # но «запиши расходы на свадьбу: зал, кольца, платье» — список, а не трата (ревью 1.1.65): решает заметка/модель
            return {"op": "ask"} if len(rest.split()) <= 3 and ":" not in rest else None
        return _split_many("expense", "", rest, t, default_currency) or _add_of("expense", "", rest, t, default_currency)
    if EAT_RX.search(t) and re.search(r"(?<![а-яё])(?:на|за)\s+" + NUM_START, t) and not QUERY_RX.search(t):
        return _add_of("expense", "", t, t, default_currency, food=True)
    if QUERY_RX.search(t):
        if CONVO_RX.search(t):                   # «сколько раз я менял бюджет», «на чём остановился» — про разговор, не про записи
            return None
        if not EXP_RX.match(t) and not INC_RX.match(t):
            return {"op": "query", "period": period(t), "kind": "income" if re.search(r"доход|заработал|получил", t)
                    else "both" if re.search(r"баланс|бюджет|финанс|деньг", t) else "expense",
                    "category": _query_category(t)}
    for kind, rx in (("expense", EXP_RX), ("income", INC_RX)):
        m = rx.match(t)
        if not m:
            continue
        rest = m.group("rest")
        amount = amount_of(rest)
        if not amount or amount <= 0 or amount > 50_000_000:
            return None
        if kind == "income" and re.match(r"получил|пришл|пришел|пришёл|дали|вернули|подарили|поступ", m.group("verb")) \
                and not re.search(CUR_IN, rest) and _category(rest, "income") == "Другое":
            return None                                   # «получил 5 сообщений» — это не деньги
        if kind == "expense" and re.match(r"^(?:купил[аи]?)\s+(?:билет|подарок)?\s*$", t):
            return None                                   # «купил билет» без суммы — не запись
        many = _split_many(kind, m.group("verb"), rest, t, default_currency)
        if many:
            return many
        return _add_of(kind, m.group("verb"), rest, t, default_currency)
    return None


KOP_RX = re.compile(r"(\d+)\s*(?:рубл\w*|руб\w*|р\.?)\s*(?:и\s+)?(\d{1,2})\s*коп\w*")
# «запиши в (мои) расходы …», «занеси в траты …», «запиши трату: …» — дальше сама трата
# 1.1.53 (№1374, телефон: «Добавь мои расходы заплатил 20 руб за кофе», «Если ещё не добавила то Добавь расходы 21 руб…»):
# и «мои расходы» без «в», и «расходы», и вступление «если ещё не добавила(,) то» — то же в android/assets/www/moneyparse.js
LOG_RX = re.compile(r"^(?:(?:а|и|ну|так|слушай)\s+)*(?:если\s+(?:ещ[её]\s+|еще\s+)?не\s+(?:добавил|записал)[аи]?\s*,?\s*(?:то\s+)?)?"
                    r"(?:запиши|занеси|внеси|добавь)\s+(?:(?:мне|пожалуйста)\s+)*"
                    r"(?:(?:в|во)\s+(?:мои\s+|мой\s+)?(?:расход\w*|трат\w*)|мои\s+(?:расход\w*|трат\w*)|трату|расход(?:ы|ов)?(?![а-яё]))\s*[:,—-]?\s*(?:и\s+|что\s+)?(?P<rest>.+)$")
# «запиши в доход 200 рублей», «запиши мне в доходы 1.125 руб», «запиши в доход — 300 руб» (1.1.66, живая речь из пакетов)
INC_LOG_RX = re.compile(r"^(?:(?:а|и|ну|так|слушай)\s+)*(?:запиши|занеси|внеси|добавь)\s+(?:(?:мне|пожалуйста)\s+)*"
                        r"(?:(?:в|во)\s+(?:мои\s+|мой\s+)?доход\w*|доход(?:ы)?(?![а-яё]))\s*[:,—-]?\s*(?:и\s+|что\s+)?(?P<rest>.+)$")
# другой день, кроме «сегодня / вчера»: запись с датой — модели (она считает день), а не сегодняшним числом
OTHER_DAY_RX = re.compile(r"(?<![а-яё])(?:позавчера|(?:в|во)\s+(?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)|"
                          r"(?:на\s+)?прошл\w+\s+неде\w+|\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|"
                          r"октября|ноября|декабря))")          # «12.10» — это сумма, а не дата: цифрами день не берём
# «запиши 8,19 за столовую сегодня» — сумма, потом «за что»
FOR_RX = re.compile(r"^(?:(?:а|и|ну|так|слушай)\s+)*(?:запиши|занеси|внеси)\s+(?:мне\s+)?"
                    r"(?P<rest>\d[\d\s]*(?:[.,]\d{1,2})?\s*(?:рубл\w*|руб\w*|р\.|byn|\$|€|₽)?\s+за\s+"
                    r"(?!(?:неделю|месяц|день|год|час|минут\w*|сутки|раз|это|то|что|сегодня|вчера)(?![а-яё]))[а-яa-z].*)$")
# 1.1.89 (владелец 15.12: в «Заметках» — «8,19 за столовую», «8,19 за столовую сегодня»: сумма и «за что» без глагола уходили
# в заметку): короткая фраза «сумма [валюта] за что» — тоже трата (не длиннее шести слов; «за неделю», «за 5 минут» — нет)
# Ревью 1.1.89: «3 за ночь», «5 за тобой», «1945 за родину» — не траты. Короткая форма без глагола — только если названа
# валюта или «за что» узнаётся категорией расходов (_bare_for); дата в ней — тоже модели (OTHER_DAY_RX)
BARE_FOR_RX = re.compile(r"^(?P<rest>\d[\d\s]*(?:[.,]\d{1,2})?\s*(?P<cur>рубл\w*|руб\w*|р\.|byn|\$|€|₽|долл\w*|евро)?\s+за\s+"
                         r"(?P<what>(?!(?:неделю|месяц|день|год|час|минут\w*|сутки|раз|это|то|что|сегодня|вчера|всё|все)(?![а-яё]))"
                         r"[а-яa-z][^\d]*))$")
EAT_RX = re.compile(r"(?<![а-яё])(?:покушал|поел|пообедал|поужинал|позавтракал|перекусил)[аи]?(?![а-яё])")


def _bare_for(t):
    """«8,19 за столовую», «200 рублей за подарок» — трата без глагола: до шести слов, валюта или узнанная категория."""
    m = BARE_FOR_RX.match(t) if len(t.split()) <= 6 else None
    return m if m and (m.group("cur") or _category(m.group("what"), "expense") != "Другое") else None


def _add_of(kind, verb, rest, t, default_currency, food=False):
    """Запись из разобранной фразы -> {"op": "add", …} или None (нет суммы)."""
    amount = amount_of(rest)
    if not amount or amount <= 0 or amount > 50_000_000:
        return None
    note = _clean_note(EAT_RX.sub(" ", rest) if food else re.sub(r"^(?:купил[аи]?|потратил[аи]?|заплатил[аи]?|оплатил[аи]?)\s+", "", rest))
    if kind == "income" and not note:
        note = {"получил": "", "заработал": "заработок"}.get(re.sub(r"[аи]$", "", verb), "")
    cat = _category(rest + " " + verb, kind)
    if food and cat == "Другое":
        cat = "Еда"
    day = dt.date.today() - dt.timedelta(days=1) if re.search(r"\bвчера\b", t) else dt.date.today()
    return {"op": "add", "kind": kind, "amount": round(amount, 2), "currency": _currency(rest, default_currency),
            "category": cat, "note": note[:80], "date": day.isoformat()}


# 1.1.65 (№1401, №1402: «запиши в расходы» без суммы ушло в заметку «В расходы»): просьба записать трату без суммы — op "ask"
_RS = r"(?:расход(?:ы|ов|ах|е)?|трат(?:ы|у|ах)?)"
# №1514 (17.12): «по этому чеку / у этому чеку (так распознало) добавь в мои расходы», «добавь этот чек в расходы» — тоже без суммы
ASK_RX = re.compile(r"^(?:(?:а|и|ну|так|слушай|это|вот)\s+)*(?:(?:по|у|к|с|из|для)\s+(?:этому|этого|этим|этой|моему|тому)?\s*(?:чек\w*|фото\w*|снимк\w*)\s+(?:пожалуйста\s+)?)?"
                    r"(?:запиши|занеси|внеси|добавь)\s+(?:(?:мне|это|его|чек|пожалуйста|этот\s+чек|мой\s+чек)\s+)*"
                    r"(?:(?:в|во)\s+(?:мои\s+|мой\s+)?" + _RS + r"|мои\s+" + _RS + r"|трату|расход(?:ы)?|чек(?:и)?)"
                    r"(?:\s+(?:в|во)\s+(?:мои\s+)?" + _RS + r")?(?:\s+(?:с|по)\s+(?:чек(?:у|ам)|фото|снимк[уа]))?"
                    r"(?:\s+(?:пожалуйста|плиз))?$")
# «не 37, а 27» — поправка суммы на ходу (№1402); «13 71 потратил» — сумма до глагола и копейки без «руб/коп» (№1401)
FIX_RX = re.compile(r"\s*,?\s*(?<![а-яё])не\s+(\d+(?:[.,]\d{1,2})?)\s*(?:руб\w*|р(?![а-яё])\.?)?\s*,?\s+а\s+(\d+(?:[.,]\d{1,2})?)"
                    r"(?:\s*(?:руб\w*|р(?![а-яё])\.?))?")
PAIR_RX = re.compile(r"(?<![\d.,])(\d{1,4}) (\d{2})(?![\d.,])(?!\s*(?:руб\w*|р(?![а-яё])|коп\w*))")
LEAD_AMT_RX = re.compile(r"^(?P<lead>(?:(?:а|и|ну|так|слушай|запиши|я)\s+)*)(?P<amt>\d[\d ]*(?:[.,]\d{1,2})?(?:\s*(?:" + CUR_ANY + r")\.?)?)"
                         r"\s+(?P<verb>потратил[аи]?|заплатил[аи]?|оплатил[аи]?|отдал[аи]?|купил[аи]?|расход)\s+(?P<rest>.+)$")
# сумма с валютой — или без неё перед «на …» («потратил 20 на такси 15 на обед»: распознавание теряет запятые — 1.1.97)
AMT_TOK_RX = re.compile(r"(?<![\d.,])\d+(?:[.,]\d{1,2})?(?:\s*(?:" + CUR_ANY + r")|(?=\s+на\s))")
AMT_CUR_RX = re.compile(r"(?<![\d.,])\d+(?:[.,]\d{1,2})?\s*(?:" + CUR_ANY + ")")    # только с валютой (доход: «2 на 3 месяца» — не доход)


FILLER_RX = re.compile(r"^(?:(?:э+(?:-э+)*|эм+|отлично|хорошо|окей|ок|ладно|так|ну|слушай)(?:[\s,.!-]+|$))+")


def _spoken(t):
    """Огрехи живой речи до разбора: «э-э-э, отлично, так,» в начале; поправка «не 37, а 27» (37 в начале фразы
    становится 27), «13 71» — рубли и копейки, сумма до глагола («13,71 потратил на столовую» → «потратил 13,71 на
    столовую», «43,66 расход на продукты», «20 долларов потратил на …»)."""
    t = FILLER_RX.sub("", t)
    for _ in range(3):
        m = FIX_RX.search(t)
        if not m:
            break
        head, bad, good = t[:m.start()], m.group(1), m.group(2)
        hits = list(re.finditer(r"(?<![\d.,])" + re.escape(bad) + r"(?!\d|[.,]\d)", head))
        if not hits:
            break
        h = hits[-1]
        t = (head[:h.start()] + good + head[h.end():] + " " + t[m.end():]).strip()
    t = PAIR_RX.sub(lambda m: f"{m.group(1)},{m.group(2)}" if int(m.group(1)) < 10000 else m.group(0), t)
    m = LEAD_AMT_RX.match(t)
    # «2 купил билета» — не сумма: перед «купил» число считаем суммой, только если с валютой (ревью 1.1.66)
    if m and not (m.group("verb").startswith("купил") and not re.search(CUR_IN, m.group("amt"))):
        t = f"{m.group('lead')}{m.group('verb')} {m.group('amt')} {m.group('rest')}"
    return " ".join(t.split())


def _split_amounts(kind, verb, rest, t, default_currency):
    """«2,70 руб на минералку 27 руб до магазина» — две траты без «и» и запятой: делим перед каждой суммой с валютой, только
    если у каждой части своё «что» (повтор суммы без слов — не новая трата)."""
    toks = list(AMT_TOK_RX.finditer(rest))
    if len(toks) < 2 or len(toks) > 6:
        return None
    cuts = [0] + [m.start() for m in toks[1:]] + [len(rest)]
    parts = [rest[cuts[i]:cuts[i + 1]].strip(" ,;") for i in range(len(cuts) - 1)]
    if any(len(AMT_TOK_RX.findall(x)) != 1 for x in parts):
        return None
    items = []
    for x in parts:
        if not re.search(r"[а-яa-z]{2}", _clean_note(x)):
            return None
        it = _add_of(kind, verb, x, t, default_currency)
        if not it:
            return None
        items.append(it)
    return {"op": "multi", "items": items}


def _split_many(kind, verb, rest, t, default_currency):
    """«Купил хлеб за 3 и молоко за 4 рубля» — две траты, а не одна на 4 (стенд 07.12, money_two: 0 из 5 и «до», и «после»).
    Делим по «и» и запятой, только если у КАЖДОЙ части своя сумма и своё «что»; валюта, названная в конце, — на все.
    -> {"op": "multi", "items": [...]} | None."""
    # запятая внутри суммы («2,70») — не разделитель
    parts = [x.strip() for x in re.split(r"\s*(?:(?<!\d),|,(?!\d)|;|(?<![а-яё])(?:и|а\s+также|плюс)(?![а-яё]))\s*", rest) if x.strip()]
    if len(parts) < 2 or len(parts) > 6:
        return _split_amounts(kind, verb, rest, t, default_currency)
    cur = next((_currency(x, "") for x in reversed(parts) if re.search(CUR_IN, x)), "") or default_currency
    items = []
    for x in parts:
        a = amount_of(x)
        what = _clean_note(x)
        if not a or a <= 0 or a > 50_000_000 or not re.search(r"[а-яa-z]{2}", what):
            return None
        it = _add_of(kind, verb, x, t, cur)
        if not it:
            return None
        if not re.search(CUR_IN, x):
            it["currency"] = cur
        items.append(it)
    return {"op": "multi", "items": items}


# стенд 16.12: «Потратила 300 на продукты» → «И 170 на такси» — вторая трата терялась (5/5 в обоих вариантах): «и / а» и сразу
# сумма — то же продолжение (проверки ниже: категория узнана, есть «на / за / в»)
MORE_RX = re.compile(r"^(?:(?:и\s+|а\s+)?(?:ещ[её]|еще|плюс)\s+|(?:и|а)\s+(?=\d))(?P<rest>.+)$")


# ревью 1.1.90: «ещё 12.50 на кофе», «300 на встречу», «20 на обед завтра» — траты: время — только «15:00» или «в/к/до 15.30»
MORE_NOT_RX = (r"\d{1,2}:\d{2}(?!\d)|(?<![а-яё])(?:в|во|к|до)\s+\d{1,2}(?:[.:]\d{2})?(?![\d,])|(?<![а-яё])(?:дел[аоу]?|напомн\w*|запланир\w*|задач\w*|"
               r"будильник\w*|напоминани\w*)(?![а-яё])")


def parse_more(text, last, default_currency="BYN"):
    """«И ещё 1250 на кафе» сразу после записи — та же запись ещё раз (экзамен 0.84.1: ответила «Записал: 1 250 руб.», а не
    записала). last — {"kind", "currency", "category"} прошлой записи. -> {"op": "add", …} | None."""
    if not last:
        return None
    t = re.sub(r"[«»\"“”!?]", " ", (text or "").lower().replace("ё", "е"))
    t = " ".join(t.split()).strip(" .")
    m = MORE_RX.match(t)
    if not m:
        return None
    rest = m.group("rest")
    if re.search(r"\b(?:раз|минут|час|дн|штук|слов|песн|пример)", rest):
        return None                                       # «ещё 5 минут», «ещё 3 песни» — не деньги
    # стенд 16.12: «Ещё запиши на завтра дела …, на 15:00» через 15 минут после траты — записалось расходом 15 руб.: время
    # суток и дела на день — не деньги (тот же класс — moneyparse.js parseMore)
    if re.search(MORE_NOT_RX, rest):
        return None
    amount = amount_of(rest)
    if not amount or amount <= 0 or amount > 50_000_000:
        return None
    kind = last.get("kind") or "expense"
    cat = _category(rest, kind)
    if not re.match(r"(?:и\s+|а\s+)?(?:ещ[её]|еще|плюс)\s", t) and (
            cat == "Другое" or not re.search(r"\b(?:на|за|в)\s+\w", rest) or "?" in str(text or "")
            or re.search(r"(?<![а-яё])(?:хватит|хватит ли|много|мало|сколько|нужно|надо|отлож\w*|куп\w*|в\s+месяц|в\s+неделю|в\s+год|"
                         r"бюджет\w*|план\w*|можно|стоит|дорого|дешево)(?![а-яё])", rest)):
        return None                                       # «И 3 за ночь», «а 300 на продукты хватит?», «а 1000 на отпуск в месяц» —
                                                          # без «ещё» только с узнанной категорией и не вопрос, не план (ревью 1.1.91)
    if cat == "Другое" or not re.search(r"\b(?:на|за|в)\s+\w", rest):
        cat = last.get("category") or cat
    cur = _currency(rest, last.get("currency") or default_currency) if re.search(CUR_IN, rest) else (last.get("currency") or default_currency)
    return {"op": "add", "kind": kind, "amount": round(amount, 2), "currency": cur, "category": cat,
            "note": _clean_note(rest)[:80], "date": dt.date.today().isoformat()}


# ---- поправка и удаление записи словами (владелец 15.12, пакет 1481: «если оставил расход, а потом попытался отменить или
# откорректировать, Лира не понимала и не видела его»). Слой, а не фраза: классы — tests/money_fix1215_test.py; то же —
# android/assets/www/moneyparse.js. Какую запись править, решает программа по записям (acts_day._money_fix), не модель.
_BOOK = r"(?:расход\w*|трат\w*|доход\w*|покупк\w*)"
_DEL_V = r"(?:отмени|удали|убери|сотри|вычеркни)"
_PLZ = r"(?:(?:мне|пожалуйста|плиз|ее|её|его)\s+)*"
# «запись» — только «запись о трате / про расход»: «отмени запись к парикмахеру», «удали запись в дневнике» — не деньги (ревью 1.1.84)
DEL_WHAT_RX = re.compile(r"^" + _DEL_V + r"\s+" + _PLZ + r"(?:(?:последн\w+|эту|ту|мою)\s+)?(?:" + _BOOK + r"|запись\s+(?:о|об|про)\s+" + _BOOK + r")\s+"
                         r"(?:(?:на|за|про|о|об|с|со)\s+)?(?P<what>.+)$")
DEL_FROM_RX = re.compile(r"^" + _DEL_V + r"\s+" + _PLZ + r"(?:из\s+(?:моих\s+)?(?P<b1>" + _BOOK + r")\s+(?P<a>.+)|"
                         r"(?P<b>.+?)\s+из\s+(?:моих\s+)?(?P<b2>" + _BOOK + r"))$")
# «удали трату за вчера», «удали все траты», «удали траты 12 декабря» — не одна названная запись: решает модель
NOT_WHAT_RX = re.compile(r"^(?:за\s+)?(?:сегодня|вчера|позавчера|неделю|месяц|год|все|всё|их|это|эту)$|^(?:все|всё)\s|"
                         r"\d{1,2}\s+(?:январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)")
FIX_LEAD = (r"^(?:(?:нет|ой|стоп|извини|прости|подожди|погоди|я\s+ошибся|я\s+ошиблась|ошибся|ошиблась|ошибка|поправка|там|это|"
            r"было|была|были)\s*[,:.!-]?\s*)*")
NOT_BUT_RX = re.compile(FIX_LEAD + r"не\s+(?P<a>[^,]+?)\s*,?\s+а\s+(?P<b>.+?)(?:\s*[,.]?\s*(?:исправь|поправь|пожалуйста)(?:\s+пожалуйста)?)?$")
FIX_VERB_RX = re.compile(r"^(?:исправь|поправь|измени|поменяй|замени|перепиши)\s+" + _PLZ +
                         r"(?:(?:сумму|валюту)\s+)?(?:(?:в\s+)?(?:последн\w+|эт\w+|прошл\w+)\s+)?(?:" + _BOOK + r"|запис\w+)?\s*"
                         r"(?:(?:на|за|про)\s+(?P<what>[^\d].*?)\s+)?(?:(?:на|в)\s+|[:—-]\s*)(?P<to>.+)$")
# «исправь трату кофе на 6», «поправь расход на гугл: 20 долларов» — запись названа словами
FIX_WHAT_RX = re.compile(r"^(?:исправь|поправь|измени|поменяй|замени|перепиши)\s+" + _PLZ + r"(?:(?:сумму|валюту)\s+)?"
                         r"(?:(?:в\s+)?(?:последн\w+|эт\w+|прошл\w+)\s+)?(?:" + _BOOK + r"|запис\w+)\s+(?:(?:на|за|про)\s+)?"
                         r"(?P<what>[^\d\s].*?)\s*(?:\s(?:на|в)\s+|[:—-]\s*)(?P<to>.+)$")
CUR_ONLY_RX = re.compile(FIX_LEAD + r"(?:это\s+)?(?:был[аио]?\s+)?(?:в\s+)?(?P<cur>[^,]+?)(?:\s*,?\s*а\s+не\s+(?:в\s+)?(?P<was>.+?))?$")
# «…, добавь в мои расходы» в конце фразы — просьба записать, а не вопрос «мои расходы» (пакет 1481: ответ-отчёт вместо записи)
TAIL_LOG_RX = re.compile(r"^(?P<rest>.+?)\s*[,.;—-]?\s*(?:и\s+)?(?:добавь|запиши|занеси|внеси)\s+(?:(?:это|мне|пожалуйста|его|ее|её)\s+)*"
                         r"(?:(?:в|во)\s+(?:мои\s+|мой\s+)?(?P<book>расход\w*|трат\w*|доход\w*)|мои\s+(?P<b2>расход\w*|трат\w*))"
                         r"(?:\s+(?:пожалуйста|плиз))?$")
_CUR_WORDS = re.compile(r"(?:" + RUB_WORD + r"|" + "|".join(rx for _, rx in CURRENCIES.values()) + r"|" + UE +
                        r"|(?<![а-яё])(?:белорусск\w*|российск\w*|американск\w*)(?![а-яё]))")


def _amt_cur(x, default):
    """«20 долларов», «20», «доллары», «в долларах», «двадцать рублей» -> [сумма|None, валюта|None]; None — там не только
    сумма и валюта («хлеб», «вчера», «5 минут»)."""
    x = " ".join(str(x or "").replace(",", " ").split()).strip(" .")
    x = re.sub(r"^(?:в|на)\s+", "", x)
    if not x:
        return None
    cur = _currency(x if re.search(r"\d", x) else "1 " + x, default) if re.search(CUR_IN + r"|" + RUB_WORD, x) else None
    n, _ = words_to_number(x)
    left = _CUR_WORDS.sub(" ", re.sub(r"\d[\d\s]*(?:[.,]\d{1,2})?", " ", _thousands(x)))
    if n:
        left = re.sub(r"(?<![а-яё])(?:" + "|".join(list(UNITS) + list(SCALES) + ["полторы", "полтора"]) + r")(?![а-яё])", " ", left)
    if left.strip(" .-") or not (n or cur):
        return None
    return [round(n, 2) if n else None, cur]


def fix_of(t, default_currency="BYN"):
    """Приведённая фраза (нижний регистр, ё→е) -> {"op": "fix", "act": "delete"|"update", "find": слова о записи ("" —
    последняя), "kind": ""|"income", "was": [сумма, валюта]|None — что названо «было», "to": [сумма, валюта]|None} | None."""
    td = " ".join(t.replace(",", " ").split())          # «удали, пожалуйста, трату гугл»
    m = DEL_FROM_RX.match(td) or DEL_WHAT_RX.match(td)
    if m:
        gd = m.groupdict()
        what = re.sub(r"\s+(?:пожалуйста|плиз)$", "", (gd.get("what") or gd.get("a") or gd.get("b") or "").strip(" .,"))
        if not what or NOT_WHAT_RX.search(what) or re.match(r"^(?:последн\w+|эту|ту)?\s*" + _BOOK + "$", what):
            return None
        book = gd.get("b1") or gd.get("b2") or td
        return {"op": "fix", "act": "delete", "find": what, "kind": "income" if "доход" in book else "", "was": None, "to": None}
    m = NOT_BUT_RX.match(t)
    if m:
        a, b = _amt_cur(m.group("a"), default_currency), _amt_cur(m.group("b"), default_currency)
        if not a or not b or a == b:
            return None
        if b[0] is None and a[0] is not None and b[1]:
            b = [a[0], b[1]]                              # «не 20 рублей, а долларов»
        return {"op": "fix", "act": "update", "find": "", "kind": "", "was": a, "to": b}
    for rx in (FIX_VERB_RX, FIX_WHAT_RX):
        m = rx.match(t)
        b = m and _amt_cur(m.group("to"), default_currency)
        if b:
            return {"op": "fix", "act": "update", "find": (m.group("what") or "").strip(), "kind": "", "was": None, "to": b}
    if FIX_VERB_RX.match(t) or FIX_WHAT_RX.match(t):
        return None
    m = CUR_ONLY_RX.match(t)
    # только валюта — с вводным словом («это были доллары», «нет, в долларах») или с «а не в рублях»; просто «доллары» — нет
    if m and (m.group("was") or re.match(FIX_LEAD.rstrip("*") + "+", t)):
        b = _amt_cur(m.group("cur"), default_currency)
        a = _amt_cur(m.group("was"), default_currency) if m.group("was") else None
        if b and b[0] is None and b[1] and (not m.group("was") or (a and a[0] is None and a[1] != b[1])):
            return {"op": "fix", "act": "update", "find": "", "kind": "", "was": a, "to": b}
    return None


def _query_category(t):
    """Категория в вопросе («сколько ушло на такси») — только после «на/в/за», иначе ""."""
    for name, rx in EXPENSE_CATS + INCOME_CATS:
        if re.search(r"\b(?:на|в|за)\s+\w*(?:" + rx + r")", t):
            return name
    return ""


def period(t, today=None):
    """«за неделю», «в сентябре», «сегодня», «за прошлый месяц», «в этом году» → (с, по) включительно, даты.
    Неделя и год — от начала до сегодня; названный месяц позже текущего — прошлогодний; иначе — текущий месяц."""
    d = today or dt.date.today()
    # «ма[йяе]»: май — единственный месяц, у которого основа меняется в предложном падеже («в мае»)
    months = ["январ", "феврал", "март", "апрел", "ма[йяе]", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр"]
    if re.search(r"сегодня", t):
        return d, d
    if re.search(r"вчера", t):
        return d - dt.timedelta(days=1), d - dt.timedelta(days=1)
    if re.search(r"прошл\w+\s+недел", t):
        s = d - dt.timedelta(days=d.weekday() + 7)
        return s, s + dt.timedelta(days=6)
    if re.search(r"недел", t):
        return d - dt.timedelta(days=d.weekday()), d
    if re.search(r"прошл\w+\s+месяц", t):
        e = d.replace(day=1) - dt.timedelta(days=1)
        return e.replace(day=1), e
    if re.search(r"\bгод|году\b", t):
        return d.replace(month=1, day=1), d
    for i, mrx in enumerate(months):
        if re.search(r"\b(?:в|за)\s+" + mrx, t):
            y = d.year if i + 1 <= d.month else d.year - 1
            s = dt.date(y, i + 1, 1)
            e = (dt.date(y + (i + 1) // 12, (i + 1) % 12 + 1, 1) - dt.timedelta(days=1))
            return s, min(e, d) if y == d.year and i + 1 == d.month else e
    return d.replace(day=1), d                     # по умолчанию — этот месяц


def fmt(n, cur):
    """1234.5, "BYN" → «1 234,50 руб.»; целые — без «,00»."""
    s =f"{n:,.2f}".replace(",", " ").replace(".", ",")
    if s.endswith(",00"):
        s = s[:-3]
    return f"{s} {CURRENCIES.get(cur, (cur,))[0]}"


# слова о самой записи, а не о предмете траты — по ним одну покупку от другой не отличить
_NOT_ITEM = ("запи", "расх", "трат", "рубл", "руб", "копе", "коп", "поку", "купи", "купл", "потр", "запл", "опла", "долл", "евро",
             "сего", "вчер", "завт", "пожа", "тоже", "надо", "нужн", "сдел", "внес", "внёс", "доба", "прос", "сказ", "гово", "поче",
             "разв", "сейч", "тепе", "толь", "было", "были", "была", "уже", "твой", "твоя", "меня", "мене", "тебе", "тебя", "забы",
             "почт", "прав", "точн", "ладн", "хоро", "долж", "этот", "этой", "того", "весь", "свою", "свой", "поже", "мой", "моих",
             "дохо", "дене", "день", "деньг", "сумм", "итог", "сколь", "надо", "ведь", "тоже", "проч", "други", "лира", "лера", "патр", "dewi")   # и обращение к персонажу


def _item_stems(x):
    """Предмет записи: заметка и сказанное; категория — только если их нет («25 рублей продукты» не делает любую покупку
    продуктов той же цены той же тратой — ревью 1.1.68)."""
    w = content_stems(f"{x.get('note') or ''} {x.get('said') or ''}")
    return w or content_stems(x.get("category") or "")



def _in_turn(x, since):
    """Запись сделана в этом ходе (since — его начало, сек.)? По точному made_at; у старых записей — по целым секундам created.
    Стенд 12.12 (телефон, money_no_dup1401): упрёк пришёл в ту же секунду, что и запись, — по целым секундам прошлая трата
    выглядела «этим ходом», и повтор записывался."""
    at = x.get("made_at")
    if at:
        return float(at) >= float(since)
    return float(x.get("created") or 0) >= int(since)

def content_stems(text):
    """Предметные слова (основа — 4 буквы): «13,71 за столовую» -> {«стол»}; «ты же не записала!» -> пусто."""
    t = str(text or "").lower().replace("ё", "е")
    return {w[:4] for w in re.findall(r"[а-яa-z]{4,}", t) if not w[:4].startswith(_NOT_ITEM)}


# «Ещё одна такая же», «снова 150 за кофе», «второй кофе» — человек сам говорит, что трата новая. Упрёк «ещё не записала»,
# «опять не записала» и просьба повторить «ещё раз: 13,71 за столовую» — не новая трата
# №1420 (10.12, второй раз): фото чека и «мне 80 коп … магазин 30 руб 50 коп» (распознавание спутало) — ушло модели, та
# позвала запись без суммы, трата так и не записалась. Фото + слова о трате (любые: сумма, «чек», «магазин», «запиши»…) — чек
# читает программа. Вопрос о чеке без просьбы записать («сколько я потратил на молоко?») — модели
# Ревью 1.1.71: только слова о ДЕНЬГАХ, целыми словами — глагол записи сам по себе не трата («запиши в заметки» с фото —
# заметка), «копию», «чеклист», «итоги», «рубашка», «список покупок» — не чек
RECEIPT_WORDS = re.compile(r"(?<![а-яё])(?:чек(?:и|а|ов|ом|у|ам)?|расход\w*|трат(?:а|ы|у|ой|ил\w*)|потратил\w*|заплатил\w*|"
                           r"оплатил\w*|покупк(?:а|у|ой|и)|магазин\w*|кассов\w*|руб(?:ль|ля|лей)?|коп(?:еек|ейк[аи])?|"
                           r"byn)(?![а-яё])|₽", re.I)
# фото к напоминанию, заметке, календарю, списку, контакту; доход («получил зарплату») — не чек расхода
NOT_RECEIPT_RX = re.compile(r"(?<![а-яё])(?:напомн\w*|напомина\w*|заметк\w*|папк\w*|календар\w*|списо?к\w*|контакт\w*|"
                            r"копи[юяи]|чеклист\w*|расписани\w*|получил\w*|зарплат\w*|доход\w*|перевод\w*|"
                            # «смотри, что я купила», «как думаешь, подойдёт?» — показывают вещь, а не чек (ревью 1.1.71)
                            r"смотри|зацени\w*|думаешь|нравит\w*|подойд\w*|идет|идёт)(?![а-яё])", re.I)
RECORD_WORDS = re.compile(r"(?<![а-яё])(?:запиш|внес|внёс|занес|добав|учти|сохран)", re.I)
QUESTION_RX = re.compile(r"\?\s*$|^\s*(?:а\s+)?(?:что|сколько|какой|какая|какие|где|почему|как)(?![а-яё])", re.I)


def receipt_agrees(total, said):
    """Названная сумма и итог чека — одно и то же? Округление («на 30» при 29,87; «500» при 498,50) — да: до 3 % или до 1."""
    try:
        total, said = float(total), float(said)
    except (TypeError, ValueError):
        return False
    return abs(total - said) <= max(1.0, 0.03 * max(total, said))


def receipt_intent(text):
    """Фото + эти слова — это трата по чеку: читает программа (а не модель с записью без суммы)."""
    t = str(text or "").strip()
    if not t:
        return False
    c = parse(t) or {}
    if NOT_RECEIPT_RX.search(t) or c.get("kind") == "income":
        return False
    if c.get("op") in ("ask", "add"):
        return True                                # сумму назвали — чек сверит её (acts_day: не совпала — по словам)
    if QUESTION_RX.search(t) and not RECORD_WORDS.search(t):
        return False
    return bool(RECEIPT_WORDS.search(t))


def again(said):
    """Человек сам говорит, что это ещё одна такая же трата (а не упрёк «не записала»)? «Ещё одна / ещё 150 / второй /
    повторно / дважды» — да; «снова / опять» — только без упрёка (ревью 1.1.68: «ты опять ничего не записала!», «запиши
    снова» — упрёк и повтор просьбы, не новая трата)."""
    t = str(said or "").lower().replace("ё", "е")
    if re.search(r"(?<![а-яё])(?:еще\s+(?:одн|один|\d)|повторно|дважды|втор(?:ой|ую|ая|ое)(?![а-яё]))|два\s+раза", t) \
            or re.match(r"^\W*(?:и\s+|а\s+)?(?:еще|плюс)\s(?!не\s|ничего|раз)", t):        # «и ещё кофе за 5» (parse_more) — новая трата
        return True
    reproach = re.search(r"(?<![а-яё])(?:не|ничего|забыл\w*|так\s+и)(?![а-яё])|(?:запиш|внес|добав)\w*\s+(?:снова|опять)", t)
    return bool(not reproach and re.search(r"(?<![а-яё])(?:снова|опять)(?![а-яё])", t))


class Money:
    """Записи о деньгах: path — money.json, workspace — папка ассистента для «Финансы/*.md» (None — без них),
    currency_fn() — валюта по умолчанию. on_change (ставится снаружи) вызывается после каждого сохранения.
    Запись: id, date (ГГГГ-ММ-ДД), kind (expense/income), amount, currency, category, note, said, created (целые сек.),
    made_at (точное время записи, сек. с долями — «в этом ли ходе», twin; у старых записей нет)."""

    def __init__(self, path, workspace=None, currency_fn=None):
        self.path = Path(path)
        self.ws = workspace
        self.currency_fn = currency_fn or (lambda: "BYN")
        self._lock = threading.RLock()                    # _save → _write_month → list() под тем же замком
        self.items = self._load()
        self.on_add = None                                # новая запись -> (семейный бюджет, engine.py)
        self.on_delete = None                             # запись удалена (в т. ч. «отмени последнюю трату») -> семье
        self.on_update = None                             # запись поправили (money_fix) -> семье (ревью 1.1.71, как телефон)
        self.rates = None                                 # курсы (rates.Rates) — пересчёт других валют в итогах (1.1.21)

    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d.get("items", []) if isinstance(d, dict) else []
        except (OSError, ValueError):
            return []

    def _save(self, months=()):
        """Записать money.json (через .tmp — файл не останется недописанным), позвать on_change и переписать
        «Финансы/*.md» за затронутые месяцы (ГГГГ-ММ). Ошибки on_change и .md не мешают сохранению."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"items": self.items}, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)
        if getattr(self, "on_change", None):
            try:
                self.on_change()
            except Exception:  # noqa: BLE001
                pass
        for ym in set(months):
            try:
                self._write_month(ym)
            except OSError:
                pass

    def currency(self):
        return (self.currency_fn() or "BYN").upper()

    def usual_currency(self, last=60):
        """В какой валюте человек сам ведёт деньги -> код или "" (записей меньше трёх или ни одна валюта не набрала половины).
        Владелец 12.12 (Mac): всё записано в белорусских рублях и долларах, а «Как в системе» на Mac — российский рубль
        (пояс и язык системы — не страна человека): итоги в ₽, и новая «купил хлеб на 5» ушла бы в рубли России. Своё
        прежде системы — так «Как в системе» одинаково на всех его компьютерах (записи у них общие)."""
        with self._lock:
            its = sorted(self.items, key=lambda x: (str(x.get("date") or ""), x.get("created") or 0))[-last:]
        cnt = {}
        for x in its:
            c = str(x.get("currency") or "").upper()
            if c:
                cnt[c] = cnt.get(c, 0) + 1
        if sum(cnt.values()) < 3:
            return ""
        c, n = max(cnt.items(), key=lambda kv: kv[1])
        return c if n * 2 >= sum(cnt.values()) else ""

    def add(self, kind, amount, currency=None, category="", note="", date=None, said=""):
        if kind not in ("expense", "income"):
            raise ValueError("вид — расход или доход")
        amount = round(float(amount), 2)
        if amount <= 0:
            raise ValueError("сумма должна быть больше нуля")
        day = str(date or dt.date.today().isoformat())[:10]
        dt.date.fromisoformat(day)                         # проверка даты: неверная — ValueError
        it = {"id": uuid.uuid4().hex[:10], "date": day, "kind": kind, "amount": amount,
              "currency": (currency or self.currency()).upper(), "category": canon_category(category, kind) or _category(note, kind),
              "note": (note or "").strip()[:200], "said": (said or "")[:300], "created": int(time.time()),
              "made_at": round(time.time(), 3)}   # точное время записи: «в этом ли ходе» (стенд 12.12 — упрёк в ту же секунду)
        with self._lock:
            self.items.append(it)
            self._save([day[:7]])
        if self.on_add:                                    # семейный бюджет (family.py): расход — семье
            try:
                self.on_add(it)
            except Exception:  # noqa: BLE001
                logging.getLogger("dewiar.money").exception("семья: трата не ушла")
        return it

    def update(self, iid, patch):
        with self._lock:
            it = next((x for x in self.items if x["id"] == iid), None)
            if not it:
                raise ValueError("записи нет")
            old = it["date"][:7]
            for k in ("date", "kind", "amount", "currency", "category", "note"):
                if k in patch and patch[k] not in (None, ""):
                    it[k] = round(float(patch[k]), 2) if k == "amount" else str(patch[k])
            self._save([old, it["date"][:7]])
        if self.on_update:
            try:
                self.on_update(dict(it))
            except Exception:  # noqa: BLE001
                logging.getLogger("dewiar.money").exception("семья: правка не ушла")
        return it

    def upsert(self, item):
        """Синхронизация: запись с другого устройства — создать или заменить запись с тем же id -> копия записи.
        said и created своей записи сохраняются; .md переписывается за старый и новый месяц."""
        day = str(item.get("date") or dt.date.today().isoformat())[:10]
        dt.date.fromisoformat(day)
        with self._lock:
            it = next((x for x in self.items if x["id"] == item["id"]), None)
            old = it["date"][:7] if it else day[:7]
            if it is None:
                try:                                    # когда записали на том устройстве (1.1.54: время траты в списке)
                    made = int(item.get("created") or 0)
                except (TypeError, ValueError):
                    made = 0
                it = {"id": item["id"], "created": made if 1_500_000_000 < made <= time.time() + 600 else int(time.time()), "said": ""}
                self.items.append(it)
            it.update(date=day, kind=item.get("kind") if item.get("kind") in ("expense", "income") else "expense",
                      amount=round(float(item.get("amount") or 0), 2), currency=str(item.get("currency") or self.currency()).upper(),
                      category=str(item.get("category") or ""), note=str(item.get("note") or "")[:200])
            self._save([old, day[:7]])
            return dict(it)

    def relabel(self, old, new):
        """Записи в валюте old — в new (сумма та же: исправить ошибочную валюту, №422) -> сколько записей."""
        old, new = str(old or "").upper()[:6], str(new or "").upper()[:6]
        if not old or not new or old == new:
            return 0
        with self._lock:
            hit = [x for x in self.items if (x.get("currency") or "").upper() == old]
            for x in hit:
                x["currency"] = new
            if hit:
                self._save([x["date"][:7] for x in hit])
        return len(hit)

    def delete(self, iid):
        with self._lock:
            it = next((x for x in self.items if x["id"] == iid), None)
            if not it:
                return None
            self.items.remove(it)
            self._save([it["date"][:7]])
        if self.on_delete:
            try:
                self.on_delete(iid)
            except Exception:  # noqa: BLE001
                logging.getLogger("dewiar.money").exception("семья: удаление не ушло")
        return it

    def twin(self, kind, amount, currency=None, date=None, words="", within=900, since=0):  # noqa: C901
        """Та же запись, сделанная только что (за within секунд): вид, сумма (±0,01), валюта и день совпадают, и слова не
        говорят о другой покупке -> копия или None. words — что сказано сейчас (и заметка): в них есть предмет («молоко»),
        а у записи свой («хлеб») — это другая трата той же цены; предмета нет («ты же не записала!») или общий
        («столовую») — та же. Стенд 10.12 (money_no_dup1401): на упрёк модель записывала ту же трату второй раз; повтор
        действия не должен удваивать мир (идемпотентность, план «Качество», шаг 3)."""
        new_w = content_stems(words)
        try:
            amount = round(float(amount), 2)
        except (TypeError, ValueError):
            return None
        cur = (currency or self.currency()).upper()
        day = str(date or dt.date.today().isoformat())[:10]
        now = time.time()
        with self._lock:
            hits = [x for x in self.items if x.get("kind") == kind and abs(float(x.get("amount") or 0) - amount) < 0.011
                    and str(x.get("currency") or "").upper() == cur and x.get("date") == day and now - float(x.get("created") or 0) <= within
                    and not (since and _in_turn(x, since))   # записано в этом же ходе — другая трата
                    and (not new_w or new_w & _item_stems(x))]
        return dict(max(hits, key=lambda x: x.get("created", 0))) if hits else None

    def respelled(self, kind, amount, currency=None, date=None, words="", within=300):
        """Та же трата, только что записанная в ДРУГОЙ валюте (пакет 1481: «потратил на гугл 20 рублей», через минуту «…20
        долларов» — вторая запись вместо поправки): последняя запись за within секунд, вид, сумма и день те же, валюта другая,
        предмет тот же (или не назван) -> копия или None."""
        last = self.last()
        try:
            amount = round(float(amount), 2)
        except (TypeError, ValueError):
            return None
        if not last or time.time() - float(last.get("created") or 0) > within or last.get("kind") != kind \
                or abs(float(last.get("amount") or 0) - amount) > 0.011 or last.get("date") != str(date or dt.date.today().isoformat())[:10] \
                or str(last.get("currency") or "").upper() == (currency or self.currency()).upper():
            return None
        w = " ".join(re.findall(r"[а-яёa-z]{2,}", str(words or "").lower().replace("ё", "е")))
        if not w:
            return dict(last)                              # предмет не назван («…а 20 долларов»)
        hay = f"{last.get('note') or ''} {last.get('said') or ''}".lower().replace("ё", "е")
        return dict(last) if content_stems(w) & _item_stems(last) or w in hay else None

    def last(self):
        """Последняя добавленная запись (для «отмени последнюю трату»)."""
        with self._lock:
            return max(self.items, key=lambda x: x.get("created", 0)) if self.items else None

    def list(self, start=None, end=None):
        """Копии записей с start по end включительно (строки ГГГГ-ММ-ДД), новые сначала."""
        s, e = str(start or "0000"), str(end or "9999")
        with self._lock:
            out = [dict(x) for x in self.items if s <= x["date"] <= e]
        return sorted(out, key=lambda x: (x["date"], x.get("created", 0)), reverse=True)

    def find(self, start=None, end=None, amount=None, text="", currency="", kind="", limit=20):
        """Записи для правки голосом (идея №75): период, сумма (±0,01), слова в заметке или категории, валюта, вид.
        -> копии, новые сначала (не больше limit)."""
        words = [w for w in re.findall(r"[\wё]{3,}", str(text or "").lower().replace("ё", "е"))]
        out = []
        for x in self.list(start, end):
            if amount not in (None, "") and abs(float(x["amount"]) - float(amount)) > 0.011:
                continue
            if currency and x["currency"].upper() != str(currency).upper():
                continue
            if kind in ("expense", "income") and x["kind"] != kind:
                continue
            hay = f"{x.get('note', '')} {x.get('category', '')} {x.get('said', '')}".lower().replace("ё", "е")
            if words and not all(w[:max(3, len(w) - 2)] in hay for w in words):
                continue
            out.append(x)
            if len(out) >= limit:
                break
        return out

    def _in_base(self, x, base):
        """Запись в валюте человека: (валюта, сумма, пересчитана ли, курс точный ли). Курса нет — как есть."""
        c = x["currency"]
        if c == base or not getattr(self, "rates", None):
            return c, x["amount"], False, True
        r, exact = self.rates.rate(c, base, x.get("date") or "")
        if r is None:
            return c, x["amount"], False, True
        return base, round(x["amount"] * r, 2), True, exact

    def list_view(self, start=None, end=None):
        """Записи для студии: у записи в другой валюте — ещё in_base (сумма в валюте человека) и approx."""
        base, out = self.currency(), []
        if getattr(self, "rates", None):
            self.rates.fresh()
        for x in self.list(start, end):
            y = dict(x)
            y["cat"] = show_category(x.get("category"), x.get("kind"), x.get("note"))      # для показа (1.1.52)
            c, v, conv, exact = self._in_base(x, base)
            if conv:
                y.update(in_base=v, base=base, approx=not exact)
            out.append(y)
        return out

    def summary(self, start=None, end=None):
        """Итоги за период: по каждой валюте — доходы, расходы, остаток и категории; days — по дням для первой.
        С 1.1.21 (владелец 02.12: «рубли и доллары будут нормально считаться?») траты в других валютах пересчитаны в
        валюту человека по курсу на день траты (rates.py) и входят в её итоги и категории; в её записи — converted
        (что пересчитано: валюта, вид, исходная сумма, сумма в валюте человека) и approx (курс не на тот день). Курса
        нет — валюта отдельной записью, как раньше. Валюта человека — первой."""
        items = self.list(start, end)
        base = self.currency()
        if getattr(self, "rates", None):
            self.rates.fresh()
        tot, cats, conv, approx, rows = {}, {}, {}, False, []
        for x in items:
            c, v, was, exact = self._in_base(x, base)
            rows.append((x, c, v))
            if was:
                e = conv.setdefault((x["kind"], x["currency"]), [0, 0])
                e[0] += x["amount"]; e[1] += v
                approx = approx or not exact
            k = (x["kind"], c)
            tot[k] = tot.get(k, 0) + v
            ck = (x["kind"], c, show_category(x["category"], x["kind"], x.get("note")))
            cats[ck] = cats.get(ck, 0) + v
        curs = sorted({c for _, c in tot}, key=lambda c: (c != base, c)) or [base]
        by_cur = []
        for c in curs:
            inc, exp = round(tot.get(("income", c), 0), 2), round(tot.get(("expense", c), 0), 2)
            one = {"currency": c, "income": inc, "expense": exp, "balance": round(inc - exp, 2),
                   "expense_cats": sorted([{"name": n, "sum": round(v, 2)} for (k, cc, n), v in cats.items()
                                           if k == "expense" and cc == c], key=lambda x: -x["sum"]),
                   "income_cats": sorted([{"name": n, "sum": round(v, 2)} for (k, cc, n), v in cats.items()
                                          if k == "income" and cc == c], key=lambda x: -x["sum"])}
            if c == base and conv:
                one["converted"] = [{"currency": cc, "kind": k, "sum": round(a, 2), "in_base": round(b, 2)}
                                    for (k, cc), (a, b) in sorted(conv.items())]
                one["approx"] = approx
            by_cur.append(one)
        days = {}
        for x, c, v in rows:
            if c == curs[0]:
                d = days.setdefault(x["date"], {"income": 0, "expense": 0})
                d[x["kind"]] = round(d[x["kind"]] + v, 2)
        return {"from": str(start or ""), "to": str(end or ""), "count": len(items), "by_currency": by_cur, "days": days}

    def answer(self, q):
        """Ответ голосом на вопрос из parse() («сколько я потратил за неделю?») — одна-две фразы."""
        s, e = q["period"]
        sm = self.summary(s.isoformat(), e.isoformat())
        when = _period_words(s, e)
        if not sm["count"]:
            return f"{when.capitalize()} записей о деньгах нет."
        parts = []
        for c in sm["by_currency"]:
            if q.get("category"):
                # и записи прежних версий с категорией «Кафе» — тоже «Кафе и рестораны» (same_category)
                hit = [x for x in c["expense_cats"] + c["income_cats"] if same_category(x["name"], q["category"])]
                total = round(sum(x["sum"] for x in hit), 2)
                parts.append(f"на «{q['category']}» — {fmt(total, c['currency'])}" if hit else
                             f"на «{q['category']}» ничего")
                continue
            if q["kind"] in ("expense", "both") and c["expense"]:
                top = ", ".join(f"{x['name'].lower()} {fmt(x['sum'], c['currency'])}" for x in c["expense_cats"][:3])
                cv = [x for x in c.get("converted") or [] if x["kind"] == "expense"]
                cvs = (f"{'примерно, ' if c.get('approx') else ''}с пересчётом "
                       + ", ".join(fmt(x["sum"], x["currency"]) for x in cv) + " по курсу") if cv else ""
                parts.append(f"расходы {fmt(c['expense'], c['currency'])}" + (f" (больше всего: {top})" if top else "")
                             + (f" — {cvs}" if cvs else ""))
            if q["kind"] in ("income", "both") and c["income"]:
                parts.append(f"доходы {fmt(c['income'], c['currency'])}")
            if q["kind"] == "both":
                parts.append(f"остаток {fmt(c['balance'], c['currency'])}")
        if not parts:
            return f"{when.capitalize()} {'доходов' if q['kind'] == 'income' else 'расходов'} не записано."
        return f"{when.capitalize()}: " + "; ".join(parts) + "."

    def _write_month(self, ym):
        """Переписать «Финансы/ГГГГ-ММ.md» целиком; месяц без записей — файл удаляется. Правки в .md не читаются."""
        if self.ws is None:
            return
        y, m = map(int, ym.split("-"))
        start = dt.date(y, m, 1)
        end = dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1)
        items = self.list(start.isoformat(), end.isoformat())
        base = Path(self.ws.ensure()) / "Финансы"
        base.mkdir(parents=True, exist_ok=True)
        p = base / f"{ym}.md"
        if not items:
            p.unlink(missing_ok=True)
            return
        sm = self.summary(start.isoformat(), end.isoformat())
        lines = [f"# Деньги — {MONTHS_NOM[m - 1]} {y}", "", "_Файл обновляется сам. Добавить: «купил …», «получил …»; "
                 "поправить — в студии, «Календарь» → «Деньги»._", ""]
        for c in sm["by_currency"]:
            lines += [f"**Доходы:** {fmt(c['income'], c['currency'])} · **Расходы:** {fmt(c['expense'], c['currency'])} · "
                      f"**Остаток:** {fmt(c['balance'], c['currency'])}", ""]
            if c["expense_cats"]:
                lines += ["| Категория | Сумма |", "|---|---:|"] + [f"| {x['name']} | {fmt(x['sum'], c['currency'])} |"
                                                                    for x in c["expense_cats"]] + [""]
        lines += ["## Операции", ""]
        for x in items:
            sign = "+" if x["kind"] == "income" else "−"
            lines.append(f"- {x['date'][8:10]}.{x['date'][5:7]} {sign}{fmt(x['amount'], x['currency'])} · {x['category']}"
                         + (f" — {x['note']}" if x["note"] else ""))
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")


MONTHS_NOM = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь",
              "декабрь"]
MONTHS_PREP = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре",
               "декабре"]


def _period_words(s, e):
    """Период словами для ответа: «сегодня», «на этой неделе», «в сентябре», «с 01.09 по 15.09»."""
    d =dt.date.today()
    if s == e == d:
        return "сегодня"
    if s == e == d - dt.timedelta(days=1):
        return "вчера"
    if s == d - dt.timedelta(days=d.weekday()) and e == d:
        return "на этой неделе"
    if s.day == 1 and s.month == d.month and s.year == d.year and e == d:
        return "в этом месяце"
    if s.day == 1 and (e + dt.timedelta(days=1)).day == 1 and s.month == e.month:
        return f"в {MONTHS_PREP[s.month - 1]}"
    if s == d.replace(month=1, day=1):
        return "в этом году"
    return f"с {s:%d.%m} по {e:%d.%m}"


# ---------- 1.1.65: сумма — только из слов человека или с чека (№1401: модель записала 13,71 из старого разговора) ----------

def amounts_in(text):
    """Все суммы, названные в тексте (цифрами и словами, «8 руб 19 коп», «13 71», «2.000», «3к»), -> set(float)."""
    t = " ".join(re.sub(r"[«»\"“”!?]", " ", (text or "").lower().replace("ё", "е")).split())
    t = _thousands(KOP_RX.sub(lambda m: f"{m.group(1)},{int(m.group(2)):02d} руб", t))
    out = set()
    for src in (t, _spoken(t)):
        for m in re.finditer(r"(?<![\d])(\d[\d ]*(?:[.,]\d{1,2})?)\s*(к(?![а-яё])|k(?![a-z])|тыс\w*|тыщ\w*|млн|миллион\w*)?", src):
            mul = 1_000_000 if (m.group(2) or "").startswith(("млн", "миллион")) else 1000 if m.group(2) else 1
            for raw in {m.group(1).strip(), *m.group(1).split()}:
                try:
                    out.add(round(float(raw.replace(" ", "").replace(",", ".")) * mul, 2))
                except ValueError:
                    pass
    for m in re.finditer(r"(?<![а-яё])(?:" + "|".join(list(UNITS) + list(SCALES) + ["полторы", "полтора"]) + r")(?![а-яё])", t):
        n, _ = words_to_number(t[m.start():])
        if n:
            out.add(round(n, 2))
    return out


def _derived(xs):
    """Суммы, которые модель честно посчитала из названных: «3 кофе по 5» → 15, «890 и 1250» → 2140."""
    xs = sorted(xs)[:12]
    out = set(xs)
    out.update(round(a * b, 2) for i, a in enumerate(xs) for b in xs[i + 1:])
    if len(xs) > 1:
        out.add(round(sum(xs), 2))
    return out


def grounded(amount, *texts):
    """Сумма названа человеком (в одном из текстов)? Модель не придумывает трату за человека."""
    try:
        a = round(float(amount), 2)
    except (TypeError, ValueError):
        return False
    return any(abs(a - x) < 0.006 for t in texts if t for x in _derived(amounts_in(t)))


# Чек на фото читает программа одним вопросом к модели со зрением (тот же текст — moneyparse.js RECEIPT_ASK)
RECEIPT_ASK = ("На фото — кассовый чек? Ответь только JSON, без пояснений: {\"receipt\": true, \"total\": число — ИТОГО к оплате, "
               "\"currency\": \"BYN\", \"RUB\", \"USD\", \"EUR\" или \"\", \"shop\": название магазина или \"\", "
               "\"date\": \"ГГГГ-ММ-ДД\" или \"\", \"items\": [до 5 главных покупок словами]}. Если это не чек или итог не виден — "
               "{\"receipt\": false}.")


def receipt_of(text, default_currency="BYN", today=None):
    """Ответ модели на RECEIPT_ASK -> {"op": "add", …, "shop"} или None (не чек, итога нет, ответ не JSON)."""
    import json as _json
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = _json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("receipt") is False:
        return None
    try:
        total = round(float(str(d.get("total")).replace(" ", "").replace(",", ".")), 2)
    except (TypeError, ValueError):
        return None
    if not 0 < total < 1_000_000:
        return None
    shop = " ".join(str(d.get("shop") or "").split())[:40]
    items = [str(x) for x in (d.get("items") or []) if str(x).strip()][:5] if isinstance(d.get("items"), list) else []
    cur = str(d.get("currency") or "").upper()
    if cur not in CURRENCIES:
        cur = default_currency
    td = today or dt.date.today()
    day = td
    try:
        d_ = dt.date.fromisoformat(str(d.get("date") or "")[:10])
        if td - dt.timedelta(days=60) <= d_ <= td:          # дата с чека — если правдоподобна (не будущее, не старше 2 месяцев)
            day = d_
    except ValueError:
        pass
    cat = _category(" ".join(items) + " " + shop, "expense")
    if cat == "Другое" and re.search(r"магазин|маркет|супер|гипер|универсам|евроопт|санта|гиппо|корона|пятёрочк|пятерочк|магнит|лента|ашан|дикси|перекр[её]ст", shop.lower()):
        cat = "Продукты"
    return {"op": "add", "kind": "expense", "amount": total, "currency": cur, "category": cat,
            "note": (shop or (items[0] if items else "чек"))[:80], "date": day.isoformat(), "shop": shop}
