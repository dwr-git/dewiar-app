"""«Близкие»: переписка между помощниками разных людей через облако Dewiar — со сквозным шифрованием.

«Лира, напиши Андрею, что я задержусь» — у Андрея его помощник покажет сообщение и скажет вслух: «Сообщение от Михаила…».
Близкими становятся по приглашению: ссылка (…/download.php?close=ТОКЕН) или QR с ней; принять — accept(ссылка).
Устройство хранит свою пару ключей X25519 (закрытый — зашифрован ключом этого компьютера, crypt.device_key) и шлёт
серверу только открытый (/close/hello). Сообщение шифруется для всех устройств получателя и для других своих
(closecrypto.encrypt_for); сервер (server/dwrapp/cloud.php, close_handler) видит лишь, кому и когда.
Входящие забирает фоновый поток (loop): раз в 20 с, если есть близкие или висит приглашение, иначе — раз в 10 минут.
Файлы — до 10 МБ, шифруются отдельным ключом и сами сохраняются в папку ассистента «Близкие/<имя>».
Телефон делает то же самое в app.js (раздел «Близкие») — формат общий."""

import base64
import hashlib
import json
import logging
import mimetypes
import os
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx

import closecrypto as CC
from settings import CONFIG_DIR, STATE_DIR

log = logging.getLogger("dewiar.close")
HIST_MAX = 300
FILE_MAX = 10 * 1024 * 1024
NATT_WAIT = 7 * 86400                 # вложения заметки с телефона ждут саму заметку (синхронизацию) не дольше недели


def _rx_text(rx, name):
    """Реакции на сообщение — для модели (close_read): « [реакции: Мама ❤️, вы 👍]»."""
    rx = rx or {}
    parts = [f"{name} {rx['them']}" if rx.get("them") else "", f"вы {rx['me']}" if rx.get("me") else ""]
    parts = [x for x in parts if x]
    return f" [реакции: {', '.join(parts)}]" if parts else ""


def _mark_text(m, mk):
    """Моё письмо: дошло ли и прочитано ли — для модели («Андрей прочитал?»). Старые письма без номера — ничего."""
    sid = _int((m or {}).get("sid"))
    if not m.get("out") or not sid or not isinstance(mk, (list, tuple)) or len(mk) != 2:
        return ""
    return " [прочитано]" if _int(mk[1]) >= sid else " [доставлено, ещё не прочитано]" if _int(mk[0]) >= sid else " [ещё не доставлено — его Dewiar не забирал почту]"


def _int(v):
    """Число из чужих данных: не число — 0 (кривое сообщение не должно ронять приём)."""
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):
        return 0


_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def safe_name(s, fallback="без имени", limit=120):
    """Имя папки или файла из чужих данных: без разделителей пути, «..», управляющих символов и имён, запретных в Windows."""
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", str(s or "")).strip().strip(".").strip()[:limit].strip()
    if not s or s.split(".")[0].lower() in _RESERVED:
        return fallback
    return s



def _ver():
    try:
        from version import VERSION
        return VERSION
    except Exception:  # noqa: BLE001
        return "0"


IMG_SIG = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif"))


def _with_ext(name, data, typ=""):
    """Имя файла с расширением картинки, если его нет (30.10: «PNG непонятно, загрузились или нет» — файл без «.png»
    студия показывала строкой, а Windows не открывал): по типу из письма или по началу файла."""
    if re.search(r"\.[A-Za-z0-9]{2,5}$", name or ""):
        return name
    ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}.get(str(typ or "").lower(), "")
    if not ext:
        head = bytes(data[:16])
        ext = next((e for sig, e in IMG_SIG if head.startswith(sig)), "")
        if not ext and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            ext = ".webp"
    return (name or "файл") + ext

class CloseError(Exception):
    """Ошибка с понятным человеку текстом."""


def token_of(link):
    """Ссылка-приглашение в любом виде (…download.php?close=…, dewiar://close?t=…, сам токен) -> токен."""
    s = (link or "").strip()
    if "://" in s or "?" in s:
        q = parse_qs(urlparse(s).query)
        s = (q.get("close") or q.get("t") or [""])[0]
    s = re.sub(r"[^A-Za-z0-9_-]", "", s)
    return s if 8 <= len(s) <= 64 else ""


def _stem(w):
    w = re.sub(r"[^а-яёa-z]", "", (w or "").lower().replace("ё", "е"))
    return w


# «Люда», «Люде», «Людочке» → Людмила: уменьшительные имена близких (как CL_NICK в app.js)
NICKS = {"ол": "ольга", "макс": "максим", "люд": "людмила", "тан": "татьяна", "саш": "александр александра", "шур": "александр александра", "жен": "евгений евгения", "миш": "михаил", "лен": "елена", "кат": "екатерина катерина", "маш": "мария", "наташ": "наталья наталия", "натах": "наталья наталия", "оль": "ольга", "свет": "светлана", "вов": "владимир", "дим": "дмитрий", "кол": "николай", "сереж": "сергей", "серег": "сергей", "андрюш": "андрей", "ван": "иван", "леш": "алексей", "юл": "юлия", "ир": "ирина", "гал": "галина", "вал": "валентина валентин валерия", "над": "надежда", "люб": "любовь", "ан": "анна", "пет": "петр", "паш": "павел", "кост": "константин", "ген": "геннадий", "тол": "анатолий", "вит": "виктор виталий", "слав": "вячеслав ярослав станислав владислав", "гош": "георгий", "лид": "лидия", "том": "тамара", "нин": "нина", "зин": "зинаида", "рит": "маргарита", "вик": "виктория", "лех": "алексей", "сан": "александр александра", "наст": "анастасия", "даш": "дарья", "ксюш": "ксения", "лиз": "елизавета", "сон": "софья софия", "мит": "дмитрий", "жор": "георгий", "ром": "роман", "вер": "вера", "валер": "валерий валерия", "бор": "борис", "лев": "лев"}
NICK_BARE = {"ол", "вер", "бор", "ром", "вал", "лев", "сон", "мит", "жор", "лиз", "наст", "даш", "лех"}      # без окончания это другое слово («сон») или его нет
_END = r"(?:к(?:а|е|у|и|ой|ою)|а|я|е|у|ю|ы|и|ой|ей|ою|ею|очк[а-я]*|ечк[а-я]*|оньк[а-я]*|еньк[а-я]*|ьк[а-я]*|ек|ик[а-я]*|ок|ул[а-я]*|ус[а-я]*|юш[а-я]*|уш[а-я]*)"
NICK_RX = re.compile(r"^(" + "|".join(sorted(NICKS, key=lambda k: (-len(k), k))) + r")(" + _END + r")?$")


WIFE = {"жена", "жене", "жену", "женой", "жены"}            # «жене» — жене, а не Евгению; «Жена» в списке — не Евгения


def _nicks(w):
    """«Саше», «Сашке», «Сашеньке» -> полные имена, для которых это уменьшительное («александр», «александра»); нет — []."""
    m = NICK_RX.match(w)
    return NICKS[m.group(1)].split() if m and w not in WIFE and (m.group(2) or m.group(1) not in NICK_BARE) else []


def match_name(name, people):
    """«Андрею», «маме», «Исаевой Людмиле» -> человек из близких (по общему началу слов, порядок любой), иначе None
    (или несколько одинаково подходящих — тоже None)."""
    qs = [w for w in (_stem(x) for x in re.split(r"[\s,]+", str(name or ""))) if w]
    if not qs:
        return None

    def hit(q, n):
        k = 0
        while k < min(len(n), len(q)) and n[k] == q[k]:
            k += 1
        need = min(len(n), 3) if len(n) <= 4 else max(3, len(n) - 2)
        return k + 10 if n == q else (k if k >= need else 0)
    best, score, tie = None, 0, False
    for p in people:
        ws = [w for w in (_stem(x) for x in p.get("name", "").split()) if w]
        if not ws:
            continue
        # уменьшительное — слабее настоящего имени: «Соне» — Соня, а не Софья (проверяющий 1.2.12)
        if set(qs) & WIFE and ws[:1] != ["жена"] and ws != ["женя"]:
            continue                                         # «жене» — не Женя Коллега
        per = [max(max(hit(q, n), 2 if n in _nicks(q) else 0) for n in ws + ["".join(ws)]) for q in qs]
        s = sum(per) - 4 * per.count(0)
        if not any(per) or s <= 0:
            continue
        s += 0.5 if len(ws) == len(qs) else 0                # «маме» — Мама, а не Мама Лены
        if s > score:
            best, score, tie = p, s, False
        elif s == score and best is not p:
            tie = True
    return None if tie else best


COLORS = ["#9BD4FF", "#FFB547", "#3DF5C8", "#FF7AB6", "#B78CFF", "#9BE15D", "#7C8CFF", "#FF6B5A"]


def _color_of(pid):
    """Цвет кружка близкого — как в студии и на телефоне (по сумме кодов символов pid)."""
    return COLORS[sum(ord(ch) for ch in str(pid)) % len(COLORS)]


class Close:
    def __init__(self, host, state_path=None, key_path=None):
        """host: credentials() -> (token, link, url), emit(event, **kw), s (настройки), announce(text), push(title, text),
        workspace (root), device_name()."""
        self.host = host
        self.path = Path(state_path or STATE_DIR / "close.json")
        self.key_path = Path(key_path or CONFIG_DIR / "close.key")
        self._lock = threading.RLock()
        self.soon = threading.Event()
        self.error = ""
        self.st = self._load()
        self._priv = None
        self.calls = {}                 # id звонка → {role, pid, name, video, offer, token, at, fast}

    # ---------- состояние ----------
    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d.setdefault("dev", "pc-" + uuid.uuid4().hex[:10])
        d.setdefault("cursor", 0)
        d.setdefault("people", [])
        d.setdefault("me", {})
        d.setdefault("hist", {})
        d.setdefault("unread", {})
        d.setdefault("seen_mid", [])
        d.setdefault("marks", {})                # pid -> [доставлено до, прочитано до] — номера моих писем в его ящике (sid)
        d.setdefault("read_up", {})              # pid -> до какого номера его письма уже отмечены прочитанными на сервере
        d.setdefault("work", {"staff": [], "bosses": []})   # «Работа» (режим «Сотрудник», 0.55): связи с устройствами — /work/peers
        return d

    def _save(self):
        # пакет 04.11 (Windows): «PermissionError … close.tmp» — один close.tmp на все потоки, и его на миг держал антивирус.
        # Своё имя временного файла и повтор (atomicio); под замком — состояние не меняется посреди записи
        import atomicio
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._lock:
                data = json.dumps(self.st, ensure_ascii=False)
            atomicio.write_text(self.path, data)
        except OSError:
            log.exception("близкие: сохранить")

    def _keys(self):
        """Своя пара ключей: закрытый — в состоянии, зашифрованный ключом этого компьютера."""
        if self._priv:
            return self._priv, self.st["pub"]
        from crypt import CryptError, device_key, seal, unseal
        try:
            dk = device_key(self.key_path)
        except CryptError as e:
            dk = self._key_reset(e)
        if self.st.get("priv"):
            try:
                self._priv = unseal(CC.b64d(self.st["priv"]), dk)
                return self._priv, self.st["pub"]
            except (CryptError, ValueError):
                log.warning("близкие: ключ устройства не открылся — создаю новый")
        priv, pub = CC.keypair()
        self.st.update(priv=CC.b64e(seal(priv, dk)), pub=CC.b64e(pub))
        self._priv = priv
        self._save()
        return priv, self.st["pub"]

    def _key_reset(self, why):
        """Частый сбой 04.11 (7 раз у одного человека): «Близкие — CryptError: Windows не дал доступ к ключу сейфа». Файл ключа
        этого компьютера есть, а Windows (DPAPI) его не открывает — так бывает после сброса пароля Windows, переноса папки
        настроек с другого компьютера или из другой учётной записи; само это не пройдёт, и опрос падал каждые несколько
        секунд. Теперь: прежний файл — в сторону (close.key.broken, не стираем), новый ключ и новая пара ключей «Близких»;
        близкие получат новый открытый ключ при следующем приветствии. Старые сообщения, зашифрованные для прежнего ключа,
        прочитать уже нельзя — так и пишем в журнал, один раз."""
        from crypt import device_key
        p = Path(self.key_path)
        try:
            p.replace(p.with_name(p.name + ".broken"))
        except OSError:
            try:
                p.unlink()
            except OSError:
                pass
        log.warning("Близкие: Windows не открыл ключ этого компьютера (%s) — так бывает после сброса пароля Windows или переноса "
                    "настроек; новый ключ, переписка продолжится (сообщения, отправленные на прежний ключ, не откроются)", why)
        self.st.pop("priv", None)
        self._priv = None
        self.st["hello_at"] = 0                         # новый открытый ключ — на сервер при ближайшем опросе (тот же dev)
        self.st["key_reset_at"] = time.time()
        # человеку — одной заметкой, а не только строкой журнала. Прочитанная переписка хранится здесь уже открытой
        # (close.json → hist) и не пропадает; не откроются только сообщения, зашифрованные на прежний ключ и ещё не забранные
        self._notify_user("Близкие: новый ключ переписки",
                   "Windows не дал открыть ключ переписки этого компьютера (так бывает после сброса пароля Windows или переноса "
                   "настроек) — создан новый. Близкие пишут вам как прежде, вся переписка на этом компьютере на месте. Сообщения, "
                   "отправленные в эти минуты, могут не открыться — тогда я скажу, от кого, и их стоит попросить повторить.")
        return device_key(self.key_path, create=True)

    def _name_of(self, pid):
        with self._lock:
            return next((x.get("name") or "" for x in self.st.get("people") or [] if x.get("pid") == pid), "")

    def _notify_user(self, title, text):
        """Сказать человеку: уведомление на компьютере и заметка в виджете и студии (host.push), без Telegram."""
        try:
            self.host.push(title, text, telegram=False)
        except TypeError:
            self.host.push(title, text)
        except Exception:  # noqa: BLE001
            log.debug("близкие: уведомление", exc_info=True)

    # ---------- сеть ----------
    def _req(self, method, path, body=None, raw=None, params=None, timeout=20):
        token, link, url = self.host.credentials()
        if not token:
            raise CloseError("«Близкие» работают через Dewiar: войдите аккаунтом dewiar.pro или подключите ключ Dewiar.")
        h = {"Authorization": "Bearer " + token, "User-Agent": "Dewiar-PC/" + _ver()}
        params = dict(params or {}, p=path)              # httpx заменяет запрос в адресе целиком — p кладём сюда же
        if link and link != token:
            h["X-Sync-Link"] = link
        try:
            if raw is not None:
                h["Content-Type"] = "application/octet-stream"
                r = httpx.post(url, content=raw, headers=h, params=params, timeout=120)
            elif method == "GET":
                r = httpx.get(url, headers=h, params=params, timeout=timeout)
            else:
                r = httpx.post(url, json=body or {}, headers=h, params=params, timeout=timeout)
        except httpx.HTTPError as e:
            raise CloseError("нет связи с Dewiar — проверьте интернет") from e
        if r.status_code >= 400:
            try:
                msg = r.json()["error"]["message"]
            except (ValueError, KeyError, TypeError):
                msg = ("файл слишком большой — до 10 МБ" if r.status_code == 413      # nginx/PHP отказали до cloud.php (30.10)
                       else f"облако ответило {r.status_code}")
            raise CloseError(msg)
        return r

    def _people(self, d):
        with self._lock:
            self.st["me"] = d.get("me") or {}
            self.st["people"] = self._named(d.get("people") or [])
            self.st["offers"] = d.get("offers") or []   # «… зовёт вас в «Близкие»» (из «Рефералов») — ждут ответа
            if "groups" in d:                           # «Группы своих» (0.61): gid, name, mine, owner, members (как близкие)
                self.st["groups"] = d.get("groups") or []
            mine = sorted({x.get("dev") for x in (self.st["me"].get("devs") or []) if x.get("dev") and x.get("dev") != self.st.get("dev")})
            new = set(mine) - set(self.st.get("own_devs") or [])
            self.st["own_devs"] = mine
            self._save()
        self.host.emit("close", state=self.state())
        if new:                                         # появилось ещё одно своё устройство — передать ему общее (умный дом)
            snap = getattr(self.host, "own_snapshot", lambda: None)()   # а у самого нет — попросить у своих
            threading.Thread(target=self._own_quiet, args=(snap or {"want": ["home"]},), daemon=True).start()

    def hello(self):
        """Представиться серверу: открытый ключ этого устройства и имя для близких. -> состояние."""
        _, pub = self._keys()
        name = (self.host.s.get("close", "name") or self.host.s.get("user_name") or "").strip()
        d = self._req("POST", "/close/hello", {"dev": self.st["dev"], "pub": pub, "devname": self.host.device_name(), "name": name,
                                               "ver": "pc " + _ver()}).json()
        self.st["hello_at"] = time.time()
        self._people(d)
        return self.state()

    def state(self):
        with self._lock:
            people = [dict(p, unread=int(self.st["unread"].get(p["pid"], 0)), marks=list((self.st.get("marks") or {}).get(p["pid"]) or [0, 0]),
                           last=(self.st["hist"].get(p["pid"]) or [{}])[-1]) for p in self.st["people"]]
            groups = [dict(g, unread=int(self.st["unread"].get(g["gid"], 0)), last=(self.st["hist"].get(g["gid"]) or [{}])[-1],
                           marks=dict((self.st.get("gmarks") or {}).get(g["gid"]) or {}))
                      for g in self.st.get("groups") or []]
            out = {"me": self.st.get("me") or {}, "people": people, "offers": list(self.st.get("offers") or []), "groups": groups,
                   "error": self.error, "invite": self.st.get("invite") or None,
                   "ready": bool(self.st.get("pub"))}
        out["geo"] = self.geo_state()
        return out

    # ---------- радар «Рядом» (на компьютере — только смотреть и махать: место знает телефон) ----------
    def _geo(self, pid, g, mine=False):
        """Место близкого (или моего телефона — mine) для радара. g: {lat, lon, acc, ts, until} или {off}."""
        ok = isinstance(g, dict) and not g.get("off") and isinstance(g.get("lat"), (int, float)) and isinstance(g.get("lon"), (int, float)) \
            and -90 <= g["lat"] <= 90 and -180 <= g["lon"] <= 180
        with self._lock:
            geo = self.st.setdefault("geo", {})
            if mine:
                self.st["mygeo"] = {"lat": float(g["lat"]), "lon": float(g["lon"]), "acc": float(g.get("acc") or 0),
                                    "ts": min(int(time.time() * 1000), int(g.get("ts") or time.time() * 1000))} if ok else None
            elif ok:
                until = g.get("until")
                geo[pid] = {"lat": float(g["lat"]), "lon": float(g["lon"]), "acc": float(g.get("acc") or 0),
                            "ts": min(int(time.time() * 1000), int(g.get("ts") or time.time() * 1000)),
                            "until": -1 if until == -1 else int(until or time.time() * 1000 + 3600e3)}
            else:
                geo.pop(pid, None)
            self._save()
        self.host.emit("close_geo", geo=self.geo_state())

    def geo_state(self):
        """{people: {pid: место}, me: место моего телефона или None} — просроченное убирается."""
        now = int(time.time() * 1000)
        with self._lock:
            pids = {p["pid"] for p in self.st["people"]}
            geo = self.st.get("geo") or {}
            for pid in [k for k, v in geo.items() if k not in pids or (v.get("until") != -1 and v.get("until", 0) < now) or now - v.get("ts", 0) > 7 * 864e5]:
                geo.pop(pid, None)
            me = self.st.get("mygeo")
            return {"people": dict(geo), "me": me if me and now - me.get("ts", 0) < 7 * 864e5 else None}

    MEET = {"/meet/state": "GET", "/meet/rules": "POST", "/meet/here": "POST", "/meet/leave": "POST", "/meet/wave": "POST",
            "/meet/block": "POST", "/meet/report": "POST"}
    MEET_FRESH = 30 * 60 * 1000                   # место телефона свежее — можно отметиться с компьютера

    def meet(self, path, body=None):
        """«Встречи» из студии (22.10, владелец: «добавить и на компе, но чтобы работало с телефона»): то же пространство,
        что у телефона, — его отметка и люди рядом. Отметиться с компьютера — по месту телефона (свежее 30 минут); уже
        отмечены — изменить и продлить можно и без места (сайт берёт прежнее). -> ответ сайта (meet_state)."""
        if path not in self.MEET:
            raise CloseError("такого действия во Встречах нет")
        body = {k: v for k, v in dict(body or {}).items() if k not in ("lat", "lon")}
        if path == "/meet/here" and not body.pop("keep", False):
            g = self.geo_state().get("me")
            if not g or time.time() * 1000 - float(g.get("ts") or 0) > self.MEET_FRESH:
                raise CloseError("Компьютер не знает, где вы: отметьтесь на телефоне («Близкие» → «Встречи») или откройте там "
                                 "«Рядом» — место телефона появится здесь, и можно будет отметиться отсюда.")
            body.update(lat=float(g["lat"]), lon=float(g["lon"]))
        d = self._req(self.MEET[path], path, None if self.MEET[path] == "GET" else body).json()
        if isinstance(d.get("state"), dict):          # помахали друг другу — новый человек в «Близких»
            self._people(d["state"])
        return d

    def wave(self, who):
        """👋 близкому: обычное сообщение {wave: 1, t: "👋"} — у него волны, «… машет вам» и голос."""
        return self.send(who, "👋", payload={"wave": 1})

    def history(self, pid, mark_read=True):
        with self._lock:
            if mark_read and self.st["unread"].pop(pid, None):
                self._save()
                self.host.emit("close", state=self.state())
            h = list(self.st["hist"].get(pid) or [])
        if mark_read:
            self._mark_read(pid, h)
        return h

    def _mark_read(self, pid, h=None):
        """Переписку открыли (или помощница прочитала её вслух) — близкому «прочитано»: его письма до последнего номера
        (24.10, владелец: «не понятно, прочитал ли человек сообщение, дошло ли оно»). Сервер видит только номер."""
        if self.group_of(pid):                          # группа: сайту — до какой строки ящика открыли (/close/gseen)
            h = h if h is not None else list(self.st["hist"].get(pid) or [])
            top = max([int(m.get("sid") or 0) for m in h if not m.get("out")] or [0])
            if top > int(self.st.setdefault("read_up", {}).get(pid) or 0):
                def gs():
                    try:
                        self._req("POST", "/close/gseen", {"gid": pid, "upto": top})
                        with self._lock:
                            self.st["read_up"][pid] = top
                            self._save()
                    except Exception as e:  # noqa: BLE001
                        log.debug("группа: «прочитано» не ушло: %s", e)
                threading.Thread(target=gs, daemon=True).start()
            return
        h = h if h is not None else list(self.st["hist"].get(pid) or [])
        top = max([int(m.get("sid") or 0) for m in h if not m.get("out")] or [0])
        if top <= int(self.st.setdefault("read_up", {}).get(pid) or 0):
            return

        def run():
            try:
                self._req("POST", "/close/seen", {"peer": pid, "upto": top})
                with self._lock:
                    self.st["read_up"][pid] = max(top, int(self.st["read_up"].get(pid) or 0))
                    self._save()
            except Exception as e:  # noqa: BLE001 — старый сайт без /close/seen или нет связи: попробуем в следующий раз
                log.debug("близкие: «прочитано» не ушло: %s", e)
        threading.Thread(target=run, daemon=True).start()

    def set_name(self, name):
        self.host.s.update({"close": {"name": (name or "").strip()[:40]}})
        return self.hello()

    # ---------- карточка «Я» (0.45): фото, имя, о себе — для «Близких» и (если разрешено) «Встреч» ----------
    def set_card(self, name=None, about=None, face=None, face_meet=None):
        """Сохранить карточку на сайте. face: base64 / data URI (студия сама сжимает до 256×256 JPEG), "" — убрать фото.
        Фото хранится на dewiar.pro как аватар в мессенджере: видят близкие и — если face_meet — люди рядом во «Встречах»."""
        body = {}
        if name is not None:
            name = str(name).strip()[:40]
            self.host.s.update({"close": {"name": name}})
            body["name"] = name
        if about is not None:
            body["about"] = str(about).strip()[:160]
        if face is not None:
            body["face"] = str(face)
        if face_meet is not None:
            body["face_meet"] = bool(face_meet)
        self._people(self._req("POST", "/close/me", body).json())
        return self.state()

    FACE_DIR = STATE_DIR / "close_faces"

    def face(self, pid, v, meet=False):
        """Фото близкого (pid) или человека во «Встречах» (meet: pid = mid) -> data URI; кэш по номеру версии v."""
        import base64
        import re as _re
        pid, v = _re.sub(r"[^a-z0-9]", "", str(pid or ""))[:40], int(v or 0)
        if not pid or not v:
            return {"data": ""}
        f = self.FACE_DIR / f"{'m' if meet else 'p'}-{pid}-{v}"
        try:
            b = f.read_bytes()
        except OSError:
            r = self._req("GET", "/meet/face" if meet else "/close/face", params={"mid" if meet else "pid": pid})
            b = r.content
            try:
                self.FACE_DIR.mkdir(parents=True, exist_ok=True)
                for old in self.FACE_DIR.glob(f"{'m' if meet else 'p'}-{pid}-*"):   # прежние версии этого фото
                    old.unlink(missing_ok=True)
                f.write_bytes(b)
            except OSError:
                pass
        t = "image/png" if b[:4] == b"\x89PNG" else "image/webp" if b[:4] == b"RIFF" else "image/jpeg"
        return {"data": f"data:{t};base64," + base64.b64encode(b).decode()}

    def invite(self, renew=False):
        d = self._req("POST", "/close/invite", {"renew": bool(renew)}).json()
        self.st["invite"] = {"link": d["link"], "app": d.get("app", ""), "expires": d.get("expires", 0)}
        self._save()
        self.soon.set()
        return self.st["invite"]

    def peek(self, link):
        t = token_of(link)
        if not t:
            raise CloseError("Это не ссылка-приглашение в «Близкие».")
        return self._req("GET", "/close/peek", params={"t": t}).json()

    def accept(self, link):
        t = token_of(link)
        if not t:
            raise CloseError("Это не ссылка-приглашение в «Близкие».")
        self._keys()
        if not self.st["me"]:
            self.hello()
        d = self._req("POST", "/close/accept", {"t": t}).json()
        self._people(d)
        self.soon.set()
        return d.get("person") or {}

    # ---------- свои устройства: общее, что не должно лежать на сервере открытым (ключ умного дома) ----------
    def own_send(self, body):
        """Конверт всем своим устройствам (тот же аккаунт или связанный ключ). Шифруется их открытыми ключами — сервер
        видит только шифротекст. Приходит им в ящик как kind «own» -> host.own_apply(body)."""
        priv, pub = self._keys()
        if not self.st.get("me") or time.time() - float(self.st.get("hello_at") or 0) > 600:
            self.hello()
        targets = {d["dev"]: CC.b64d(d["pub"]) for d in (self.st.get("me") or {}).get("devs") or [] if d.get("pub") and d.get("dev")}
        targets.pop(self.st["dev"], None)
        if not targets:
            return False                                # других своих устройств пока нет
        targets[self.st["dev"]] = CC.b64d(pub)          # и себе — своё эхо из ящика откроется и будет пропущено
        env = CC.encrypt_for(dict(body, ts=int(time.time() * 1000)), priv, self.st["dev"], targets)
        self._req("POST", "/close/self", {"env": env})
        return True

    def _own_quiet(self, body):
        try:
            self.own_send(body)
        except Exception as e:  # noqa: BLE001 — нет связи: дойдёт со следующим изменением или новым устройством
            log.info("свои устройства: не отправилось: %s", e)

    # ---------- вложения заметок со своего телефона ----------
    # Телефон кладёт фото и файлы заметки зашифрованными в /close/file (себе) и шлёт своим устройствам конверт «own»
    # {natt: {note, title, files: [{id, key, name, type, size, aid}]}}. Сама заметка (текст) приходит синхронизацией
    # (sync.py, «note:<id>») — может позже конверта, поэтому вложения ждут её в st["natt"] до NATT_WAIT; файл кладём
    # рядом с заметкой (workspace.note_attach), строку-ссылку — в конец её текста. Уже положенные — по aid в natt_done.
    def _natt_add(self, natt):
        # «pc…» — вложения, которые отправил компьютер (natt_share): они уже лежат у заметки на нём; другому компьютеру
        # их не класть — его копия заметки пришла синхронизацией вместе со строками-ссылками, вышли бы двойники
        files = [f for f in natt.get("files") or [] if isinstance(f, dict) and f.get("id") and f.get("key")
                 and (not str(f.get("aid") or "").startswith("pc") or self._natt_rel(f.get("rel")))][:12]
        if not files or not str(natt.get("note") or ""):
            return
        with self._lock:
            q = self.st.setdefault("natt", [])
            q[:] = [x for x in q if x.get("note") != natt["note"]] + [{"note": str(natt["note"]), "title": str(natt.get("title") or "")[:120],
                                                                          "files": files, "at": time.time()}]
            del q[:-50]
            self._save()
        self._natt_kick()

    def _natt_rel(self, rel):
        """Файл с другого компьютера с путём (блокнот, core/pad.py): кладётся туда же, где лежал там, если его здесь ещё
        нет. -> путь от корня папки ассистента или "" (без пути, не «Заметки/…», или уже есть — не нужен)."""
        rel = str(rel or "")
        if not rel.startswith("Заметки/") or ".." in rel.split("/") or "\\" in rel:
            return ""
        try:
            return "" if self.host.workspace.safe(rel).exists() else rel
        except Exception:  # noqa: BLE001
            return ""

    def _natt_kick(self):
        if not getattr(self, "_natt_busy", False):
            self._natt_busy = True
            threading.Thread(target=self._natt_run, daemon=True).start()

    def _natt_run(self):
        try:
            for job in list(self.st.get("natt") or []):
                try:
                    if self._natt_one(job) or time.time() - float(job.get("at") or 0) > NATT_WAIT:
                        with self._lock:
                            self.st["natt"] = [x for x in self.st.get("natt") or [] if x is not job]
                            self._save()
                except Exception as e:  # noqa: BLE001 — нет связи: попробуем со следующей проверкой ящика
                    log.info("вложения заметки с телефона: пока не получилось: %s", e)
        finally:
            self._natt_busy = False

    def _natt_one(self, job):
        """-> True — всё положено (или класть некуда насовсем); False — заметка ещё не пришла синхронизацией."""
        rel = getattr(self.host, "note_rel_of", lambda nid: None)(job["note"])
        if not rel:
            return False
        ws = self.host.workspace
        p = ws.safe(rel)
        done = self.st.setdefault("natt_done", [])
        lines = []
        for f in job["files"]:
            aid = str(f.get("aid") or f["id"])
            if aid in done:
                continue
            if aid.startswith("pc"):                       # с другого компьютера — на то же место, строк в текст не добавляем
                to = self._natt_rel(f.get("rel"))
                if to:
                    r = self._req("GET", "/close/file", params={"id": f["id"]}, timeout=120)
                    dst = ws.safe(to)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(CC.unseal(CC.b64d(f["key"]), r.content))
                with self._lock:
                    done.append(aid)
                    del done[:-2000]
                    self._save()
                continue
            r = self._req("GET", "/close/file", params={"id": f["id"]}, timeout=120)
            data = CC.unseal(CC.b64d(f["key"]), r.content)
            name = str(f.get("name") or "файл")
            if not Path(name).suffix:                      # «фото» с телефона — без расширения: по типу
                name += mimetypes.guess_extension(str(f.get("type") or "")) or (".jpg" if f.get("type") == "image" else "")
            lines.append(ws.note_attach(rel, name, data)["line"])
            with self._lock:
                done.append(aid)
                del done[:-2000]
                self._save()
        if lines:
            text = p.read_text(encoding="utf-8").rstrip("\n")
            p.write_text(text + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
            log.info("📎 к заметке «%s» с телефона: вложений %d", job.get("title") or p.stem, len(lines))
            sy = getattr(self.host, "sync", None)
            if sy is not None:
                sy.soon.set()
            self.host.emit("notes_changed")
        return True

    def natt_share(self, note, title, files):
        """Фото и файлы заметки этого компьютера — своим телефонам (обратно к _natt_add; на телефоне — ownApply → nattTake):
        каждый файл шифруется своим ключом и кладётся в /close/file себе, ключи — в конверте own {natt}. files — [(путь от
        корня папки ассистента, Path)]; aid «pc» + отпечаток пути: телефон кладёт каждый файл один раз и не шлёт обратно.
        -> сколько отправлено (0 — других своих устройств нет)."""
        self._keys()
        if not self.st.get("me") or time.time() - float(self.st.get("hello_at") or 0) > 600:
            self.hello()
        me = self.st.get("me") or {}
        if not me.get("pid") or not any(d.get("dev") and d.get("dev") != self.st["dev"] for d in me.get("devs") or []):
            return 0
        out = []
        for rel, path in list(files)[:12]:
            data = path.read_bytes()
            if not data or len(data) > FILE_MAX:
                continue
            fk = os.urandom(32)
            d = self._req("POST", "/close/file", raw=CC.seal(fk, data), params={"to": me["pid"]}, timeout=120).json()
            out.append({"id": d["id"], "key": CC.b64e(fk), "name": path.name, "size": len(data), "rel": str(rel),
                        "type": mimetypes.guess_type(path.name)[0] or "", "aid": "pc" + hashlib.sha1(str(rel).encode("utf-8")).hexdigest()[:14]})
        if out:
            self.own_send({"natt": {"note": str(note), "title": str(title or "")[:120], "files": out}})
            log.info("📎 вложения заметки «%s» — своим телефонам: %d", title, len(out))
        return len(out)

    # ---------- «Рефералы»: свой первый уровень — в «Близкие» с согласия ----------
    def ref_map(self, rids):
        """Знаки связи из ref_info -> {rid: {pid} — уже близкий | {offered} — позвали, ждём ответа}."""
        rids = [str(r) for r in (rids or []) if r][:120]
        return self._req("POST", "/close/refs", {"rids": rids}).json().get("map") or {} if rids else {}

    def ref_close(self, rid):
        """«Позвать в Близкие» реферала. -> {person} — уже (или сразу, если он тоже звал) близкий; {offered} — ждём согласия."""
        self._keys()
        if not self.st["me"]:
            self.hello()
        d = self._req("POST", "/close/ref", {"rid": str(rid or "")}).json()
        if d.get("person"):
            self._people(d)
            self.soon.set()
            return {"person": d["person"]}
        return {"offered": True}

    def offer(self, pid, yes):
        """Ответ на «… зовёт вас в «Близкие»»: yes — близкие оба. -> состояние."""
        self._keys()
        if not self.st["me"]:
            self.hello()
        self._people(self._req("POST", "/close/offer", {"pid": pid, "yes": bool(yes)}).json())
        self.soon.set()
        return self.state()

    def _named(self, people):
        """Своё имя близкого (№128, 04.11: «как редактировать контакт без имени»): имя приходит с его устройства, а если он
        его не вписал — «Без имени». Своё имя (rename) хранится только здесь и заменяет присланное везде — в списке, в
        переписке, голосом («напиши маме»); присланное остаётся в поле orig. Без своего имени — как прислал."""
        names = self.st.get("names") or {}
        out = []
        for p in people:
            p = dict(p)
            own = str(names.get(p.get("pid")) or "").strip()
            if own:
                p["orig"] = p.get("orig") or p.get("name") or ""
                p["name"] = own
            out.append(p)
        return out

    def rename(self, pid, name):
        """Назвать близкого по-своему (только на этом компьютере). Пустое имя — снова как он сам себя назвал. -> состояние."""
        name = " ".join(str(name or "").split())[:40]
        with self._lock:
            p = next((x for x in self.st["people"] if x.get("pid") == pid), None)
            if p is None:
                raise CloseError("такого близкого нет")
            names = self.st.setdefault("names", {})
            orig = p.get("orig") or p.get("name") or ""
            if name and name != orig:
                names[pid] = name
            else:
                names.pop(pid, None)
            base = dict(p, name=orig)
            base.pop("orig", None)
            self.st["people"] = [self._named([base])[0] if x.get("pid") == pid else x for x in self.st["people"]]
            self._save()
        self.host.emit("close", state=self.state())
        return self.state()

    def remove(self, pid):
        self._people(self._req("POST", "/close/remove", {"pid": pid}).json())
        return self.state()

    def forget(self, pid, mids=None):
        """Убрать сообщения из переписки на этом устройстве (отзыв 17.10: «очистить диалоги с близкими нельзя, или
        выборочно поудалять лишнее» — перед съёмкой). mids — какие (mid), None — всю переписку. У близкого и на других
        ваших устройствах всё остаётся: история хранится на каждом устройстве своя. -> {removed, state}."""
        with self._lock:
            h = self.st["hist"].get(pid) or []
            if mids is None:
                keep = []
            else:
                drop = {str(m) for m in mids}
                keep = [x for x in h if str(x.get("mid") or "") not in drop]
            n = len(h) - len(keep)
            if keep:
                self.st["hist"][pid] = keep
            else:
                self.st["hist"].pop(pid, None)
            if not keep:
                self.st["unread"].pop(pid, None)
            self._save()
        self.host.emit("close", state=self.state())
        return {"removed": n, "state": self.state()}

    def person(self, who):
        """pid или имя («Андрею», «маме») -> запись человека; нет — CloseError с подсказкой."""
        with self._lock:
            people = list(self.st["people"])
        p = next((x for x in people if x["pid"] == who), None) or match_name(who, people)
        if not p:
            names = ", ".join(x["name"] for x in people) or "пока никого"
            raise CloseError(f"Не нашла «{who}» среди близких (сейчас: {names}). Добавить — студия → «Близкие» → «Пригласить».")
        return p

    # ---------- «Группы своих» (0.61; сервер — /close/group, /close/gsend) ----------
    def group_of(self, gid):
        return next((g for g in self.st.get("groups") or [] if g.get("gid") == gid), None) if str(gid or "").startswith("g") else None

    def group_match(self, who):
        """«группу Семья», «в группу семья», «Семья» -> группа или None."""
        w = re.sub(r"^(?:в\s+)?(?:групп[аеуы]|чат[еу]?)\s+", "", str(who or "").lower().replace("ё", "е")).strip(" «»\"")
        if not w:
            return None
        gs = list(self.st.get("groups") or [])
        n = lambda g: str(g.get("name") or "").lower().replace("ё", "е")   # noqa: E731
        return next((g for g in gs if n(g) == w), None) or next((g for g in gs if len(w) >= 3 and (n(g).startswith(w) or w.startswith(n(g)))), None)

    def group(self, op, **kw):
        """Создать {name, pids, icon} / rename {gid, name} / icon {gid, icon — эмодзи или ""} / add {gid, pids} / drop {gid, pid} / leave {gid} / delete {gid}. -> состояние."""
        d = self._req("POST", "/close/group", dict(kw, op=op)).json()
        with self._lock:
            self.st["groups"] = d.get("groups") or []
            self._save()
        out = self.state()
        out["gid"] = d.get("gid", "")
        self.host.emit("close", state=out)
        return out

    def gsend(self, gid, text="", files=None, remind_at=None):
        """Письмо в группу: один конверт на все устройства участников (и мои). remind_at (datetime) — «Лира в группе»:
        напоминание у каждого участника (и у меня) в этот срок."""
        if not self.st.get("me") or time.time() - float(self.st.get("hello_at") or 0) > 600:
            self.hello()
        g = self.group_of(gid)
        if not g:
            raise CloseError("Такой группы больше нет.")
        if not any(m.get("devs") for m in g.get("members") or []):
            raise CloseError(f"В «{g['name']}» ещё никто не открывал Dewiar — сообщение не дойдёт.")
        priv, _ = self._keys()
        fl = [self._upload(None, Path(p), gid=gid) for p in files or []]
        body = {"t": (text or "").strip(), "ts": int(time.time() * 1000), "mid": uuid.uuid4().hex[:16],
                "name": (self.st.get("me") or {}).get("name", ""), "g": gid}
        if remind_at is not None:
            body["rem"] = {"at": int(remind_at.timestamp() * 1000), "t": body["t"][:300]}
        if fl:
            body["f"] = fl
        if not body["t"] and not fl:
            raise CloseError("пустое сообщение")
        targets = {}
        for m in g.get("members") or []:
            targets.update(self._targets_of(m.get("devs")))
        targets.update(self._targets({}))
        d = self._req("POST", "/close/gsend", {"gid": gid, "env": CC.encrypt_for(body, priv, self.st["dev"], targets)}).json()
        item = {"mid": body["mid"], "ts": body["ts"], "out": True, "t": body["t"], "f": [dict(x, path=str(Path(f).resolve())) for x, f in zip(fl, files or [])],
                "sid": _int(d.get("id"))}            # номер письма — по нему «прочитали» участники
        if remind_at is not None:
            item["rem"] = {"at": body["rem"]["at"], "rid": self._remind(g, body["rem"])}
        self._add(gid, item)
        log.info("💌 В группу «%s» ← %s", g["name"], f"текст, {len(body['t'])} зн." if body["t"] else "файл")
        return dict(item, to=f"в группу «{g['name']}»")

    def _remind(self, g, rem, who=""):
        """«Напомни всем в группе …»: напоминание здесь (reminders ядра). -> id или ""."""
        rs = getattr(self.host, "reminders", None)
        try:
            at = datetime.fromtimestamp(int(rem.get("at")) / 1000)
        except (TypeError, ValueError, OverflowError, OSError):
            return ""
        if rs is None or not timedelta(minutes=-1) < at - datetime.now() < timedelta(days=366):
            return ""
        text = f"«{g.get('name') or 'Группа'}»: {str(rem.get('t') or 'напоминание')[:300]}" + (f" (просит {who.split()[0]})" if who else "")
        try:
            it = rs.add(at, text)
            return str((it or {}).get("id") or "") if isinstance(it, dict) else str(getattr(it, "id", "") or "")
        except Exception:  # noqa: BLE001
            log.exception("группа: напоминание не встало")
            return ""

    def forward(self, src, mid, to):
        """«Переслать» (0.62): сообщение из переписки src (человек или группа) — другому близкому или в группу. Файлы —
        скачанные на этот компьютер (path); ещё не скачанные — не пересылаются. -> запись истории."""
        with self._lock:
            m = next((x for x in self.st["hist"].get(src) or [] if x.get("mid") == mid), None)
        if not m:
            raise CloseError("такого сообщения нет")
        paths = [f["path"] for f in m.get("f") or [] if f.get("path") and Path(f["path"]).is_file()]
        if (m.get("f") or []) and not paths and not m.get("t"):
            raise CloseError("файл ещё не скачался на этот компьютер — подождите минуту")
        return self.send(to, m.get("t") or "", paths)

    @staticmethod
    def _targets_of(devs):
        return {d["dev"]: CC.b64d(d["pub"]) for d in devs or [] if d.get("pub")}

    # ---------- отправка ----------
    def _targets(self, p):
        devs = {d["dev"]: CC.b64d(d["pub"]) for d in p.get("devs") or [] if d.get("pub")}
        devs.update({d["dev"]: CC.b64d(d["pub"]) for d in (self.st.get("me") or {}).get("devs") or [] if d.get("pub")})
        devs[self.st["dev"]] = CC.b64d(self._keys()[1])
        return devs

    def send(self, who, text="", files=None, kind="msg", payload=None):
        """Сообщение близкому (text и/или файлы — список путей). -> запись истории. Группа (gid или «в группу Семья») — всем в ней."""
        if kind == "msg" and payload is None:
            with self._lock:
                people = list(self.st["people"])
            g = self.group_of(who) or (None if any(x["pid"] == who for x in people) or match_name(who, people) else self.group_match(who))
            if g:
                return self.gsend(g["gid"], text, files)
        p = self.person(who)
        priv, _ = self._keys()
        if not self.st.get("me") or time.time() - float(self.st.get("hello_at") or 0) > 600:
            self.hello()
            p = self.person(p["pid"])
        if not p.get("devs"):
            raise CloseError(f"У {p['name']} Dewiar ещё не открывался после приглашения — сообщение дойдёт, когда откроет.")
        fl = []
        for path in files or []:
            fl.append(self._upload(p, Path(path)))
        body = dict(payload or {}, t=(text or "").strip(), ts=int(time.time() * 1000), mid=uuid.uuid4().hex[:16],
                    name=(self.st.get("me") or {}).get("name", ""))
        if fl:
            body["f"] = fl
        if kind == "msg" and not body["t"] and not fl:
            raise CloseError("пустое сообщение")
        env = CC.encrypt_for(body, priv, self.st["dev"], self._targets(p))
        d = self._req("POST", "/close/send", {"to": p["pid"], "env": env, "kind": kind}).json()
        if kind != "msg":
            return d
        item = {"mid": body["mid"], "ts": body["ts"], "out": True, "t": body["t"], "f": [dict(x, path=str(Path(f).resolve())) for x, f in zip(fl, files or [])],
                "sid": _int(d.get("id"))}                 # номер письма у близкого: по нему «доставлено» и «прочитано»
        self._add(p["pid"], item)
        log.info("💌 Близким: %s ← %s", p["name"], f"текст, {len(body['t'])} зн." if body["t"] else "файл")   # содержимое — не в журнал
        return item

    # ---------- реакции (отзыв 13.10: 👍🤝✋😁😊😂😳🤔😱❤️ на сообщения) ----------
    # Реакция — обычное сообщение {re: mid, e, t: e}: новые программы (здесь и app.js на телефоне) ставят её значком на
    # сообщение mid, а старые покажут просто «👍». В истории: item["rx"] = {"me": …, "them": …}.
    def react(self, who, mid, e):
        g = self.group_of(who)
        if g:                                          # в группе (0.62): реакция — всем участникам, у сообщения — rx[кто]
            e = str(e or "")[:8]
            was = ((next((x for x in self.st["hist"].get(g["gid"]) or [] if x.get("mid") == mid), None) or {}).get("rx") or {}).get("me", "")
            if not self._react(g["gid"], mid, "me", e):
                raise CloseError("такого сообщения нет")
            try:
                priv, _ = self._keys()
                body = {"re": mid, "e": e, "t": e, "ts": int(time.time() * 1000), "mid": uuid.uuid4().hex[:16], "name": (self.st.get("me") or {}).get("name", ""), "g": g["gid"]}
                targets = {}
                for m in g.get("members") or []:
                    targets.update(self._targets_of(m.get("devs")))
                targets.update(self._targets({}))
                self._req("POST", "/close/gsend", {"gid": g["gid"], "env": CC.encrypt_for(body, priv, self.st["dev"], targets)})
            except Exception:
                self._react(g["gid"], mid, "me", was)
                raise
            return {"ok": True}
        p = self.person(who)
        e = str(e or "")[:8]
        priv, _ = self._keys()
        if not p.get("devs"):
            raise CloseError(f"У {p['name']} Dewiar ещё не открывался — реакция не дойдёт.")
        was = ((next((x for x in self.st["hist"].get(p["pid"]) or [] if x.get("mid") == mid), None) or {}).get("rx") or {}).get("me", "")
        if not self._react(p["pid"], mid, "me", e):
            raise CloseError("такого сообщения нет")
        body = {"re": mid, "e": e, "t": e, "ts": int(time.time() * 1000), "mid": uuid.uuid4().hex[:16], "name": (self.st.get("me") or {}).get("name", "")}
        try:
            env = CC.encrypt_for(body, priv, self.st["dev"], self._targets(p))
            self._req("POST", "/close/send", {"to": p["pid"], "env": env, "kind": "msg"})
        except Exception:
            self._react(p["pid"], mid, "me", was)
            raise
        return {"ok": True}

    def _react(self, pid, mid, who, e):
        with self._lock:
            m = next((x for x in self.st["hist"].get(pid) or [] if x.get("mid") == mid), None)
            if m is None:
                return False
            rx = dict(m.get("rx") or {})
            if e:
                rx[who] = e
            else:
                rx.pop(who, None)
            m["rx"] = rx
            self._save()
        self.host.emit("close", state=self.state())
        return True

    def _upload(self, p, path, gid=""):
        data = path.read_bytes()
        if len(data) > FILE_MAX:
            raise CloseError(f"«{path.name}» больше 10 МБ — такие пока не отправить.")
        fk = os.urandom(32)
        d = self._req("POST", "/close/file", raw=CC.seal(fk, data), params={"g": gid} if gid else {"to": p["pid"]}).json()
        return {"id": d["id"], "name": path.name, "size": len(data), "type": mimetypes.guess_type(path.name)[0] or "", "key": CC.b64e(fk)}

    def _add(self, pid, item):
        with self._lock:
            h = self.st["hist"].setdefault(pid, [])
            if any(x.get("mid") == item.get("mid") for x in h):
                return False
            h.append(item)
            h.sort(key=lambda x: x.get("ts", 0))
            del h[:-HIST_MAX]
            self._save()
        self.host.emit("close", state=self.state())
        return True

    # ---------- приём ----------
    def poll(self):
        """Забрать новое. -> сколько новых входящих сообщений."""
        priv, _ = self._keys()
        d = self._req("GET", "/close/inbox", params={"after": int(self.st["cursor"]), "geo": 1, "gup": 1}).json()   # и места для радара, и «группы изменились»
        got, refreshed = 0, False
        self._batch = []
        for it in d.get("items") or []:
            try:                                   # одно кривое сообщение не должно стопорить весь ящик
                n, refreshed = self._take(it, priv, refreshed)
                got += n
            except Exception:  # noqa: BLE001
                log.exception("близкие: сообщение %s пропущено", it.get("id") if isinstance(it, dict) else "?")
        with self._lock:
            self.st["cursor"] = max(int(self.st["cursor"]), int(d.get("last") or 0))
            self._save()
        self._tell_batch()
        lost, self._lost = getattr(self, "_lost", []), []
        if lost:
            who = ", ".join(dict.fromkeys(x for x in lost if x)) or "близких"
            self._notify_user("Близкие: сообщение не открылось",
                       f"Не открылись сообщения ({len(lost)}) — от: {who}. Они зашифрованы прежним ключом этого компьютера; "
                       "попросите повторить — новые дойдут как обычно.")
        if self.st.get("natt"):
            self._natt_kick()
        gm = d.get("gmarks")
        if isinstance(gm, dict) and gm != self.st.get("gmarks"):   # «прочитали» в группах: gid -> {pid: до какой строки}
            with self._lock:
                self.st["gmarks"] = {str(k): {str(p): _int(v) for p, v in (x or {}).items()} for k, x in gm.items() if isinstance(x, dict)}
                self._save()
            got = got or -1
        marks = d.get("marks")
        if isinstance(marks, dict):                  # мои письма у близких: доставлено / прочитано до номера
            mk = {str(k): [_int(v[0]), _int(v[1])] for k, v in marks.items() if isinstance(v, list) and len(v) == 2}
            if mk != self.st.get("marks"):
                with self._lock:
                    self.st["marks"] = mk
                    self._save()
                got = got or -1                      # сообщений нет, а отметки сменились — студии перерисовать
        if got:
            self.host.emit("close", state=self.state())
        return max(got, 0)

    def _take(self, it, priv, refreshed):
        """Одно входящее из ящика. -> (1, если новое сообщение — для счёта, обновлён ли список устройств)."""
        if it.get("kind") == "ring":                    # признак звонка — для телефона в фоне; сам звонок — в «sig»
            return 0, refreshed
        if it.get("kind") == "gup":                     # группы изменились (создали, позвали, переименовали) — список сразу (30.10)
            if not refreshed:
                try:
                    self.hello()
                except CloseError:
                    pass
            return 0, True
        if it.get("kind") in ("workin", "workx"):        # «Работа»: сотрудник вошёл по коду / связь кончилась (знак сервера)
            try:
                self.work_peers()
            except CloseError:
                pass
            team = getattr(self.host, "team", None)
            if team is not None and hasattr(team, "app_event"):
                try:
                    team.app_event(it["kind"], it.get("peer", ""), it.get("env") or {}, it.get("name") or "")
                except Exception:  # noqa: BLE001
                    log.exception("работа: знак не применился")
            return 0, True
        if it.get("kind") == "work" and not self._work_peer(it.get("peer", "")) and not it.get("out"):
            try:
                self.work_peers()                       # новый сотрудник — его устройства ещё не знаем
            except CloseError:
                pass
        env, peer = it.get("env") or {}, it.get("peer", "")
        gid = str(env.get("g") or "") if it.get("kind") == "grp" else ""

        def pub_of():
            if gid and not it.get("out"):                # участник группы — не обязательно близкий: ключ из группы
                m = next((x for x in (self.group_of(gid) or {}).get("members") or [] if x.get("pid") == peer), None)
                d = next((x for x in (m or {}).get("devs") or [] if x.get("dev") == env.get("fd")), None)
                if d:
                    return CC.b64d(d["pub"])
            return self._pub_of(peer, env.get("fd", ""), it.get("out"))
        pub = pub_of()
        if pub is None and not refreshed:
            refreshed = True
            try:
                self.hello()
            except CloseError:
                pass
            pub = pub_of()
        if pub is None:
            log.info("близкие: неизвестное устройство %s — пропускаю", env.get("fd"))
            return 0, refreshed
        try:
            body = CC.decrypt_from(env, priv, self.st["dev"], pub)
        except CC.CloseCryptoError as e:
            log.info("близкие: не открылось (%s)", e)
            # ключ этого компьютера недавно сменился (_key_reset) — это сообщение шло на прежний: сказать, от кого (poll)
            if time.time() - float(self.st.get("key_reset_at") or 0) < 7 * 86400 and not it.get("out") and it.get("kind") in ("msg", "grp", None):
                self._lost = getattr(self, "_lost", []) + [it.get("name") or self._name_of(peer)]
            return 0, refreshed
        if not isinstance(body, dict):
            return 0, refreshed
        if it.get("kind") == "sig":
            self._sig(peer, it.get("name", ""), body)
            return 0, refreshed
        if it.get("kind") == "geo":                     # место близкого для радара «Рядом» (телефон, app.js radPush)
            if not it.get("out"):
                self._geo(peer, body.get("g"))
            return 0, refreshed
        if it.get("kind") == "own":                     # от своего же устройства (ключ шифрования — из моих устройств)
            if it.get("out") and env.get("fd") != self.st["dev"]:
                if isinstance(body.get("natt"), dict):  # фото и файлы заметки с телефона — к той же заметке здесь
                    self._natt_add(body["natt"])
                if isinstance(body.get("mygeo"), dict):  # где мой телефон — центр радара на компьютере
                    self._geo("", body["mygeo"], mine=True)
                try:
                    getattr(self.host, "own_apply", lambda b: None)(body)
                    snap = body.get("want") and getattr(self.host, "own_snapshot", lambda: None)()
                    if snap:                            # другое моё устройство просит — отдаём, что есть
                        threading.Thread(target=self._own_quiet, args=(snap,), daemon=True).start()
                except Exception:  # noqa: BLE001
                    log.exception("свои устройства: не применилось")
            return 0, refreshed
        if it.get("kind") == "work":                    # «Работа»: поручения и ответы (team.py — app_incoming)
            team = getattr(self.host, "team", None)
            if team is not None and hasattr(team, "app_incoming") and not it.get("out"):
                try:
                    team.app_incoming(peer, body, it.get("name") or "")
                except Exception:  # noqa: BLE001
                    log.exception("работа: не применилось")
            return 0, refreshed
        if it.get("kind") == "fam":                     # семейный бюджет (family.py): траты, общие платежи, лимит
            fam = getattr(self.host, "family", None)
            if fam is not None:
                try:
                    fam.incoming(peer, it.get("name") or "", body, out=bool(it.get("out")))
                except Exception:  # noqa: BLE001
                    log.exception("семья: не применилось")
            return 0, refreshed
        if it.get("kind") == "grp":                     # «Группы своих»: в историю группы, с именем написавшего
            if gid and not self.group_of(gid) and not refreshed:   # письмо пришло раньше, чем мы узнали о группе (30.10)
                refreshed = True
                try:
                    self.hello()
                except CloseError:
                    pass
            return self._take_group(it, gid, body), refreshed
        if body.get("re"):                              # реакция на сообщение — значком на нём, а не новым сообщением
            if self._react(peer, str(body["re"]), "me" if it.get("out") else "them", str(body.get("e") or "")[:8]) and not it.get("out"):
                self.host.emit("close_react", pid=peer, mid=str(body["re"]), e=str(body.get("e") or "")[:8], name=it.get("name") or "")
            return 0, refreshed
        item = {"mid": body.get("mid") or str(it.get("id")), "ts": _int(body.get("ts")) or _int(it.get("ts")) * 1000, "out": bool(it.get("out")),
                "t": str(body.get("t") or "")[:20000], "f": [x for x in body.get("f") or [] if isinstance(x, dict)][:10],
                "sid": _int(it.get("rid")) if it.get("out") else _int(it.get("id"))}   # номер письма в ящике получателя
        if body.get("wave"):
            item["wave"] = 1
        if not self._add(peer, item) or item["out"]:
            return 0, refreshed
        if body.get("wave"):                            # 👋 с радара — для студии: волны от кружка близкого
            self.host.emit("close_wave", pid=peer, name=it.get("name") or "")
        name = it.get("name") or "близкого"
        with self._lock:
            self.st["unread"][peer] = int(self.st["unread"].get(peer, 0)) + 1
            self._save()
        self.host.emit("close_msg", pid=peer, name=name, text=item["t"], files=[x.get("name") for x in item["f"]])
        if item["f"]:
            threading.Thread(target=self._fetch_files, args=(peer, name, item), daemon=True).start()
        self._heard(peer, name, item)
        return 1, refreshed

    def _take_group(self, it, gid, body):
        if not gid:
            return 0
        g = self.group_of(gid) or {}
        if body.get("re"):                              # реакция в группе — значком у сообщения: rx[pid] (или «me»)
            who = "me" if it.get("out") else it.get("peer", "")
            if self._react(gid, str(body["re"]), who, str(body.get("e") or "")[:8]) and not it.get("out"):
                self.host.emit("close_react", pid=gid, mid=str(body["re"]), e=str(body.get("e") or "")[:8], name=it.get("name") or "")
            return 0
        item = {"mid": body.get("mid") or str(it.get("id")), "ts": _int(body.get("ts")) or _int(it.get("ts")) * 1000, "out": bool(it.get("out")),
                "t": str(body.get("t") or "")[:20000], "f": [x for x in body.get("f") or [] if isinstance(x, dict)][:10],
                "from": it.get("peer", ""), "who": str(it.get("name") or body.get("name") or "")[:40], "sid": _int(it.get("id"))}
        rem = body.get("rem") if isinstance(body.get("rem"), dict) else None
        if rem and not item["out"] and not any(x.get("mid") == item["mid"] for x in self.st["hist"].get(gid) or []):
            item["rem"] = {"at": _int(rem.get("at")), "rid": self._remind(g, rem, item["who"])}   # «Лира в группе»: напомнит и здесь
        if not self._add(gid, item) or item["out"]:
            return 0
        name = f"{(item['who'] or 'Кто-то').split()[0]} в «{g.get('name') or 'группе'}»"
        with self._lock:
            self.st["unread"][gid] = int(self.st["unread"].get(gid, 0)) + 1
            self._save()
        self.host.emit("close_msg", pid=gid, name=name, text=item["t"], files=[x.get("name") for x in item["f"]])
        if item["f"]:
            threading.Thread(target=self._fetch_files, args=(gid, g.get("name") or "Группа", item), daemon=True).start()
        self._heard(gid, name, item)
        return 1

    def _pub_of(self, peer, dev, out):
        who = self.st.get("me") if out else (next((p for p in self.st["people"] if p["pid"] == peer), None) or self._work_peer(peer))
        for d in (who or {}).get("devs") or []:
            if d.get("dev") == dev:
                return CC.b64d(d["pub"])
        if out and dev == self.st["dev"]:
            return CC.b64d(self._keys()[1])
        return None

    FRESH_MS = 15 * 60 * 1000      # сообщение свежее — читаем вслух; старше (компьютер был выключен) — не пересказываем

    def _heard(self, pid, name, item):
        """Новое входящее — сказать о нём после разбора всего ящика (_tell_batch): пачкой пришедшее — одной фразой."""
        b = getattr(self, "_batch", None)
        if b is None:
            self._tell(name, item)
        else:
            b.append((pid, name, item))

    def _tell_batch(self):
        """Владелец 01.12, 21:01: «мне написали в Близкие, и оно начало пересказывать написанное» — компьютер включили
        вечером, из ящика пришли 12 сообщений Арса за утро (уже прочитанных и отвеченных на телефоне), и Лира читала их
        вслух одно за другим, а между ними слушала — и приняла хвост собственного пересказа за вопрос. Теперь:
        отвеченные с другого устройства (после них в переписке есть ваш ответ) — прочитаны: не вслух и не в «новых»;
        свежие (до 15 минут) — вслух, как раньше, если их одно-два; пачка или старые — одной фразой: от кого и сколько."""
        batch, self._batch = getattr(self, "_batch", None) or [], None
        if not batch:
            return
        now = time.time() * 1000
        by = {}
        for pid, name, item in batch:
            by.setdefault(pid, (name, []))[1].append(item)
        for pid, (name, items) in by.items():
            hist = self.st["hist"].get(pid) or []
            last_out = max((_int(x.get("ts")) for x in hist if x.get("out")), default=0)
            new = [x for x in items if _int(x.get("ts")) > last_out]
            if len(new) < len(items):                   # на часть уже ответили с телефона — они прочитаны
                with self._lock:
                    unread = sum(1 for x in hist if not x.get("out") and _int(x.get("ts")) > last_out)
                    self.st["unread"][pid] = min(int(self.st["unread"].get(pid, 0)), unread)
                    if not self.st["unread"][pid]:
                        self.st["unread"].pop(pid, None)
                    self._save()
                self.host.emit("close", state=self.state())
            if not new:
                continue
            fresh = [x for x in new if now - _int(x.get("ts")) < self.FRESH_MS]
            if len(new) <= 2 and len(fresh) == len(new):
                for x in new:
                    self._tell(name, x)
                continue
            n = len(new)
            word = "сообщение" if n % 10 == 1 and n % 100 != 11 else "сообщения" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "сообщений"
            text = f"{name}: {n} {word}" + ("" if fresh else ", пока вас не было") + " — в «Близких»."
            try:
                self.host.push(f"💌 {name}", f"{n} {word}", telegram=False)
            except TypeError:
                self.host.push(f"💌 {name}", f"{n} {word}")
            if self.host.s.get("close", "speak") is not False:
                self.host.announce(text)

    def _tell(self, name, item):
        """Вслух и в окна: «Сообщение от Михаила: …» (если не выключено в студии)."""
        files = item.get("f") or []
        what = item["t"] or ""
        if files:
            what = (what + " " if what else "") + ("Файл «" + files[0].get("name", "") + "»." if len(files) == 1 else f"Файлов: {len(files)}.")
        text = f"{name} пишет: {what}".strip()              # без склонения имени: «Анна пишет: …»
        if item.get("wave"):                            # 👋 с радара «Рядом» на телефоне — «Анна машет вам»
            what, text = "машет вам 👋", f"{name} машет вам!"
        try:
            self.host.push(f"💌 {name}", what or "сообщение", telegram=False)
        except TypeError:
            self.host.push(f"💌 {name}", what or "сообщение")
        if self.host.s.get("close", "speak") is not False:
            self.host.announce(text[:600])

    def _fetch_files(self, pid, name, item):
        """Скачать и расшифровать файлы в папку ассистента «Близкие/<имя>»."""
        base = (Path(self.host.workspace.root) / "Близкие").resolve()
        root = base / safe_name(name)
        if root.resolve().parent != base:                   # имя придумал собеседник — из «Близких» не выходим
            root = base / "без имени"
        for f in item.get("f") or []:
            try:
                r = self._req("GET", "/close/file", params={"id": f["id"]}, timeout=120)
                data = CC.unseal(CC.b64d(f["key"]), r.content)
                root.mkdir(parents=True, exist_ok=True)
                safe = _with_ext(safe_name(f.get("name"), "файл"), data, f.get("type"))   # картинка без «.png» — с ним (30.10)
                out = root / safe
                n = 1
                while out.exists() and hashlib.sha1(out.read_bytes()).hexdigest() != hashlib.sha1(data).hexdigest():
                    out = root / f"{Path(safe).stem} ({n}){Path(safe).suffix}"
                    n += 1
                out.write_bytes(data)
                f["path"] = str(out)
            except (CloseError, CC.CloseCryptoError, OSError, KeyError) as e:
                f["error"] = str(e)
                log.info("близкие: файл %s не скачался: %s", f.get("name"), e)
        with self._lock:
            for x in self.st["hist"].get(pid) or []:
                if x.get("mid") == item["mid"]:
                    x["f"] = item["f"]
            self._save()
        self.host.emit("close", state=self.state())
        self.host.emit("close_files", pid=pid, mid=item["mid"])      # студия: перечитать переписку — фото сразу видно (30.10)

    # ---------- фон ----------
    def _team_on(self):
        try:
            return bool(getattr(self.host, "_team_on", lambda: False)())
        except Exception:  # noqa: BLE001
            return False

    def active(self):
        w = self.st.get("work") or {}
        return bool(self.st["people"] or w.get("staff") or w.get("bosses") or time.time() < _int(self.st.get("work_wait"))
                    or time.time() < float(getattr(self.host, "_brains_until", 0) or 0)      # ждём мозги со своего устройства
                    or self._team_on()                                                       # «Поручения»: команды с телефона руководителя
                    or (self.st.get("invite") and time.time() < _int(self.st["invite"].get("expires"))))

    # ---------- «Работа»: руководитель — сотрудник (режим «Сотрудник», 0.55) ----------
    # Не «Близкие»: своя связь на сервере (work_links), свои конверты kind «work» — их разбирает «Поручения» (team.py,
    # host.team.app_*). Знаки «workin» (сотрудник вошёл по коду) и «workx» (связь кончилась) — без содержимого.

    def work_peers(self):
        d = self._req("GET", "/work/peers").json()
        with self._lock:
            self.st["work"] = {"staff": d.get("staff") or [], "bosses": d.get("bosses") or []}
            self._save()
        return self.st["work"]

    def work_invite(self, mid, team="", who="", boss="", renew=False, seat=False):
        """Код и ссылка для сотрудника mid (печать Dewiar — та же ссылка). seat — руководитель компании: тем же входом
        сотрудник получит и место в ней (одно приглашение, 18.11). -> {token, link, app, expires}."""
        self._keys()
        if not self.st.get("me") or time.time() - float(self.st.get("hello_at") or 0) > 600:
            self.hello()                                 # ключ этого устройства — на сервере до того, как сотрудник войдёт
        d = self._req("POST", "/work/invite", {"mid": mid, "team": team, "who": who, "boss": boss, "renew": bool(renew),
                                                 **({"seat": True} if seat else {})}).json()
        with self._lock:
            self.st["work_wait"] = max(_int(self.st.get("work_wait")), _int(d.get("expires")))   # ждём входа — опрос чаще
            self._save()
        self.soon.set()
        return d

    def work_leave(self, mid="", pid=""):
        d = self._req("POST", "/work/leave", {"mid": mid} if mid else {"pid": pid}).json()
        with self._lock:
            self.st["work"] = {"staff": d.get("staff") or [], "bosses": d.get("bosses") or []}
            self._save()
        return True

    def _work_peer(self, pid):
        w = self.st.get("work") or {}
        return next((x for x in (w.get("staff") or []) + (w.get("bosses") or []) if x.get("pid") == pid), None)

    def work_send(self, pid, body):
        """Конверт «work» руководителю или сотруднику pid (шифруется для его устройств и моих)."""
        priv, _ = self._keys()
        p = self._work_peer(pid)
        if not p or not p.get("devs"):
            self.work_peers()
            p = self._work_peer(pid)
        if not p:
            raise CloseError("связь по работе кончилась")
        if not p.get("devs"):
            raise CloseError("сотрудник ещё не открывал Dewiar после входа — поручение дойдёт позже")
        if not self.st.get("me") or time.time() - float(self.st.get("hello_at") or 0) > 600:
            self.hello()
        body = dict(body, ts=int(time.time() * 1000), mid=uuid.uuid4().hex[:16])
        env = CC.encrypt_for(body, priv, self.st["dev"], self._targets(p))
        return self._req("POST", "/close/send", {"to": pid, "env": env, "kind": "work"}).json()

    def work_file(self, fid, key):
        """Фото к «Сделано» от сотрудника: скачать и открыть. -> байты."""
        r = self._req("GET", "/close/file", params={"id": fid})
        return CC.unseal(CC.b64d(key), r.content)

    def loop(self, stopping):
        time.sleep(8)
        while not stopping.is_set():
            try:
                import egress
                token = self.host.credentials()[0]
                if egress.local_only():                      # стоп-кран: «Близкие» на паузе
                    self.error = "на паузе: включён режим «Ничего не уходит в интернет»"
                    token = ""
                if token:
                    # раз в час: новые близкие и «зовут в Близкие»; и сразу при запуске (№843: телефон по «Взять мозги» не
                    # находил компьютер, пока тот не представился — «запустите Dewiar на нём» теперь действительно помогает)
                    if time.time() - float(self.st.get("hello_at") or 0) > 3600 or not getattr(self, "_hello_boot", False):
                        self._hello_boot = True                  # одна попытка при запуске; не вышло — как раньше, раз в час
                        self.hello()
                    self.poll()
                    self.error = ""
                    self._fail_n = 0
            except CloseError as e:
                # 30.10 (владелец: «сейчас вообще пишет, что нет связи», хотя сообщения ходят): один сорвавшийся опрос —
                # не «нет связи»: через 3 с ещё раз, и только второй подряд сбой показываем человеку
                self._fail_n = getattr(self, "_fail_n", 0) + 1
                if self._fail_n >= 2 or "нет связи" not in str(e):
                    self.error = str(e)
                log.info("Близкие: %s (подряд %s)", e, self._fail_n)
            except ValueError as e:      # ответ сайта оборвался или пришла страница ошибки вместо JSON — повторим (пакет 23.10, №209)
                log.info("Близкие: сайт ответил не так, как ждали (%s) — повторю", e)
            except Exception as e:  # noqa: BLE001
                from crypt import CryptError
                if isinstance(e, CryptError):            # ключ не открылся и новый не завёлся (диск, права) — понятно и без лавины
                    self.error = "не открылся ключ шифрования этого компьютера — переписка на паузе; перезапустите Dewiar"
                    self._fail_n = 0
                    if time.time() - getattr(self, "_crypt_logged", 0) > 3600:
                        self._crypt_logged = time.time()
                        log.warning("Близкие: %s (%s)", self.error, e)
                    self.soon.wait(600)
                    continue
                log.exception("Близкие")
            try:
                wait = 1 if self._fast() else 3 if getattr(self, "_fail_n", 0) == 1 else 6 if self.active() else 600
            except Exception:  # noqa: BLE001 — поток опроса не должен умирать
                log.exception("Близкие: пауза")
                wait = 60
            self.soon.wait(wait)
            self.soon.clear()

    # ---------- звонки (страница ui/call.html в браузере, assets/call.js — WebRTC) ----------
    CALL_CMDS = ("call_info", "call_sig", "call_ice", "call_fast", "call_done")

    def _fast(self):
        """Идёт звонок — опрос раз в секунду (сигналы WebRTC не должны ждать)."""
        now = time.time()
        for cid, c in list(self.calls.items()):
            if now - c["at"] > 4 * 3600:
                self.calls.pop(cid, None)
        return any(self._live(c, now) for c in list(self.calls.values()))

    @staticmethod
    def _live(c, now):
        """Звонок идёт: страница звонка жива (напоминает о себе раз в 20 с; закрыли вкладку — через 90 с уже нет)."""
        return bool(c.get("fast")) and not c.get("ended") and now - c.get("seen", c["at"]) < 90 and now - c["at"] < 4 * 3600

    def _open_call(self, c):
        import callpage
        token = "c-" + uuid.uuid4().hex
        self.host.bridge.allow(token, self.CALL_CMDS)
        url = f"{callpage.base()}/call.html?call={c['call']}&token={token}&port={self.host.bridge.port}"
        from tools import launch
        launch(["xdg-open", url])
        return url

    def call(self, who, video=False):
        """Позвонить близкому: открыть страницу звонка в браузере (она сама звонит). -> {call, name}."""
        p = self.person(who)
        if not p.get("devs"):
            raise CloseError(f"У {p['name']} Dewiar ещё не открывался — позвонить пока нельзя.")
        cid = uuid.uuid4().hex[:12]
        c = self.calls[cid] = {"call": cid, "role": "caller", "pid": p["pid"], "name": p["name"], "video": bool(video), "offer": "", "at": time.time(), "fast": True}
        self.soon.set()
        try:                                            # открытый признак «звонят»: у близкого с закрытым приложением
            self._req("POST", "/close/send", {"to": p["pid"], "kind": "ring", "env": {"v": 0, "video": bool(video)}})   # зазвонит телефон
        except CloseError:
            pass
        self._open_call(c)
        return {"call": cid, "name": p["name"]}

    def _sig(self, peer, name, body):
        s = (body or {}).get("s") or {}
        if s.get("type") == "ring":
            if time.time() * 1000 - _int(s.get("ts")) > 60000 or s.get("call") in self.calls:
                return
            if not re.fullmatch(r"[0-9a-z]{6,32}", str(s.get("call") or "")):           # id звонка уходит в адрес страницы
                return
            if any(self._live(c, time.time()) for c in list(self.calls.values())):
                try:                                   # уже идёт звонок — «занято»
                    self.send(peer, kind="sig", payload={"s": {"type": "busy", "call": s.get("call")}})
                except CloseError:
                    pass
                return
            p = next((x for x in self.st["people"] if x["pid"] == peer), None)
            if not p:
                return
            c = self.calls[s["call"]] = {"call": s["call"], "role": "callee", "pid": peer, "name": p["name"], "video": bool(s.get("video")),
                                         "offer": s.get("sdp") or "", "at": time.time(), "fast": True}
            log.info("📞 Звонит %s", p["name"])
            self.soon.set()
            self._open_call(c)
            try:
                self.host.push(f"📞 {p['name']}", "видеозвонок" if c["video"] else "звонит", telegram=False)
            except TypeError:
                self.host.push(f"📞 {p['name']}", "звонит")
            self.host.emit("close_ring", pid=peer, name=p["name"], video=c["video"])
            if self.host.s.get("close", "speak") is not False:     # окно звонка в браузере может не сыграть звонок само
                self.host.announce(f"{p['name']} звонит{' по видео' if c['video'] else ''}. Окно звонка открыто.")
            return
        self.host.emit("close_sig", peer=peer, name=name, sig=body)

    def call_cmd(self, cmd, a):
        """Команды страницы звонка (временный токен — только они)."""
        c = self.calls.get(a.get("call", ""))
        if cmd == "call_ice":
            return self._req("GET", "/close/ice").json().get("iceServers") or []
        if not c:
            raise CloseError("звонок уже закончился")
        c["seen"] = time.time()                              # страница звонка жива
        if cmd == "call_info":
            return {"call": c["call"], "role": c["role"], "video": c["video"], "offer": c["offer"],
                    "peer": {"pid": c["pid"], "name": c["name"], "color": _color_of(c["pid"])}}
        if cmd == "call_sig":
            self.send(c["pid"], kind="sig", payload={"s": dict(a.get("s") or {}, call=c["call"])})
            return {"ok": True}
        if cmd == "call_fast":
            c["fast"] = bool(a.get("on"))
            self.soon.set()
            return {"ok": True}
        if cmd == "call_done":
            c["ended"], c["fast"] = True, False
            secs = int(a.get("secs") or 0)
            t = f"📞 Звонок · {secs // 60:02d}:{secs % 60:02d}" if secs else "📞 " + (a.get("reason") or "Звонок")
            self._add(c["pid"], {"mid": "call" + c["call"] + c["role"], "ts": int(time.time() * 1000), "out": c["role"] == "caller", "t": t, "call": True})
            self.host.emit("call_end", call=c["call"])
            return {"ok": True}
        raise CloseError("неизвестная команда звонка")

    # ---------- для помощницы ----------
    def prompt(self, lean=False):
        """Кому можно написать через Dewiar — в подсказку. lean (вычитание, 1.1.83: крупное «Близкие» включено) — только имена:
        как писать, читать и звонить, формы имени, группы — в описании самого действия (data/skills.json)."""
        with self._lock:
            names = [p["name"] for p in self.st["people"]]
        if not names:
            return ""
        if lean:
            return ("\n\nБЛИЗКИЕ (через Dewiar — действием close): " + ", ".join(names)
                    + ". Им — всегда через Dewiar, в первую очередь; другим людям — как обычно, мессенджерами.")
        return ("\n\nБЛИЗКИЕ (переписка с их помощниками Dewiar, сообщения шифруются): " + ", ".join(names)
                + ". «Напиши/передай/скажи Андрею…» кому-то из них — инструмент close_send (дойдёт в его Dewiar, он услышит вслух); "
                  "«что мне писали», «что ответила мама» — close_read; «позвони маме» — close_call (откроется окно звонка; «по видео» — video true). Имя может быть в любой форме "
                  "(«Люде» = Людмила, «Исаевой Людмиле» = Людмила Исаева) — люди из этого списка ВСЕГДА через Dewiar, в первую очередь. "
                  "Другим людям (не из этого списка) — как обычно, мессенджерами.")

    def recent(self, who="", n=8):
        with self._lock:
            people = list(self.st["people"])
        g = who and (self.group_of(who) or (None if match_name(who, people) else self.group_match(who)))
        if g:                                           # «что ответили в группе Семья?» — «кто что берёт?» Лира собирает ответы
            n = max(n, 20)
            lines = [f"{time.strftime('%d.%m %H:%M', time.localtime(m.get('ts', 0) / 1000))} {'вы' if m.get('out') else (m.get('who') or 'кто-то')}: "
                     f"{m.get('t') or ''}" + (f" [файлы: {', '.join(x.get('name', '') for x in m.get('f') or [])}]" if m.get("f") else "")
                     for m in (self.st["hist"].get(g["gid"]) or [])[-n:]]
            with self._lock:
                self.st["unread"].pop(g["gid"], None)
                self._save()
            return (f"Группа «{g['name']}» (участники: {', '.join(m.get('name', '') for m in g.get('members') or [])}):\n" + "\n".join(lines)) if lines \
                else f"В группе «{g['name']}» сообщений пока нет."
        ps = [self.person(who)] if who else people
        out = []
        for p in ps:
            for m in (self.st["hist"].get(p["pid"]) or [])[-n:]:
                out.append((m.get("ts", 0), f"{time.strftime('%d.%m %H:%M', time.localtime(m.get('ts', 0) / 1000))} "
                                            f"{'вы → ' + p['name'] if m.get('out') else p['name']}: {m.get('t') or ''}"
                                            + (f" [файлы: {', '.join(x.get('name', '') for x in m.get('f') or [])}]" if m.get("f") else "")
                                            + _rx_text(m.get("rx"), p["name"]) + _mark_text(m, (self.st.get("marks") or {}).get(p["pid"]))))
            self.st["unread"].pop(p["pid"], None)
            self._mark_read(p["pid"])
        self._save()
        out.sort()
        return "\n".join(x for _, x in out[-n * 2:]) or "Сообщений пока нет."
