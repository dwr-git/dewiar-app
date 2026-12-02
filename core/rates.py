"""Курсы валют для «Денег» и «Платежей» (владелец 02.12: «Суммы в рублях и долларах будут нормально считаться? …или мне
самому нужно указывать эквивалент в рублях?»). Было: каждая валюта считалась отдельно — «39,65 руб. и 20 $». Теперь
итоги, категории и «всего за месяц» — в валюте человека, а траты в других валютах пересчитаны по курсу на день траты:
белорусский рубль — по курсу Нацбанка РБ, российский — ЦБ РФ, остальные — по открытому дневному курсу (без истории —
последний известный). Запись хранит исходную сумму («−20 $»), пересчёт — только при подсчёте.

Курсы кэшируются в rates.json рядом с money.json: курс на прошедший день не меняется, за день — один запрос на валюту.
Нет связи — последний известный курс этой валюты (итог помечается «примерно»); нет никакого — запись остаётся в своей
валюте отдельно, как было. Сеть — не больше NET_MAX запросов на один подсчёт, чтобы студия не ждала."""
import json
import logging
import threading
from datetime import date, timedelta
from pathlib import Path

log = logging.getLogger("dewiar.rates")

NET_MAX = 8
TIMEOUT = 4


def _get(url):
    import httpx
    r = httpx.get(url, timeout=TIMEOUT, headers={"User-Agent": "Dewiar"}, follow_redirects=True)
    if r.status_code != 200:
        raise ValueError(f"HTTP {r.status_code}")
    return r.json()


def _nbrb(cur, day):
    """BYN за 1 единицу cur на день day (Нацбанк РБ)."""
    d = _get(f"https://api.nbrb.by/exrates/rates/{cur}?parammode=2&ondate={day.isoformat()}")
    return float(d["Cur_OfficialRate"]) / float(d["Cur_Scale"])


def _cbr(cur, day):
    """RUB за 1 единицу cur на день day (ЦБ РФ; в выходные архива нет — берём ближайший рабочий день раньше)."""
    for back in range(8):
        dd = day - timedelta(days=back)
        try:
            d = _get(f"https://www.cbr-xml-daily.ru/archive/{dd:%Y/%m/%d}/daily_json.js")
        except ValueError:
            continue
        v = d.get("Valute", {}).get(cur)
        if v:
            return float(v["Value"]) / float(v["Nominal"])
        return None
    return None


def _open(cur, base):
    """base за 1 cur по открытому дневному курсу (без истории)."""
    d = _get(f"https://open.er-api.com/v6/latest/{cur}")
    v = (d.get("rates") or {}).get(base)
    return float(v) if v else None


class Rates:
    def __init__(self, path, fetch=None):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._fetch = fetch                         # для проверок: (cur, base, day) -> курс | None
        try:
            self.cache = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.cache = {}
        self.budget = NET_MAX
        self._miss = set()

    def _net(self, cur, base, day):
        if self._fetch:
            return self._fetch(cur, base, day)
        if base == "BYN":
            return _nbrb(cur, day)
        if base == "RUB":
            return _cbr(cur, day)
        return _open(cur, base)

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass

    def rate(self, cur, base, day):
        """-> (курс, точный ли) или (None, False). day — ГГГГ-ММ-ДД; будущее — как сегодня."""
        cur, base = str(cur or "").upper(), str(base or "").upper()
        if not cur or not base or cur == base:
            return 1.0, True
        try:
            d = min(date.fromisoformat(str(day)[:10]), date.today())
        except ValueError:
            d = date.today()
        key = f"{base}:{cur}:{d.isoformat()}"
        with self._lock:
            if key in self.cache:
                return self.cache[key], True
            if self.budget > 0 and key not in self._miss:
                self.budget -= 1
                try:
                    v = self._net(cur, base, d)
                except Exception as e:  # noqa: BLE001 — нет связи, сайт банка не ответил: ниже — последний известный
                    log.info("курс %s→%s на %s не получен: %s", cur, base, d, e)
                    v = None
                    self.budget = 0                     # нет связи — в этом подсчёте больше не ждём сеть
                if not v:
                    self._miss.add(key)                 # банк не знает такую валюту — в этом подсчёте не спрашиваем снова
                if v:
                    self.cache[key] = round(float(v), 6)
                    self._save()
                    return self.cache[key], True
            near = sorted((k for k in self.cache if k.startswith(f"{base}:{cur}:")),
                          key=lambda k: abs((date.fromisoformat(k.rsplit(":", 1)[1]) - d).days))
            return (self.cache[near[0]], False) if near else (None, False)

    def fresh(self):
        """Новый подсчёт — снова можно сходить в сеть (не больше NET_MAX раз)."""
        self.budget = NET_MAX
        self._miss = set()
