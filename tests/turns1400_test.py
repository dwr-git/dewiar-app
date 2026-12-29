"""1.4 «Очередь в разговоре» (core/ears_turns.py; владелец 29.12: «полноценно пообщаться с Лирой невозможно»): голос поверх ответа —
пауза, а не обрыв; мне ли это — по словам, громкости и смыслу; «угу» не обрывает рассказ; недосказанную просьбу дослушиваем.
Без звука и сети: решения — на классах фраз, порядок действий — на подставном движке. Живой звук — tools/talkbench."""
import json, os, queue, sys, threading, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import numpy as np  # noqa: E402
import ears_turns as T  # noqa: E402
from audio_io import Player  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


BACK = ["угу", "ага, понятно", "интересно", "ничего себе", "ну надо же", "да-да", "вот это да", "понятно, понятно", "ого", "Ясно.", "ну хорошо"]
NOT_BACK = ["а почему?", "стоп, расскажи про космос", "нет, не про это", "хватит", "ага, а что потом?", "погоди", "да, поставь", "интересно, а сколько он жил"]
ok([x for x in BACK if not T.backchannel(x)] == [], f"поддакивания узнаны: {[x for x in BACK if not T.backchannel(x)]}")
ok([x for x in NOT_BACK if T.backchannel(x)] == [], f"вопрос и просьба — не поддакивание: {[x for x in NOT_BACK if T.backchannel(x)]}")
CUT = ["найди мне в интернете", "напомни мне завтра", "Напомни завтра в шесть вечера", "Лира, напомни мне", "поставь будильник на", "расскажи мне о", "хочу узнать, что",
       "напиши маме, что", "сколько будет, если", "мне нужен самый", "напомни через полчаса", "найди в сети"]
WHOLE = ["найди рецепт пирога", "напомни завтра позвонить маме", "который час", "поставь будильник на семь утра", "расскажи", "запиши", "что это", "как дела",
         "найди мне в интернете рецепт", "включи музыку", "ну и как", "включи свет на кухне", "напомни", "запомни это", "поставь таймер на пять минут", "включи ещё",
         "что на завтра", "какая погода завтра", "стоп", "да", "нет", "спасибо", "что ты умеешь", "открой браузер"]
ok([x for x in CUT if not T.unfinished(x)] == [], f"оборвано на полуслове — ждём: {[x for x in CUT if not T.unfinished(x)]}")
ok([x for x in WHOLE if T.unfinished(x)] == [], f"законченное — без задержки: {[x for x in WHOLE if T.unfinished(x)]}")
ok(all(T.fix_like(x) for x in ["ой нет, на восемь", "точнее, послезавтра", "не, на десять минут", "нет, лучше в 7:30", "ой, давай лучше на полдевятого"])
   and not any(T.fix_like(x) for x in ["нет спасибо", "нет, поставь другую", "на восемь персон стол", "не знаю"]), "поправка времени узнана")
ok(T.turn_words("Слушай, а ты отправил им договор") == "" and T.turn_words("Расскажи лучше про космос") == "me", "«слушай» люди говорят и друг другу — решает модель; явная просьба — мне")
ok(T.turn_words("да", asked=True) == "me" and T.turn_words("да") == "back", "«да» на мой вопрос — ответ, посреди рассказа — поддакивание")
ok(T.turn_words("я отправил, но они ещё не подписали", far=True) == "other" and T.turn_words("угу", far=True) == "back", "голос в стороне — не мне")
ok([T.judge_answer(x) for x in ["МНЕ", "людям.", "Дальше", "", "не знаю"]] == ["me", "other", "back", "", ""], "ответ модели разобран")

# --- плеер: пауза и продолжение с того же места
pl = Player(null=True)
pl.start(16000)
pcm = (np.arange(16000, dtype=np.int16)).tobytes()          # секунда
pl.pause(True)
th = threading.Thread(target=pl.write, args=(pcm,), daemon=True)
th.start()
time.sleep(0.25)
n0 = len(b"".join(pl.captured))
pl.pause(False)
th.join(4)
ok(n0 == 0 and b"".join(pl.captured) == pcm, "пауза: ни куска не прозвучало; потом — всё, без потерь и повторов")
pl.start(16000)
pl.pause(True)
th = threading.Thread(target=pl.write, args=(pcm,), daemon=True)
th.start()
time.sleep(0.1)
pl.stop()
th.join(1)
ok(not th.is_alive() and not pl._pause_at, "«стоп» на паузе — сразу, следующий ответ звучит")

# --- решение: порядок действий на подставном движке


class S:
    def get(self, *a):
        return None


class P:
    on = None

    def pause(self, on):
        self.on = on


class Eng(T.TurnsMixin):
    def __init__(self, heard, model="", spoken="Жил на берегу смотритель маяка."):
        self.s, self.player, self.heard, self.model, self.log = S(), P(), heard, model, []
        self.turn = type("Turn", (), {"spoken": [spoken], "q": "расскажи про маяк"})()
        self.aliases, self.pending_confirm, self._barge_name_until = {"lira": ["лира"]}, None, 0.0
        self.follow_up_until = self._typed_t = 0.0
        self.barge_hit, self.wake_time, self._now_saying, self.check_q = -1, 0.0, "", queue.Queue()
        self.state, self.stopping, self.stt_q = "speaking", threading.Event(), queue.Queue()

    def current_stt(self):
        return type("Stt", (), {"transcribe": lambda _, p: self.heard, "name": "x"})()

    def _is_self_echo(self, text, barge=False):
        return "смотритель маяка" in text

    def emit(self, *a, **k):
        pass

    def _lang2(self, pcm, text):
        return text

    def _stt_spare(self, stt, e):
        return type("Spare", (), {"transcribe": lambda _, p: "Расскажи лучше про космос"})()

    def _answer_confirm(self, text):
        self.log.append("подтверждение: " + text)
        return True

    def interrupt(self, why, follow=True):
        self.log.append("стоп")
        self._turn_drop()

    def handle_text(self, text, by_wake, follow, forced=None, dur=None):
        self.log.append("ответ: " + text)

    def _turn_ask_model(self, *a, **k):
        self.log.append("модель")
        return self.model

    def set_state(self, st):
        self.state = st

    def cancel_turn(self):
        self.log.append("отмена")

    def say(self, loud=8000, asker=8000, sec=2.0):
        rng = np.random.default_rng(1)
        mk = lambda a, s: (rng.normal(0, a, int(16000 * s))).astype(np.int16).tobytes()   # noqa: E731
        if asker:
            self._final_mark(mk(asker, 2), 1, True, False)
            self._last_final["t"] -= 30
        self._turn_hold(7)
        held = self.player.on
        assert self._turn_utterance(mk(loud, sec), 7)
        for _ in range(100):
            if self._hold_turn is None:
                break
            time.sleep(0.02)
        return held, self.player.on, [x for x in self.log if x != "модель"], "модель" in self.log


held, on, log_, asked = Eng("Ага, понятно").say()
ok(held is True and on is False and log_ == [] and not asked, "«ага, понятно» — пауза и дальше, без модели")
e = Eng("Я отправил но они ещё не подписали давай подождём", "other")
_, on, log_, asked = e.say()
ok(on is False and log_ == [] and asked and e._turn_quiet_until > time.monotonic() + 5, "разговор рядом — рассказ продолжается, вопросом не становится")
_, on, log_, asked = Eng("Я отправил но они ещё не подписали").say(loud=1200)
ok(on is False and log_ == [] and not asked, "тихий чужой голос — и модель не спрашиваем")
_, on, log_, asked = Eng("Расскажи лучше про космос").say()
ok(log_ == ["стоп", "ответ: Расскажи лучше про космос"] and not asked, "просьба поверх ответа — остановилась и отвечает")
_, on, log_, asked = Eng("А почему он жил один", "me").say(asker=0)
ok(log_ == ["стоп", "ответ: А почему он жил один"] and asked, "вопрос по рассказу (спросили с клавиатуры) — мне")
_, on, log_, _ = Eng("Лира, хватит про маяк").say(loud=1000)
ok(log_[:1] == ["стоп"], "по имени — мне, даже тихо")
_, on, log_, _ = Eng("смотритель маяка зажигал огонь").say()
ok(on is False and log_ == [], "свой же голос из колонок — продолжаю")
_, on, log_, _ = Eng("Да", spoken="Включить джаз?").say()
ok(log_ == ["стоп", "ответ: Да"], "«да» на мой вопрос — ответ")
_, on, log_, _ = Eng("Там три позиции не сходятся в накладной", "").say()
ok(on is False and log_ == [], "модель молчит, на обращение не похоже — продолжаю")
_, on, log_, _ = Eng("").say()
ok(on is False and log_ == [], "шум без слов — продолжаю")

# --- не договорил
e = Eng("")
e.state = "thinking"
e._final_mark(b"\x10\x27" * 32000, 1, True, False)
now = time.monotonic()
ok(e._join_start(2, now, 9000) and e._last_final["held"] and e.log == ["отмена"] and e.state == "listening", "заговорил, пока я думаю, — ход отменён, дослушиваю")
ok(not e._join_start(2, now, 9000), "второй раз ту же фразу не отменяем")
e = Eng("")
e.state = "thinking"
e._final_mark(b"\x10\x27" * 32000, 1, True, False)
ok(not e._join_start(2, time.monotonic(), 900), "заговорил кто-то вдалеке — ответ готовлю дальше")
p1 = b"\x10\x27" * 16000
e._final_mark(p1, 3, True, False)
t0 = time.monotonic()
ok(not e._wait_more(p1, "который час") and time.monotonic() - t0 < 0.05, "законченная фраза — ни миллисекунды ожидания")
t0 = time.monotonic()
ok(not e._wait_more(p1, "найди мне в интернете") and 1.2 < time.monotonic() - t0 < 1.9, "оборванная — ждём и отвечаем на то, что есть")
threading.Timer(0.3, lambda: e._last_final.update(held=True)).start()
t0 = time.monotonic()
ok(e._wait_more(p1, "найди мне в интернете") and time.monotonic() - t0 < 0.8, "продолжил — первая часть отдельно не уходит")

# --- ничего не виснет, не теряется и не делается дважды
e = Eng("")
e.state = "thinking"; e._final_mark(b"\x10\x27" * 32000, 1, True, False); e._acted_at = time.monotonic()
ok(not e._join_start(2, time.monotonic(), 9000) and e.log == [] and e._last_final["acted"] and not e._last_final.get("held"),
   "дело по первой части уже сделано — ход не отменяем и второй раз не делаем")
e = Eng(""); T.JOIN_LOST_S = 0.5
e.state = "thinking"; e._final_mark(b"\x10\x27" * 32000, 1, True, False)
e._join_start(2, time.monotonic(), 9000)
got = e.stt_q.get(timeout=4)
ok(got[0] is e._last_final["pcm"] and got[1:] == (True, False) and not e._last_final["held"], "продолжения не вышло (кашель, микрофон выключили) — отвечаю на первую часть")
e = Eng("")
e.state = "thinking"; e._final_mark(b"\x10\x27" * 32000, 1, True, False); e._join_start(2, time.monotonic(), 9000); e.interrupt("стоп")
time.sleep(1.2)
ok(e.stt_q.empty(), "остановили — первую часть не воскрешаем")
e = Eng("Расскажи дальше"); T.HOLD_LOST_S = 0.4
e._turn_hold(7); time.sleep(0.9)
ok(e._hold_turn is None and e.player.on is False and e.log == [], "решение не пришло — ответ продолжается сам")
T.HOLD_LOST_S = 2.0
e = Eng("Расскажи дальше"); e._is_self_echo = lambda *a, **k: 1 / 0
e._turn_hold(7); e._turn_utterance(b"\x10\x27" * 16000, 7); time.sleep(0.4)
ok(e._hold_turn is None and e.player.on is False, "сбой в решении — ответ не остаётся на паузе")
e = Eng("Который час"); e._turn_hold(7); e.turn = type("Turn", (), {"spoken": [], "q": "другое"})()
e._turn_utterance(b"\x10\x27" * 16000, 7); time.sleep(0.4)
ok(e._hold_turn is None and e.log == [], "пока решала, вопрос набрали с клавиатуры — новый ответ не обрываю")

# --- проверяющий 1.4.0: позвали в той же фразе, телевизор, вопрос ещё звучит, отказ распознавания, медленное распознавание, «Выполнить?»
PCM = b"\x10\x27" * 16000
e = Eng("я отправил им договор вчера и жду ответа", "other"); e._turn_hold(7); e._turn_judge(e._hold_turn, PCM * 3, False); time.sleep(0.4)
t0 = time.monotonic() - 5
ok(e._turn_rest(7, t0) == 0 and e._turn_skip == 7, "говорили не со мной — остаток фразы не вопрос")
e.wake_time = t0 + 3.4
ok(2.5 < e._turn_rest(7, t0) < 3 and not e._turn_utterance(PCM, 7), "…а в конце позвали по имени — беру с этого места")
e = Eng(""); e.state = "thinking"; e._final_mark(PCM * 2, 1, True, False)
ok(not e._join_start(2, time.monotonic() + 2, 9000) and e.log == [], "через две секунды заговорил телевизор — ответ не отменяю")
e._last_final.update(open=True)
ok(e._join_start(2, time.monotonic() + 2, 9000), "…но оборванную просьбу («найди мне в…») дослушиваю и через две")
for heard, model, want in (("Маша, иди, суп остынет", "other", []), ("Только весёлый", "me", ["отмена", "ответ: Посоветуй фильм на вечер Только весёлый"]), ("Ага", "", [])):
    e = Eng(heard, model); e.state = "thinking"; e._final_mark(PCM * 2, 1, True, False); lf = e._last_final; lf["text"] = "Посоветуй фильм на вечер"
    e._join_start(2, lf["t"] + 0.6, 9000); e._join_ask(lf, PCM); got = [x for x in e.log if x != "модель"]
    ok(lf.get("soft") and got == want, f"просьба закончена, пока думаю — «{heard}»: {got}")
e = Eng("я отправил им договор вчера и жду ответа", "other"); e._turn_hold(7); e._turn_judge(e._hold_turn, PCM * 3, False); time.sleep(0.4); e._turn_utterance(PCM * 5, 7)
ok(e.check_q.qsize() == 1 and e.check_q.get()[0] == "utt", "после чужой речи в той же фразе — точная модель слушает остаток: вдруг позвали")
e = Eng(""); e.state = "thinking"; e._final_mark(PCM * 2, 1, True, False); e._last_final["joins"] = T.JOIN_MAX
ok(not e._join_start(2, time.monotonic(), 9000), "одну просьбу больше двух раз не склеиваем")
e = Eng("Да, хорошо", spoken="Есть джаз."); e._now_saying = "Хотите, включу музыку для вечера?"; e._turn_hold(7); e._turn_utterance(PCM, 7); time.sleep(0.4)
ok(e.log == ["стоп", "ответ: Да, хорошо"], f"ответ на вопрос, который ещё звучит: {e.log}")
e = Eng(""); e.current_stt = lambda: type("Bad", (), {"transcribe": lambda _, p: 1 / 0, "name": "x"})(); e._turn_hold(7); e._turn_utterance(PCM, 7); time.sleep(0.4)
ok(e.log == ["стоп", "ответ: Расскажи лучше про космос"], f"распознавание отказало — запасное, просьба не пропала: {e.log}")
T.HOLD_QUIET_S = 0.4
e = Eng("Расскажи лучше про космос"); e.current_stt = lambda: type("Slow", (), {"transcribe": lambda _, p: (time.sleep(1.2), "Расскажи лучше про космос")[1], "name": "x"})()
e._turn_hold(7); e._turn_utterance(PCM, 7); time.sleep(0.8); mid = e.player.on; time.sleep(0.9)
ok(mid is False and e.log == ["стоп", "ответ: Расскажи лучше про космос"], f"медленное распознавание — рассказ идёт, а просьбу всё равно слышу: {e.log}")
T.HOLD_QUIET_S = 3.5
e = Eng("Да, конечно"); e.pending_confirm = {"event": 1}; e._turn_hold(7); e._turn_utterance(PCM, 7); time.sleep(0.4)
ok(e.log == ["подтверждение: Да, конечно"] and e.player.on is False, f"«да» на «Выполнить?» — ответ на вопрос, а не новая просьба: {e.log}")
home = ["Маша, найди мои ключи", "Оля, включи чайник", "Сделай уроки сначала", "Скажи папе, что ужин готов", "Позвони бабушке", "Включи телевизор", "Маша, иди сюда"]
ok(not [x for x in home if T.turn_words(x) == "me"] and T.turn_words("Маша, иди сюда", asked=True) == "" == T.turn_words("Алло, да, слушаю", asked=True), "просьбы домашним — по смыслу, а не сразу «мне»")
ok(all(T.backchannel(x) for x in ("Ух ты", "Ну и дела", "Дальше", "Uh-huh", "Wow, really", "I see")) and not any(T.backchannel(x) for x in ("Правда?", "А?", "Нет", "Ты", "Go")), "поддакивают и по-английски; вопрос — не поддакивание")
ok(all(T.fix_like(x) for x in ("ой, на восемь", "извини, на полвосьмого", "я ошибся, в шесть", "точнее, послезавтра")) and not any(T.fix_like(x) for x in ("нет, семья дома", "нет, один раз хватит", "нет, в три раза больше")), "поправка — только время целиком")
ok(all(T.unfinished(x) for x in ("напомни мне купить", "сколько стоит", "мне надо", "найди мне в интернете")) and not any(T.unfinished(x) for x in ("найди это", "запиши это", "открой в браузере", "сделай быстро", "покажи завтра")), "оборвано — только когда и правда оборвано")

# --- выключатель и экзамен
src = (ROOT / "core/ears_listen.py").read_text(encoding="utf-8")
ok("self.turns_on()" in src and '"turns": True' in (ROOT / "core/settings.py").read_text(encoding="utf-8"), "за переключателем audio.turns")
sc = [x for x in json.loads((ROOT / "data/exam/scenarios.json").read_text(encoding="utf-8"))["scenarios"] if x["group"] == "Кому сказано"]
hs = [h for x in sc for h in x["turns"]["heard"]]
ok(len(sc) == 4 and len(hs) >= 28 and {h["who"] for h in hs} == {"me", "other", "back"}, f"экзамен «Кому сказано»: {len(hs)} фраз")
wrong = [h["t"] for x in sc for h in x["turns"]["heard"] if (v := T.turn_words(h["t"])) and (v == "me") != (h["who"] == "me")]
ok(wrong == [], f"по словам ни одной ошибки, остальное — модели: {wrong}")
print("—" * 40)
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
