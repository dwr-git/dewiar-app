"""№1591 (25.12, Linux, 1.2.25, после сна компьютера): «2 раза начинала рассказывать, 2 раза прекращала, потом „я слышу себя“». Эхоподавление
включено, но после сна не работало: своё «Привет, Миша» перебило приветствие; повтор ушёл как «сложный» вопрос человека — с плагином «Проверка
договора» и 34 действиями; своё «остальные на…» быстрый слух принял за «остановись». Теперь: проснулись — эхоподавление загружается заново; прорвалось
эхо — тоже, а «стоп» и имя 10 минут перепроверяются, как без него; служебный ход повторяется служебным; совет — не «включите», раз включено."""
import collections, os, sys, tempfile, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp()); os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_STATE_DIR=str(tmp / "s"), DEWIAR_WORKSPACE_DIR=str(tmp / "w"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import engine as E  # noqa: E402
from engine_base import Turn  # noqa: E402
SAID = "Привет, Миша! Ты закрыла оплату коммуналки, так что этот груз с плеч снят. Остальные напоминания по-прежнему в расписании."


class S(dict):
    def get(self, *k):
        v = self
        for x in k:
            v = dict.get(v or {}, x)
        return v


def mk(aec=True):
    e = E.Engine.__new__(E.Engine)
    e.s = S(persona="lira", audio={"barge_in": "smart"}); e._said = collections.deque(maxlen=40)
    e._echo_hits, e._echo_until, e._spoke_until, e._barge_snap, e._barge_name_until = [], 0.0, 0.0, None, 0.0
    e._turn_lock, e.turn, e.turn_n, e.pending_confirm, e.player, e.alarm = threading.RLock(), None, 5, None, None, None
    e.history, e.notes, e.asked, e.status = [], [], [], {"aec": True, "aec_real": aec, "headphones": False}
    e.state, e.follow_up_until, e._now_saying, e._intro_ear, e.wav_input = "speaking", 0.0, "", None, None
    e.restart_audio, e.stopping = threading.Event(), threading.Event(); e.reloads = 0; e._mic_rest_due = lambda: False
    e.emit = lambda *a, **k: None; e.note = e.notes.append; e.set_state = lambda st: setattr(e, "state", st); e.ask = lambda q, **k: e.asked.append((q, k))

    def loop():                                          # поток звука: переоткрылся
        while not e.stopping.is_set():
            if e.restart_audio.wait(0.02):
                e.restart_audio.clear(); time.sleep(0.25); e.reloads += 1; e._audio_opens = e.reloads     # как в ears_mic: флажок снят раньше, чем звук открыт
    threading.Thread(target=loop, daemon=True).start()
    return e


def greet(e, raw=True):
    t = Turn(5); t.q, t.images, t.full, t.spoken, t.gen_done = "Сегодня отмечено 1 дело.\n\n[Вечер, пользователь вернулся к компьютеру] Подведи итог дня", [], "", [], False
    t.raw, t.shown = raw, "👋 С возвращением" if raw else None
    e.state = "speaking"; e._spoke_until = time.monotonic()
    e.turn = t; e._said.append((time.monotonic(), SAID)); e._now_saying = SAID


e = mk(); ok(e._aec_ok(), "эхоподавление работает — ему верим")
greet(e); e.interrupt("речь"); e.handle_text("Привет, Миша, ты закрыла.", True, False)
ok(e.reloads == 1 and not e.restart_audio.is_set(), f"повтор — только когда звук уже открыт; услышала себя — эхоподавление загружено заново до ответа: {e.reloads}")
ok(e.asked and e.asked[0][1].get("raw") is True and e.asked[0][1].get("shown") == "👋 С возвращением", f"приветствие повторяется приветствием: {e.asked[0][1] if e.asked else None}")
ok(not e._aec_ok(), "десять минут «стоп» и имя перепроверяются")
greet(e); e.interrupt("речь"); e.handle_text("Ты закрыла оплату коммуналки, так что этот груз с плеч снят", True, False)
ok(e.reloads == 1, "второй раз подряд звук не дёргается (раз в 2 минуты)")
ok(e.notes and "включите" not in e.notes[-1] and "Эхоподавление сбилось" in e.notes[-1], f"совет по делу: {e.notes[-1:]}")
e.stopping.set()
e = mk(); greet(e, raw=False); e.interrupt("речь"); e.handle_text("Привет, Миша, ты закрыла.", True, False)
ok(e.asked and e.asked[0][1].get("raw") is False and e.asked[0][1].get("shown") is None, "вопрос человека повторяется вопросом"); e.stopping.set()
e = mk(aec=False); greet(e); e.interrupt("речь"); e.handle_text("Привет, Миша, ты закрыла.", True, False); e._echo_heard("ещё раз")
ok(e.reloads == 0 and any("включите" in n for n in e.notes), "без эхоподавления — как раньше: совет включить, звук не трогаем"); e.stopping.set()

# сон: тик раз в 5 с, а прошло больше минуты
e = mk(); e.state = "idle"; e.hold = None; e.s["welcome"] = {"away_min": 20}; e._auto_update_tick = lambda i: None; e._listen_watchdog = lambda: None; e.back = []; e._welcome_back = lambda g, **k: e.back.append((g, e.reloads))
import presence  # noqa: E402
sleeps = iter([0.0, 0.0, 0.0, 3600.0, 3600.0, 3600.0, 3600.0])
presence.idle_seconds = lambda: 1


class Stop:
    n = 0

    def wait(self, s):
        Stop.n += 1; e.state = "speaking" if Stop.n == 2 else "idle"; Stop.busy = e.reloads if Stop.n == 3 else getattr(Stop, "busy", 0); return Stop.n > 4

    def is_set(self):
        return False


stop0, e.stopping = e.stopping, Stop()
total, presence.slept_total = presence.slept_total, lambda: next(sleeps, 3600.0)
try:
    e._welcome_loop()
finally:
    presence.slept_total = total
ok(e.reloads == 1, f"проснулись — эхоподавление загружено заново один раз: {e.reloads}"); stop0.set()
ok(Stop.busy == 0, "говорит — не обрываем, обновим, когда освободится")
ok(abs(presence.slept_total()) < 1e9 and "CLOCK_BOOTTIME" in (ROOT / "core/presence.py").read_text(encoding="utf-8"), "сон — по часам загрузки: перевод часов не сон")
src = (ROOT / "core/ears_listen.py").read_text(encoding="utf-8")
ok('self.status.get("aec_real") and not self._aec_ok() \\\n                        and self._stop_verify(phrase, b"".join(self._mic_ring), now)' in src and "not self._aec_ok() and self._own_word(phrase)" in src, "слух: «стоп» после прорыва эха решает точная модель")

# №1589: «Удали эту задачу» — название другим ключом не теряется, пустое — понятная просьба
import domains as D, tools_tasks as TT  # noqa: E401,E402
from tools_base import ToolError  # noqa: E402
for k in ("name", "title", "task"):
    ok(D.LOWER["tasks"]["remove"]({"op": "remove", k: "Оптимизация сервера"}) == ("remove_task", {"name": "Оптимизация сервера"}), f"удалить задачу: ключ {k}")
ok(D.LOWER["tasks"]["tell"]({"text": "готово", "what": "вот файлы"}) == ("tell_task", {"text": "готово"}), "сообщение задаче — не её название")
ok(D.LOWER["tasks"]["remove"]({"title": "Задача", "id": "a1b2c3d4"}) == ("remove_task", {"name": "a1b2c3d4"}) and D.LOWER["tasks"]["remove"]({"id": 1, "text": "по"}) == ("remove_task", {}), "точный id — первым; номер и обрывок текста — не название")


class TM:                                                # удаление — без корзины: чужую задачу не трогать (рецензия 1.2.26)
    def __init__(self):
        self.gone = []
        self.all = [{"id": "a1b2c3d4", "title": "Смета на ремонт"}, {"id": "b1b2c3d4", "title": "Задача по физике"}, {"id": "c1b2c3d4", "title": "Отчёт за 2021 год"}, {"id": "d1b2c3d4", "title": "План ремонта"}]

    def list(self):
        return self.all

    def get(self, x):
        t = next((t for t in self.all if x in (t["id"], t["title"])), None)
        if not t:
            raise KeyError(f"нет задачи «{x}»")
        return types.SimpleNamespace(**t)

    def delete(self, tid):
        self.gone.append(tid)


def rm(name):
    tm = TM(); TT._tm = lambda ctx: tm
    try:
        TT.t_remove_task({"name": name} if name else {}, {}); return tm.gone, ""
    except ToolError as x:
        return tm.gone, str(x)


for n, w in (("Смета", ["a1b2c3d4"]), ("a1b2c3d4", ["a1b2c3d4"]), ("задача по физике", ["b1b2c3d4"]), ("ремонт", []), ("задача", []), ("эту задачу", []), ("1", []), ("по", []), ("", [])):
    g, r = rm(n)
    ok(g == w and ("спроси" in r.lower() or bool(w)) and "x00" not in r, f"удалить «{n}» → {g or r[:90]}")
import audio_io as A  # noqa: E402
ec = A.EchoCancel(); ec.active = True; seen = []
A._run = lambda a, **k: (seen.append(a), (0, f"7\tmodule-null-sink\t\n9\tmodule-echo-cancel\taec_method=webrtc source_name={A.AEC_SOURCE} sink_name=x", ""))[1]
A.shutil.which = lambda n: "/usr/bin/pactl"; A._pulsectl_ok = lambda: False
ec.teardown(); ok(not seen, "при выходе чужой модуль (вторая копия) не трогаем")
ec.active = True; ec.teardown(left=True)
ok(["pactl", "unload-module", "9"] in seen, f"модуль от прошлого запуска тоже выгружается: {seen}")
import talk_lean as T, modules  # noqa: E401,E402
talk = lambda s: T.talk_turn(s, [], modules.wanted(s))  # noqa: E731
ok(not any(map(talk, ("Устала читать, прочти вслух", "Моя встреча во сколько?", "Как думаешь, дождь будет?", "Стоит ли брать зонт?"))), "просьба в хвосте, «во сколько» и погода — не болтовня")
ok(not [s for s in ("Пожалей меня", "Спокойной ночи", "Мне грустно, день был тяжёлый", "Устала, боюсь не справиться", "Как ты думаешь, почему люди врут?") if T.tail_ask(s)], "беседу за просьбу не принимаем")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}")); sys.exit(bool(fails))
