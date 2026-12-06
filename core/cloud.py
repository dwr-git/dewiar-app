"""Dewiar Облако: модели сервера Dewiar по ключу (dw-…) и «заряд» в талерах.

Ключ выдаёт администратор Dewiar и пополняет его баланс; вместо ключа можно войти аккаунтом сайта (connect(account=True)).
Программа ходит к моделям через cloud.php на сайте как к обычному OpenAI-совместимому серверу (адрес …/cloud.php?p= —
к нему приписывается /chat/completions): профиль модели "dewiar-cloud" в настройках llm. Человек видит не деньги,
а полосу заряда и сколько примерно ответов осталось. Серверная часть — server/dwrapp/cloud.php."""
import os
import logging
import re
import threading
import time

import httpx

log = logging.getLogger("dewiar.cloud")
DEFAULT_URL = "https://dewiar.pro/dwrapp/cloud.php"
PROFILE_ID = "dewiar-cloud"
REFRESH = 600                       # заряд в фоне — раз в 10 минут
AFTER_TURN = 20                     # и через 20 с после ответа облачной модели (не чаще)


class CloudError(Exception):
    """Ошибка с понятным человеку текстом (из ответа облака)."""


def base_of(url):
    """Адрес облака в любом виде -> https://…/cloud.php без параметров (пусто — облако на dewiar.pro)."""
    u =(url or "").strip() or DEFAULT_URL
    u = u.split("?", 1)[0].rstrip("/")
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    if not u.endswith(".php"):
        u += "/cloud.php"
    return u


def api_base(url):
    """base_url для OpenAI-клиента: путь API (/chat/completions, /models…) окажется в параметре p."""
    return base_of(url) + "?p="


def is_cloud(profile):
    """Профиль модели ведёт в облако Dewiar? (флаг cloud или адрес вида cloud.php?p=)"""
    return bool(profile and (profile.get("cloud") or "cloud.php?p=" in (profile.get("base_url") or "")))


def norm_key(key):
    """Ключ из буфера обмена: без пробелов, переносов строк и кавычек; ключ dw- — в нижнем регистре."""
    k ="".join((key or "").split()).strip().strip("«»\"'")
    return k.lower() if k.lower().startswith("dw-") else k          # токен аккаунта сайта — как есть (регистр важен)


def fetch(url, key, path, timeout=10, body=None):
    """Запрос к облаку (GET, с body — POST) -> JSON-словарь. Ошибка — CloudError с текстом облака;
    нет связи — с подсказкой, что делать, если dewiar.pro блокирует провайдер."""
    try:
        h = {"Authorization": f"Bearer {norm_key(key)}"}
        r = httpx.post(api_base(url) + path, headers=h, json=body, timeout=timeout) if body is not None else \
            httpx.get(api_base(url) + path, headers=h, timeout=timeout)
    except httpx.ConnectError as e:
        from net import blocked_hint
        raise CloudError("нет связи с облаком Dewiar — проверьте интернет." + blocked_hint()) from e
    except httpx.TimeoutException as e:
        from net import blocked_hint
        raise CloudError("облако Dewiar не ответило вовремя." + blocked_hint()) from e
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or not isinstance(d, dict):
        msg = ((d.get("error") or {}).get("message") if isinstance(d, dict) and isinstance(d.get("error"), dict) else "") or \
            f"облако ответило ошибкой {r.status_code}"
        err = CloudError(msg)
        err.code = str(((d.get("error") or {}).get("code") or "") if isinstance(d, dict) and isinstance(d.get("error"), dict) else "")
        raise err
    return d



def low_text(c):
    """Заряд «мало» или кончился — напоминание в мессенджер. «Компания» (18.11): у сотрудника пополняет руководитель —
    так и сказать; руководителю — что это баланс компании."""
    n = int(c.get("turns") or 0)
    left = f" — осталось около {n} " + ("ответа" if n % 10 == 1 and n % 100 != 11 else "ответов") + ". "
    co = c.get("company") if isinstance(c.get("company"), dict) else None
    if co and co.get("own_wallet"):                    # руководитель со счётом dewiar.pro (30.11): заряд — его собственный
        co = None
    if co and co.get("role") != "owner":
        return (f"Баланс компании «{co.get('name')}» закончился — я не смогу отвечать, пока руководитель его не пополнит. " if c.get("empty")
                else f"Баланс компании «{co.get('name')}» на исходе{left}") + "Скажите руководителю: пополнить — у него в «Мозге»."
    if co:
        return (f"Баланс компании «{co.get('name')}» закончился — сотрудники и я не сможем отвечать. " if c.get("empty")
                else f"Баланс компании «{co.get('name')}» на исходе{left}") + "Пополнить: студия → «Мозг» → «Пополнить»."
    return (("Талеры Dewiar закончились — пока вы не пополните, я не смогу отвечать. " if c.get("empty") else
             ("Талеры заканчиваются" if c.get("paid", True) else "Подарок почти закончился") + left)
            + "Пополнить: студия → «Мозг» → «Пополнить».")


MONTHS_GEN = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
              "декабря")


def _num(x):
    return f"{round(float(x or 0), 2):g}"


def paid_text(pl, info, lang="ru"):
    """Счёт пополнен (1.0.53, владелец 20.11: «как подарочные талеры — и когда пользователь просто пополняет»): одна тихая
    строка — деньги дошли, сколько теперь и на сколько ответов. pl — balance.paid_last {ts, amount}; info — заряд целиком."""
    amt, bal, turns = _num(pl.get("amount")), _num(info.get("balance")), int(info.get("turns") or 0)
    if lang == "en":
        return f"Top-up received: +{amt} talers. Balance: {bal}" + (f" — about {turns} answers." if turns else ".")
    amt, bal = amt.replace(".", ","), bal.replace(".", ",")
    return f"Счёт пополнен: +{amt} тал. Теперь на счёте {bal} тал." + (f" — это примерно {turns} ответов." if turns else "")


def gift_month_text(g, lang="ru"):
    """Подарок месяца пришёл (1.0.31 — на сайте, 1.0.48 — сказать человеку; владелец 20.11: «при начислении сообщать…
    и о том, что если не потратят, оно сгорит»). g — balance.gift: amount, left, until (ГГГГ-ММ-ДД)."""
    amt = f"{float(g.get('amount') or 0):g}"
    if lang == "en":
        try:
            import datetime as _dt
            dd = _dt.date.fromisoformat(str(g.get("until") or ""))
            when = ("January February March April May June July August September October November December".split()[dd.month - 1]
                    + f" {dd.day}")                          # не strftime: «%-d» нет в Windows, «%B» — по языку системы
        except (ValueError, TypeError):
            when = "the end of the month"
        return (f"Monthly gift: {amt} talers for Lira's answers. It is spent first; whatever you don't use by {when} "
                "expires — and a new one arrives then.")
    amt = amt.replace(".", ",")
    try:
        y, m, d = (int(x) for x in str(g.get("until") or "").split("-"))
        when = f"{d} {MONTHS_GEN[m - 1]}"
    except (ValueError, IndexError):
        when = "конца месяца"
    return (f"Подарок месяца: {amt} талера на ответы Лиры. Тратится первым; что не потратите до {when}, сгорит — "
            "тогда же придёт новый.")


def public(url, path, body=None, timeout=20):
    """Запрос к облаку без ключа (заявка на доступ, код другого устройства) -> JSON; ошибка — CloudError с текстом облака."""
    try:
        r = httpx.post(api_base(url) + path, json=body, timeout=timeout) if body is not None else httpx.get(api_base(url) + path, timeout=timeout)
    except httpx.HTTPError as e:
        from net import blocked_hint
        raise CloudError("нет связи с облаком Dewiar — проверьте интернет." + blocked_hint()) from e
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or not isinstance(d, dict):
        msg = ((d.get("error") or {}).get("message") if isinstance(d, dict) and isinstance(d.get("error"), dict) else "") or \
            f"облако ответило ошибкой {r.status_code}"
        raise CloudError(msg)
    return d


def join_send(url, name, contact, note="", device="компьютер", auto=False, ids=()):
    """Заявка на модели Dewiar без регистрации (cloud.php ?p=/join) -> {id, secret, status: new|ok, key?, gift, gift_turns, text}.
    auto — автоподключение при первом запуске (0.69): без контакта, сайт одобряет сам. ids — постоянные номера этого
    компьютера (device_ids, 0.82.1): по ним сайт узнаёт его и вместо нового подарка возвращает прежний ключ."""
    body = {"name": name, "contact": contact, "note": note, "device": device}
    if ids:
        body["ids"] = list(ids)[:3]
    if auto:
        body["auto"] = 1
    return public(url, "/join", body)


def _machine_id():
    """Номер машины от системы (Linux — /etc/machine-id, Windows — MachineGuid, Mac — IOPlatformUUID) или ''."""
    import sys
    try:
        if sys.platform.startswith("win"):
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
                return str(winreg.QueryValueEx(k, "MachineGuid")[0])
        if sys.platform == "darwin":
            import subprocess
            out = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True, timeout=5).stdout
            m = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', out)
            return m.group(1) if m else ""
        for f in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try:
                t = open(f, encoding="ascii").read().strip()
                if t:
                    return t
            except OSError:
                continue
    except Exception:  # noqa: BLE001 — нет номера машины — обойдёмся номером установки
        pass
    return ""


def device_ids(settings):
    """Постоянные номера этого компьютера для /join (0.82.1, владелец 04.11: «Убрать ключ» и переустановка давали новый
    подарок): номер установки (cloud.dev — «Убрать ключ» его не трогает) и хэш номера машины (переживает переустановку).
    Сам номер машины наружу не уходит — только sha256 с солью Dewiar."""
    import hashlib
    import secrets
    dev = settings.get("cloud", "dev") or ""
    if not re.fullmatch(r"pc-[0-9a-f]{24}", dev):
        dev = _dev_kept() or "pc-" + secrets.token_hex(12)
        settings.update({"cloud": {"dev": dev}})
    _dev_keep(dev)
    out = [dev]
    mid = _machine_id()
    if mid:
        out.append("mid-" + hashlib.sha256(("dewiar-join|" + mid).encode("utf-8")).hexdigest()[:40])
    return out


DEV_REG = r"Software\Dewiar"          # №567: номер установки — и в реестре пользователя: «удалить настройки» при удалении его не стирает


def _dev_kept():
    """Номер установки, сохранённый вне папки настроек (Windows — HKCU\\Software\\Dewiar, значение cloud_dev) или ''.
    №567/569/571 (05.11): переустановка с «удалить настройки» стирала номер — сайт не узнавал программу и выдавал новый
    ключ с нулём, а заряд оставался на прежнем. Тесты подменяют хранилище переменной DEWIAR_DEV_KEEP (путь к файлу)."""
    import sys
    f = os.environ.get("DEWIAR_DEV_KEEP")
    try:
        if f:
            v = open(f, encoding="ascii").read().strip()
        elif sys.platform.startswith("win"):
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, DEV_REG) as k:
                v = str(winreg.QueryValueEx(k, "cloud_dev")[0])
        else:
            return ""                          # Linux, Mac: при удалении пакета настройки остаются на месте
    except (OSError, ValueError):
        return ""
    return v if re.fullmatch(r"pc-[0-9a-f]{24}", v or "") else ""


def _dev_keep(dev):
    import sys
    f = os.environ.get("DEWIAR_DEV_KEEP")
    try:
        if f:
            open(f, "w", encoding="ascii").write(dev)
        elif sys.platform.startswith("win") and _dev_kept() != dev:
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, DEV_REG) as k:
                winreg.SetValueEx(k, "cloud_dev", 0, winreg.REG_SZ, dev)
    except OSError:
        pass


def gift_text(d):
    """Честно, что с подарком после подключения (ответ /join): примерно сколько ответов и где пополнить."""
    d = d or {}
    if d.get("prev"):                     # №567: новый ключ, а заряд — на прежнем ключе этого компьютера: не пропал
        if not re.fullmatch(r"DW-\d+", str(d["prev"])):      # совпал только номер машины — номер ключа сайт не называет
            return ("Подключено новым ключом. Если раньше на этом компьютере у вас был заряд Dewiar, он не пропал: студия → «Мозг» → "
                    "«Перенести прежний заряд» — администратор проверит и перенесёт.")
        return (f"Подключено новым ключом. Прежний заряд этой программы не пропал — он на ключе {d['prev']}. "
                "Перенести его сюда: студия → «Мозг» → «Перенести прежний заряд».")
    if d.get("gift") == "again":
        return "Подключено — вернулся ваш прежний ключ. Пополнить: студия → «Мозг» → «Пополнить»."
    if d.get("gift") == "none":
        return "Подключено. Подарок на этом компьютере уже был — пополнить: студия → «Мозг» → «Пополнить»."
    if d.get("gift") == "busy":
        return "Подключено. Сейчас подключается необычно много людей — подарок не выдан. Пополнить: студия → «Мозг» → «Пополнить»."
    if d.get("gift") == "ip":
        return "Подключено. С этого адреса сегодня подключалось много людей — подарок меньше. Пополнить: студия → «Мозг» → «Пополнить»."
    n = int(d.get("gift_turns") or 0)
    return ("Подключено. В подарок — " + (f"примерно {n} {plural_answers(n)}" if n else "несколько ответов")
            + ", дальше — пополнение: студия → «Мозг» → «Пополнить».")


def plural_answers(n):
    a, b = n % 10, n % 100
    return "ответ" if a == 1 and b != 11 else "ответа" if 2 <= a <= 4 and not 12 <= b <= 14 else "ответов"


def join_status(url, jid, secret):
    """Что с заявкой -> {status: new|ok|no, key?, reply, text}."""
    import urllib.parse
    return public(url, f"/join&id={int(jid)}&s={urllib.parse.quote(str(secret))}")


def pair_claim(url, code):
    """Код из 6 цифр с другого устройства -> ключ dw- того устройства."""
    return public(url, "/pair/claim", {"code": re.sub(r"\D", "", str(code))}).get("key", "")


def key_gone(e):
    """Ключ dw- удалён или перевыпущен на сайте (облако его не знает)? Узнаём по тексту ошибки cloud.php."""
    return bool(re.search(r"ключ dewiar не найден|invalid_api_key|ключ отозван", str(e), re.I))


class Cloud:
    """Подключение к облаку и заряд. Ключ и адрес — в настройках (cloud.key, cloud.url); заряд — в памяти,
    обновляется фоном (loop) и после ответов облачной модели; каждое обновление уходит в студию событием "cloud"."""

    def __init__(self, settings, emit):
        self.s, self.emit = settings, emit
        self.info, self.at, self.error = None, 0.0, ""
        self._lock = threading.Lock()
        self._next = 0.0
        self._stop = threading.Event()
        self.on_low = None              # (info) -> None: заряд стал «мало» или кончился — напомнить в мессенджер
        self.on_gift = None             # (gift) -> None: пришёл подарок месяца — сказать один раз (1.0.48)
        self.on_paid = None             # (paid_last, info) -> None: счёт пополнили — сказать один раз (1.0.53)
        self.on_key_gone = None         # () -> None: ключ dw- удалили на сайте — перейти на аккаунт, если вошли (engine_brain)

    # ---------- ключ ----------
    @property
    def key(self):
        return (self.s.get("cloud", "key") or "").strip()

    @property
    def url(self):
        return self.s.get("cloud", "url") or DEFAULT_URL

    def connect(self, key, url="", account=False, activate=True):
        """Ключ dw-… или (account=True) токен входа аккаунта сайта: облако узнаёт пользователя сайта и даёт ему свой заряд.
        Проверяет ключ (/balance, /models), создаёт профиль модели с первой моделью из списка и (activate) делает его
        активным -> status() + выбранная модель. Ответ /models заодно говорит, есть ли в облаке распознавание речи."""
        key, url = norm_key(key), (url or "").strip() or self.url
        if not account and key and key == norm_key(self.key) and self.s.get("cloud", "account"):
            account = True                     # переподключение тем же входом аккаунтом («Отвечать моделями Dewiar»)
        if not account and not key.startswith("dw-"):
            raise CloudError("это не ключ Dewiar: он начинается с dw-. Вошли аккаунтом dewiar.pro — ключ не нужен")
        info = fetch(url, key, "/balance")
        md = fetch(url, key, "/models")
        models = md.get("data") or []
        if not models:
            raise CloudError("в облаке пока нет доступных моделей — напишите администратору")
        m = models[0]
        prof = {"name": "Dewiar Облако", "kind": "openai", "base_url": api_base(url), "api_key": key, "model": m["id"],
                "cloud": True, "title": m.get("title") or m["id"],
                "net": bool(self.s.get("cloud", "net_share"))}       # «Сеть Лиры»: X-Dewiar-Net — только если человек разрешил (liranet.py)
        profiles = dict(self.s.get("llm", "profiles") or {})
        profiles[PROFILE_ID] = prof
        llm = {"profiles": profiles}
        if activate:
            llm["active"] = PROFILE_ID
        self.s.update({"llm": llm, "cloud": {"key": key, "url": base_of(url), "account": bool(account), "stt_ok": bool(md.get("stt")), "tts_ok": bool(md.get("tts")),
                                             "forgot": 0}})        # подключили снова — автоподключение опять можно (0.82.1)
        self._set(info)
        log.info("☁ Подключён ключ Dewiar Облака …%s (%s): заряд %s%%", key[-4:], info.get("label"), info.get("percent"))
        return dict(self.status(), model=m["id"], title=prof["title"], profile=PROFILE_ID)

    def stt_is_cloud(self):
        """Распознавание речи идёт через облако (set_stt(True))? Без ключа оно работать не будет."""
        return self.s.get("stt", "engine") == "remote" and bool(self.s.get("stt", "remote", "cloud"))

    def forget(self, stt_local=""):
        """Отключить облако: убрать ключ и профиль модели; был активным — активным станет первый оставшийся профиль.
        Распознавание через облако без ключа сломается: с stt_local (имя своего движка) переключает его на него само
        (в ответе stt_reset=True — движки надо перезапустить), иначе отдаёт stt_cloud=True — вызывающий переключает сам
        (ему известен движок для этого компьютера). -> status() + stt_cloud, stt_reset."""
        profiles = dict(self.s.get("llm", "profiles") or {})
        profiles.pop(PROFILE_ID, None)
        active = self.s.get("llm", "active")
        patch = {"llm": {"profiles": profiles}, "cloud": {"key": "", "account": False}}
        if active == PROFILE_ID:
            patch["llm"]["active"] = next(iter(profiles), "")
        stt_cloud, stt_reset = self.stt_is_cloud(), False
        if stt_cloud and stt_local:
            patch["stt"] = {"engine": stt_local, "remote": {"cloud": False, "api_key": ""}}   # ключа больше нет — не храним его копию
            stt_cloud, stt_reset = False, True
        self.s.update(patch)
        self.info, self.error = None, ""
        self.emit("cloud", connected=False)
        return dict(self.status(), stt_cloud=stt_cloud, stt_reset=stt_reset)

    # ---------- заряд ----------
    def _set(self, info):
        """Новый заряд: сразу в студию. on_low — только при переходе в «мало» или «пусто», если облако — активная
        модель, и не при первом получении после запуска (иначе напоминание приходило бы при каждом старте)."""
        prev = self.info or {}
        self.info, self.at, self.error = info, time.monotonic(), ""
        im = info.get("images")
        if isinstance(im, dict):                     # 1.1.48 «Фото»: рисует / правит ли облако сейчас — свежо, с каждым зарядом
            img = {"gen": bool(im.get("gen")), "edit": bool(im.get("edit"))}
            if img != (self.s.get("cloud", "img") or {}):
                self.s.update({"cloud": {"img": img}})
                cb = getattr(self, "on_img", None)          # 1.1.49: облако научилось рисовать — поставить «Фото» (engine)
                if cb:
                    try:
                        cb(img)
                    except Exception:  # noqa: BLE001
                        log.exception("облако: картинки")
        self.emit("cloud", **self.status())
        newly = (info.get("empty") and not prev.get("empty")) or (info.get("low") and not prev.get("low") and not info.get("empty"))
        if prev and newly and self.on_low and self.s.get("llm", "active") == PROFILE_ID:
            try:
                self.on_low(info)
            except Exception:  # noqa: BLE001
                log.exception("облако: напоминание о заряде")
        g = info.get("gift") if isinstance(info.get("gift"), dict) else None
        if g and (g.get("left") or 0) > 0 and g.get("until") and g["until"] != self.s.get("cloud", "gift_seen") \
                and self.on_gift and self.s.get("llm", "active") == PROFILE_ID:
            self.s.update({"cloud": {"gift_seen": g["until"]}})        # один раз за месяц, и после перезапуска тоже
            try:
                self.on_gift(g)
            except Exception:  # noqa: BLE001
                log.exception("облако: подарок месяца")
        # счёт пополнили (на сайте, автопополнением, с другого устройства) — один раз, тихо; самое первое знакомство с
        # пополнением (после обновления программы) — только запомнить: старое пополнение не новость
        pl = info.get("paid_last") if isinstance(info.get("paid_last"), dict) else None
        if pl and pl.get("ts"):
            seen = self.s.get("cloud", "paid_seen")
            if seen != pl["ts"]:
                self.s.update({"cloud": {"paid_seen": pl["ts"]}})
                if seen is not None and time.time() - float(pl["ts"]) < 3 * 86400 and self.on_paid \
                        and self.s.get("llm", "active") == PROFILE_ID:
                    try:
                        self.on_paid(pl, info)
                    except Exception:  # noqa: BLE001
                        log.exception("облако: пополнение")
        elif self.s.get("cloud", "paid_seen") is None and "paid_last" in info:
            self.s.update({"cloud": {"paid_seen": 0}})           # пополнений не было — следующее уже новость

    # ---------- расход, пополнение, модели, распознавание ----------
    def usage(self):
        return fetch(self.url, self.key, "/usage") if self.key else {"days": []}

    def limits_set(self, day=None, month=None):
        """1.0.31: свои лимиты трат (талеры в день и в месяц, 0 — без лимита) — на сайте, для всех устройств этого ключа."""
        if not self.key:
            raise CloudError("сначала подключите ключ Dewiar")
        body = {k: v for k, v in (("day", day), ("month", month)) if v is not None and str(v).strip() != ""}
        return fetch(self.url, self.key, "/limits", body=body)

    def autopay_set(self, args):
        """1.0.32: автопополнение — on, below, amount, cap, forget (POST /autopay). Без сохранённой карты сайт отвечает
        need_card и адресом страницы оплаты (setup.url)."""
        if not self.key:
            raise CloudError("сначала подключите ключ Dewiar")
        body = {k: args[k] for k in ("on", "below", "amount", "cap", "forget") if k in args and args[k] not in (None, "")}
        return fetch(self.url, self.key, "/autopay", body=body)

    def company(self, args):
        """«Компания» (пилот 18.11, сервер — cloud/company.php): op info|join|create {name, move}|invite|seat|remove|limit|leave|uninvite|fund {amount}|withdraw {amount}.
        Ответ — {company: {...}} (и code у приглашения); после изменения заряд обновляется сразу (кто платит — поменялось)."""
        if not self.key:
            raise CloudError("сначала подключите ключ Dewiar")
        body = {k: args[k] for k in ("op", "code", "name", "key", "lim", "move", "amount") if k in args and args[k] is not None}
        r = fetch(self.url, self.key, "/company", body=body)
        if body.get("op") in ("join", "leave", "remove", "seat", "limit", "create", "fund", "withdraw"):
            threading.Thread(target=self.refresh, daemon=True).start()
        return r

    def topup_info(self):
        return fetch(self.url, self.key, "/topup") if self.key else {}

    def topup_request(self, amount=0, note="", image=""):
        """Заявка «я оплатил»: сумма, комментарий, снимок оплаты (data:image/…;base64,…). Администратор проверит и зачислит."""
        if not self.key:
            raise CloudError("сначала подключите ключ Dewiar")
        r = fetch(self.url, self.key, "/topup", timeout=40, body={"amount": amount, "note": note, "image": image})
        log.info("☁ Заявка на пополнение №%s отправлена", r.get("id"))
        return r

    def models(self):
        return fetch(self.url, self.key, "/models") if self.key else {"data": []}

    def set_model(self, mid):
        profiles = dict(self.s.get("llm", "profiles") or {})
        prof = profiles.get(PROFILE_ID)
        if not prof:
            raise CloudError("облако не подключено")
        m = next((x for x in self.models().get("data") or [] if x["id"] == mid), None)
        if not m:
            raise CloudError("такой модели в облаке нет")
        prof.update(model=m["id"], title=m.get("title") or m["id"])
        self.s.update({"llm": {"profiles": profiles}})
        return prof

    def set_stt(self, on):
        """Распознавание речи через облако (для слабых компьютеров) — или снова своё (GigaAM)."""
        if on:
            if not self.key:
                raise CloudError("сначала подключите ключ Dewiar")
            self.s.update({"stt": {"engine": "remote", "remote": {"base_url": api_base(self.url), "api_key": self.key, "model": "gigaam",
                                                                  "language": "ru", "cloud": True}}})
        else:
            self.s.update({"stt": {"engine": "gigaam", "remote": {"cloud": False}}})
        return self.s.get("stt")

    def set_tts(self, on, local="vosk"):
        """«Голос Dewiar»: говорит облако — те же голоса, что у телефона («Голос Dewiar»), у каждого персонажа свой
        (voice.remote: serena, aiden…). Облако отдаёт WAV целиком (cloud.php proxy_tts), поэтому extra — wav без потока.
        Выключить — снова свой голос (local)."""
        if on:
            if not self.key:
                raise CloudError("сначала подключите ключ Dewiar или войдите аккаунтом")
            self.s.update({"tts": {"engine": "remote", "remote": {"base_url": api_base(self.url), "api_key": self.key, "model": "tts-1",
                                                                  "sample_rate": 24000, "voice_f": "", "voice_m": "",
                                                                  "extra": {"response_format": "wav", "stream": False},
                                                                  "cloud": True, "from_account": True}}})
        else:
            self.s.update({"tts": {"engine": local, "remote": {"cloud": False, "from_account": False, "extra": {}}}})
        return self.s.get("tts")

    def refresh(self):
        """Узнать заряд сейчас -> status(). Ключ dw- больше не действует (и вход не по аккаунту) — on_key_gone
        в отдельном потоке: переход на аккаунт идёт по сети и не должен держать вызывающего."""
        if not self.key:
            return self.status()
        gone = False
        with self._lock:
            try:
                self._set(fetch(self.url, self.key, "/balance"))
            except CloudError as e:
                self.error, self.at = str(e), time.monotonic()
                log.info("☁ Заряд не узнал: %s", e)
                gone = key_gone(e) and not self.s.get("cloud", "account") and self.on_key_gone
        if gone:
            threading.Thread(target=self.on_key_gone, daemon=True).start()
        elif self.error:
            self.emit("cloud", **self.status())
        return self.status()

    def status(self, refresh=False):
        """Состояние для студии. Устарело (REFRESH) или ещё неизвестно — обновляется в фоне; refresh=True — сразу.
        От ключа dw- показываем только 4 последних знака, от токена аккаунта — ничего."""
        if not self.key:
            return {"connected": False, "url": self.url}
        if refresh or (self.info is None and not self.error) or time.monotonic() - self.at > REFRESH:
            threading.Thread(target=self.refresh, daemon=True).start() if not refresh else self.refresh()
        d = {"connected": True, "url": self.url, "tail": "" if self.s.get("cloud", "account") else self.key[-4:], "error": self.error,
             "active": (self.s.get("llm", "active") == PROFILE_ID), "account": bool(self.s.get("cloud", "account")),
             "prev": str(self.s.get("cloud", "prev") or "")}       # №567: заряд остался на прежнем ключе этого компьютера
        d.update(self.info or {})
        return d

    def after_turn(self, profile):
        """Ответила облачная модель — через ~20 с узнаём новый заряд (виджет предупредит, если мало)."""
        if not is_cloud(profile) or not self.key:
            return
        now = time.monotonic()
        if now < self._next:
            return
        self._next = now + AFTER_TURN
        threading.Timer(AFTER_TURN, self.refresh).start()

    def loop(self):
        """Фоновая проверка заряда раз в REFRESH секунд (поток запускает engine.py)."""
        while not self._stop.wait(REFRESH):
            if self.key:
                self.refresh()
