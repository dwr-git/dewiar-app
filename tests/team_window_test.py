"""Персонажи не отвечают друг за друга (отзыв 13.10: «обсудила задачу с Патриком, переключилась на Лиру — а она мне
про задачу Патрика»). core/engine_answer.team_window: разговор с коллегой — одной справкой «это их разговор, не
продолжай его», свой — дословно; перед вопросом после чужого разговора — «[Теперь пользователь обращается к тебе:]»."""
import srctext  # noqa: E402 — текст исходника вместе с частями (tests/srctext.py)
import os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from engine_answer import team_window  # noqa: E402
NAMES = {"lira": "Лира", "patrik": "Патрик"}
H = [{"role": "user", "content": "Лира, привет"}, {"role": "assistant", "content": "Привет!", "who": "lira"},
     {"role": "user", "content": "Патрик, давай обсудим ремонт ванной"}, {"role": "assistant", "content": "План: плитка, сантехника.", "who": "patrik"},
     {"role": "user", "content": "Отлично, завтра начнём"}, {"role": "assistant", "content": "Всё записано, завтра начнём.", "who": "patrik"}]
w = team_window(H, "lira", NAMES.get)
# 23.10 (письмо пользователя): у каждого персонажа свой разговор — чужой в окно не попадает вовсе;
# №515 (04.11): но что слово переходило к коллеге — пометкой «до этого — Патрик, дальше — ты»
ok([m["role"] for m in w] == ["user", "assistant", "user"] and w[0]["content"] == "Лира, привет" and w[1]["content"] == "Привет!",
   f"у Лиры — её разговор и пометка о Патрике: {[m['content'][:20] for m in w]}")
ok(w[2].get("team") and "с коллегой — Патрик (2 реплики)" in w[2]["content"] and "дальше отвечаешь ты — Лира" in w[2]["content"]
   and "ремонт" not in w[2]["content"] and "плитка" not in w[2]["content"], "№515: пометка — кто говорил и кто дальше, без чужого разговора")
w2 = team_window(H, "patrik", NAMES.get)
ok([m["role"] for m in w2] == ["user", "user", "assistant", "user", "assistant"] and w2[0].get("team") and "коллегой — Лира (1 реплика)" in w2[0]["content"]
   and "дальше отвечаешь ты — Патрик" in w2[0]["content"] and "привет" not in w2[0]["content"].lower(), "у Патрика — его разговор, а перед ним пометка о Лире")
H2 = H[:-1] + [dict(H[-1], handoff="lira")]
w3 = team_window(H2, "lira", NAMES.get)
ok(w3[-1].get("team") and "передал(а) слово тебе" in w3[-1]["content"] and "Патрик: План: плитка" in w3[-1]["content"],
   "Патрик сам передал слово Лире («позови Лиру») — его разговор справкой")
# ---- 24.12 (экзамен sit_goal): вопрос передала программа — нить не рвётся ----
import time  # noqa: E402
from answer_rules import relay_to  # noqa: E402
LONG = "Первый — о провальном проекте. " + "Подробности. " * 60 + "Второй — о конфликте приоритетов. Третий — о буксующей команде."
R = [{"role": "user", "content": "В среду собеседование, какие три вопроса зададут?", "t": time.time()},
     {"role": "assistant", "content": LONG, "who": "patrik", "handoff": "lira", "relay": ["lira"]}]
w4 = team_window(R, "lira", NAMES.get)
ok(len(w4) == 1 and "Третий — о буксующей команде" in w4[0]["content"] and "один и тот же разговор" in w4[0]["content"] and "Не говори, что не видишь" in w4[0]["content"],
   "ответ специалиста Лира видит целиком и продолжает, а не «я не видела вашего разговора»")
T = [{"role": "user", "content": "Еду в Казань на три дня с детьми", "t": time.time()}, {"role": "assistant", "content": "Чудесно! Возьмите тёплые вещи.", "who": "lira"}]
relay_to(T, "patrik", "lira"); relay_to(T, "patrik", "lira")
w5 = team_window(T + [{"role": "user", "content": "Что лучше выбрать — поезд или самолёт?"}], "patrik", NAMES.get)
ok(T[-1]["relay"] == ["patrik"] and "Казань на три дня с детьми" in w5[0]["content"], "специалист, которому передали вопрос, знает, о чём шла речь")
OLD = [dict(T[0], t=time.time() - 7200), {"role": "assistant", "content": "Ок", "who": "lira"}]; relay_to(OLD, "patrik", "lira")
ok("relay" not in OLD[-1], "разговор двухчасовой давности не передаётся")
ok("ремонт" not in str(team_window(H, "lira", NAMES.get)), "позвали Патрика сами — его разговор по-прежнему отдельный")
# рецензия 24.12: свежесть — у каждой реплики, а не у последней; личный разговор с Патриком до передачи — не Лирин
now = time.time(); u = lambda c, dt=0: {"role": "user", "content": c, "t": now - dt}; a = lambda c, w, **k: {"role": "assistant", "content": c, "who": w, **k}  # noqa: E731
M = [u("Мой диагноз — гастрит", 90000), a("Берегите себя", "lira"), u("Привет"), a("Здравствуйте!", "lira")]; relay_to(M, "patrik", "lira")
ok("диагноз" not in str(team_window(M + [u("Помоги с речью")], "patrik", NAMES.get)) and M[-1].get("relay") == ["patrik"], "вчерашнее после сегодняшнего «привет» специалисту не уходит")
P = [u("Думаю уволиться, жене не говори"), a("Понимаю", "patrik"), u("Какие вопросы зададут?"), a("Три вопроса.", "patrik", relay=["lira"])]
ok("уволиться" not in str(team_window(P, "lira", NAMES.get)) and "Три вопроса" in str(team_window(P, "lira", NAMES.get)), "разговор с Патриком до передачи Лире не показан")
G = [u("Еду в Казань с детьми"), a("Чудесно!", "lira")]; relay_to(G, "patrik", "lira"); G += [u("Как провести день?"), a("Утром — кремль.", "patrik", relay=["lira"])]; relay_to(G, "gaston", "lira")
w6 = str(team_window(G + [u("А что там поесть?")], "gaston", NAMES.get)); ok("Казань" in w6 and "кремль" in w6, "третий специалист знает и Лиру, и второго")
BIG = [x for k in range(6) for x in (u(f"Вопрос {k}"), a(f"Ответ {k}. " + "слово " * 460, "patrik", relay=["lira"]), u("Ясно"), a("Хорошо.", "lira"))]
sz = sum(len(m["content"]) for m in team_window(BIG + [u("Что дальше?")], "lira", NAMES.get)); ok(sz < 7500, f"шесть передач с длинными ответами — справка не распухает: {sz} знаков")
CUT = [u("Подробно про вопросы"), a("Первый — о провале …(меня перебили)", "patrik", relay=["lira"])]
ok("о провале" in str(team_window(CUT + [u("Хватит")], "lira", NAMES.get)), "перебили специалиста — Лира знает, что он успел сказать")
from llm_text import ServiceNoteFilter  # noqa: E402
sf = ServiceNoteFilter(); ok("один и тот же разговор" not in sf.feed(w4[0]["content"]) + sf.tail(), "пометку о разговоре модель вслух не повторит")
import engine_tools as ET  # noqa: E402


class RP:
    def get(self, pid): return {"id": pid, "main": pid == "lira"}
    def all(self): return [{"id": "agent", "route": r"\b(код|программ|приложени)"}, {"id": "patrik", "route": r"\b(собеседован|обсуд)"}]


re_ = type("RE", (), {"s": type("S0", (), {"get": lambda self, *k: "lira" if k == ("persona",) else None})(), "personas": RP(), "REMIND_ASK": ET.ToolsMixin.REMIND_ASK})()
rt = lambda q: ET.ToolsMixin._route(re_, q)  # noqa: E731
ok(rt("Помоги с собеседованием") == "patrik" and rt("На первый я отвечу так: «Я вёл проект запуска приложения, команда 6 человек». Нормально?") is None
   and rt("Поправь код программы") == "agent" and rt("«Программа»") is None and rt("Прочти „Код программы“") is None, "слова в кавычках — не тема: реплика не уходит третьему")
ok(team_window([{"role": "user", "content": "Как дела?"}], "lira", NAMES.get) == [{"role": "user", "content": "Как дела?"}], "без ответа — реплика нынешнего")


class P:
    def get(self, pid): return {"name": NAMES.get(pid, "Коллега")}


class S:
    def get(self, *k, default=None): return {("llm", "history_turns"): 20, ("llm", "history_reset_seconds"): 28800, ("persona",): "lira"}.get(tuple(k), default)


class C:
    def expired(self, s): return False
    def window(self, h, n): return h


import engine_answer as EA  # noqa: E402
eng = type("E", (), {"s": S(), "conv": C(), "history": H, "personas": P()})()
cls = next(v for v in vars(EA).values() if isinstance(v, type) and "_messages" in vars(v))
msgs = cls._messages(eng, "Помоги с поздравлением маме")
ok(msgs[-1]["role"] == "user" and msgs[-1]["content"].endswith("[Теперь пользователь обращается к тебе:]\nПомоги с поздравлением маме")
   and "Патрик" in msgs[-1]["content"] and not any("ремонт" in str(m["content"]) for m in msgs),
   f"Лира не видит разговора о ремонте с Патриком, но знает, что говорил он: {[str(m['content'])[:30] for m in msgs]}")
eng.history = H2
msgs = cls._messages(eng, "Что думаешь?") if "cls" in dir() else EA.AnswerMixin._messages(eng, "Что думаешь?")
ok("[Теперь пользователь обращается к тебе:]" in msgs[-1]["content"], "после передачи слова — вопрос явно к Лире")
src = srctext.text(ROOT, "core/engine_commands.py")
ok('m["who"] = a["id"] + "~удалён"' in src, "удалили персонажа — его разговор в архив, новый с тем же именем начнёт с чистого листа")
pp = (ROOT / "core/personas.py").read_text(encoding="utf-8")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("не продолжай его и не отвечай за коллегу" in pp and "не продолжай его и не отвечай за коллегу" in app, "правило команды — в подсказке на компьютере и телефоне")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
