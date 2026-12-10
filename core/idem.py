"""Повтор действия не удваивает мир (план «Качество», шаг 3) — отправки. Траты (money.twin), напоминания (Reminders.add) и
заметки (workspace.save_note) узнают повтор по своим данным; у сообщения данных у нас нет — оно ушло. Поэтому здесь — память
отправленного за последние минуты: то же сообщение тому же адресату тем же путём (Близкие, письмо, мессенджер, сотрудник)
за 3 минуты — уже ушло, второй раз не шлём («ты же не отправила!», модель вызвала дважды, повтор просьбы). Человек сам просит
ещё раз («отправь ещё раз», «продублируй», «повтори сообщение») — шлём."""
import re
import threading
import time

WITHIN = 180
_LOCK = threading.Lock()
_SENT = {}                                            # ключ -> время отправки

AGAIN_RX = re.compile(r"(?<![а-яё])(?:ещ[её]\s+раз|снова|повтори|повторно|продублируй|дублир|ещ[её]\s+одно|второе|опять\s+отправ)",
                      re.I)


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", str(s or "").lower().replace("ё", "е"))).strip()


def _key(kind, to, text):
    return f"{kind}\x00{_norm(to)}\x00{_norm(text)}"


def again(said):
    """Человек сам просит отправить ещё раз? Упрёк «ты же не отправила» — не просьба повторить."""
    t = str(said or "").lower().replace("ё", "е")
    return bool(AGAIN_RX.search(t)) and not re.search(r"(?<![а-яё])(?:не\s+отправ|ничего\s+не|так\s+и\s+не)", t)


def seen(kind, to, text, said="", within=WITHIN):
    """То же сообщение уже ушло за within секунд -> «ЧЧ:ММ», иначе "". Пустой текст (только файлы) — не сверяем."""
    if not _norm(text) or again(said):
        return ""
    now = time.time()
    with _LOCK:
        for k in [k for k, t in _SENT.items() if now - t > max(within, WITHIN)]:
            _SENT.pop(k, None)
        t = _SENT.get(_key(kind, to, text))
    return time.strftime("%H:%M", time.localtime(t)) if t and now - t <= within else ""


def mark(kind, to, text):
    """Отправлено — запомнить на несколько минут."""
    if _norm(text):
        with _LOCK:
            _SENT[_key(kind, to, text)] = time.time()


def already(to, hm, what="сообщение"):
    """Итог «уже ушло» — для модели и человеку (op exists: журнал хода не считает это «отправила сейчас»)."""
    from outcome import Done
    who = f" {to}" if to else ""
    return Done(f"Не отправлено повторно: это же {what}{who} уже ушло в {hm}. Скажи человеку, что оно уже отправлено (не «отправила "
                "сейчас»); если нужно ещё раз — пусть скажет «отправь ещё раз».", cap="send", op="exists",
                say=f"Это {what}{who} уже ушло в {hm} — второй раз не отправляю. Нужно ещё раз — скажите «отправь ещё раз».")
