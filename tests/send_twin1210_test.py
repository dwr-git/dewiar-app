"""План «Качество», шаг 3 — повтор действия не удваивает мир: отправки и задачи. «Напиши маме: буду в 7», потом «ты же не
отправила! напиши маме: буду в 7» или модель вызвала дважды — мама получила бы два одинаковых сообщения; две одинаковые задачи
жгли бы лимит и писали в одни файлы. Теперь то же сообщение тому же тем же путём за 3 минуты — «уже ушло в ЧЧ:ММ» (op exists:
журнал хода не считает это «отправила сейчас»); «отправь ещё раз» — шлём; та же задача в работе — вторую не запускаем."""
import os, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_STATE_DIR"] = tempfile.mkdtemp()
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import idem  # noqa: E402
import ledger  # noqa: E402
import tools_people as TP  # noqa: E402
import tools_mail as TMa  # noqa: E402
import tools_tasks as TT  # noqa: E402

for t, want in (("отправь ещё раз", True), ("продублируй маме", True), ("повтори сообщение", True), ("отправь снова", True),
                ("ты же не отправила!", False), ("так и не отправила маме", False), ("напиши маме: буду в 7", False),
                ("ничего не отправила, отправь ещё раз", False)):
    ok(idem.again(t) == want, f"«{t}» — {'просит ещё раз' if want else 'не просьба повторить'}")


class Close:
    def __init__(self):
        self.sent = []

    def send(self, to, text, files):
        self.sent.append((to, text))
        return {"to": to}

    def person(self, n):
        return {"name": n}


said = {"t": "напиши маме: буду в 7"}
c = Close()
ctx = {"close": c, "turn_text": lambda: said["t"]}
r1 = TP.t_close_send({"to": "Мама", "text": "Буду в 7"}, ctx)
said["t"] = "ты же не отправила! напиши маме: буду в 7"
r2 = TP.t_close_send({"to": "мама", "text": "буду в 7!"}, ctx)
ok(len(c.sent) == 1 and str(r2).startswith("Не отправлено повторно") and getattr(r2, "out", {}).get("op") == "exists",
   f"«Близкие»: то же сообщение второй раз — не ушло: {str(r2)[:70]}")
r3 = TP.t_close_send({"to": "Мама", "text": "И купи хлеба"}, ctx)
ok(len(c.sent) == 2, "другой текст — уходит")
said["t"] = "отправь ещё раз маме"
TP.t_close_send({"to": "Мама", "text": "Буду в 7"}, ctx)
ok(len(c.sent) == 3, "«отправь ещё раз» — уходит")
acts = [{"name": "close_send", "ok": True, "out": {"op": "exists"}}]
ok(not ledger.backed("Отправила маме.", acts), "журнал хода: «отправила» итогом «уже ушло» не подкреплено")


class Mail:
    def __init__(self):
        self.n = 0

    def send(self, to, subject, body, files, box=None):
        self.n += 1
        return {"subject": subject, "to": [to], "attachments": []}

    def configured(self):
        return True


m = Mail()
said["t"] = "отправь письмо Ивану"
mctx = {"mail": m, "turn_text": lambda: said["t"]}
TMa._mail = lambda ctx: ctx["mail"]
TMa.t_send_email({"to": "ivan@example.com", "subject": "Отчёт", "body": "Привет, отчёт во вложении"}, mctx)
r = TMa.t_send_email({"to": "ivan@example.com", "subject": "Отчёт", "body": "Привет, отчёт во вложении"}, mctx)
ok(m.n == 1 and str(r).startswith("Не отправлено повторно") and "письмо" in str(r), "письмо второй раз — не ушло")


class Task:
    def __init__(self, status, goal):
        self.status, self.title, self.data = status, "Чистка Загрузок", {"goal": goal}


tm = types.SimpleNamespace(tasks={"a": Task("running", "Почисти Загрузки от дубликатов")})
TT._tm = lambda ctx: tm
r = TT.t_start_task({"goal": "почисти загрузки от дубликатов!"}, {})
ok(str(r).startswith("Такая задача уже есть") and getattr(r, "out", {}).get("op") == "exists", f"та же задача в работе — вторую не запускаем: {str(r)[:60]}")
tm.tasks["a"].status = "done"
created = []
tm.create = lambda *a, **k: created.append(a) or types.SimpleNamespace(title="x")
TT._start_ask = lambda a, ctx, goal: ""
TT.t_start_task({"goal": "почисти загрузки от дубликатов"}, {})
ok(created, "прошлая такая же уже закончилась — новая запускается")

app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("SENT_RECENT[sentKey(a.to, a.text)] = Date.now()" in app and "Не (?:записано|отправлено) повторно" in app,
   "телефон: «Близкие» — то же правило, журнал хода — «уже было»")
if fails:
    sys.exit(1)
print("ALL OK")
