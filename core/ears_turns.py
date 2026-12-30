"""Слух — очередь в разговоре (1.4): кто сейчас говорит, со мной ли и договорил ли (часть Engine).

Владелец 29.12: «с Алисой поговорить можно, а с нашей Лирой пока нет: то не слушает, то не так понимает». Разговорный стенд
(tools/talkbench) воспроизвёл четыре причины, и слой у них один — Лира решала по тишине и громкости, а не по смыслу:
  • любой голос дольше 0,8 с обрывал ответ, а «мне ли это» выяснялось потом (разговор коллег уходил вопросом);
  • «ага, понятно» посреди рассказа — и рассказ не продолжался;
  • пауза на подумать посреди просьбы — ответ на половину, остальное пропадало;
  • «на семь… ой нет, на восемь» — поправка пропадала.
Теперь наоборот: голос поверх ответа — ПАУЗА (плеер ждёт на том же месте), распознаём, решаем (turn_words, при сомнении —
короткий вопрос модели «кому это?»), и только потом: продолжаем с того же места или отвечаем.

Выключатель — audio.turns (True); False — прежнее поведение. Проверка — tests/turns1400_test.py, стенд — tools/talkbench."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
from acts_base import confirm_word
from engine_base import ack_phrase, is_sleep_phrase, late_follow_ok

EARLY_S = 1.6              # столько речи поверх ответа — первая попытка понять, кому это
STEP_S = 2.0               # дальше — раз в столько
HOLD_QUIET_S = 3.5         # голос стих, а решение ещё не готово — столько тишины, потом рассказ продолжается
HOLD_LOST_S = 2.0          # голос стих, а фраза так и не закончилась (микрофон выключили, сменилось устройство)
JOIN_LOST_S = 2.5          # ход отменили ради продолжения, а его нет столько тишины — отвечаю на первую часть
HOLD_MAX_S = 9.0           # дольше на паузе не стоим: решаем по тому, что есть
QUIET_S = 60.0             # рядом говорят не со мной — столько перебить можно только именем или «стоп»
JOIN_S = 0.35              # заговорил сразу после конца фразы — он не договорил, это была пауза на вдох
JOIN_SOFT_S = 4.0          # позже, пока я думаю: ответ готовлю дальше, а сказанное сначала понимаю — мне ли (_join_ask)
JOIN_OPEN_S = 4.0          # …а если фраза явно оборвана («найди мне в…») — ждём продолжения дольше
JOIN_MAX = 2               # больше двух раз одну просьбу не склеиваем: телевизор рядом не должен отменять ответ снова и снова
WAIT_MORE_S = 1.4          # фраза явно не закончена («найди мне в…») — столько ждём продолжения
EARLY_FRAMES = 8           # ≈ 0,26 с тишины внутри фразы — распознаём сказанное заранее
EARLY_FAR = 12             # …на сервере — позже (≈ 0,38 с)
EARLY_END = 13             # ≈ 0,42 с — конец фразы, если по словам она закончена
FAR = 0.3                  # во столько раз тише спросившего — говорит кто-то другой, подальше

# отклики слушателя: «я слушаю, продолжай» — не вопрос и не просьба замолчать
_BACK = {"угу", "ага", "мм", "ммм", "хм", "гм", "да", "интересно", "здорово", "классно", "прикольно", "круто", "супер", "вау", "ого", "ух",
         "правда", "серьезно", "понятно", "ясно", "точно", "верно", "согласен", "согласна", "хорошо", "ладно", "ок", "окей", "отлично",
         "класс", "смешно", "забавно", "надо", "же", "ничего", "себе", "вот", "это", "как", "ну", "так", "а", "и", "очень", "понял", "поняла", "ох", "эх",
         "дальше", "продолжай", "ты", "дела", "мило", "жесть", "слушаю",
         "yeah", "yes", "yep", "right", "wow", "cool", "nice", "really", "interesting", "okay", "ok", "great", "oh", "hm", "hmm", "mm", "mhm", "uh", "huh",
         "i", "see", "got", "it", "sure", "go", "on", "sounds", "good"}
_BACK_KEY = _BACK - {"надо", "же", "ничего", "себе", "вот", "это", "как", "ну", "так", "а", "и", "очень", "ты", "дела", "i", "it", "on", "go", "got"}
_BACK_SET = {"надо же", "ничего себе", "ну надо же", "вот это да", "вот как", "ну и ну", "вот оно что", "ну и дела", "вот это дела", "go on", "got it"}

# на этих словах русская фраза не кончается: предлог, союз, частица, «мне»
_DANGLE = {"в", "во", "на", "с", "со", "к", "ко", "о", "об", "обо", "от", "до", "из", "у", "по", "за", "под", "над", "при", "про", "для", "без", "через",
           "между", "перед", "около", "после", "и", "или", "а", "но", "что", "чтобы", "чтоб", "если", "когда", "потому", "который", "которая",
           "которое", "которые", "как", "где", "не", "ни", "мой", "мою", "моё", "мое", "мои", "этот", "эту", "самый", "самую", "очень",
           "например", "ну", "эээ", "ээ", "эм", "короче", "типа"}
_DANGLE_OK = re.compile(r"(?:что это|как это|и что|а что|ну и как|это как|зачем это|где это|кто это|включи это|сделай это|покажи это|запомни это|не это|"
                        r"а если|потому что|что и как|кто где|или не|или как|или что|ты где|я где|это где|это что|который|и как|ну как|а как|как)$")
# просьба, у которой ещё нет предмета: глагол и одни «обстоятельства» («найди мне в интернете», «напомни завтра в шесть»)
_VERB = (r"(?:напомни|запиши|найди|поищи|поставь|включи|напиши|отправь|расскажи|подскажи|посоветуй|добавь|создай|переведи|узнай|"
         r"посчитай|запомни|купи|закажи|прочитай|объясни)")
_CIRC = (r"(?:мне|нам|пожалуйста|ка|лира|завтра|сегодня|послезавтра|утром|днем|вечером|ночью|утра|дня|вечера|ночи|потом|срочно|быстро|ещё|еще|"
         r"в интернете|в сети|в браузере|на компьютере|на телефоне|в (?:понедельник|вторник|среду|четверг|пятницу|субботу|воскресенье)|"
         r"через (?:час|полчаса|минуту|(?:\d+|[а-я]+) (?:минут[уы]?|час(?:а|ов)?|дн(?:я|ей)))|"
         r"(?:в|к) (?:\d{1,2}(?:[: ]\d{2})?|час|два|три|четыре|пять|шесть|семь|восемь|девять|десять|одиннадцать|двенадцать)(?: час(?:а|ов)?)?)")
_NO_OBJECT = re.compile(rf"^(?:(?:ну|а|и|так|слушай|можешь|давай|лира)\s+)*{_VERB}(?:\s+{_CIRC})*$")
_BARE_OK = re.compile(r"^(?:(?:ну|а|и|так|лира)\s+)*(?:напомни|поставь|расскажи|покажи|прочитай|объясни|подскажи|посчитай|переведи|запиши|запомни|сделай|поищи|найди|узнай|включи|"
                      r"открой|добавь|создай|отправь|напиши|купи|закажи|посоветуй)(?:\s+(?:пожалуйста|еще|ещё|ка))*$")

# начало, за которым обязательно что-то следует: «я хочу…», «сколько стоит…», «напомни мне купить…»
_OPEN_END = re.compile(r"(?:^|\s)(?:сколько стоит|я хочу|я бы хотела?|мне (?:надо|нужно|нужен|нужна)|напомни (?:\S+ ){0,4}(?:купить|забрать|отправить|заказать|написать|передать|спросить|взять))$")


def _plain(text):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s:-]", " ", str(text or "").lower().replace("ё", "е"))).strip(" -")


# Законченная фраза — только то, к чему добавить нечего: вопрос со знаком «?» от распознавания (его модель ставит по голосу) и несколько вопросов целиком.
# Команды и «да» — никогда: сделанное не вернуть («включи свет… в спальне», «да… но не сейчас» — рецензия 1.4.5).
_WHOLE = re.compile(r"^(?:(?:а|ну|лира|скажи|подскажи)\s+)*(?:который (?:сейчас )?час|сколько (?:сейчас )?времени|как тебя зовут|как (?:у тебя )?дела|как ты|что ты умеешь|кто ты(?: такая)?|"
                    r"как(?:ая|ой) (?:сейчас |сегодня |завтра )?(?:погода|день недели)(?: сегодня| завтра| сейчас)?|какое сегодня число|спасибо(?: большое| тебе)?)$")
_GOES_ON = re.compile(r"^(?:(?:а|ну|и|так|лира|слушай)\s+)*(?:(?:ты\s+)?(?:можешь|сможешь|можно|умеешь|знаешь|помнишь|хочешь)|когда|если|как только|как насч[её]т)(?![а-я])"
                      r"|(?:^|\s)(?:плюс|минус|умножить|разделить|умножь|раздели|насч[её]т|про|будет|называется|находится|\S+(?:ая|яя|ый|ий|ое|ую|ые|ие|ого|ой|их|ых))$")


def closed(text):
    """По словам ясно, что фраза закончена: ждать ещё четверть секунды тишины незачем. Сомнение — нет."""
    t = _plain(text)
    ws = t.split()
    if not ws or len(ws) > 14 or unfinished(text):
        return False
    if _WHOLE.match(t):
        return True
    return len(ws) >= 3 and str(text).rstrip(" »\"").endswith("?") and not _GOES_ON.search(t)


def backchannel(text):
    """«Угу», «ага, понятно», «надо же», «ничего себе» — слушатель поддакивает: рассказ продолжается."""
    t = _plain(text)
    ws = t.replace("-", " ").split()
    if not ws or len(ws) > 4 or str(text).rstrip(" »\"").endswith("?"):     # «правда?», «а?» — может быть и вопрос: по смыслу
        return False
    return t in {x.replace("ё", "е") for x in _BACK_SET} or ack_phrase(t) or (all(w in _BACK for w in ws) and any(w in _BACK_KEY for w in ws))


def unfinished(text):
    """Фраза оборвана на полуслове: кончилась предлогом или союзом, или просьба есть, а о чём — ещё не сказано. Одно слово
    («найди», «запиши») — команда, на которую есть свой ответ («Что записать?»), её не задерживаем."""
    t = _plain(text)
    ws = t.split()
    if not ws or len(ws) > 14:
        return False
    if ws[-1] in _DANGLE and len(ws) > 1 and not _DANGLE_OK.search(t):
        return True
    return bool(_OPEN_END.search(t)) or bool(_NO_OBJECT.match(t)) and not _BARE_OK.match(t)


# «слушай», «ты», «они», «ему», «мам», «алло»… — в разговоре людей таких слов больше, чем в просьбе ко мне: решит модель
_ASIDE = re.compile(r"(?<![а-я])(?:слушай|смотри|ты|вы|он|она|они|мы|его|ее|их|ему|ей|им|тебе|вам|нам|алло|мам\w*|пап\w*|бабушк\w*|дедушк\w*|баб|дед|сын\w*|доч\w*)(?![а-я])")
# «Маша, иди сюда» — имя и запятая в начале: зовут кого-то (моё имя проверяют раньше); «Да, …», «Нет, …» — не имя
_CALL = re.compile(r"^\s*(?:(?:эй|а|ну)[\s,]+)?([А-ЯЁ][а-яё]{2,}),")
_NOT_NAME = {"нет", "ладно", "хорошо", "конечно", "давай", "ага", "угу", "окей", "отлично", "стоп", "хватит", "подожди", "погоди", "извини", "прости", "пожалуйста",
             "слушай", "понятно", "ясно", "спасибо", "наверное", "может", "точнее", "вернее", "знаешь", "кстати", "интересно", "первое", "второе", "оба"}
# про сам мой рассказ и голос — такое говорят только мне; остальные просьбы («включи чайник», «найди ключи») — по смыслу
_TALK = re.compile(r"^(?:(?:а|ну|и|так|нет|да|подожди|погоди|стоп|давай|лучше|хватит|пожалуйста)\s+)*(?:расскажи|рассказывай|подожди|погоди|стоп|хватит|перестань|повтори|"
                   r"помедленнее|медленнее|быстрее|громче|тише|говори|скажи еще раз|замолчи|помолчи|который час|сколько времени|какая погода|другую|другое|следующ\w+)(?![а-я])")


def turn_words(text, asked=False, far=False):
    """Кому фраза поверх ответа, если это ясно по словам: "back" — поддакивает, "me" — мне, "other" — не мне, "" — неясно.
    asked — последнее, что я сказала, — вопрос («да» тогда — ответ); far — говорят заметно тише, чем спросивший."""
    t = _plain(text)
    if len(t) < 2:
        return "back"                                      # шум, кашель — продолжаю
    if not asked and backchannel(text):
        return "back"
    n = len(t.split())
    if far:                                                # чужой голос в стороне: мне — только имя, а его проверяют раньше
        return "other" if n > 2 else "back"
    if is_sleep_phrase(text):                              # «замолчи», «спасибо, хватит»
        return "me"
    call = _CALL.match(str(text or ""))
    if _ASIDE.search(t) or call and call.group(1).lower().replace("ё", "е") not in _NOT_NAME:
        return ""
    if n <= 8 and _TALK.match(t) or asked and n <= 6:
        return "me"
    return ""


JUDGE = ("Ты — слух голосовой помощницы. Она говорила вслух, и в это время рядом прозвучала фраза. Реши, кому она сказана. "
         "МНЕ — человек перебил помощницу: просьба, вопрос или поправка ей, реплика о том, что она говорит. "
         "ЛЮДЯМ — люди рядом говорят между собой, по телефону, работает телевизор: речь о своих делах, обращение к другому человеку. "
         "ДАЛЬШЕ — слушатель поддакивает, удивляется, смеётся: помощнице надо просто продолжать. Ответь одним словом: МНЕ, ЛЮДЯМ или ДАЛЬШЕ.")


def judge_answer(out):
    """Слово модели → "me" | "other" | "back" | ""."""
    t = str(out or "").upper()
    for w, v in (("ЛЮДЯМ", "other"), ("ДАЛЬШЕ", "back"), ("МНЕ", "me")):
        if w in t:
            return v
    return ""


def fix_like(text):
    """Похоже на поправку времени к только что поставленному: «ой нет, на восемь», «точнее, послезавтра». Саму поправку делает
    слой переноса (acts_quick._rem_move_cmd) — здесь лишь ответ на «мне ли это»; какие слова — время, знает when."""
    from when import time_fix
    return time_fix(text)


class TurnsMixin:
    _turn_quiet_until = 0.0    # рядом говорят не со мной: до этого времени перебить можно только именем или «стоп»
    _hold_turn = None          # пауза поверх ответа: {"uid","at","tries","busy","done"}
    _join_uid = -1             # фраза, которую уже примеряли как продолжение
    _asker_rms = 0.0           # громкость голоса, которым задали последний вопрос

    def turns_on(self):
        return self.s.get("audio", "turns") is not False

    def _asker(self):
        """Громкость голоса спросившего; 0 — вопрос набрали (тогда рядом может говорить кто угодно)."""
        return self._asker_rms if getattr(self, "_asker_at", 0.0) >= getattr(self, "_typed_t", 0.0) else 0.0

    @staticmethod
    def _pcm_rms(pcm):
        """Громкость речи: 80-й процентиль по кадрам — паузы и щелчки не в счёт."""
        a = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
        n = len(a) // 512
        if not n:
            return 0.0
        r = np.sqrt(np.mean(a[:n * 512].reshape(n, 512) ** 2, axis=1))
        return float(np.percentile(r, 80))

    # ---------- голос поверх ответа: пауза, понять, решить ----------

    def _turn_hold(self, uid):
        """Поверх ответа заговорили: ответ — на паузу, на том же месте."""
        self._hold_turn = {"uid": uid, "at": time.monotonic(), "tries": 0, "busy": False, "done": False, "turn": self.turn}
        if self.player:
            self.player.pause(True)
        log.info("⏸ Поверх ответа заговорили — пауза, слушаю, мне ли это")
        self.emit("turn_hold", on=True)
        threading.Thread(target=self._turn_watch, args=(self._hold_turn,), name="turn-watch", daemon=True).start()

    def _turn_watch(self, h):
        """Тишина вместо рассказа — хуже любого ответа. Голос стих, а решения нет (медленное распознавание, выключили микрофон,
        сменилось устройство) — рассказ продолжаю; решение «мне» придёт позже — тогда и остановлюсь."""
        while self._hold_turn is h and not h["done"] and not self.stopping.is_set():
            time.sleep(0.1)
            now = time.monotonic()
            quiet = now - max(h["at"], float(getattr(self, "mic_voice_t", 0) or 0))
            if quiet < (HOLD_QUIET_S if h["busy"] else HOLD_LOST_S) and now - h["at"] < HOLD_MAX_S + HOLD_QUIET_S:
                continue
            if not h.get("on"):
                h["on"] = True
                log.info("⏸ Решения пока нет — продолжаю ответ")
                if self.player:
                    self.player.pause(False)
            if not h["busy"] or now - h["at"] > 30:       # решать больше некому: фраза так и не закончилась
                if self._hold_turn is h and not h["done"]:
                    self._turn_end(h, "back", "", 0, True)
                return

    def _turn_listen(self, utt, uid, said_s):
        """Каждый кадр речи поверх ответа на паузе: пора ли пробовать понять (EARLY_S, потом раз в STEP_S)."""
        h = self._hold_turn
        if not h or h["done"] or h["uid"] != uid or h["busy"]:
            return
        if said_s >= EARLY_S + h["tries"] * STEP_S:
            h["tries"] += 1
            self._turn_judge(h, b"".join(utt), final=False)

    def _turn_judge(self, h, pcm, final):
        h["busy"] = True
        threading.Thread(target=self._turn_decide, args=(h, pcm, final), name="turn-judge", daemon=True).start()

    def _turn_decide(self, h, pcm, final):
        try:
            self._turn_think(h, pcm, final)
        except Exception as e:  # noqa: BLE001                 — сбой решения не должен оставить ответ на паузе
            log.warning("⏸ Кому сказано — не решила (%s), продолжаю ответ", e)
            if self._hold_turn is h and not h["done"]:
                self._turn_end(h, "back", "", 0, final)

    def _turn_think(self, h, pcm, final):
        """Распознать и решить. final — фраза закончилась: решение обязательно; иначе «неясно» — слушаем дальше."""
        text, verdict, why = "", "", "по словам"
        stt = self.current_stt()
        try:
            text = stt.transcribe(pcm).strip()
        except Exception as e:  # noqa: BLE001                — то же, что у обычной фразы: запасной распознаватель
            spare = self._stt_spare(stt, e)
            text = spare.transcribe(pcm).strip() if spare is not None else ""
        text = self._lang2(pcm, text)
        if h["done"] or self._hold_turn is not h:
            return
        if self._turn_other(h):
            return
        t = self.turn
        said = " ".join([*(getattr(t, "spoken", None) or []), str(getattr(self, "_now_saying", "") or "")]).strip()[-300:] if t else ""    # и то, что звучит сейчас
        ref = self._asker()
        far = bool(ref) and self._pcm_rms(pcm) < FAR * ref
        if text and self._is_self_echo(text, barge=True):
            verdict, why = "back", "мой же голос"
            self._turn_quiet_until = time.monotonic() + QUIET_S
        elif text and find_name(text, self.aliases)[0]:
            verdict, why = "me", "по имени"
        elif (self.pending_confirm or getattr(t, "asking", "")) and confirm_word(text) is not None:
            if not final:                                  # «да…» — дослушаем: вдруг «да, но не сейчас»
                h["busy"] = False
                if h.get("last") is not None:
                    self._turn_judge(h, h.pop("last"), True)
                return
            verdict, why = "me", "ждала ответа"
        elif final and time.monotonic() - (getattr(self, "_last_made", None) or (0, 0, -1e9))[2] < 45 and fix_like(text):
            verdict, why = "me", "поправка"
        else:
            verdict = turn_words(text, asked=said.rstrip(" …»\"").endswith("?"), far=far)
            if far and verdict == "other":
                why = "голос в стороне"
            if not verdict and (final or len(text.split()) >= 6):
                verdict, why = self._turn_ask_model(text, said, getattr(t, "q", ""), not self._asker()), "по смыслу"
            if not verdict and (final or time.monotonic() - h["at"] > HOLD_MAX_S):
                verdict, why = ("me" if len(text.split()) <= 12 and late_follow_ok(text) else "other"), "по виду фразы"
        if h["done"] or self._hold_turn is not h:
            return
        if self._turn_other(h):
            return
        if not verdict or (verdict == "back" and not final):
            h["busy"] = False                              # ещё неясно — слушаем дальше
            if h.get("last") is not None:                  # пока думали, фраза кончилась
                self._turn_judge(h, h.pop("last"), True)
            return
        # саму чужую речь в журнал не пишем — только сколько слов
        from vault import mask
        log.info("👂 Поверх ответа: %s (%s%s)", {"me": f"мне — «{mask(text)[:80]}»", "back": "поддакивают, продолжаю",
                                               "other": f"говорят не со мной ({len(text.split())} слов), продолжаю"}[verdict], why,
                 f", громкость {self._pcm_rms(pcm) / ref:.2f} от спросившего" if ref else "")
        self._turn_end(h, verdict, text, len(pcm) / 2 / RATE, final)

    def _turn_other(self, h):
        """Пока решали, вопрос набрали или прислали: тот ответ уже не идёт, а новый не обрываем."""
        if self.turn is None or self.turn is h["turn"]:
            return False
        h["done"], self._hold_turn = True, None
        if self.player:
            self.player.pause(False)
        self.emit("turn_hold", on=False, who="")
        return True

    def _turn_ask_model(self, text, said, q="", typed=False, wait=2.5):
        """Неясно по словам — короткий вопрос модели: кому это. Нет ответа за 2,5 с — "" (решит вид фразы)."""
        try:
            prof = self.persona_llm()
        except Exception:  # noqa: BLE001
            prof = None
        if not prof or not prof.get("base_url"):
            return ""
        q = str(q or "")[:200]
        user = f"Человек спросил{' (набрал на клавиатуре)' if typed else ''}: «{q}»\nОна говорила: «{said[-200:]}»\nПрозвучало: «{text[:300]}»"
        out, cancel = [], threading.Event()

        def run():
            try:
                from llm import stream_chat
                for x in stream_chat(dict(prof, max_tokens=6, temperature=0, think="off", disable_thinking=True, timeout=6, _quick=True), JUDGE,
                                     [{"role": "user", "content": user}], cancel):
                    out.append(x)
            except Exception as e:  # noqa: BLE001
                log.debug("кому сказано: %s", e)
        th = threading.Thread(target=run, name="turn-ask", daemon=True)
        th.start()
        th.join(wait)
        cancel.set()
        return judge_answer("".join(out))

    def _turn_end(self, h, verdict, text, dur, final):
        """Решено: продолжить ответ с того же места или остановиться и ответить на сказанное."""
        h["done"] = True
        self._hold_turn = None
        self.emit("turn_hold", on=False, who=verdict)
        if verdict != "me":
            if verdict == "other":
                # один раз — недолго (человек может тут же обратиться ко мне); говорят и говорят — минуту только имя и «стоп»
                now, again = time.monotonic(), time.monotonic() - getattr(self, "_turn_other_at", -1e9) < 120
                self._turn_other_at = now
                self._turn_quiet_until = now + (QUIET_S if again else 8.0)
            if h.get("last") is not None:                  # пока решали, фраза закончилась
                self._turn_tail(h.pop("last"), h["uid"], dur)
            self._turn_skip, self._turn_skip_s = h["uid"], dur      # остаток этой фразы — тоже не вопрос, если меня не позвали (_turn_rest)
            if self.player:
                self.player.pause(False)
            return
        if not final:                                      # ещё говорит — фраза целиком пойдёт вопросом, когда кончится
            done, uid = h.pop("last", None), h["uid"]
            self.barge_hit = self.barge_speech = uid
            self.interrupt("речь")
            if done is not None:                           # …а пока решали, уже договорил — отправляем целиком
                self.barge_hit = self.barge_speech = -1
                self._final_mark(done, uid, True, False)
                self.stt_q.put((done, True, False))
                self.set_state("thinking")
            return
        last = getattr(self, "_last_final", None) or {}
        cont = str(last.get("text") or "")
        early = not self.pending_confirm and getattr(self.turn, "asking", "") and confirm_word(text) is not None
        if early:                                          # вопрос ещё звучит — ответ ждёт его конца (acts_confirm._confirm)
            self.turn.said_early = text
        if early or self.pending_confirm and self._answer_confirm(text):     # «да» на последних словах «Выполнить?» — ответ, ход продолжается
            if self.player:
                self.player.pause(False)
            return
        self.interrupt("речь")
        self.emit("hearing", text=text, by="", name="", ms=0, full=True)
        if cont and h["at"] - float(last.get("t") or 0) < JOIN_OPEN_S + 2 and unfinished(cont):
            text = f"{cont} {text}"                        # ответила на половину — теперь просьба целиком
            log.info("⏸ Это продолжение просьбы — отвечаю на всю")
        self._invited_until = time.monotonic() + 5         # решили, что мне, — длина уже не важна
        self.handle_text(text, False, True, dur=dur)

    # ---------- распознать заранее (1.4.5) ----------
    # От последнего слова до «фраза закончена» — 0,65–1,25 с тишины, и только потом начиналось распознавание (0,2–0,5 с). Теперь: четверть
    # секунды тишины — распознаём сказанное в фоне. Договорил — текст готов. Заговорил снова — выбрасываем. Качество то же: звук тот же.
    # И если по словам ясно, что это законченный вопрос, конец — через 0,4 с тишины, а не 0,65. Выключатель — audio.early.
    # Облако считает минуты речи за каждый запрос — там одна заготовка на фразу и позже (0,38 с): паузы внутри фразы обычно короче.

    def _early_ok(self, stt):
        """Кому можно лишний запрос: распознаванию на компьютере, облаку Dewiar, своему серверу дома. Чужой платный ключ — не тратим."""
        if stt is None or stt is getattr(self, "vosk_stt", None) or self.s.get("audio", "early") is False or not self.turns_on():
            return False
        cfg = getattr(stt, "cfg", None)
        if not isinstance(cfg, dict) or not cfg.get("base_url"):
            return True
        host = re.sub(r"^\w+://|[:/].*$", "", str(cfg["base_url"]))
        return bool(cfg.get("cloud") or host == "dewiar.pro" or host == "localhost" or re.match(r"(?:127\.\d+|10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+$", host))

    def _early_start(self, utt, silence, voiced, t0, now):
        """Четверть секунды тишины внутри фразы: если фраза, похоже, мне — распознать её в фоне."""
        uid, e = self.utt_id, getattr(self, "_early", None)
        if voiced < 8 or self.state not in ("idle", "listening") or getattr(self, "calib", None) is not None or getattr(self, "vosk_wake_check", -1) == uid or getattr(self, "prompter", None) is not None \
                and (self.prompter.on or self.prompter.enrolling is not None):
            return
        if not (self.wake_time >= t0 - 1.5 or now < self.follow_up_until + len(utt) * FRAME_S):
            return                                         # не по имени и не продолжение — может, и не мне
        if getattr(self, "stt", None) is None:
            return
        stt = self.current_stt()
        far = isinstance(getattr(stt, "cfg", None), dict) and bool(stt.cfg.get("base_url"))
        if silence != (EARLY_FAR if far else EARLY_FRAMES) or e and e["uid"] == uid and (e["voiced"] == voiced or e["n"] >= (1 if far else 3) or not e["done"].is_set()):
            return
        if not self._early_ok(stt) or not far and getattr(self, "_stt_took", 0.0) > 0.5:
            return                                         # медленный компьютер: лишнее распознавание только задержит настоящее
        pcm = b"".join(utt[:len(utt) - max(0, silence - 6)])          # ровно то, что уйдёт в _on_utterance
        e = self._early = {"uid": uid, "voiced": voiced, "n": (e["n"] + 1 if e and e["uid"] == uid else 1), "pcm": pcm, "stt": stt, "text": None, "err": None, "done": threading.Event()}

        def run():
            at = time.monotonic()
            try:
                e["text"] = str(stt.transcribe(pcm) or "").strip()
                self._stt_took = time.monotonic() - at
            except Exception as x:  # noqa: BLE001 — сбой разберёт основной путь (_early_take)
                e["err"] = x
            e["done"].set()
        threading.Thread(target=run, name="stt-early", daemon=True).start()

    def _end_soon(self, voiced, silence, need):
        """Сколько тишины ждать: по словам фраза закончена — короче обычного."""
        e = getattr(self, "_early", None)
        if silence < EARLY_END or silence >= need or not e or e["uid"] != self.utt_id or e["voiced"] != voiced or not e["done"].is_set() or not e["text"]:
            return need
        if self.s.get("audio", "end_silence_auto") is False or int(self.s.get("audio", "end_silence_extra") or 0) > 150 or getattr(self, "_early_cuts", 0) >= 2:
            return need                                    # человек говорит с паузами — не торопим
        if getattr(self, "pending_confirm", None) or getattr(self, "tasks", None) is not None and self.tasks.waiting():
            return need                                    # ждём «да» — а может быть «да… но не сейчас»
        if "closed" not in e:
            pid, end = find_name(e["text"], self.aliases)
            e["closed"] = closed(e["text"][end:] if pid else e["text"])
        if not e["closed"]:
            return need
        self._ended_soon = self.utt_id
        return EARLY_END

    def _early_take(self, stt, pcm):
        """Готовый текст этой самой фразы или None. Ещё распознаётся — дождаться: тот же запрос с тем же
        пределом (30 с), второй его только удвоил бы. Упало — та же ошибка: сразу запасной."""
        e, self._early = getattr(self, "_early", None), None
        if not e or e["stt"] is not stt or e["pcm"] != pcm:
            return None
        e["done"].wait(31)
        if e["err"] is not None:
            raise e["err"]
        return e["text"] if e["text"] else None

    def _final_mark(self, pcm, uid, by_wake, follow, named=None, at=None):
        """Фраза ушла в вопрос: запомнить её — для «не договорил» (_join_start, _wait_more) и громкости спросившего."""
        self._last_final = {"t": at or time.monotonic(), "uid": uid, "pcm": pcm, "by_wake": by_wake, "follow": follow, "named": named,
                            "soon": getattr(self, "_ended_soon", None) == uid}
        self._asker_rms, self._asker_at = self._pcm_rms(pcm), time.monotonic()

    def _turn_rest(self, uid, t0):
        """Говорили не со мной, а в той же фразе позвали: «…договор вчера. Лира, который час» или «стоп, расскажи…».
        -> сколько секунд начала фразы отбросить (чужое), иначе 0."""
        if getattr(self, "_turn_skip", None) != uid:
            return 0.0
        cut = float(getattr(self, "_turn_skip_s", 0) or 0)
        if self.barge_hit == uid or self.wake_time and self.wake_time >= t0 + cut - 1.0:
            self._turn_skip = None
            return max(0.0, cut - 0.3)
        return 0.0

    def _turn_utterance(self, pcm, uid):
        """Фраза поверх ответа закончилась -> True, если решение за нами (или уже принято: не мне)."""
        h = self._hold_turn
        if h and h["uid"] == uid and not h["done"]:
            if h["busy"]:
                h["last"] = pcm
            else:
                self._turn_judge(h, pcm, True)
            return True
        if getattr(self, "_turn_skip", None) == uid:
            self._turn_skip = None
            self._turn_tail(pcm, uid, float(getattr(self, "_turn_skip_s", 0) or 0))
            return True
        return False

    def _turn_tail(self, pcm, uid, cut):
        """Говорили не со мной, но фраза шла дальше — вдруг в остатке позвали («…не подписали. Лира, который час»): точная
        модель послушает имя, как в любой чужой фразе."""
        rest = pcm[int(max(0.0, cut - 0.3) * RATE) * 2:]
        if len(rest) / 2 / RATE > 0.7 and self.check_q.qsize() < 2 and self.s.get("audio", "asr_wake") is not False:
            self.check_q.put(("utt", rest, uid))

    def _turn_drop(self):
        """Ответ остановили (стоп, имя, кнопка) — паузы больше нет."""
        lf = getattr(self, "_last_final", None)
        if lf:
            lf["gone"] = True                              # остановили или позвали по имени — первую часть просьбы не воскрешаем,
            for k in ("cut", "soft", "held", "acted"):     # а фраза, которая сейчас звучит, — обычная: не продолжение
                lf.pop(k, None)
        h, self._hold_turn = self._hold_turn, None
        if h:
            h["done"] = True
            self.emit("turn_hold", on=False, who="")

    # ---------- человек не договорил ----------

    def _join_start(self, uid, t0, rms):
        """Заговорили, а я ещё думаю: это продолжение просьбы. Ход отменяем сейчас (иначе ответ на половину), склеит _on_utterance."""
        lf = getattr(self, "_last_final", None)
        if not lf or lf.get("held") or lf.get("cut") not in (None, uid) or self.state != "thinking" or lf.get("joins", 0) >= JOIN_MAX:
            return False
        gap = t0 - lf["t"]
        if not -0.5 <= gap <= (JOIN_OPEN_S if lf.get("open") else JOIN_S):
            if 0 <= gap <= JOIN_SOFT_S:
                lf["cut"], lf["soft"] = uid, True          # просьба закончена, а рядом (или он же) сказали ещё — решит _join_ask
            return False
        if self._join_acted(lf):                           # дело уже делается или сделано: отменить — значит сделать его дважды
            lf["cut"], lf["acted"] = uid, True             # продолжение — отдельным вопросом (_on_utterance)
            return False
        base = self._pcm_rms(lf["pcm"])
        if base and rms and rms < FAR * base:              # говорит кто-то в стороне — не он
            return False
        lf["cut"], lf["held"] = uid, True
        self.cancel_turn()
        self.set_state("listening")
        self.follow_up_until = max(self.follow_up_until, time.monotonic() + 8)
        log.info("⏸ Вы продолжили — дослушаю и отвечу на всё вместе")
        threading.Thread(target=self._join_watch, args=(lf,), name="join-watch", daemon=True).start()
        return True

    def _join_ask(self, lf, pcm):
        """Пока я думала, прозвучало ещё что-то. Просьба была закончена, поэтому ответ готовится дальше; сказанное — мне (уточнил:
        «…только весёлый») — отвечаю на всё вместе, не мне (телевизор, «Маша, иди суп остынет») — будто не слышала."""
        try:
            text = self.current_stt().transcribe(pcm).strip()
            end = time.monotonic() + 3
            while lf.get("text") is None and time.monotonic() < end:       # первая часть ещё распознаётся
                time.sleep(0.05)
            first = str(lf.get("text") or "")
            base = self._pcm_rms(lf["pcm"])
            v = turn_words(text, far=bool(base) and self._pcm_rms(pcm) < FAR * base) if text else "back"
            if v == "" and not find_name(text, self.aliases)[0]:
                v = self._turn_ask_model(text, "(ещё думает над ответом)", first)
                v = v or ("me" if len(text.split()) <= 6 and late_follow_ok(text) else "other")
        except Exception as e:  # noqa: BLE001
            return log.info("⏸ Сказанное, пока думала, не разобрала: %s", e)
        if v == "other":
            self._turn_other_at = time.monotonic()
        if v in ("other", "back") or self._last_final is not lf or lf.get("gone"):
            return log.info("👂 Пока думала, рядом сказали не мне (%d слов) — отвечаю на вопрос", len(text.split()))
        log.info("⏸ Вы добавили к просьбе — отвечаю на всё вместе")
        if self.state == "speaking" or self._join_acted(lf):
            self.interrupt("речь")
            self.handle_text(text, False, True)
        else:
            self.cancel_turn()
            self._invited_until = time.monotonic() + 5
            self.handle_text(f"{first} {text}".strip(), lf["by_wake"], bool(lf.get("follow")) or not lf["by_wake"])

    def _join_acted(self, lf):
        """По первой части просьбы программа уже что-то делает или сделала (событие действия после конца фразы)."""
        return getattr(self, "_acted_at", 0.0) >= lf["t"]

    def _join_watch(self, lf):
        """Продолжения не вышло (кашель, шум, выключили микрофон) — вопрос не теряем: отвечаю на первую часть."""
        since = time.monotonic()
        while not self.stopping.is_set():
            time.sleep(0.2)
            if self._last_final is not lf or lf.get("gone") or not lf.get("held"):
                return
            if time.monotonic() - max(since, float(getattr(self, "mic_voice_t", 0) or 0)) >= JOIN_LOST_S:
                break
        if self.stopping.is_set() or self.state in ("thinking", "speaking"):
            return
        lf["held"] = False
        log.info("⏸ Продолжения не было — отвечаю на то, что услышала")
        self.stt_q.put((lf["pcm"], lf["by_wake"], lf["follow"], lf["named"]) if lf.get("named") else (lf["pcm"], lf["by_wake"], lf["follow"]))
        self.set_state("thinking")

    def _wait_more(self, pcm, text):
        """Фраза явно не закончена — подождать продолжения. -> True: оно пришло (эту часть отвечать не нужно)."""
        lf = getattr(self, "_last_final", None)
        if not lf or lf.get("pcm") is not pcm:
            return False
        lf["text"] = text
        if lf.get("held") or lf.get("gone"):
            return True
        tail = _plain(text).split()[-1:]
        if lf.get("merged") and tail and tail[0] in ("стоп", "хватит", "отмена", "stop"):      # «расскажи сказку… стоп» — передумал
            self.go_sleep("стоп", media=False)
            return True
        pid, end = find_name(text, self.aliases)
        lf["open"] = unfinished(text[end:] if pid else text)
        if not lf["open"]:
            return False
        log.info("⏸ Фраза не закончена — подожду продолжения")
        end = time.monotonic() + WAIT_MORE_S
        while time.monotonic() < end and not self.stopping.is_set():
            if lf.get("held") or lf.get("gone"):           # продолжил — или сказал «стоп»
                return True
            time.sleep(0.04)
        return bool(lf.get("held") or lf.get("gone"))
