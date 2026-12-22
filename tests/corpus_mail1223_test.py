"""Большой набор «Почты» — уровень 1 «понимание без модели» (план владельца 16.12, п. 4; ворота — цифра не падает).
Проверить, прочитать, от кого-то, свой ящик, всё прочитано — data/mail_phrases.json × tools/corpus_mail.py. Было (1.2.12,
правило «посмотри … письм» до модели): 744 из 1749, и 506 просьб выполнялись не так — «прочитай письмо от Ивана» читало
последнее, чьё бы оно ни было, «прочитай письмо Татьяны к Онегину» лезло в ящик. Дальше — не ниже data/corpus/mail.base.json."""
import json, os, subprocess, sys, tempfile, time, types
from email.message import EmailMessage
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "tools/corpus_mail.py"), "--out", str(tmp / "p.json")], check=True, capture_output=True)
ok((tmp / "p.json").read_text(encoding="utf-8") == (ROOT / "data/corpus/mail.json").read_text(encoding="utf-8"),
   "data/corpus/mail.json — ровно то, что собирает tools/corpus_mail.py из data/mail_phrases.json")
r = subprocess.run([sys.executable, str(ROOT / "tools/corpus_mail.py"), "--measure", "--json", str(tmp / "m.json")],
                   capture_output=True, text=True, timeout=600)
print(r.stdout[-1300:], r.stderr[-500:])
m = json.loads((tmp / "m.json").read_text(encoding="utf-8")) if (tmp / "m.json").exists() else {}
base = json.loads((ROOT / "data/corpus/mail.base.json").read_text(encoding="utf-8"))
ok(m.get("n") == base["n"] and m.get("pc", 0) >= base["pc"], f"набор: {m.get('pc')} из {m.get('n')} (ворота — {base['pc']}): {[x['say'] for x in m.get('bad', [])][:3]}")
import mail_ask  # noqa: E402
t0 = time.time()
for q in ("проверь почту " * 9, "есть ли новые письма от " + "а " * 55, "посмотри " * 15, "письмо от " * 13):
    mail_ask.parse(q)
ok(time.time() - t0 < 1, f"длинное и странное разбирается быстро: {time.time() - t0:.2f} с")

# письма «от Ивана» — по отправителю в любом виде
F = mail_ask.from_match
ok(F("Ивана Петрова", "Ivan Petrov <ip@x.ru>") and F("Озона", "OZON <no-reply@ozon.ru>") and F("Марии", "Мария Иванова <m@x.ru>")
   and F("Лены", "Елена К. <e@x.ru>") and F("hh.ru", "HeadHunter <noreply@hh.ru>") and F("Яндекса", "Yandex ID <id@id.yandex.ru>"),
   "отправитель находится в падеже, латиницей, уменьшительным и по адресу")
BAD = [("Ивана", "Мария Иванова <m@x.ru>"), ("Анны", "Жанна <j@x.ru>"), ("", "x"), ("мамы", "Мамонтов Сергей"), ("Марии", "Марина <m@x.ru>"), ("Пети", "Анна Петрова"), ("Светы", "Светофор"), ("банка", "Катя <k@x.ru>")]
ok(not [x for x in BAD if F(*x)] and F("банка", "ВТБ Банк <x@vtb.ru>") and F("Оли", "Ольга Р.") and F("Иры", "Ира") and F("Марии", "Maria K"), f"«от Ивана» — не Иванова, «от мамы» — не Мамонтов, «от Оли» — Ольга: {[x for x in BAD if F(*x)]}")

# ящик: поиск по отправителю и «всё прочитано» — на поддельном IMAP
import mail  # noqa: E402


class Imap:
    def __init__(self):
        def one(frm, subj):
            e = EmailMessage(); e["From"], e["Subject"], e["Date"] = frm, subj, "Tue, 22 Dec 2026 10:00:00 +0300"; e.set_content("Текст.")
            return e.as_bytes()
        self.box = {b"1": [one("Ivan Petrov <ip@x.ru>", "Договор"), False], b"2": [one("OZON <a@ozon.ru>", "Заказ"), False], b"3": [one("Мария <m@x.ru>", "Привет"), True]}
        self.ro = None

    def select(self, folder, readonly=False): self.ro = readonly; return "OK", [b""]
    def logout(self): pass

    def uid(self, cmd, *a):
        if cmd == "search":
            return "OK", [b" ".join(k for k, v in self.box.items() if a[-1] != "UNSEEN" or not v[1])]
        if cmd == "fetch":
            raw, seen = self.box[a[0]]
            return "OK", [(b"1 (UID 1 FLAGS (" + (b"\\Seen" if seen else b"") + b")", raw), b")"]
        if cmd == "store":
            assert not self.ro
            for u in a[0].split(","):
                self.box[u.encode()][1] = True
            return "OK", [b""]


im = Imap()
bx = mail.Box({"address": "me@x.ru", "imap_host": "imap.x"})
bx._imap = lambda: im
bx.configured = lambda: True
ok([x["subject"] for x in bx.inbox(limit=5, query="Ивана")] == ["Договор"] and [x["subject"] for x in bx.inbox(limit=5, query="заказ")] == ["Заказ"],
   "ящик: «Ивана» находит письмо Ivan Petrov, слово из темы — как раньше")
im.box[b"4"] = [im.box[b"3"][0].replace("Привет".encode(), b"Ivan"), True]
im.box[b"4"][0] = im.box[b"2"][0].replace(b"\n\n", b"\n\nIvan ", 1)
ok([x["from"][:4] for x in bx.inbox(limit=5, sender="Ивана")] == ["Ivan"], "«от Ивана» — только отправитель, а не письмо, где он упомянут")
del im.box[b"4"]
ok(bx.seen_all() == 2 and all(v[1] for v in im.box.values()) and bx.seen_all() == 0, "«всё прочитано»: отмечены два непрочитанных, второй раз — нечего")

# ход: программа сама проверяет до модели, что именно просили
import engine_answer as EA  # noqa: E402
import engine_tools as ET  # noqa: E402


class TB:
    def __init__(self, empty=()): self.calls, self.empty = [], set(empty)

    def run(self, name, args):
        self.calls.append((name, dict(args)))
        if name == "read_email":
            return "От: Иван\n\nТекст."
        return "Писем не нашлось." if self.empty & set(args) else "[7] ● 22.12 · Иван <i@x.ru> · «Счёт» — …\n\nЦеликом письмо — read_email"


def go(q, **k):
    tb = TB(**k)
    e = types.SimpleNamespace(toolbox=tb, emit=lambda *a, **kw: None, _mail_on=lambda: True)
    return EA.AnswerMixin._mail_prefetch(e, q, types.SimpleNamespace()), tb.calls


c, calls = go("Прочитай письмо от Ивана")
ok(calls == [("read_emails", {"limit": 1, "sender": "ивана"}), ("read_email", {"uid": "7"})] and "Текст." in c, f"«прочитай письмо от Ивана» — его, а не последнее: {calls}")
c, calls = go("Есть новые письма?")
ok(calls == [("read_emails", {"limit": 8, "unread_only": True})], f"«есть новые письма?» — непрочитанные: {calls}")
c, calls = go("Прочитай новое письмо", empty=["unread_only"])
ok(calls[-1][0] == "read_email" and "непрочитанных нет" in c, "«прочитай новое письмо», а новых нет — сказано, что это уже прочитанное")
c, calls = go("Есть письма от Озона?", empty=["sender"])
ok("не нашлось — так и скажи" in c and "Писем не нашлось" in c, "писем от него нет — честно")
ok(go("Прочитай письмо Татьяны к Онегину") == ("", []), "письмо Татьяны — литература, ящик не трогаем")

# «отметь все письма прочитанными» — сразу и правдой
said = []


def seen(q, n=3, errs=(), conf=True, boom=None):
    said.clear()

    def sa(box=None):
        if boom:
            raise mail.MailError(boom)
        return n, list(errs)
    e = types.SimpleNamespace(mail=types.SimpleNamespace(configured=lambda: conf, seen_all=sa), emit=lambda *a, **k: None, set_state=lambda *a: None,
                              _say_quick=lambda t, *a, **k: said.append(t))
    r = ET.ToolsMixin._mail_seen_cmd(e, q)
    for _ in range(100):
        if said or not r:
            break
        time.sleep(0.02)
    return r, (said or [""])[0]


Q = "Отметь все входящие письма прочитанными"
ok(seen(Q) == (True, "Отметил прочитанными: 3 письма.") and seen(Q, 0)[1] == "Непрочитанных писем и так нет.", f"итог — настоящим числом: {said}")
ok("Не ответил ящик" in seen(Q, 1, ["a@x.ru: сеть"])[1] and "не получилось" in seen(Q, boom="сеть")[1], "не вышло — так и сказано")
ok(seen(Q, conf=False)[0] is False and seen("Не отмечай письма прочитанными")[0] is False and seen("Проверь почту")[0] is False,
   "почта не подключена, «не отмечай» и «проверь» — не сюда")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
