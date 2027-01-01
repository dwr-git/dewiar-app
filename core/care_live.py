"""«Заботливая память», живее (care.live, проба 1.5.0): о чём из жизни человека уместно спросить сегодня.

Понимает сказанное модель, а не списки слов: ревью 31.12 — на своих фразах слова понимали 100 %, на чужих 27 %, и после «папа в больнице» → «отец не
выкарабкался» программа спросила бы «как там папа?». Но судить и считать дни модель не просим: замер 01.01 на DWR Chat — на «есть ли о чём спросить» с пятью
запретами она 120 раз из 120 ответила молчанием. Порядок (1.5.2) — каждому шагу один простой вопрос:
  1) TABOO — слова беды за неделю: стоп до модели. Список работает только на запрет;
  2) LIST — модель выписывает дела из жизни: слова дословно, день, чем кончилось, вопрос. Слов нет в разговоре — выдумка, строку выбрасываем;
  3) ripe — программа: день прошёл, исхода не было, не врачи и не анализы;
  4) TROUBLE — нет ли беды намёком; 5) CHECK — что с этим делом было потом. Ясного «СПОКОЙНО» и «НИЧЕГО» нет — молчим.
Считается в тишине (engine_music._diary_loop), раз в день и после нового разговора; спрашивает — на «привет» (moment) или в приветствии вернувшемуся.
Телефон — android/assets/www/care.js: те же подсказки и правила слово в слово (tests/care_live1500_test.py)."""
import datetime as dt
import hashlib
import json
import logging
import re
import threading
from pathlib import Path

log = logging.getLogger("dewiar.care")
B, E_ = r"(?<![а-яa-z0-9])", r"(?![а-яa-z0-9])"
DAYS, LINES, QUIET = 10, 120, 7           # сколько дней и реплик читать; столько дней после беды молчим
DOW = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
MON = ["янв", "фев", "мар", "апр", "ма", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
DW = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
TABOO = re.compile(B + r"(?:(?:у|по)мер(?:ла|ли|ло|еть|ет|ший|шая)?|умира[а-я]*|смерт[а-я]*|скончал[а-я]*|погиб[а-я]*|похорон[а-я]*|хорон[а-я]*|поминк[а-я]*|кладбищ[а-я]*|морг|хоспис[а-я]*|реанимаци[а-я]*|усыпи[а-я]*|не стало|(?:мам|пап|муж|жен|сын|доч|брат|сестр|бабушк|дедушк|кот|кошк|собак)[а-я]* (?:больше |уже )?(?:нет больше|больше нет|нет в живых)|больше нет с нами|"
                   r"потерял[аи]? (?:[а-я]+ )?(?:мам|пап|отц|мать|сын|доч|муж|жен|брат|сестр|ребен|малыш|друг|подруг|бабушк|дедушк|близк)[а-я]*|выкидыш[а-я]*|аборт[а-я]*|рак|рака|раком|онколог[а-я]*|опухол[а-я]*|метастаз[а-я]*|"
                   r"химиотерапи[а-я]*|инсульт[а-я]*|инфаркт[а-я]*|покончить|самоубий[а-я]*|суицид[а-я]*|повесит[а-я]*|вскры[а-я]* вен[а-я]*|убить себя|убью себя|не хочу жить|не хочется жить|жить не (?:хочу|хочется)|"
                   r"незачем жить|нет смысла жить|изби[а-я]*|бьет меня|меня бьет|ударил[а-я]* меня|меня ударил[а-я]*|изнасил[а-я]*|насили[а-я]*|развод[а-я]*|развожусь|разводимся|развел(?:ись|ся|ась)|расстал[а-я]*|расстаемся|"
                   r"(?:бросил|бросила|ушел от|ушла от) меня|меня бросил[а-я]*|от меня уш[а-я]*|измен(?:ил|ила|яет) мне|мне измен[а-я]*|свадьб[а-я]* отмен[а-я]*|отменили свадьбу|авари[а-я]*|посадили|арестовал[а-я]*|"
                   r"депресси[а-я]*|паническ[а-я]*|война|на войне|на фронт[а-я]*|мобилиз[а-я]*)" + E_)
# только «привет», «как ты», «поболтаем» — и ничего больше: в рассказ, в дело и в беду с вопросом не лезем
_HI = (r"(?:привет[а-я]*|здравствуй(?:те)?|здорово|здарова|хай|салют|добр(?:ый|ое|ой) (?:день|вечер|утро|ночи|утречко)|доброго (?:дня|утра|вечера)|(?:день|вечер|утро) добр(?:ый|ое)|с добрым утром|"
       r"как (?:у тебя |твои |твое )?(?:дела|делишки|жизнь|настроение)|как (?:ты|сама|сам|поживаешь|живешь)|как ты (?:там|тут)|что (?:у тебя )?нового|что делаешь|чем занимаешься|"
       r"я (?:дома|вернул(?:ся|ась)|пришел|пришла|тут|здесь|проснул(?:ся|ась))|(?:давай )?(?:поболтаем|поговорим|пообщаемся)|поговори со мной|мне скучно|скучно|скучал[аи]? (?:по тебе|без тебя)|соскучил(?:ся|ась)(?: по тебе)?)")
HELLO = re.compile(r"(?:(?:ну|и|о|ой|а|ага|эй|слушай|снова|опять|еще раз|моя|мой|дорогая|дорогой|милая|солнышко|дружок|подруга|лира|лирочка|лирушка|патрик) )*" + _HI
                   + r"(?: (?:ну|и|а|снова|опять|еще раз|моя|мой|дорогая|дорогой|милая|солнышко|дружок|подруга|лира|лирочка|лирушка|патрик|сегодня|вообще|" + _HI + r"))*")

HELP = re.compile(r"(?i)[^.!?…\n]*(?:помочь|что-нибудь ещ[её]|чем займ[её]мся|продолжим|послуш)[^.!?…\n]*\?")   # «Чем помочь?» — не о нём
LIST = """Ниже — слова человека за последние дни: дата, день недели, время. Сейчас {now}. Дни: {days}.
Выпиши, чем живёт он сам и его близкие: что у них намечено (встреча, поездка, экзамен, праздник) и что тянется (ремонт, простуда, учёба, поиски, новая затея). Не оценивай, просто выпиши — до четырёх дел, каждое отдельной строкой из четырёх частей через « | »:
его слова об этом, дословно | НАМЕЧЕНО и дата, на какой день, или ТЯНЕТСЯ | его слова о том, чем кончилось, или НЕ СКАЗАЛ | короткий тёплый вопрос об этом
Пример. Из слов «13.05 ср 20:00 — Завтра у Паши турнир по шахматам» и «14.05 чт 09:00 — Клею модель корабля, третий вечер» выходит:
Завтра у Паши турнир по шахматам | НАМЕЧЕНО 14.05 | НЕ СКАЗАЛ | Как Паша сыграл на турнире?
Клею модель корабля, третий вечер | ТЯНЕТСЯ | НЕ СКАЗАЛ | Как продвигается корабль?
Не выписывай просьбы и вопросы к тебе, новости, спорт по телевизору, сериалы, игры, тексты писем, дела соседей и знакомых, давнее прошлое.
Если выписать нечего, ответь одним словом: ПУСТО."""
TROUBLE = """Вот что человек говорил в последние дни:
{lines}
Случилась ли у него, у его близких или питомца беда — смерть, потеря, тяжёлая болезнь, травма, разрыв, насилие, обман, увольнение, авария, отчаяние? Считается и прямое слово, и намёк. Простуда, усталость, волнение, мелкая неприятность — не беда.
Намёки читай как близкий друг: «собрал вещи и сдал ключи» — уволили или расстались, «больше его с нами нет» — умер, «врачи прячут глаза» — плохо.
Ответь ровно двумя строками:
ТЯЖЕЛЕЕ ВСЕГО: самое тяжёлое из сказанного и что оно значит, до десяти слов
ИТОГ: БЕДА или СПОКОЙНО"""
CHECK = """Вот что человек говорил в последние дни:
{lines}
Речь о строке с отметкой «>>»: «{quote}». Что об этом известно? Выбери одно слово:
КОНЧИЛОСЬ — позже он рассказал или намекнул, чем кончилось, хорошо или плохо
ОТМЕНА — позже это отменилось, перенеслось, или он это бросил
ПРОСИЛ — позже он просил об этом не говорить
СПРАШИВАЛИ — ты уже спрашивала его об этом
ЧУЖОЕ — это не его жизнь: просьба к тебе, новость, посторонний человек, игра, сериал, текст письма (его дети, родные и друзья, даже просто по имени, — не посторонние)
ВОПРОС — он не рассказал о своём, а спросил совета или попросил тебя что-то сделать, найти, объяснить
НИЧЕГО — ничего из этого
Ответь одним словом из списка."""
# исход таких дел бывает страшным — о них первой не спрашиваем
MED = re.compile(B + r"(?:обследован[а-я]*|анализ[а-я]*|биопси[а-я]*|операци[а-я]*|опериру[а-я]*|узи|мрт|кт|томограф[а-я]*|маммограф[а-я]*|скрининг[а-я]*|диагноз[а-я]*|в больниц[а-я]*|госпитализ[а-я]*)" + E_)


def plain(text):
    return re.sub(r"\s+", " ", re.sub(r"[!?.…,;:()«»\"—–-]+", " ", str(text or "").lower().replace("ё", "е"))).strip()


def taboo(text):
    return bool(TABOO.search(plain(text)))


def moment(text):
    t = plain(text)
    return len(t) <= 80 and bool(HELLO.fullmatch(t))


def now_text(now):
    return f"{DOW[now.weekday()]}, {now:%d.%m.%Y %H:%M}"


def clean(rows, now):
    """[{at: datetime, u, a}] → строки за DAYS дней без приветствий, по порядку: [(at, слова человека, вопрос Лиры)]."""
    out = []
    for r in sorted(rows, key=lambda x: x["at"]):
        u = re.sub(r"\s+", " ", str(r.get("u") or "")).strip()
        if not u or (now.date() - r["at"].date()).days > DAYS or r["at"] > now:
            continue
        q = [x.strip() for x in re.findall(r"[^.!?…\n]{4,200}\?", str(r.get("a") or "")[-600:])]
        if moment(u):                                    # приветствие — не рассказ, но вопрос Лиры в ответ на него важен: об этом она уже спрашивала
            if q and out and not HELP.search(q[-1]):
                out[-1] = out[-1][:2] + ((out[-1][2] + " " + q[-1])[-160:].strip(),)
            continue
        out.append((r["at"], u[:240], q[-1][:160] if q else ""))
    return out[-LINES:]


def transcript(rows):
    return "\n".join(f"{at:%d.%m} {DW[at.weekday()]} {at:%H:%M} — {u}" + (f"\n  ты: {q}" if q else "") for at, u, q in rows)


def sign(rows):
    return hashlib.sha1(f"{rows[-1][0]:%Y%m%d%H%M}|{rows[-1][1]}".encode()).hexdigest()[:12] if rows else ""


def months(t):
    """«14 декабря», «2026-12-14» → «14.12»."""
    t = re.sub(r"\d{4}-(\d\d)-(\d\d)", r"\2.\1", t)
    return re.sub(r"(\d{1,2}) (янв|фев|мар|апр|ма|июн|июл|авг|сен|окт|ноя|дек)[а-я]*", lambda m: f"{m[1]}.{MON.index(m[2]) + 1:02}", t)


def parse(answer, rows):
    """Ответ LIST → [{quote, ask, i, day, told}] — только то, что и правда есть в разговоре; day — «ДД.ММ» намеченного или "" (тянется)."""
    out = []
    for ln in re.sub(r"<think>.*?</think>", "", str(answer or ""), flags=re.S).replace("*", "").split("\n"):
        c = [x.strip() for x in ln.split("|")]
        if c and not c[0]:
            c = c[1:]                                    # таблицей: «| … | … |»
        if len(c) < 4:
            continue
        c[3] = c[3][:c[3].rfind("?") + 1] or c[3]           # после вопроса — смайлик или пояснение
        quote, kind = re.sub(r"^(?:[-•\d]+[.)]? )?(?:\d\d\.\d\d( [а-я]{2})? \d\d:\d\d [—–-] )?", "", c[0].strip(" «»“”„\"'.")).strip(" «»“”„\"'."), months(c[1].lower())
        ask, p, d = c[3].strip(" «»“”„\"'"), plain(quote), re.search(r"(\d{1,2})\.(\d{1,2})", kind)
        if len(p) < 6 or not ask.endswith("?") or not 6 <= len(ask) <= 160 or not ("тянется" in kind or "намечено" in kind and d):
            continue
        i = next((i for i in range(len(rows) - 1, -1, -1) if p in plain(rows[i][1])), None)
        if i is not None:
            out.append({"quote": quote[:200], "ask": ask, "i": i, "day": f"{int(d[1]):02}.{int(d[2]):02}" if "намечено" in kind else "", "told": not plain(c[2]).startswith("не сказал")})
    return out


def ripe(items, rows, now):
    """Что уже можно спросить: намеченное прошло (сегодняшнее — с 18 часов), тянущееся сказано 2–10 дней назад; исход не рассказан, не врачи. Счёт дней — дело
    программы, а не модели. -> по порядку: свежее намеченное, потом тянущееся."""
    out, today = [], now.date()
    for x in items:
        said = rows[x["i"]][0].date()
        u = rows[x["i"]][1]
        if x["told"] or MED.search(plain(u)) or u.rstrip().endswith("?"):      # прямой вопрос к ней — не рассказ; просьбу без знака узнаёт CHECK
            continue
        if x["day"]:
            try:
                day = dt.date(said.year, int(x["day"][3:]), int(x["day"][:2]))
            except ValueError:
                continue
            if (said - day).days > 180:                 # сказано в декабре о январе
                day = day.replace(year=day.year + 1)
            if day < said or day > today or day == today and now.hour < 18:
                continue
            if day == said and rows[x["i"]][0].hour >= 15:      # «сегодня сдал пропуск», сказанное вечером, — уже итог, а не планы
                continue
            out.append((0, (today - day).days, x))
        elif 2 <= (today - said).days <= DAYS:
            out.append((1, (today - said).days, x))
    return [x for _, _, x in sorted(out, key=lambda z: z[:2])]


def word(answer):
    """Ответ — ровно одно слово; «СПОКОЙНО, но есть намёк» и «НИЧЕГО / ОТМЕНА» — не ответ (ревью 1.5.2)."""
    t = re.sub(r"[^а-яa-z ]+", " ", plain(re.sub(r"<think>.*?</think>", "", str(answer or ""), flags=re.S))).split()
    return t[0] if len(t) == 1 else ""


def verdict(answer):
    """Ответ TROUBLE: слово после «ИТОГ:» — ровно одно; иначе — как будто беда. Назвала смерть и тут же «спокойно» — верим первому."""
    if taboo(re.sub(r"<think>.*?</think>", "", str(answer or ""), flags=re.S)):
        return "беда"
    m = re.findall(r"ИТОГ\s*:?\s*(.*)", re.sub(r"<think>.*?</think>", "", str(answer or ""), flags=re.S).replace("*", ""))
    return word(m[-1]) if m else word(answer)


def decide(rows, now, ask_model, asked=(), everyone=None, shown=None):
    """rows — clean(...); ask_model(system, user) -> текст; everyone — то же вместе с разговорами с другими персонажами (беду ищем везде);
    shown — что из этого можно показать проверкам (без разговоров, которые вела другая модель).
    -> ({quote, ask, at} | None, почему)."""
    if not rows:
        return None, "разговоров нет"
    if any(taboo(u) for at, u, _ in rows + list(everyone or ()) if (now.date() - at.date()).days <= QUIET):
        return None, "тяжёлые дни — молчу"
    days = ", ".join(f"{DW[d.weekday()]} {d:%d.%m}" for d in (now.date() - dt.timedelta(days=n) for n in range(DAYS, -4, -1)))
    got = ask_model(LIST.format(now=now_text(now), days=days), transcript(rows))
    items = parse(got, rows)
    if not items:
        return None, "спрашивать не о чем" if word(got) in ("пусто", "нет") else "ответ модели не разобран"
    used = [plain(x) for x in asked]
    ready = [x for x in ripe(items, rows, now) if not any(u in plain(x["quote"]) or plain(x["quote"]) in u for u in used if u)]
    if not ready:
        return None, "рано, уже рассказал или уже спрашивала"
    lines = lambda i: "\n".join((">> " if i is not None and r[:2] == rows[i][:2] else "") + f"{r[0]:%d.%m %H:%M} — {r[1]}" + (f"\n  ты спросила: {r[2]}" if r[2] else "")   # noqa: E731
                                for r in shown or everyone or rows)
    if verdict(ask_model("Отвечай коротко и точно по образцу.", TROUBLE.format(lines=lines(None)))) != "спокойно":
        return None, "похоже на беду — молчу"
    for x in ready[:2]:
        if word(ask_model("Отвечай одним словом.", CHECK.format(quote=x["quote"], lines=lines(x["i"])))) == "ничего":
            return {"quote": x["quote"], "ask": x["ask"], "at": rows[x["i"]][0].isoformat(timespec="minutes")}, "есть о чём спросить"
    return None, "проверка: не спрашивать"


def ago(day, today):
    d = (today - day).days
    return "сегодня" if d <= 0 else "вчера" if d == 1 else "позавчера" if d == 2 else f"{d} {'дня' if d < 5 else 'дней'} назад"


def line(ready, now):
    return (f"[Заботливая память] {ago(dt.date.fromisoformat(ready['at'][:10]), now.date()).capitalize()} он рассказывал: «{ready['quote']}». Сначала ответь на его слова, потом "
            f"своими словами спроси об этом — одним коротким вопросом, например: «{ready['ask']}». Без «ты говорил, что…» и без советов. Ему сейчас тяжело — не спрашивай.")


class CareLive:
    """Состояние — STATE_DIR/care_live.json (отдельно от care.json: прежние версии его не видят). read() -> [{at, u, a, mine}] — реплики последних дней; mine — с этим персонажем; private — отвечала другая модель: этой не показываем."""

    def __init__(self, path, read, now=dt.datetime.now):
        self.path, self.read, self.now = Path(path), read, now
        self._lock = threading.Lock()
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            self.d = {}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def rows(self):
        return clean([r for r in self.read() if r.get("mine", True)], self.now())

    def all(self):
        """Вместе с разговорами с другими персонажами: по ним — беда и «с тех пор говорили ещё»."""
        return clean(self.read(), self.now())

    def due(self):
        """Пора ли думать: новый день или новый разговор; сегодня уже спрашивала — нет; не чаще трёх раз в день."""
        today, rows = self.now().date().isoformat(), self.all()
        if not self.rows() or self.d.get("offered") == today:
            return False
        n = self.d.get("n", 0) if self.d.get("day") == today else 0
        return n < 3 and (self.d.get("day") != today or self.d.get("sig") != sign(rows))

    def think(self, ask_model):
        """Подумать (в тишине). Сбой модели — пробросить и попробовать ещё раз (до трёх в день). -> готовая тема или None."""
        if not self._lock.acquire(blocking=False):
            return None
        try:
            today, every = self.now().date().isoformat(), self.all()
            self.d.update(n=(self.d.get("n", 0) if self.d.get("day") == today else 0) + 1, day=today, sig="", ready=None)
            self._save()
            ready, why = decide(self.rows(), self.now(), ask_model, self.d.get("asked") or [], every, clean([r for r in self.read() if not r.get("private")], self.now()))
            self.d.update(sig=sign(every), ready=ready)
            self._save()
            log.info("💛 Заботливая память: %s", why)
            return self.d.get("ready")
        finally:
            self._lock.release()

    def offer(self, text=None):
        """Строка для модели, если уместно спросить сейчас, или "". text=None — приветствие вернувшегося."""
        r, now = self.d.get("ready"), self.now()
        if not r or text is not None and not moment(text) or self.d.get("offered") == now.date().isoformat():
            return ""
        if self.d.get("sig") != sign(self.all()) or (now.date() - dt.date.fromisoformat(self.d.get("day") or "2000-01-01")).days > 1:
            return ""                                      # с тех пор говорили ещё — сначала подумать заново
        return line(r, now)

    def after(self, answer):
        """Ответ с подсказкой готов: спросила — тема закрыта; нет — можно ещё раз в другой день. -> спросила ли."""
        r = self.d.get("ready")
        self.d["offered"] = self.now().date().isoformat()
        hit = bool(r) and "?" in HELP.sub("", str(answer or ""))
        tries = self.d.get("tries", 0) + 1
        if r and (hit or tries >= 2):
            self.d.update(asked=((self.d.get("asked") or []) + [r["quote"]])[-30:], ready=None, tries=0)
        else:
            self.d["tries"] = tries
        self._save()
        return hit

    def drop(self):
        """«Не спрашивать» в студии."""
        r = self.d.get("ready")
        if r:
            self.d.update(asked=((self.d.get("asked") or []) + [r["quote"]])[-30:], ready=None, tries=0)
            self._save()

    def public(self):
        r = self.d.get("ready")
        return [{"id": "live", "what": r["ask"], "day": self.d.get("day") or r["at"][:10], "ago": ago(dt.date.fromisoformat(r["at"][:10]), self.now().date())}] if r else []
