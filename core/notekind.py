"""Заметки 1.1.89 (владелец 15.12: «никогда в заметки не захожу… всё в кучу смешано»): какого вида заметка (значок в
списке) и не лежит ли в ней то, что Лира записала, но не поняла («Разобрать»).

Вид — по тексту: список (галочки или пункты), ссылка, команды (код), фото, просто текст.
«Разобрать» — короткая запись без меток, цвета, замка и закрепления в корне «Заметок» или в «Идеях» (туда кладёт значок
«Записать» на телефоне то, что не узнал), которая по тем же разборам, что быстрые команды, — трата («8,19 за столовую»),
трата без суммы («В расходы»), дело с днём или временем («обновить в понедельник…» — только из «Идей») или пустая
заготовка («000» без текста). «Оставить заметкой» — отметка inbox_ok в шапке: больше не предлагается."""
import re

LIST_RX = re.compile(r"^\s*(?:[-*+]\s+\[[ xX]\]|[-*+•]\s+\S|\d+[.)]\s+\S)", re.M)
URL_RX = re.compile(r"https?://\S+")
CODE_RX = re.compile(r"```|^\s*(?:\$\s|sudo\s|cd\s+/|ssh\s|docker\s|git\s|pip\s|npm\s|python3?\s)", re.M)
INBOX_FOLDERS = ("", "Идеи")


def kind_of(body, img=""):
    """Вид заметки для значка: list | link | code | photo | text."""
    b = str(body or "")
    if len(LIST_RX.findall(b)) >= 2:
        return "list"
    if CODE_RX.search(b):
        return "code"
    urls = URL_RX.findall(b)
    if urls and len(URL_RX.sub("", b).split()) <= 12:
        return "link"
    if img:
        return "photo"
    return "text"


MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")


def inbox_of(title, body, meta, folder, currency="BYN", mtime=None):
    """-> {"what": money | money_ask | dela | empty, "say", …} или None — обычная заметка. mtime — когда записана: «вчера»
    в заметке недельной давности — день до записи, а не до сегодня (ревью 1.1.89)."""
    meta = meta or {}
    if meta.get("inbox_ok") or meta.get("pinned") or meta.get("locked") or meta.get("archived") or meta.get("tags") or meta.get("color"):
        return None
    if folder not in INBOX_FOLDERS:
        return None
    b = " ".join(str(body or "").split())
    t = str(title or "").strip()
    # пустая заготовка — «000», «Новая заметка» без текста; «A1», «C++», «2025» — названия, а не мусор (ревью 1.1.89)
    if not b and re.fullmatch(r"(\d)\1{1,5}|[.,;:!?…-]{1,4}|Новая заметка(?: \(\d+\))?", t):
        return {"what": "empty", "say": "Пустая заготовка — без текста"}
    text = b or t
    if not text or len(text) > 120 or "\n" in str(body or "").strip():
        return None
    try:
        import money
        m = money.parse(text, currency)
    except Exception:  # noqa: BLE001 — разбор не должен ломать список заметок
        m = None
    if m and m.get("op") == "add":
        import datetime as dt
        today = dt.date.today()
        try:
            shift = dt.date.fromisoformat(str(m.get("date") or today.isoformat())[:10]) - today
        except ValueError:
            shift = dt.timedelta(0)
        day = (dt.date.fromtimestamp(mtime) if mtime else today) + shift
        when = "" if day == today else f" · {day.day} {MONTHS[day.month - 1]}"
        return {"what": "money", "text": text, "amount": m["amount"], "currency": m["currency"], "category": m.get("category", ""),
                "note": m.get("note", ""), "date": day.isoformat(),
                "say": f"Похоже на трату: {_amt(m['amount'])} {m['currency']} · {m.get('category') or 'Другое'}{when}"}
    if (m and m.get("op") == "ask") or re.fullmatch(r"(?:в|во)?\s*(?:мои\s+)?(?:расход\w*|трат\w*)", text.lower().strip(" .!")):
        # «В расходы» — обрывок «запиши в расходы» (снимок владельца 15.12)
        return {"what": "money_ask", "text": text, "say": "Похоже на трату, но без суммы"}
    if folder == "Идеи":
        try:
            from when import human, parse
            r = parse("напомни " + text)
        except Exception:  # noqa: BLE001
            r = None
        if r:
            return {"what": "dela", "text": text, "when": human(r["at"]), "say": f"Похоже на дело: {human(r['at'])}"}
    return None


def _amt(x):
    return (f"{x:.2f}".rstrip("0").rstrip(".")).replace(".", ",")
