"""Владелец 02.12, 23:29: играет радио — «громче» без имени: «нет реакции» (радио уже на 100 % — громче своего плеера
некуда, и слово пропадало молча; теперь — громкость системы, как с именем); «„Назад“ не понимает» — «назад» и
«предыдущая» без имени возвращают станцию, что играла до «дальше» (на компьютере, как «дальше»); «„Играй“ не работает» —
после «стоп» «играй» / «продолжи» без имени снова включают радио (10 минут после паузы); «„стоп“ перестал работать, а через
время заработал» — «стоп», пока Лира говорит «Переключаю: …», обрывал только фразу, радио играло дальше: теперь и радио на
паузу; «стоп стоп» — тоже «стоп». «Чтобы работали и там, где плеер есть управляющий» — открыт плеер «Образы» → «Музыка»:
«дальше», «назад», «громче», «играй» без имени — кнопки открытого плеера и громкость компьютера. «Лира, продолжай
играть», «играй дальше» — снова играет (было: вызов и отбой)."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import answer_direct as AD  # noqa: E402
import listen  # noqa: E402
import music  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def eng(vol):
    e = types.SimpleNamespace(radio=types.SimpleNamespace(playing=True, volume=vol), calls=[])
    e._radio_step = types.MethodType(AD.DirectMixin._radio_step, e)
    e._pc_cmd = lambda t: e.calls.append(("pc", t)) or True
    e._music_cmd = lambda t: e.calls.append(("music", t)) or True
    e.radio.set_volume = lambda v: v
    e.radio.status = lambda: {}
    e.s = types.SimpleNamespace(update=lambda d: None)
    e.emit = lambda *a, **k: None
    e.set_state = lambda st: None
    return e


e = eng(1.0)
AD.DirectMixin._media_word(e, "громче")
ok(e.calls == [("pc", "Громче")], f"радио на 100 %, «громче» без имени — громкость системы, а не тишина: {e.calls}")
e = eng(0.6)
AD.DirectMixin._media_word(e, "громче")
ok(e.calls == [], "радио тише 100 % — громче само радио, как раньше")
e = eng(0.6)
AD.DirectMixin._media_word(e, "назад")
ok(e.calls == [("music", "назад")], f"«назад» без имени — к музыке: {e.calls}")
ok("назад" in listen.MEDIA_WORDS and "предыдущая" in listen.MEDIA_WORDS, "быстрый слух слышит «назад» и «предыдущая», пока играет радио")
for t in ["назад", "Назад!", "предыдущая станция", "верни прошлую станцию", "давай обратно"]:
    ok((music.parse(t, active=True) or {}).get("op") == "prev", f"«{t}» при радио — прежняя станция")
ok((music.parse("назад", active=False) or {}).get("op") != "prev", "радио не играет — «назад» не про музыку")
ok(listen.RESUME_WORDS == ["играй", "продолжи", "продолжай"] and listen.RESUME_S >= 300, "«играй», «продолжи» — в быстром слухе, без имени — только вскоре после паузы")
e = eng(0.6)
st = {"name": "Deep Space One"}
e.radio.paused, e.radio.playing = st, False
e.radio.resume = lambda: (setattr(e.radio, "playing", True), st)[1]
said = []
e.emit = lambda kind, **k: said.append((kind, k))
AD.DirectMixin._media_resume(e, "играй")
ok(e.radio.playing and any(k == "answer" and "Снова играет «Deep Space One»" in d.get("text", "") for k, d in said), "«играй» после паузы — радио снова играет")
el = (ROOT / "core/ears_listen.py").read_text(encoding="utf-8")
ok("fin.strip() in RESUME_WORDS and not self.radio.playing" in el and "< RESUME_S" in el and "or self._music_view()" in el,
   "слух: «играй» без имени — только когда своё радио недавно на паузе или открыт плеер «Образов»")
ok('if phrase in MEDIA_STOP and self.radio.playing and not self.meeting:' in el and "all(w in MEDIA_STOP for w in fw)" in el,
   "«стоп», пока Лира говорит при музыке, — и радио на паузу; «стоп стоп» — тоже пауза")
rd = (ROOT / "core/radio.py").read_text(encoding="utf-8")
ok("self.paused_at = time.monotonic()" in rd, "радио помнит, когда поставили на паузу")
ad = (ROOT / "core/answer_direct.py").read_text(encoding="utf-8")
ok("На паузе. Продолжить — «играй»." in ad, "подсказка после паузы — «играй», без имени")
import time as _t  # noqa: E402
e = eng(0.6)
e.radio.playing, e.radio.paused = False, None
e._music_view = types.MethodType(AD.DirectMixin._music_view, e)
e._media_ext = lambda act, w: e.calls.append(("ext", act))
AD.DirectMixin._media_word(e, "дальше")
ok(e.calls == [], "радио молчит и плеер «Образов» закрыт — «дальше» без имени не трогаем")
e._music_view_at = _t.monotonic()
for w, want in (("дальше", ("ext", "next")), ("назад", ("ext", "previous")), ("громче", ("pc", "Громче"))):
    e.calls.clear()
    AD.DirectMixin._media_word(e, w)
    ok(e.calls == [want], f"открыт плеер «Образов» — «{w}» без имени: {e.calls}")
e.calls.clear()
AD.DirectMixin._media_resume(e, "играй")
ok(e.calls == [("ext", "play_pause")], f"открыт плеер «Образов» — «играй» без имени продолжает: {e.calls}")
mm = (ROOT / "core/engine_mymusic.py").read_text(encoding="utf-8")
ok("self._music_view_at = time.monotonic()" in mm, "сцена «Музыка» спрашивает спектр — ядро знает, что плеер открыт")
import answer_rules as AR  # noqa: E402
for t in ["продолжи", "продолжай играть", "играй дальше", "включи обратно", "верни радио", "давай продолжай", "сними с паузы"]:
    ok(AR.RESUME_RX.match(t) is not None, f"«Лира, {t}» на паузе — снова играет")
ok(AR.RESUME_RX.match("продолжи рассказ") is None, "«продолжи рассказ» — не про радио")
src = (ROOT / "core/engine_music.py").read_text(encoding="utf-8")
ok('if op == "prev":' in src and "self._rd_back" in src, "«дальше» запоминает станцию — «назад» её возвращает")
print("ALL OK" if not fails else f"FAILED: {len(fails)}")
sys.exit(1 if fails else 0)
