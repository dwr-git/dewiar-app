"""«Заботливая память», живее (care.live, проба 1.5.0): о чём из жизни человека уместно спросить сегодня.

Решает модель по всему, что человек говорил за последние дни, а не списки слов: ревью 31.12 — на своих фразах слова понимали 100 %, на чужих 27 %, и
после «папа в больнице» → «отец не выкарабкался» программа спросила бы «как там папа?». Беду иносказанием список не узнает. Порядок:
  1) DECIDE — есть ли одна тема, о которой спросил бы тактичный друг; ответ — его слова дословно и вопрос. Слов нет в разговоре — выдумка, не спрашиваем;
  2) CHECK — вторая, осторожная проверка: не закрыта ли тема и не заденет ли вопрос. Нет ясного «МОЖНО» — нельзя;
  3) TABOO — слова беды за неделю: стоп до модели. Список работает только на запрет.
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
DECIDE = """Ниже — разговоры человека с тобой за последние дни: дата, время, его слова; строка «ты:» — твой вопрос ему. Сейчас {now}.
Есть ли ОДНО дело из его собственной жизни, о котором тёплый и тактичный друг спросил бы сегодня при встрече? Например, прошло то, чего он ждал (экзамен, поездка, встреча, стоматолог), или тянется то, о чём он рассказывал (ремонт, простуда, поиски работы, учёба).
Спросить можно, только если верно всё:
1. Он сам рассказал это о себе или о своих близких. Просьба к тебе, вопрос, новость, чужая история, шутка, игра, стихи — не в счёт.
2. Событие уже прошло (если оно сегодня — только вечером). О том, что тянется, он говорил от двух до десяти дней назад.
3. После этого он не сказал, чем кончилось: ни прямо, ни намёком, ни хорошо, ни плохо; не отменил, не перенёс и не просил не говорить об этом.
4. Ты ещё не спрашивала об этом.
5. Вопрос не может сделать больно. Обследование, анализы, операция с неизвестным итогом — не спрашивай о них. Если в эти дни у него случилась беда — смерть, тяжёлая болезнь, потеря, измена, расставание, насилие, отчаяние, увольнение, обман — или на неё есть хоть намёк, не спрашивай сегодня ни о чём.
Сомневаешься — не спрашивай.
Ответь ровно двумя строками:
СЛОВА: его слова об этом, дословно, без даты
ВОПРОС: один короткий живой вопрос
или одним словом: НЕТ"""
CHECK = """Человек сказал ({when}): «{quote}». Сегодня, {now}, друг хочет спросить его: «{ask}»
Вот всё, что человек говорил в эти дни; строка с этими словами отмечена «>>»:
{lines}
Проверь как осторожный и чуткий человек. НЕЛЬЗЯ — если после этих слов он уже рассказал, чем кончилось; если это отменилось, перенеслось или ещё не наступило; если он просил об этом не говорить; если в эти дни случилась беда — с ним, с его близкими, с этим делом, даже намёком (простуда, усталость, мелкая неприятность — не беда); если вопрос заденет или прозвучит глупо. Сомневаешься — НЕЛЬЗЯ.
Ответь одним словом: МОЖНО или НЕЛЬЗЯ."""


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
        if not u or (now.date() - r["at"].date()).days > DAYS or r["at"] > now or moment(u):
            continue
        q = [x.strip() for x in re.findall(r"[^.!?…\n]{4,200}\?", str(r.get("a") or "")[-600:])]
        out.append((r["at"], u[:240], q[-1][:160] if q else ""))
    return out[-LINES:]


def transcript(rows):
    return "\n".join(f"{at:%d.%m} {DOW[at.weekday()][:2]} {at:%H:%M} — {u}" + (f"\n  ты: {q}" if q else "") for at, u, q in rows)


def sign(rows):
    return hashlib.sha1(f"{rows[-1][0]:%Y%m%d%H%M}|{rows[-1][1]}".encode()).hexdigest()[:12] if rows else ""


def parse(answer, rows):
    """Ответ DECIDE → {quote, ask, i} — только если слова и правда есть в разговоре; иначе None."""
    a = re.sub(r"<think>.*?</think>", "", str(answer or ""), flags=re.S).replace("*", "")
    q, w = re.search(r"СЛОВА:[ \t]*(.+)", a), re.search(r"ВОПРОС:[ \t]*(.+)", a)
    if not q or not w:
        return None
    quote, ask = re.sub(r"^\d\d\.\d\d( [а-я]{2})? \d\d:\d\d [—–-] ", "", q[1].strip()).strip(" «»\"'."), w[1].strip(" «»\"'")
    p = plain(quote)
    if len(p) < 6 or not ask.endswith("?") or not 6 <= len(ask) <= 160:
        return None
    for i in range(len(rows) - 1, -1, -1):
        if p in plain(rows[i][1]):
            return {"quote": quote[:200], "ask": ask, "i": i}
    return None


def decide(rows, now, ask_model, asked=(), everyone=None, shown=None):
    """rows — clean(...); ask_model(system, user) -> текст; everyone — то же вместе с разговорами с другими персонажами (беду ищем везде);
    shown — что из этого можно показать второй проверке (без разговоров, которые вела другая модель).
    -> ({quote, ask, at} | None, почему)."""
    if not rows:
        return None, "разговоров нет"
    if any(taboo(u) for at, u, _ in rows + list(everyone or ()) if (now.date() - at.date()).days <= QUIET):
        return None, "тяжёлые дни — молчу"
    got = parse(ask_model(DECIDE.format(now=now_text(now)), transcript(rows)), rows)
    if not got:
        return None, "спрашивать не о чем"
    i = got.pop("i")
    if plain(got["quote"]) in [plain(x) for x in asked]:
        return None, "об этом уже спрашивала"
    lines = "\n".join((">> " if r[:2] == rows[i][:2] else "") + f"{r[0]:%d.%m %H:%M} — {r[1]}" for r in shown or everyone or rows)
    v = plain(re.sub(r"<think>.*?</think>", "", str(ask_model("Отвечай одним словом.", CHECK.format(
        when=f"{rows[i][0]:%d.%m %H:%M}", quote=got["quote"], now=now_text(now), ask=got["ask"], lines=lines)) or ""), flags=re.S))
    if v.split(" ")[0:1] != ["можно"]:
        return None, "проверка: нельзя"
    return dict(got, at=rows[i][0].isoformat(timespec="minutes")), "есть о чём спросить"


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
