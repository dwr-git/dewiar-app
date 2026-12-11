"""№1439 (11.12): «при чтении писем Лира видит только текстовую часть письма, не html — не видит ссылки» (кнопка
«Посмотреть вакансию» в письме HH). Модели шла только text/plain; ссылки письма теперь — списком в конце read_email
(подпись кнопки и адрес), открыть — read_webpage; так и в описании read_email и «Почты» (op read)."""
import email, os, sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


import mailhtml  # noqa: E402
import tools  # noqa: E402
import tools_mail  # noqa: E402

msg = MIMEMultipart("alternative")
msg["From"], msg["To"], msg["Subject"] = "HH <no-reply@hh.ru>", "me@x.ru", "Новая вакансия"
msg.attach(MIMEText("Для вас есть вакансия: Инженер ПТО. Откройте письмо в HTML, чтобы увидеть кнопки.", "plain", "utf-8"))
msg.attach(MIMEText('<p>Инженер ПТО</p><a href="https://hh.ru/vacancy/123?from=mail"><b>Посмотреть вакансию</b></a>'
                    '<a href="mailto:x@y.ru">Написать</a><a href="https://hh.ru/unsubscribe">Отписаться</a>', "html", "utf-8"))
m_ = email.message_from_bytes(msg.as_bytes())
links = mailhtml.sanitize(mailhtml.html_part(m_))["links"]
ok(any(x["url"].startswith("https://hh.ru/vacancy/123") and "Посмотреть вакансию" in x["text"] for x in links), f"ссылки из HTML-части: {links}")


class Box:
    def read(self, uid, mark=False):
        return {"from": "HH", "to": "me", "subject": "Новая вакансия", "date": "сегодня", "files": [],
                "text": "Для вас есть вакансия: Инженер ПТО.", "links": links}


tools_mail._mail = lambda ctx: Box()
out = tools_mail.t_read_email({"uid": "5"}, None)
ok("Ссылки в письме" in out and "Посмотреть вакансию — https://hh.ru/vacancy/123" in out and "read_webpage" in out,
   f"read_email: ссылки списком в конце, с подписью кнопки и адресом: {out[-220:]!r}")
ok("mailto:" not in out, "почтовые адреса (mailto:) — не ссылки для read_webpage")
long_ = "https://hh.ru/click?" + "x" * 700


class Long(Box):
    def read(self, uid, mark=False):
        return dict(super().read(uid), links=[{"url": long_, "text": "Отклик"}, {"url": "HTTPS://HH.RU/A", "text": "Большими"}]
                    + [{"url": f"https://x.ru/{i}?" + "y" * 400, "text": f"r{i}"} for i in range(30)])


tools_mail._mail = lambda ctx: Long()
o2 = tools_mail.t_read_email({"uid": "5"}, None)
ok(long_ in o2 and "HTTPS://HH.RU/A" in o2, "длинная ссылка-трекер — целиком, а не обрезанной; «HTTPS://» большими — тоже ссылка")
ok(len(o2.split("Ссылки в письме")[1]) < 5000, f"ссылок много — общий предел (~4000 знаков), не 30 × 400: {len(o2.split('Ссылки в письме')[1])}")


class Plain(Box):
    def read(self, uid, mark=False):
        return dict(super().read(uid), links=[])


tools_mail._mail = lambda ctx: Plain()
ok("Ссылки в письме" not in tools_mail.t_read_email({"uid": "5"}, None), "в письме нет ссылок — без лишнего раздела")
src = (ROOT / "core/mail.py").read_text(encoding="utf-8")
ok('out["links"] = mailhtml.sanitize(src)["links"]' in src, "mail.read: ссылки — всегда, не только для студии")
ok("read_webpage" in tools.TOOLS["read_email"][0] and "ссылки и кнопки письма" in tools.TOOLS["mail"][0],
   "описания read_email и «Почты»: ссылки — в конце, открыть — read_webpage")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
