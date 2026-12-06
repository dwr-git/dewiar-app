"""№1282 (02.12): «Лира и другие агенты начинают приветствовать — долго меня не было, ничего не случилось — и запускают
какой-то урок. Я дал им чёткую команду не начинать разговор, если я их не вызываю, но она постоянно нарушается». Просьба
уходила модели, та обещала «больше не буду», а приветствие при возвращении (welcome.on) и предложение урока оставались
включены. Теперь это команда программы, без модели: «не начинай разговор первой», «молчи, пока не позову» — выключает и то
и другое; «не предлагай уроки» — только урок; «можешь снова заговаривать первой» — включает. Жалобы и просто фразы с «не»
(«почему ты не начинаешь разговор», «не говори маме») — не команда.
№1281 (02.12, Mac): run_command с «head -c 600» разрезал русскую букву — UnicodeDecodeError и автоотчёт вместо вывода."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import answer_direct as AD  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class S:
    def __init__(self):
        self.d = {"welcome": {"on": True, "away_min": 20}}

    def get(self, a, k=None):
        return self.d.get(a, {}).get(k) if k else self.d.get(a)

    def update(self, patch):
        for a, v in patch.items():
            self.d.setdefault(a, {}).update(v)

    def snapshot(self):
        return self.d


class Course:
    offer = True

    def set_offer(self, on):
        self.offer = bool(on)


def eng():
    e = types.SimpleNamespace(s=S(), course=Course(), said=[])
    e.emit = lambda *a, **k: None
    e._say_quick = lambda msg, said, via=None, **k: e.said.append(msg)
    e.cmd = types.MethodType(AD.DirectMixin._first_word_cmd, e)
    return e


OFF = ["Я сказал не начинать разговор. Тебе опять непонятно.", "Не начинай разговор, если я тебя не вызываю",
       "Лира, не заговаривай первой", "Не начинайте со мной разговор сами", "Молчи, пока я тебя не позову",
       "не здоровайся, когда я возвращаюсь", "не говори первой"]
for t in OFF:
    e = eng()
    r = e.cmd(t)
    ok(r and e.s.get("welcome", "on") is False and e.course.offer is False and "первой больше не заговорю" in e.said[-1],
       f"«{t}» — приветствие и урок выключены настройкой, сказано, как вернуть")
e = eng()
e.cmd("Не начинай разговор первой")
r = e.cmd("Лира, можешь снова заговаривать первой")
ok(r and e.s.get("welcome", "on") is True and e.course.offer is True, "«можешь снова заговаривать первой» — включено обратно")
e = eng()
r = e.cmd("не предлагай мне больше уроки")
ok(r and e.course.offer is False and e.s.get("welcome", "on") is True, "«не предлагай уроки» — только урок, приветствие остаётся")
for t in ["почему ты не начинаешь разговор?", "не говори маме про подарок", "начни разговор с анекдота", "я не хочу говорить о погоде",
          "ты не заговоришь?", "Напиши Андрею: не начинай разговор первой", "не начинай разговор с цены, это грубо",
          "скажи Пете не заговаривать первой", "не здоровайся так официально", "давай урок",
          "Напиши письмо Андрею: не начинай разговор с цены, сначала спроси, как дела, а потом уже переходи к делу, "
          "потому что он обижается, когда сразу про деньги, и вообще будь вежлив, он старый друг, ему уже за шестьдесят, и он не любит спешку"]:
    e = eng()
    ok(not e.cmd(t) and e.s.get("welcome", "on") is True and e.course.offer, f"«{t[:50]}» — не команда, настройки не тронуты")

src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._first_word_cmd(text, via)" in src and src.index("self._first_word_cmd(text, via)") < src.index("handoff = None if quiet"),
   "команда проверяется до модели")
mus = (ROOT / "core/engine_music.py").read_text(encoding="utf-8")
w = mus[mus.index("def _welcome_back"):]
ok('self.s.get("welcome", "on") is False' in w[:1500], "приветствие при возвращении молчит, когда welcome.on выключен")

# №1354 (06.12): «Ваш совет никак не помогает» — Лира поздоровалась при возвращении, а человек ответил «Я тебя звал?».
# Возражение сразу после её приветствия (5 минут) — тоже «не начинай первой»; без приветствия — обычная фраза
import time as _t  # noqa: E402
for t in ["Я тебя звал?", "Я тебя не звал. Заткнись и спрячься.", "Молчи!", "Отстань", "кто тебя спрашивал"]:
    e = eng(); e._greeted_at = _t.time() - 30
    ok(e.cmd(t) and e.s.get("welcome", "on") is False and e.said[-1].startswith("Простите.") and "первой больше не заговорю" in e.said[-1],
       f"после её приветствия «{t}» — приветствие выключено, извинилась")
for t in ["Я тебя звал?", "Отстань"]:
    e = eng()
    ok(not e.cmd(t) and e.s.get("welcome", "on") is True, f"без приветствия «{t}» — обычная фраза модели")
e = eng(); e._greeted_at = _t.time() - 600
ok(not e.cmd("Я тебя звал?") and e.s.get("welcome", "on") is True, "через 10 минут после приветствия — обычная фраза")
ok("self._greeted_at = time.time()" in mus, "приветствие при возвращении запоминает время")

import tools_pc  # noqa: E402
if os.name != "nt":
    try:
        out = tools_pc.t_run_command({"command": "printf 'абв' | head -c 3"}, {})
        ok("код выхода 0" in out and "а" in out, f"run_command: русская буква разрезана пополам — вывод, а не сбой: {out!r}")
    except Exception as ex:  # noqa: BLE001
        ok(False, f"run_command упал: {ex!r}")
print("ALL OK" if not fails else f"FAILED: {len(fails)}")
sys.exit(1 if fails else 0)
