"""№1388 (08.12, компьютер 1.1.53, Андрей): «Лира проверяет почту. Просил её не говорить ничего, если новых писем нет. Она всё
равно вылазит: „говорить нечего, новых писем нет, последнее было…“ и рассказывает, что было последнее». Раньше решала модель
(слово ТИШИНА); теперь дело-проверка помнит письма, которые уже видело (core/job_watch.py), и молчит, если нового нет, — что
бы модель ни написала. Класс: формулировки дела-проверки (по-русски и по-английски) и не-проверки; первый прогон, тот же
список, новое письмо, пустой список, ящик не ответил, модель почту не открыла; несколько ящиков. Заодно: «письма от hh.ru
(…@hh.ru)» — hh.ru отправитель, а не страница (проверка «в вопросе ссылка» каждый час гоняла модель читать главную hh.ru)."""
import os, sys, threading
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import job_watch as W  # noqa: E402

# 1) молчать ли без нового — свойство дела (only_new), а не догадка по тексту каждый час (проверяющий 1.1.55, четыре круга:
#    «если нет новых писем — скажи мне об этом» разбор текста принимал за «молчи»). Голосом при заведении — узко, и Лира
#    повторяет «если нового нет — промолчу» в подтверждении
for t in ("Каждый час проверяй почту, говори только если новое", "Каждый час проверяй почту и сообщай только о новых письмах",
          "Проверяй почту каждые 2 часа, не говори ничего, если новых писем нет", "Каждый час проверяй почту; если новых писем нет — молчи",
          "Каждый час проверяй почту, если нет новых — ничего не говори", "Проверяй почту каждый час, не беспокой, если ничего нового",
          "Каждое утро присылай курс, только если он изменился... только если появилось новое"):
    ok(W.only_new_said(t), f"при заведении — «только новое»: «{t[:70]}»")
for t in ("Каждый час проверяй почту и сообщай о важном", "Каждый час проверяй почту. Если нет новых писем, скажи мне об этом",
          "Каждый час проверяй почту, если новых писем нет — скажи, что писем нет", "Каждый час проверяй почту и сообщи, если ничего нового — что всё ок",
          "Каждое утро присылай курс доллара", "Каждый час проверяй почту и напомни выпить витамины",
          # проверяющий 1.1.55, пятый круг: отрицание и «только если» не о новизне
          "Каждый час проверяй почту и не молчи, если нет новых писем", "Каждый час проверяй почту, а если новых нет — не молчи, скажи",
          "Каждый час проверяй почту и говори только если сейчас рабочее время", "Каждый час проверяй почту, сообщай только когда я за компьютером",
          "Каждый час проверяй почту, только когда приду домой", "Каждое утро рассказывай мне только о погоде"):
    ok(not W.only_new_said(t), f"при заведении — сообщать каждый раз: «{t[:70]}»")

# 2) что видно в результате read_emails (формат tools_mail.t_read_emails)
one = ("[7946] ● Tue, 08 Dec 2026 06:22 · Команда RouterAI <s@routerai.ru> · «Неделя в RouterAI» — 13 новых моделей\n"
       "[7947] Tue, 8 Dec 2026 10:28 · \"hh.ru\" <i@site.hh.ru> · «Ваш карьерный план» — Письмо\n\n"
       "Целиком письмо — read_email с номером в скобках; ответить — send_email с reply_to=номер и текстом ответа.")
two = ("Не ответил ящик a@yandex.ru — его письма не видны.\n\n"
       "[1:7947] Tue, 8 Dec 2026 10:28 · в a@yandex.ru · hh.ru · «Ваш карьерный план» — …\n[2:15] Tue · в b@mail.ru · Банк · «Выписка» — …")
ok(W.seen_in("read_emails", one) == (["mail:7946", "mail:7947"], ""), "номера писем одного ящика")
ok(W.seen_in("read_emails", two) == (["mail:1:7947", "mail:2:15"], "Не ответил ящик a@yandex.ru — его письма не видны."), "несколько ящиков и «не ответил ящик»")
ok(W.seen_in("read_emails", "Писем не нашлось.") == ([], ""), "пустой список — список без писем")
ok(W.seen_in("web_search", one) is None and W.seen_in("read_email", one) is None, "другие действия — не список писем")


class T:
    pass


def run(job, before, *outs, only_new=True):
    t = T()
    for name, out in outs:
        W.note(t, name, out)
    return W.verdict(job, before, getattr(t, "watch", None), only_new)


JOB = "Проверить почту Андрея (все ящики) и сообщить о важном"
q, seen = run(JOB, [], ("read_emails", one))
ok(q == "" and seen == ["mail:7946", "mail:7947"], "первый прогон: письма новые — говорим, запомнили")
q2, seen2 = run(JOB, seen, ("read_emails", one), ("read_email", "От: hh.ru …"))
ok(q2 == "quiet" and seen2 == seen, "тот же список через час — молчим (случай №1388)")
q3, seen3 = run(JOB, seen, ("read_emails", one.replace("[7947]", "[7950]")))
ok(q3 == "" and "mail:7950" in seen3, "пришло новое письмо — говорим")
ok(run(JOB, seen, ("read_emails", "Писем не нашлось."))[0] == "quiet", "непрочитанных нет — молчим")
ok(run(JOB, seen)[0] == "", "модель почту не открывала — решает прежний путь (job_nothing)")
ok(run(JOB, seen, ("read_emails", "Не ответил ящик a@yandex.ru — его письма не видны.\n\nПисем не нашлось."))[0] == "err",
   "ящик не ответил и писем не видно — сказать о сбое (раз в сутки решает _run_job)")
ok(run(JOB, ["mail:1:7947", "mail:2:15"], ("read_emails", two))[0] == "err",
   "один ящик не ответил, у другого старое — не молчим: человек должен узнать, что ящик сломан (проверяющий 1.1.55)")

# составное дело — почта и ещё что-то: нового в почте нет, но погоду, календарь, курс человек ждёт (проверяющий 1.1.55)
for job, extra in (("Проверить почту и рассказать погоду", ("weather", "−5, снег")),
                   ("Каждое утро: проверить почту, календарь на день и курс доллара", ("calendar_list", "10:00 планёрка")),
                   ("Проверяй почту и Telegram-канал, сообщай о новом", ("web_search", "…")),
                   ("Следи за ценой биткоина и почтой", ("crypto", "…")),
                   ("Monitor my inbox and summarize the weather", ("weather", "…")),
                   ("Проверяй почту и сайт школы, говори только если новое", ("read_webpage", "…"))):
    t = T()
    W.note(t, "read_emails", one)
    W.note(t, extra[0], extra[1], {"url": "https://school12.by/news"} if extra[0] == "read_webpage" else {})
    ok(W.verdict(job, seen, t.watch, True)[0] == "", f"составное дело не глушим даже при only_new: «{job}»")
# а разбор писем (заметка, чтение заметки, страница вакансии по ссылке из письма) — это всё ещё почта (случай №1388)
t = T()
W.note(t, "read_emails", one)
W.note(t, "find_notes", "Заметки/Работа/Вакансии.md")
W.note(t, "read_file", "# Вакансии")
W.note(t, "read_webpage", "Напишите телефон…", {"url": "https://hh.ru"})
ok(W.verdict(JOB, seen, t.watch, True)[0] == "quiet", "разбор писем (заметка, страница hh.ru из письма) — всё ещё почта: молчим")
# сайт, названный в деле, — отдельный источник, даже если от него есть рассылка в ящике (проверяющий 1.1.55, второй круг)
HB = "[9001] Tue · Хабр <digest@habr.com> · «Лучшее за неделю» — …"
t = T()
W.note(t, "read_emails", HB)
W.note(t, "read_webpage", "…", {"url": "https://habr.com/ru/news/"})
ok(W.verdict("Проверяй почту и сайт habr.com, говори только если новое", ["mail:9001"], t.watch, True)[0] == "",
   "сайт из дела (habr.com) — не разбор письма, даже при рассылке Хабра в ящике")
# свой ящик — не отправитель: news.mail.ru не становится «почтовым» из-за адреса ящика @mail.ru
t = T()
W.note(t, "read_emails", "[5] Tue · в me@mail.ru · Банк <info@bank.by> · «Выписка» — …\n[6] Tue · в me@mail.ru · Магазин <s@shop.by> · «Скидки» — …")
W.note(t, "read_webpage", "…", {"url": "https://news.mail.ru"})
ok(W.verdict(JOB, ["mail:5", "mail:6"], t.watch, True)[0] == "", "страница с домена своего ящика — не разбор письма")
# отправитель, названный в деле, — разбор письма, даже если его писем нет в последних
t = T()
W.note(t, "read_emails", one)
W.note(t, "read_webpage", "…", {"url": "https://hh.ru"})
ok(W.verdict("Проверять почту, сообщать о важном; письма от hh.ru — разобрать", seen, t.watch, True)[0] == "quiet",
   "отправитель из дела (hh.ru) — разбор письма: молчим")
# старое письмо, впервые попавшее в список (модель взяла limit побольше), — не новое (проверяющий 1.1.55)
older = one + "\n[7700] Mon, 1 Dec 2026 · Банк <b@bank.by> · «Выписка» — …"
ok(run(JOB, seen, ("read_emails", older))[0] == "quiet", "старое письмо (номер меньше виденных) — не новое: молчим")
ok(run(JOB, ["mail:1:50"], ("read_emails", "[1:49] · старое\n[2:10] · другой ящик, впервые"))[0] == "",
   "ящик, которого дело ещё не видело, — его письма новые")
qn, sn = run(JOB, seen, ("read_emails", one), only_new=False)
ok(qn == "" and sn, "дело без only_new — не глушим (решает модель и job_nothing), но письма помним")
ok(run(JOB, ["mail:9000"], ("read_emails", "[12] Tue · Банк · «Новое» — …"))[0] == "",
   "нумерация ящика сменилась (ни одного виденного в списке) — невиданное считаем новым")
ok(len(run(JOB, [f"mail:{i}" for i in range(400)], ("read_emails", one))[1]) == W.KEEP, "память ограничена")

# 3) _run_job: модель пишет «новых писем нет, последнее было…» — молчим и сохраняем память в деле
import engine_music as EM  # noqa: E402


class R:
    def __init__(self):
        self.upd = []

    def update(self, rid, patch):
        self.upd.append((rid, patch))


class E(EM.MusicMixin):
    def __init__(self, answer, out):
        self.turn, self.state, self.alarm = None, "idle", None
        self.reminders, self.said, self.notes = R(), [], []
        self.answer, self.out = answer, out
        self.stopping = threading.Event()

    def _eve_done_today(self, item):
        return False

    def _job_prompt(self, item):
        return "…"

    def _bot_for(self, d):
        return None

    def ask(self, prompt, **kw):
        t = T()
        t.via_job = True
        W.note(t, "read_emails", self.out)
        kw["report"](True, self.answer, getattr(t, "watch", None))

    def emit(self, *a, **k):
        pass

    def announce(self, text):
        self.said.append(text)

    def note(self, text):
        self.notes.append(text)

    def health_problem(self, *a, **k):
        pass


ANS = "Говорить нечего: новых писем нет. Последнее было от hh.ru — «Ваш карьерный план на 2027 год», про рост в ИТ."
item = {"id": "j1", "kind": "job", "text": JOB, "deliver": "voice", "only_new": True}
e = E(ANS, one)
e._run_job(item)
ok(e.said == [ANS], "первый прогон после обновления — говорит (письма для дела новые)")
ok(any(p.get("seen") == ["mail:7946", "mail:7947"] for _, p in e.reminders.upd), "память дела сохранена (reminders.update seen)")
item["seen"] = ["mail:7946", "mail:7947"]
e2 = E(ANS, one)
e2._run_job(item)
ok(e2.said == [] and e2.notes == [], "через час то же — молчит, хотя модель написала длинный пересказ")
e3 = E("Новое письмо от банка: выписка за ноябрь.", one.replace("[7947]", "[7951]"))
e3._run_job(dict(item))
ok(e3.said == ["Новое письмо от банка: выписка за ноябрь."], "новое письмо — говорит")
BAD = "Не ответил ящик a@yandex.ru — его письма не видны.\n\n" + one
e4 = E("Ящик a@yandex.ru не ответил — проверьте пароль. Новых писем в остальных нет.", BAD)
it4 = dict(item)
e4._run_job(it4)
ok(len(e4.said) == 1 and it4.get("err_said"), "ящик сломан — сказала один раз")
e5 = E("Ящик a@yandex.ru не ответил — проверьте пароль.", BAD)
e5._run_job(it4)
ok(e5.said == [], "через час тот же сбой — молчит (раз в сутки)")
e6 = E("Новых писем нет.", BAD)
it6 = dict(item)
e6._run_job(it6)
ok(len(e6.said) == 1 and "Не ответил ящик a@yandex.ru" in e6.said[0], "модель промолчала о сбое — программа скажет сама (раз в сутки)")

src = (ROOT / "core/tools_remind.py").read_text(encoding="utf-8")
ok('"title", "seen", "err_said", "only_new")' in src, "reminders.update хранит seen и день сообщения о сбое")
src = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok('if getattr(turn, "via_job", False):' in src and "job_watch.note(turn, name, out, args)" in src, "ход дела запоминает список писем")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok('turn.full.strip() or turn.error, getattr(turn, "watch", None))' in src, "итог хода передаёт делу, что видели")

# 4) hh.ru в просьбе о почте — отправитель, а не страница
from quality_answer import ask_url  # noqa: E402

for a, want in (
        ("Проверить почту (все ящики, включая a@yandex.ru): если есть письма от hh.ru (no-reply@hh.ru) с вакансиями — кратко записать.", ""),
        ("Разбери рассылку из linkedin.com и кратко запиши вакансии в заметку", ""),
        ("Посмотри письма с ozon.ru и коротко скажи, что там", ""),
        ("Посмотри сайт python.org и коротко напиши, что там", "python.org"),
        ("Прочитай письмо и открой https://hh.ru/vacancy/123 — кратко, что там", "https://hh.ru/vacancy/123"),
        ("Проверь почту, нет ли писем с ozon.ru, и посмотри сайт wildberries.ru — что там нового", "wildberries.ru"),
        ("что на сайте dewiar.pro?", "dewiar.pro"),
        # проверяющий 1.1.55: сайт рядом со словом «почта» — всё ещё сайт
        ("Прочитай статью с habr.com и перешли мне по почте", "habr.com"),
        ("Открой новость из vc.ru и отправь письмом Пете", "vc.ru"),
        ("Посмотри, что пишут на сайте со skillbox.ru, и ответь на письмо", "skillbox.ru")):
    ok(ask_url(a) == want, f"ссылка в «{a[:60]}…» — {want or 'нет'}")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
