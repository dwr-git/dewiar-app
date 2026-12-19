"""Веха 1.3, шаг «Ответ строит программа» — для всего ядра (1.2.7): «Близкие» (написать, позвонить, напомнить группе), почта
(письмо, ответ), задачи (запуск) возвращают итог данными (outcome.Done: cap, op, state, say) — фраза о сделанном собирается
из настоящего результата, модель не говорит «отправила» за программу (fast_confirm.confirm_log при «Журнале хода»).
Почта отклонила адресата — фразы нет: говорит модель, с оговоркой. Крупное («Близкие» op send) не теряет данные (domains.as_big)."""
import os, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import idem  # noqa: E402
idem.seen = lambda *a, **k: ""                      # повторы — своя проверка (idem), здесь — первое действие
idem.mark = lambda *a, **k: None
from outcome import say_of, out_of  # noqa: E402
from tools_people import t_close_send, t_close_call  # noqa: E402
from tools_mail import t_send_email  # noqa: E402
import fast_confirm, domains  # noqa: E401,E402


class Close:
    # как настоящие close.send / person / call (ревью 1.2.7): у человека в записи нет «to», имя — как в «Близких» (именительный)
    def send(self, to, text, files):
        return {"f": files}

    def person(self, to):
        return {"name": {"мама": "Мама", "андрей": "Андрей", "людмила": "Исаева Людмила"}.get(to, to)}

    def call(self, to, video):
        return {"name": self.person(to)["name"]}

    def group_of(self, g):
        return {"gid": "g1"}

    def gsend(self, gid, text, files, remind_at=None):
        return {"to": "в группу «Семья»"}


class Mail:
    def __init__(self, refused=()):
        self.ref = list(refused)

    def configured(self):
        return True

    def send(self, to, subject, body, files, box=None):
        return {"subject": subject, "to": [to], "attachments": [], "refused": self.ref}


ctx = {"close": Close(), "turn_text": lambda: ""}
r = t_close_send({"to": "мама", "text": "Буду в 7"}, ctx)
ok(say_of(r) == "Отправил: Мама." and (out_of(r) or {}).get("op") == "send", f"«Близкие» — написать: фраза из итога: {say_of(r)!r}")
for who, name in (("андрей", "Андрей"), ("людмила", "Исаева Людмила")):   # имя — как в «Близких», без склонения наугад
    ok(say_of(t_close_send({"to": who, "text": "x"}, ctx)) == f"Отправил: {name}.", f"«Близкие» — «{name}»: {name!r} без кривого падежа")
r = t_close_call({"to": "мама"}, ctx)
ok(say_of(r) == "Звоню: Мама.", f"«Близкие» — позвонить: {say_of(r)!r}")
r = t_close_send({"to": "Семья", "text": "дача", "remind_when": "в субботу в 10"}, ctx)
ok(say_of(r).startswith("Отправил в группу «Семья»: у каждого встанет напоминание"), f"«Близкие» — напомнить группе: {say_of(r)!r}")
ok(say_of(domains.as_big(t_close_send({"to": "мама", "text": "x"}, ctx), {"close"})) == "Отправил: Мама.",
   "крупное «Близкие» (op send) — данные итога не теряются")
r = t_send_email({"to": "a@b.c", "subject": "Счёт", "body": "…"}, {"mail": Mail(), "turn_text": lambda: ""})
ok(say_of(r) == "Отправил письмо «Счёт»: a@b.c.", f"почта — письмо: {say_of(r)!r}")
r = t_send_email({"to": "a@b.c", "subject": "Счёт", "body": "…"}, {"mail": Mail(["x@y.z"]), "turn_text": lambda: ""})
ok(not say_of(r) and "отклонила" in str(r), "почта отклонила адресата — фразы нет: говорит модель, с оговоркой")
ok(fast_confirm.confirm_log("Напиши маме, что буду в 7", [{"name": "close_send"}], [t_close_send({"to": "мама", "text": "Буду в 7"}, ctx)])
   == "Отправил: Мама.", "ход: «напиши маме…» — ответ строит программа (confirm_log)")
from gender import feminine  # noqa: E402
ok(feminine("Взялся за задачу «Отчёт» — сообщу, когда будет готово.").startswith("Взялась") and feminine("Отправил: Мама.").startswith("Отправила"),
   "у Лиры — в женском роде: «Взялась за задачу…», «Отправила: Мама.»")
# быстрый круг 1.2.7: в t_start_task был ещё и местный «from outcome import Done» — запуск падал (UnboundLocalError);
# поэтому запуск — по-настоящему, с менеджером задач-заглушкой
from tools_tasks import t_start_task  # noqa: E402
import types  # noqa: E402


class TM:
    tasks = {}

    def all(self):
        return []

    def estimate(self, goal):
        return {}

    def create(self, title, goal, project="", **kw):
        return types.SimpleNamespace(title=title, id="t1", status="running", data={"goal": goal})


try:
    r = t_start_task({"title": "Отчёт", "goal": "Собрать отчёт по продажам за месяц"}, {"tasks": TM(), "turn_text": lambda: ""})
    ok(say_of(r) == "Взялся за задачу «Отчёт» — сообщу, когда будет готово.", f"задачи — запуск: {say_of(r)!r}")
except Exception as e:  # noqa: BLE001
    ok(False, f"задачи — запуск упал: {type(e).__name__}: {e}")
src = (ROOT / "core/tools_tasks.py").read_text(encoding="utf-8")
ok('say=f"Взялся за задачу «{t.title}» — сообщу, когда будет готово."' in src and "from outcome import Done" in src.split("def ")[0],
   "задачи — запуск: «взялся… сообщу, когда будет готово» из итога")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
