"""«Сообщения Лиры» — журнал её строк под обликом (владелец 01.12: «иногда Лира показывает полезную информацию — мало
памяти и такого рода сообщения, — человек не успевает прочитать: появилось на виджете и исчезло; идёт в переписку
посмотреть, а там нет»). Engine.note() показывает строку под обликом; полезную — ещё и записывает сюда, а «Чат» студии
вставляет их в ленту переписки по времени — тихой серой строкой, модели они не уходят. Пустяки не пишутся: «Слушаю…»,
«Скачиваю…» с процентами, «чего ждём — «Стоп» — прервать». Одинаковая строка в течение 30 минут — одна запись (счётчик).
Файл — STATE_DIR/notices.json, последние 80."""

import json
import re
import threading
import time

from settings import STATE_DIR

MAX = 80
SAME = 30 * 60
_lock = threading.Lock()
_SKIP = re.compile(r"…\s*$|\.\.\.\s*$|\d+\s*%\s*$|«Стоп» — прервать|^Слушаю|^Думаю|^Готовлюсь|^Скачиваю|^Загружаю", re.I)


def path():
    return STATE_DIR / "notices.json"


def load():
    try:
        d = json.loads(path().read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def worth(text):
    t = str(text or "").strip()
    return len(t) >= 12 and not _SKIP.search(t)


def keep(text, now=None):
    """Строку под обликом — в журнал, если она не пустяк. -> запись или None."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not worth(t):
        return None
    now = int(now or time.time())
    with _lock:
        items = load()
        last = next((x for x in reversed(items) if x.get("text") == t), None)
        if last and now - int(last.get("ts") or 0) < SAME:
            last["n"] = int(last.get("n") or 1) + 1
            last["last"] = now
            item = last
        else:
            item = {"id": f"n{now}{len(items) % 100:02d}", "ts": now, "text": t[:600]}
            items.append(item)
        items = items[-MAX:]
        try:
            from atomicio import write_text
            write_text(path(), json.dumps(items, ensure_ascii=False), mode=0o600)
        except Exception:  # noqa: BLE001
            path().write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
        return dict(item)


def since(ts=0):
    return [x for x in load() if int(x.get("last") or x.get("ts") or 0) >= int(ts or 0)]
