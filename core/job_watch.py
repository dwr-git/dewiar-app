"""Память дела-проверки: что оно уже видело (№1388, 08.12).

«Проверять почту и говорить, только если новое» — раньше решала модель: ответь словом ТИШИНА, если нового нет. Модель
каждый час всё равно рассказывала «говорить нечего, новых писем нет, последнее было…» — и пересказывала старое письмо
(пакет 27.10 о том же). Гарантия — в программе, а не в просьбе к модели.

Молчать ли без нового — свойство самого дела (only_new), а не догадка по его тексту каждый час: проверяющий 1.1.55 за четыре
круга показал, что разбор текста ошибается в обе стороны («если нет новых — скажи мне об этом» принимал за «молчи»).
only_new ставят, когда дело заводят или меняют (schedule_job / change_reminder / dela — модель по словам человека; голосом —
`ONLY_NEW_RX` в jobs-команде), и Лира говорит это вслух при подтверждении — видно и поправимо.

При only_new молчим, когда: весь прогон — почта и её разбор (ни погоды, ни календаря, ни поиска, ни страницы сайта, названного
в деле; страница по ссылке из письма — разбор письма) и нет нового письма (номер больше виденных в том же ящике). Ящик не
ответил — говорим об этом (раз в сутки решает engine_music._run_job). Иначе — прежний путь (модель и job_nothing).
"""
import re

# голосом при заведении дела: «…говори, только если новое», «если новых нет — молчи», «не беспокой, если ничего нового».
# Узко и только при заведении: Лира повторяет «если нового нет — промолчу» в подтверждении, человек слышит и может поправить
_N = r"(?:нов|появ|прид[её]т|придут|пришл|поступ|важн)"     # о новизне, а не «приду домой» (проверяющий 1.1.55, пятый круг)
ONLY_NEW_RX = re.compile(
    r"(?<![а-яё])(?:(?:говори|сообщай|скажи|пиши|присылай|рассказывай)\w*\s+(?:мне\s+)?только\s+(?:(?:если|когда)\s+(?:\w+\s+){0,2}" + _N
    + r"|(?:о|об|про)\s+(?:\w+\s+)?" + _N + r")"
    r"|только\s+(?:если|когда)\s+(?:\w+\s+){0,2}" + _N +
    r"|(?<!не\s)(?:молчи|не\s+говори|не\s+беспокой|не\s+сообщай|не\s+пиши)(?:те)?(?![а-яё])(?:\s+мне)?(?:\s+ничего)?,?\s+(?:если|когда)\s+(?:\w+\s+){0,2}(?:нет|ничего|пусто)"
    r"|(?:если|когда)\s+(?:\w+\s+){0,3}?(?:нет|ничего\s+нового)(?:\W+\w+){0,2}?\W+(?<!не\s)(?:молчи|не\s+говори|не\s+беспокой|ничего\s+не\s+говори)(?:те)?(?![а-яё]))", re.I)


def only_new_said(text):
    """Человек при заведении дела сказал «только если новое»?"""
    return bool(ONLY_NEW_RX.search(str(text or "")))


LIST_TOOLS = {"read_emails"}                # список писем: строки «[номер] …» (tools_mail.t_read_emails)
MAIL_TOOLS = LIST_TOOLS | {"read_email"}
# действия, которые не приносят человеку новых сведений помимо писем: служебные и разбор писем в заметку
QUIET_OK = MAIL_TOOLS | {"more_tools", "find_tool", "use_skill", "save_note", "update_note", "append_note", "remember",
                         "write_diary", "lab_write", "find_notes", "read_file"}
_ITEM = re.compile(r"^\[([^\]\s]{1,60})\]", re.M)
_ERR = re.compile(r"^Не ответил ящик[^\n]*", re.M)
_DOM = re.compile(r"(?:@|https?://(?:www\.)?|\b)((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)
_OWN = re.compile(r"^(?:Кому:|Не ответил ящик)[^\n]*|· в [^\s·]+ ·", re.M)     # свой ящик — не отправитель
KEEP = 300                                  # сколько номеров писем помнить у дела


def seen_in(name, out):
    """Результат действия -> (номера писем, текст «ящик не ответил» или "") или None, если это не список писем."""
    if name not in LIST_TOOLS:
        return None
    s = str(out or "")
    e = _ERR.search(s)
    return ["mail:" + m.group(1) for m in _ITEM.finditer(s)], (e.group(0).strip() if e else "")


def _host(url):
    m = _DOM.search(str(url or ""))
    return m.group(1).lower().removeprefix("www.") if m else ""


def _same(h, hosts):
    return any(h == x or h.endswith("." + x) or x.endswith("." + h) for x in hosts)


def note(turn, name, out, args=None):
    """Запомнить в ходе дела (engine_tools._use_tool, только у дел по расписанию): номера писем, сбой ящика, хосты из писем,
    открытые страницы и прочие действия."""
    w = getattr(turn, "watch", None) or {"listed": 0, "items": [], "err": "", "other": [], "hosts": [], "pages": []}
    if name in MAIL_TOOLS:
        s = _OWN.sub(" ", str(out or ""))
        w["hosts"] = list(dict.fromkeys(w["hosts"] + [h.lower() for h in _DOM.findall(s)]))[-200:]
    r = seen_in(name, out)
    if r is not None:
        w["listed"] += 1
        w["items"] = list(dict.fromkeys(w["items"] + r[0]))
        w["err"] = w["err"] or r[1]
    elif name == "read_webpage":
        w["pages"].append(_host((args or {}).get("url")))
    elif name not in QUIET_OK:
        w["other"].append(name)
    turn.watch = w


def _pages_other(job_text, watch):
    """Страница — отдельный источник? Сайт, названный в деле, — да; отправитель из дела или из писем — разбор письма."""
    from quality_answer import URL_RX, ask_urls
    sites = {_host(u) for u in ask_urls(job_text)} - {""}
    senders = {_host(m.group(0)) for m in URL_RX.finditer(str(job_text or ""))} - sites - {""}
    mail = set(watch.get("hosts") or []) | senders
    return any(not h or _same(h, sites) or not _same(h, mail) for h in watch.get("pages") or [])


def verdict(job_text, before, watch, only_new=False):
    """-> ("quiet" | "err" | "", новый список виденного).
    quiet — молчим (условия — в начале файла); err — то же, но ящик не ответил: сказать (раз в сутки — _run_job);
    "" — решает прежний путь (job_nothing)."""
    before = list(before or [])
    if not watch or not watch.get("listed"):
        return "", before
    items = list(watch.get("items") or [])
    old = set(before)
    top = {}                                    # ящик -> наибольший виденный номер (номера писем IMAP в папке только растут)
    for x in before:
        b, _, n = x[5:].rpartition(":")
        if n.isdigit():
            top[b] = max(top.get(b, 0), int(n))
    unseen = [x for x in items if x not in old]
    keep = (before + unseen)[-KEEP:]

    known = {x[5:].rpartition(":")[0] for x in items if x in old}    # ящики, в списке которых есть виденное

    def is_new(x):
        """Новое — номер больше всех виденных в этом ящике: старое письмо, впервые попавшее в список (модель взяла limit
        побольше или поиск), — не новое (проверяющий 1.1.55). Ни одного виденного в списке ящика — нумерация могла смениться
        (ящик удалили, и второй стал первым; сброс счёта на сервере): тогда всё невиданное — новое, один раз скажем."""
        b, _, n = x[5:].rpartition(":")
        if x in old:
            return False
        return not n.isdigit() or b not in top or b not in known or int(n) > top[b]
    fresh = [x for x in items if is_new(x)]
    if not only_new or fresh or watch.get("other") or _pages_other(job_text, watch):
        return "", keep
    return ("err" if watch.get("err") else "quiet"), keep


def err_text(watch):
    """Что сказать о сбое ящика, если модель промолчала: строка из read_emails."""
    return str((watch or {}).get("err") or "").strip()
