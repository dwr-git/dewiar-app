"""№1415–1417 (10.12, компьютер): пароль приложения Google вставили — «почта не подключается»; рассылка двум клиентам и письмо
сотруднику — ни одно не ушло, а в «Рассылке» стояло «ушла» с зелёной полосой. Теперь: пароль из буфера — без невидимых знаков
и пробелов любого вида (неразрывных, «тонких»); рассылка не начинается, если последняя проверка ящика не прошла (с понятным
«что сделать»); не ушло ни одного — «не ушла», часть — «ушла не всем»."""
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


import mail  # noqa: E402
for raw in ("abcd efgh ijkl mnop", "abcd efgh ijkl mnop", "abcd efgh ijkl mnop", " abcd efgh ijkl mnop\n",
            "​abcdefghijklmnop​", "abcdefghijklmnop"):
    ok(mail.app_password(raw) == "abcdefghijklmnop", f"пароль приложения {raw!r} — 16 букв без пробелов")
ok(mail.app_password("my pass 12") == "my pass 12", "обычный пароль с пробелами — как есть (только края)")
b = mail.Box({}, None, lambda: None)
b.save({"address": "someone@gmail.com", "password": "abcd efgh ijkl mnop"})
ok(b.data.get("password") == "abcdefghijklmnop", "при сохранении из студии — то же")

import mailing  # noqa: E402
import tempfile  # noqa: E402


class FakeSMTP:
    def __init__(self):
        self.sent = []

    def send_message(self, msg):
        self.sent.append(msg)
        return {}

    def quit(self):
        pass


def box(check):
    b = mail.Box({"address": "me@firma.ru", "password": "x", "smtp_host": "smtp.firma.ru", "imap_host": "imap.firma.ru"},
                 None, lambda: None)
    if check is not None:
        b.data["check"] = dict(check)
    b._smtp = FakeSMTP
    return b


class Host:
    def __init__(self, boxes):
        self.events, self.pushes = [], []
        bx = boxes
        self.mail = type("M", (), {"configured": lambda s: True, "boxes": bx, "addresses": lambda s: ["me@firma.ru"],
                                   "send": lambda s, *a, **k: {"to": ["a@b.ru"]}})()

    def emit(self, ev, **k):
        self.events.append((ev, k))

    def push(self, *a, **k):
        self.pushes.append(a)


def starts(check):
    m = mailing.Mailing(Host([box(check)]), Path(tempfile.mkdtemp()) / "m.json")
    m.pause_s = 0
    d = m.draft("Тема", "Здравствуйте!", "list", "a@b.ru")
    try:
        m.start(d["id"])
        return True
    except mailing.MailingError as e:
        return "вход не прошёл" in str(e) and False


# класс: не прошла отправка — не начинаем; не прошло только чтение (IMAP закрыт) — рассылке не мешает (ревью 1.1.71)
ok(not starts({"ok": False, "smtp": False, "imap": True}), "вход для отправки не прошёл — рассылка не начинается")
ok(not starts({"ok": False}), "старая проверка без «smtp» — по общему итогу: не начинается")
ok(starts({"ok": False, "smtp": True, "imap": False}), "закрыто только чтение почты — рассылка идёт: отправка работает")
ok(starts(None) and starts({"ok": True, "smtp": True, "imap": True}), "проверки не было или прошла — рассылка идёт")
# «Письмо себе» ушло — отправка работает: «вход не прошёл» снят
b = box({"ok": False, "smtp": False, "imap": True, "auth": True})
b.send("", "Dewiar: проверка почты", "проверка")
ok(b.data["check"]["smtp"] is True and b.data["check"]["ok"] is True and not b.data["check"]["auth"],
   f"письмо ушло — проверка ящика обновлена, рассылку больше не держит: {b.data['check']}")
js = (ROOT / "ui/studio/mailing.js").read_text(encoding="utf-8")
ok('"не ушла"' in js and '"ушла не всем"' in js and "c.failed && !c.sent" in js, "«Рассылка»: не ушло ни одного — «не ушла», часть — «ушла не всем»")
css = (ROOT / "ui/studio/studio.css").read_text(encoding="utf-8")
ok(".mg-c.st-failed .mg-bar i" in css, "и полоса — не зелёная")
if fails:
    sys.exit(1)
print("ALL OK")
