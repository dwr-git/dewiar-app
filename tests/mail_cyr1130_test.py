"""Частый сбой пакета 30.11: «инструмент read_emails — UnicodeEncodeError: 'ascii' codec can't encode characters». В логине
или пароле почты — русские буквы, а imaplib.login и smtplib.login шлют только ASCII: Лира падала непонятной ошибкой.
Теперь IMAP входит через AUTHENTICATE PLAIN в UTF-8; не приняли — понятный совет про раскладку. SMTP — тот же совет."""
import imaplib
import os
import smtplib
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import mail as M  # noqa: E402

fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


SEEN = []


class FakeIMAP:
    error = imaplib.IMAP4.error
    accept = True

    def __init__(self, *a, **k): pass

    def login(self, user, pw):
        (user + pw).encode("ascii")                   # как настоящий imaplib: только ASCII
        SEEN.append(("login", user))

    def authenticate(self, mech, cb):
        SEEN.append((mech, cb(b"")))
        if not FakeIMAP.accept:
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    def select(self, *a, **k): return "OK", [b"0"]
    def uid(self, *a): return "OK", [b""]
    def logout(self): pass
    def shutdown(self): pass


class FakeSMTP:
    def __init__(self, *a, **k): pass
    def ehlo(self, *a): pass
    def starttls(self, *a, **k): pass
    def login(self, user, pw): (user + pw).encode("ascii")
    def quit(self): pass
    def close(self): pass


imaplib.IMAP4_SSL = imaplib.IMAP4 = FakeIMAP
smtplib.SMTP_SSL = smtplib.SMTP = FakeSMTP


def box(pw):
    return M.Box({**M.guess("user@yandex.ru"), "address": "user@yandex.ru", "password": pw})


try:
    box("abcdefghijklmnop").inbox()
    ok(SEEN and SEEN[-1] == ("login", "user@yandex.ru"), "латинский пароль — обычный LOGIN, как раньше")
except Exception as e:  # noqa: BLE001
    ok(False, f"латинский пароль: {type(e).__name__}: {e}")

pw = "парольприложения"
try:
    box(pw).inbox()
    ok(SEEN[-1] == ("PLAIN", b"\0user@yandex.ru\0" + pw.encode("utf-8")), "русские буквы — AUTHENTICATE PLAIN в UTF-8, письма читаются")
except Exception as e:  # noqa: BLE001
    ok(False, f"русские буквы: {type(e).__name__}: {e}")

FakeIMAP.accept = False
try:
    box(pw).inbox()
    ok(False, "почта не приняла — должна быть ошибка")
except M.MailError as e:
    ok("раскладку" in str(e) and "пароль приложения" in str(e).lower() or "раскладку" in str(e), f"не приняли — совет про раскладку: {e}")
except Exception as e:  # noqa: BLE001
    ok(False, f"не приняли — непонятная ошибка {type(e).__name__}: {e}")

try:
    box(pw).send("user@yandex.ru", "т", "т")
    ok(False, "SMTP с русским паролем — должна быть ошибка")
except M.MailError as e:
    ok("раскладку" in str(e), f"отправка: тот же понятный совет ({e})")
except Exception as e:  # noqa: BLE001
    ok(False, f"отправка — непонятная ошибка {type(e).__name__}: {e}")

print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
