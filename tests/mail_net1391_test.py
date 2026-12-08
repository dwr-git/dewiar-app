"""№1391 (08.12, сам при сбое, компьютер 1.1.55): почтовый сервер не ответил на чтение письма за 25 с — TimeoutError улетел
мимо MailError, ход упал с отчётом «сам при сбое». Класс: любой обрыв связи или ответа IMAP после входа (тайм-аут, разрыв,
ошибка протокола) в любом действии с ящиком — понятная MailError; при нескольких ящиках остальные показываются."""
import imaplib, os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_HOME", tempfile.mkdtemp())
import mail as M  # noqa: E402
import tools_mail  # noqa: E402
from tools import ToolError  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


class Conn:
    """IMAP после входа: выбрать папку и найти письма можно, а чтение письма обрывается ошибкой err."""
    def __init__(self, err, letters=()):
        self.err, self.letters = err, list(letters)

    def select(self, *a, **k):
        return "OK", [b"1"]

    def uid(self, cmd, *a):
        if cmd == "search":
            return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.letters) or 1))]
        if self.err:
            raise self.err
        n = int(a[0]) - 1
        raw = f"From: a@b.c\r\nSubject: {self.letters[n]}\r\nDate: Tue, 8 Dec 2026 14:48:00 +0300\r\n\r\nтекст".encode()
        return "OK", [(b"1 (FLAGS () BODY[]<0>", raw), b")"]

    def logout(self):
        pass


ERRS = [("тайм-аут чтения", TimeoutError("The read operation timed out")),
        ("разрыв соединения", ConnectionResetError(54, "Connection reset by peer")),
        ("ошибка TLS", __import__("ssl").SSLError("bad record mac")),
        ("сервер оборвал сессию", imaplib.IMAP4.abort("socket error: EOF")),
        ("ошибка ответа IMAP", imaplib.IMAP4.error("FETCH failed"))]


def mk(boxes):
    m = M.Mail(Path(tempfile.mkdtemp()) / "mail.json")
    m.boxes = []
    for addr, host, conn in boxes:
        b = M.Box({"address": addr, "password": "x", "smtp_host": "s", "imap_host": host, "imap_port": 993})
        b._imap = (lambda c: lambda: c)(conn)
        m.boxes.append(b)
    return m


NET = {"тайм-аут чтения": "не ответил вовремя", "разрыв соединения": "прервалась", "ошибка TLS": "прервалась",
       "сервер оборвал сессию": "прервалась", "ошибка ответа IMAP": "не приняла команду"}
for what, err in ERRS:
    b = mk([("me@yandex.ru", "imap.yandex.ru", Conn(err))]).boxes[0]
    for name, call in [("список писем", lambda: b.inbox(5)), ("письмо целиком", lambda: b.read("1")),
                       ("заголовки для таблицы", lambda: b.headers(5)), ("от кого и тема", lambda: b.peek("1"))]:
        try:
            call()
            ok(False, f"{what} · {name}: ошибки нет")
        except M.MailError as e:
            ok(NET[what] in str(e) and ("imap.yandex.ru" in str(e) or what == "ошибка ответа IMAP"),
               f"{what} · {name}: понятная ошибка — сеть так и названа, отказ команды — не «сеть»: {e}")
        except Exception as e:  # noqa: BLE001
            ok(False, f"{what} · {name}: улетело мимо MailError — {type(e).__name__}: {e}")

b = mk([("me@yandex.ru", "imap.yandex.ru", Conn(ERRS[0][1]))]).boxes[0]
try:
    b.inbox(5)
except M.MailError as e:
    ok("не ответил вовремя" in str(e) and "ещё раз" in str(e), f"тайм-аут — «не ответил вовремя, ещё раз»: {e}")

# один ящик молчит — read_emails отвечает текстом ошибки (ToolError), а не падает ход
ctx = {"mail": mk([("me@yandex.ru", "imap.yandex.ru", Conn(ERRS[0][1]))])}
tools_mail._mail = lambda c: c["mail"]
try:
    tools_mail.t_read_emails({"limit": 5}, ctx)
    ok(False, "один ящик, тайм-аут: read_emails без ошибки")
except ToolError as e:
    ok("не ответил вовремя" in str(e), f"один ящик, тайм-аут: read_emails — понятная ошибка: {e}")

# два ящика, один молчит — письма второго видны, о первом сказано
ctx = {"mail": mk([("me@yandex.ru", "imap.yandex.ru", Conn(ERRS[0][1])), ("me@gmail.com", "imap.gmail.com", Conn(None, ["Gas bill"]))])}
out = tools_mail.t_read_emails({"limit": 5}, ctx)
ok("Gas bill" in out and out.startswith("Не ответил ящик me@yandex.ru") and "не ответил вовремя" in out,
   f"два ящика, один молчит: письма второго и строка про первый — {out[:400]!r}")

# пересылка: обрыв SMTP посреди отправки — назван SMTP-сервер и «могло уйти», а не «повторите» про IMAP
class Smtp:
    def send_message(self, msg):
        raise TimeoutError("The write operation timed out")

    def quit(self):
        pass


bx = mk([("me@yandex.ru", "imap.yandex.ru", Conn(None, ["Gas bill"]))]).boxes[0]
bx.data["smtp_host"] = "smtp.yandex.ru"; bx._smtp = lambda: Smtp()
try:
    bx.send("a@b.c", "Тема", "Текст")
    ok(False, "обрыв SMTP: ошибки нет")
except M.MailError as e:
    ok("smtp.yandex.ru" in str(e) and "могло уйти" in str(e) and "Отправленные" in str(e), f"обрыв SMTP при отправке — сервер отправки и «загляните в Отправленные»: {e}")

print("ИТОГ:", "все проверки прошли" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
