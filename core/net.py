"""Сеть Dewiar: прокси только для серверов Dewiar (dewiar.pro, его поддомены и свой сайт из аккаунта/облака/обновлений).
Бывает, что провайдер блокирует dewiar.pro — тогда вход, облако, Знания, речь на сервере, обновления и модели идут
через прокси, а всё остальное (свой сервер моделей, радио, поиск) — напрямую. У Telegram свой прокси (telegram.py).

Как: httpx для каждого запроса выбирает «транспорт» по адресу (mounts). install() (из main.py) подменяет
httpx.Client.__init__ и добавляет каждому клиенту транспорт через прокси для адресов Dewiar — так это работает во всех
модулях сразу, включая httpx.get/post/stream (они создают Client внутри). httpx.AsyncClient не затронут.
Настройки берутся при создании клиента из bind(provider) — смена прокси действует со следующего запроса.
check() — проверка связи для студии: напрямую и через прокси.

Дома — напрямую (set_lan): сайт Dewiar стоит дома, а снаружи к нему ходят по имени через прокси или VPN; дома так медленно
(ответ модели — минута вместо секунд), а то и вовсе не открывается. Сайт сообщает внутренний адрес своей папки
(cloud.php ?p=/lan: http://192.168.x.x:порт/dwrapp/ и метку). Запросы к той же папке по имени (https://dewiar.pro/dwrapp/…)
идут на внутренний адрес, если он отвечает и это именно наш сайт (подпись метки на случайное число — чужой сервер с тем же
адресом в другой сети ответить так не сможет). Не отвечает — как обычно (прокси или напрямую); проверка — не чаще раза в
LAN_OK_SEC, неудача — снова не раньше чем через LAN_BAD_SEC."""
import logging
import os
import re
import threading
import time
from urllib.parse import parse_qs, quote, urlparse

import httpx

log = logging.getLogger("dewiar.net")

BASE_HOSTS = ("dewiar.pro",)
RETRIES = 3                            # прокси нередко пускает «не с первого раза» — сколько раз повторить
BACKOFF = (0.4, 1.2, 2.5)              # паузы между повторами, секунды
DIRECT_SEC = 900                       # прокси подвёл, а напрямую работает — столько секунд ходим напрямую
RESERVE_SEC = 900                      # напрямую dewiar.pro не открылся, а запасным путём — да: столько секунд сразу запасным
_state = {"proxy": "", "hosts": BASE_HOSTS, "provider": None, "reserve": ""}
_reserve_bad = {}                      # хост -> до какого времени напрямую не пробуем (запасной путь, _DirectFirst)
on_reserve = None                      # engine: «перешёл на запасной путь» — сказать человеку один раз
on_proxy_auth = None                   # engine: прокси ответил 407 — логин прокси Dewiar устарел, взять свежий (12.11)
_direct_ok = {}                        # адрес -> до какого времени ходить к нему напрямую
_tl = threading.local()                # _tl.off = True — клиенты этого потока без прокси (на время check())
_orig_init = httpx.Client.__init__
_installed = False
LAN_OK_SEC, LAN_BAD_SEC, LAN_TIMEOUT = 300, 180, 1.5
_lan = {"public": "", "base": "", "id": "", "ok_until": 0.0, "bad_until": 0.0, "lock": threading.Lock()}
# Запасной вход через SSH (sshlink.py, только у владельца сервера): та же папка сайта через туннель на этом компьютере
# (http://127.0.0.1:порт/dwrapp/) — когда домен не отвечает. Проверка — той же подписью метки, что и «дома».
_ssh = {"public": "", "base": "", "id": "", "ok_until": 0.0, "bad_until": 0.0, "lock": threading.Lock()}
on_lan_ok = None                       # engine: «сайт ответил напрямую» — запомнить, что этот компьютер бывает рядом с сервером
# 21.11 (пакет: сайт отдаёт первое слово модели за 1,2 с, а у людей первый байт — через 5,6 с): адрес сайта в домашней сети
# сайт сообщает ВСЕМ, у кого есть ключ, — и каждый компьютер раз в 3 минуты проверял 192.168.x.x прямо на пути запроса
# (соединение до 1,5 с, а чужой сервер по тому же адресу — до 4 с чтения). Голос после паузы платил эти секунды каждый раз.
# Теперь на пути запроса проверяют только компьютеры, которые уже бывали дома у сервера (lan_seen); остальные — в фоне,
# только из той же подсети, а не вышло — следующая попытка через LAN_FAR_SEC.
lan_seen = False
LAN_FAR_SEC = 6 * 3600
_lan_bg = {"busy": False}


def set_lan(public="", base="", lid=""):
    """Папка сайта по имени (https://dewiar.pro/dwrapp/) и она же в домашней сети (http://192.168.1.46:9099/dwrapp/) с меткой
    сайта; пусто — выключить. Новый адрес проверяется заново при первом запросе."""
    public, base = (public or "").strip(), (base or "").strip()
    if public and not public.endswith("/"):
        public += "/"
    if base and not base.endswith("/"):
        base += "/"
    if (public, base, lid or "") != (_lan["public"], _lan["base"], _lan["id"]):
        _lan.update(public=public if base and lid else "", base=base if public and lid else "", id=lid or "", ok_until=0.0, bad_until=0.0)
        if _lan["base"]:
            log.info("Дома — напрямую: %s → %s (если отвечает)", public, base)


def set_ssh(public="", base="", lid=""):
    """Туннель SSH поднят — папка сайта по имени и её адрес через туннель; пусто — туннеля нет."""
    public, base = (public or "").strip(), (base or "").strip()
    public += "" if not public or public.endswith("/") else "/"
    base += "" if not base or base.endswith("/") else "/"
    ok = bool(public and base and lid)
    if (public, base, lid or "") != (_ssh["public"], _ssh["base"], _ssh["id"]):
        _ssh.update(public=public if ok else "", base=base if ok else "", id=lid if ok else "", ok_until=0.0, bad_until=0.0)
        log.info("Запасной вход через SSH: %s", f"{public} → {base}" if ok else "выключен")


def ssh_status():
    return {"base": _ssh["base"], "ok": bool(_ssh["base"]) and time.time() < _ssh["ok_until"]}


def lan_status():
    """Для студии и проверок: {"base", "ok"} — ok: последняя проверка прошла (дома, ходим напрямую)."""
    return {"base": _lan["base"], "ok": bool(_lan["base"]) and time.time() < _lan["ok_until"]}


def home_of(url):
    """Тот же адрес сайта в домашней сети — для тех, кто ходит к сайту мимо httpx ядра (плагины — отдельные процессы,
    core/sitecall.py). №1377 (07.12): ядро дома ходило к сайту напрямую (192.168.1.46:9099), а «Фото» — по имени
    dewiar.pro, и роутер отказывал («Connection refused»: петли через внешний адрес у него нет).
    -> {"url": адрес дома, "base": папка сайта дома, "id": метка для проверки «это наш сайт», "first": дома сейчас} или None."""
    url = str(url or "")
    st = _lan
    if not (st["public"] and st["base"] and st["id"] and url.startswith(st["public"])):
        return None
    return {"url": st["base"] + url[len(st["public"]):], "base": st["base"], "id": st["id"],
            "first": bool(time.time() < st["ok_until"])}


def _lan_ok(st=None):
    """Отвечает ли внутренний адрес (или туннель SSH — st=_ssh) и наш ли это сайт. Кэш: да — LAN_OK_SEC, нет — LAN_BAD_SEC."""
    st = _lan if st is None else st
    if not st["base"]:
        return False
    now = time.time()
    if now < st["ok_until"]:
        return True
    if now < st["bad_until"]:
        return False
    with st["lock"]:
        if time.time() < st["ok_until"]:
            return True
        if time.time() < st["bad_until"]:
            return False
        import hashlib
        import hmac
        import secrets
        n = secrets.token_hex(16)
        ok = False
        try:
            with httpx.HTTPTransport(retries=0) as t:
                r = t.handle_request(httpx.Request("GET", st["base"] + f"cloud.php?p=/lan&n={n}",
                                                   extensions={"timeout": {"connect": LAN_TIMEOUT, "read": 4 if st is _lan else 12, "write": 4, "pool": 4}}))
                r.read()
            want = hmac.new(st["id"].encode(), n.encode(), hashlib.sha256).hexdigest()
            ok = r.status_code == 200 and hmac.compare_digest(str((r.json() or {}).get("h") or ""), want)
        except Exception:  # noqa: BLE001 — не дома, адрес не отвечает, ответил не наш сервер
            ok = False
        if ok:
            if st["ok_until"] == 0:
                log.info("%s (%s)", "Дома: сайт отвечает напрямую — хожу к нему без прокси" if st is _lan else
                         "Через SSH: сайт отвечает по туннелю — хожу к нему так, пока домен не вернётся", st["base"])
                if st is _lan and on_lan_ok:
                    try:
                        on_lan_ok()
                    except Exception:  # noqa: BLE001
                        pass
            st["ok_until"], st["bad_until"] = time.time() + LAN_OK_SEC, 0.0
        else:
            st["ok_until"], st["bad_until"] = 0.0, time.time() + (LAN_BAD_SEC if st is _lan else 20)
        return ok


def _same_net(base):
    """Этот компьютер в той же подсети (/24), что и домашний адрес сайта, — иначе дома у сервера мы точно не сейчас."""
    host = urlparse(base).hostname or ""
    ip = my_lan_ip()
    return bool(ip and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", host) and ip.rsplit(".", 1)[0] == host.rsplit(".", 1)[0])


def _lan_try(st):
    """Можно ли идти домой сейчас, не задерживая запрос. Бывал дома (lan_seen) или туннель SSH — проверка на месте, как
    раньше (дома по имени сайт может и не открыться). Не бывал — только по свежему «да»; иначе проверка в фоне."""
    if st is not _lan or lan_seen:
        return _lan_ok(st)
    now = time.time()
    if now < st["ok_until"]:
        return True
    if now >= st["bad_until"] and not _lan_bg["busy"]:
        if not _same_net(st["base"]):
            st["bad_until"] = now + LAN_FAR_SEC          # другая сеть — дома у сервера нас нет
            return False
        _lan_bg["busy"] = True

        def bg():
            try:
                if not _lan_ok(st):
                    st["bad_until"] = time.time() + LAN_FAR_SEC
            finally:
                _lan_bg["busy"] = False
        threading.Thread(target=bg, name="lan-probe", daemon=True).start()
    return False


class _LanFirst(httpx.BaseTransport):
    """Адреса папки сайта — сначала на внутренний адрес (дома), иначе — inner (прокси или напрямую)."""

    def __init__(self, inner, verify, cert):
        self.inner, self.verify, self.cert, self.t = inner, verify, cert, None

    def handle_request(self, request):
        url = str(request.url)
        st = next((x for x in (_lan, _ssh) if x["public"] and url.startswith(x["public"]) and _lan_try(x)), None)   # дома, иначе туннель
        if st is not None:
            pub = st["public"]
            new = st["base"] + url[len(pub):]
            nu = httpx.URL(new)
            headers = [(b"Host", nu.netloc)] + [(k, v) for k, v in request.headers.raw if k.lower() != b"host"]
            req = httpx.Request(request.method, nu, headers=headers, stream=request.stream, extensions=request.extensions)
            if self.t is None:
                self.t = httpx.HTTPTransport(verify=self.verify, cert=self.cert)
            try:
                return self.t.handle_request(req)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                st["ok_until"], st["bad_until"] = 0.0, time.time() + (LAN_BAD_SEC if st is _lan else 20)   # ушли из дома — как обычно
        try:
            return self.inner.handle_request(request)
        except httpx.ConnectError as e:
            # по имени сайт отказал сразу («Connection refused»), а домашний адрес у нас есть и его недавно сочли
            # недоступным (проверяли при сне или до подъёма сети) — проверить его сейчас же и пойти туда, если он наш
            st = _lan if (_lan["public"] and url.startswith(_lan["public"]) and time.time() >= _lan["ok_until"]) else None
            if st is None or "refused" not in str(e).lower():
                raise
            st["bad_until"] = 0.0
            if not _lan_ok(st):
                raise
            log.info("Дома: по имени сайт отказал, домашний адрес отвечает — иду туда")
            return self.handle_request(request)

    def close(self):
        for x in (self.t, self.inner):
            if x is not None:
                x.close()


def _private_host(host):
    """Этот компьютер или своя сеть: localhost, *.local/*.lan, имя без точки («homeassistant», «nas» — как «не использовать
    прокси для локальных адресов» в Windows), 127.*, 10.*, 192.168.*, 172.16–31.*, 169.254.*, ::1, fc00::/7."""
    import ipaddress
    h = (host or "").strip("[]").lower()
    if h in ("localhost",) or h.endswith((".local", ".lan", ".localdomain", ".home.arpa")):
        return True
    if h and "." not in h and ":" not in h:
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local


class _SysProxy(httpx.BaseTransport):
    """Прокси системы (Windows: «Параметры → Сеть → Прокси», переменные HTTP(S)_PROXY) — для интернета, а к своей модели
    на этом компьютере и в своей сети — напрямую (№358, 27.10: «пока включено прокси на компьютере, локальная модель не
    подключается»: httpx слал запрос к localhost:11434 на прокси, а у прокси свой localhost). Как «Не использовать
    прокси для локальных адресов» в Windows."""

    def __init__(self, env_mounts, verify, cert):
        from httpx._utils import URLPattern
        self.pats = sorted(((URLPattern(k), v) for k, v in env_mounts.items()), key=lambda kv: kv[0])   # как у httpx: точнее — раньше
        self.verify, self.cert, self.t, self.d = verify, cert, {}, None

    def _direct(self):
        if self.d is None:
            self.d = httpx.HTTPTransport(verify=self.verify, cert=self.cert, trust_env=False)
        return self.d

    def handle_request(self, request):
        host = request.url.host
        px = None
        if not _private_host(host):
            for pat, val in self.pats:
                if pat.matches(request.url):
                    px = val
                    break
        if not px:
            return self._direct().handle_request(request)
        if px not in self.t:
            self.t[px] = httpx.HTTPTransport(proxy=px, verify=self.verify, cert=self.cert, trust_env=False)
        return self.t[px].handle_request(request)

    def close(self):
        for x in list(self.t.values()) + [self.d]:
            if x is not None:
                x.close()


SOCKS4 = {"seen": ""}      # системный прокси SOCKS4 (Windows) — его показывает «Сеть» (net_cmd: sys_socks4)
SOCKS4_HINT = ("Прокси компьютера — SOCKS4 ({px}): Dewiar его не умеет и ходит через этот адрес как через SOCKS5 (программы VPN — "
               "v2rayN, Clash, Nekoray — обычно понимают оба). Если связи нет — в программе VPN включите SOCKS5 или HTTP-прокси "
               "или впишите прокси здесь: socks5://адрес:порт или http://адрес:порт.")


def _socks4_fix(env):
    """Сбой 04.11 (8 раз, 4 компьютера): «dewiar.sync: ValueError: Unknown scheme for proxy URL socks4://127.0.0.1:10808».
    Windows отдаёт прокси «socks=адрес:порт» (v2rayN, Clash) как socks4:// — httpx такого не знает и не создавал ни одного
    соединения: синхронизация, облако, обновления падали. Берём тот же адрес как SOCKS5 и запоминаем — «Сеть» скажет."""
    out = {}
    for k, v in (env or {}).items():
        if v and str(v).lower().startswith("socks4"):
            if not SOCKS4["seen"]:
                log.warning("🌐 Прокси компьютера — SOCKS4 (%s): httpx его не знает — иду через него как через SOCKS5", hide(v))
            SOCKS4["seen"] = str(v)
            v = "socks5" + str(v)[str(v).index(":"):]
        out[k] = v
    return out


def _env_proxies():
    """Прокси из окружения и системы, как их видит httpx: {шаблон: прокси | None (без прокси)}; SOCKS4 — как SOCKS5."""
    try:
        from httpx._utils import get_environment_proxies
        return _socks4_fix(get_environment_proxies())
    except Exception:  # noqa: BLE001
        return {}


class _Plain(httpx.BaseTransport):
    """Обычный путь (без прокси) — создаётся при первом запросе, как у httpx по умолчанию."""

    def __init__(self, verify, cert, trust_env):
        self.verify, self.cert, self.trust_env, self.t = verify, cert, trust_env, None

    def handle_request(self, request):
        if self.t is None:
            self.t = httpx.HTTPTransport(verify=self.verify, cert=self.cert, trust_env=self.trust_env)
        return self.t.handle_request(request)

    def close(self):
        if self.t is not None:
            self.t.close()


class NetError(Exception):
    pass


def normalize_proxy(text):
    """socks5://user:pass@host:1080, http://host:3128, host:port (HTTP), ссылка tg://socks?… или t.me/socks?… -> адрес прокси
    ("" — без прокси). socks:// понимается как socks5://. MTProto-прокси (tg://proxy?…secret=…) — только для приложения
    Telegram: программам он не подходит, на него — NetError с объяснением. Общий разбор и для Telegram (telegram.py)."""
    t = (text or "").strip()
    if not t:
        return ""
    low = t.lower()
    if low.startswith(("tg://socks", "https://t.me/socks", "http://t.me/socks", "t.me/socks")):
        q = parse_qs(urlparse(t if "://" in t else "https://" + t).query)
        host, port = (q.get("server") or [""])[0], (q.get("port") or ["1080"])[0]
        if not host:
            raise NetError("в ссылке нет адреса прокси (server=…)")
        user, pw = (q.get("user") or [""])[0], (q.get("pass") or [""])[0]
        cred = f"{quote(user, safe='')}:{quote(pw, safe='')}@" if user else ""
        return f"socks5://{cred}{host}:{port}"
    if low.startswith(("tg://proxy", "https://t.me/proxy", "http://t.me/proxy", "t.me/proxy")) or "secret=" in low:
        raise NetError("это MTProto-прокси — он работает только в приложении Telegram. Нужен SOCKS5- или "
                       "HTTP-прокси (socks5://адрес:порт) или VPN на компьютере")
    # №526 (04.11): продавцы прокси дают «адрес:порт:логин:пароль» — люди вписывают это и с http:// впереди, а получали
    # «нужен адрес и порт». Переводим в обычный вид scheme://логин:пароль@адрес:порт; «адрес:порт@логин:пароль» — тоже
    m = re.fullmatch(r"(?:(?P<s>[a-z0-9]+)://)?(?P<h>[^:/@\s]+):(?P<p>\d{1,5}):(?P<u>[^:@\s]+):(?P<w>\S+)", t, re.I) or \
        re.fullmatch(r"(?:(?P<s>[a-z0-9]+)://)?(?P<h>[^:/@\s]+):(?P<p>\d{1,5})@(?P<u>[^:@\s]+):(?P<w>\S*\D\S*)", t, re.I)
    if m:                                       # (во втором виде пароль не из одних цифр: «логин:1234@адрес:порт» — обычный)
        t = (f"{m.group('s') or 'http'}://{quote(m.group('u'), safe='')}:{quote(m.group('w'), safe='')}@"
             f"{m.group('h')}:{m.group('p')}")
    if "://" not in t:
        t = "http://" + t
    u = urlparse(t)
    if u.scheme.lower() in ("socks4", "socks4a"):
        raise NetError("socks4 не поддерживается — используйте socks5 или http (в программе VPN обычно есть оба): "
                       "socks5://адрес:порт или http://адрес:порт")
    if u.scheme.lower() not in ("http", "https", "socks5", "socks5h", "socks"):
        raise NetError("прокси — socks5://адрес:порт или http://адрес:порт")
    if u.scheme.lower() == "socks":
        t = "socks5" + t[len(u.scheme):]
    try:
        port = u.port
    except ValueError:
        port = None
    if not u.hostname or not port:
        raise NetError("у прокси нужен адрес и порт: http://адрес:порт, с логином — http://логин:пароль@адрес:порт "
                       "(или адрес:порт:логин:пароль), для SOCKS — socks5://…")
    return t


def hide(px):
    """Прокси для показа и журнала: пароль заменён точками."""
    import re
    return re.sub(r"//([^:/@]+):[^@]*@", r"//\1:•••@", px or "")


def host_of(url):
    try:
        return (urlparse(url if "://" in (url or "") else "https://" + (url or "")).hostname or "").lower()
    except ValueError:
        return ""


# «Где сейчас Лира» (core/where.py, владелец 03.12): сайт переехал на другой домен — подписанный файл в открытом репозитории
# называет новый; все запросы к dewiar.pro и его поддоменам идут туда (тот же путь, те же прокси). "" — живём на dewiar.pro
_moved = {"host": ""}


def set_moved(host=""):
    """Новый адрес сайта из проверенного where.txt ("" или dewiar.pro — переезда нет)."""
    h = (host or "").lower().strip(".")
    _moved["host"] = "" if not h or h in BASE_HOSTS else h


def moved():
    return _moved["host"]


def moved_url(url):
    """https://dewiar.pro/… и https://x.dewiar.pro/… -> тот же путь на новом адресе (без переезда — как было).
    Для мест мимо httpx: «Канал Лиры» (wss://), urllib."""
    new = _moved["host"]
    if not new or not url:
        return url
    try:
        u = urlparse(url)
    except ValueError:
        return url
    h = (u.hostname or "").lower()
    base = next((b for b in BASE_HOSTS if h == b or h.endswith("." + b)), "")
    if not base:
        return url
    nh = h[: len(h) - len(base)] + new
    return u._replace(netloc=u.netloc.replace(u.hostname, nh, 1)).geturl()


class _Moved(httpx.BaseTransport):
    """Запрос к dewiar.pro -> на новый адрес сайта (заголовок Host — новый), дальше — как к новому адресу."""

    def __init__(self, inner):
        self.inner = inner

    def handle_request(self, request):
        nu = httpx.URL(moved_url(str(request.url)))
        headers = [(b"Host", nu.netloc)] + [(k, v) for k, v in request.headers.raw if k.lower() != b"host"]
        return self.inner.handle_request(httpx.Request(request.method, nu, headers=headers, stream=request.stream, extensions=request.extensions))

    def close(self):
        self.inner.close()


def _hosts(extra):
    """dewiar.pro + дополнительные адреса (ссылки или имена) -> кортеж имён. Свой компьютер через прокси не пускаем."""
    hosts = list(BASE_HOSTS) + ([_moved["host"]] if _moved["host"] else [])
    for h in extra or ():
        h = host_of(h) if "/" in (h or "") or ":" in (h or "") else (h or "").lower().strip(".")
        if h and h not in ("localhost", "127.0.0.1", "::1") and h not in hosts:
            hosts.append(h)
    return tuple(hosts)


def configure(proxy="", extra_hosts=()):
    """Прокси для серверов Dewiar ("" — напрямую) и дополнительные адреса (свой сайт, свой сервер облака).
    Отменяет bind(): дальше действуют эти постоянные значения."""
    _state.update(proxy=proxy or "", hosts=_hosts(extra_hosts), provider=None)


def bind(provider):
    """provider() -> (прокси, [адреса]) — читается при создании каждого httpx.Client: смена настроек действует сразу
    (engine.py передаёт сюда чтение настроек)."""
    _state["provider"] = provider


def _conf():
    """-> (прокси, адреса, запасной прокси). provider может вернуть (прокси, адреса) или (прокси, адреса, запасной)."""
    f = _state.get("provider")
    if f:
        try:
            r = f()
            px, extra = r[0], r[1]
            _state["px_dewiar"] = bool(len(r) > 3 and r[3])
            return px or "", _hosts(extra), (r[2] if len(r) > 2 else "") or ""
        except Exception:  # noqa: BLE001
            log.debug("net: настройки не прочитались", exc_info=True)
    return _state["proxy"], _state["hosts"], _state.get("reserve") or ""


def current():
    """-> (прокси, адреса Dewiar). Если provider упал — последние значения из configure()."""
    px, hosts, _ = _conf()
    return px, hosts


def wake_reset():
    """Компьютер проснулся (или сеть сменилась): что запомнили про пути к серверам Dewiar до сна — «напрямую не открывается»,
    «прокси подвёл» — уже неправда; заново, с прямого пути (13.11)."""
    _direct_ok.clear()
    _reserve_bad.clear()
    # 15.11 (владелец, Ubuntu после сна: «Connection refused» на https://dewiar.pro, а в браузере открывается): «дома —
    # напрямую» проверили, когда сеть ещё не поднялась, и 3 минуты не пробовали; а по имени изнутри дома роутер часто не
    # пускает (нет «петли») — отсюда отказ. После сна — проверить домашний адрес заново, при первом же запросе
    for st in (_lan, _ssh):
        st["ok_until"], st["bad_until"] = 0.0, 0.0


def reserve():
    """Запасной путь к серверам Dewiar — прокси Dewiar, полученный заранее, пока сайт открывался; действует, только
    когда свой прокси не задан и галочка «Использовать прокси Dewiar» не стоит (тогда и так всё через прокси)."""
    px, _, rv = _conf()
    return "" if px else rv


try:
    from socksio.exceptions import ProtocolError as _SocksProto      # «Malformed reply» приходит отсюда, мимо httpx
except ImportError:  # noqa: BLE001 — без socksio SOCKS5 нет вовсе
    class _SocksProto(Exception):
        pass


_px_alt = {}                           # прокси -> тот же адрес другим типом, если так он отвечает (SOCKS5 ↔ HTTP)


def _wrong_type(e, px):
    """Прокси ответил не на языке своего типа: SOCKS5-клиент получил «Malformed reply» (там HTTP-прокси), HTTP-клиент —
    обрыв без ответа или мусор вместо строки статуса (там SOCKS5)."""
    m, sch = str(e), (px or "").split(":", 1)[0].lower()
    if sch.startswith("socks"):
        return isinstance(e, httpx.ProxyError) and bool(re.search(r"malformed|protocol|invalid|unexpected", m, re.I))
    return isinstance(e, (httpx.RemoteProtocolError, httpx.ProxyError)) and bool(
        re.search(r"disconnected without sending|illegal status line|invalid http|malformed|protocol", m, re.I))


def _px_other(px):
    """socks5://… -> http://… и обратно (логин и пароль те же)."""
    sch = (px or "").split(":", 1)[0].lower()
    if sch.startswith("socks"):
        return "http" + px[len(sch):]
    if sch in ("http", "https"):
        return "socks5" + px[len(sch):]
    return ""


class _Lazy(httpx.BaseTransport):
    """Транспорт через прокси, который создаётся только при первом запросе (обычные запросы не платят за него)."""

    def __init__(self, proxy, verify, cert, strict=False):
        self.proxy, self.verify, self.cert, self.t, self.d = proxy, verify, cert, None, None
        self.strict = strict

    def _direct(self, request):
        if self.d is None:
            self.d = httpx.HTTPTransport(verify=self.verify, cert=self.cert)
        return self.d.handle_request(request)

    def handle_request(self, request):
        """Прокси не пускает к серверу Dewiar (403, обрыв TLS, молчит), а напрямую сервер доступен — идём напрямую и
        помним это DIRECT_SEC: прокси нужен только там, где dewiar.pro заблокирован, а не чтобы ломать связь там, где нет.
        strict — свой прокси профиля модели: только через него. Владелец 26.11 (судья стенда — Gemini через купленный прокси —
        «давал отказы»): прокси перегружен, запрос шёл напрямую, и 15 минут все запросы — мимо прокси, а напрямую Google
        отвечает «страна не поддерживается» (соединение-то есть). Сервер модели за таким прокси напрямую недоступен
        по смыслу — да и свой адрес человек ему не показывает."""
        if self.strict:
            try:
                return self._via_proxy(request)
            except (httpx.ProxyError, httpx.ConnectError, httpx.ConnectTimeout) as e:
                raise httpx.ProxyError(f"прокси не ответил ({e or type(e).__name__}) — запрос к {request.url.host} "
                                       "напрямую не отправлен", request=request) from None
        if time.time() < _direct_ok.get(request.url.host, 0):
            try:
                return self._direct(request)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                _direct_ok.pop(request.url.host, None)            # напрямую перестало — снова через прокси
        try:
            return self._via_proxy(request)
        except (httpx.ProxyError, httpx.ConnectError, httpx.ConnectTimeout) as e:
            try:
                r = self._direct(request)                        # до сервера через прокси ничего не дошло — повтор безопасен
            except (httpx.ConnectError, httpx.ConnectTimeout) as e2:
                # 13.11: прокси просит логин (407), а напрямую нет связи (компьютер только проснулся) — настоящая причина
                # в сети, а не в прокси: показываем её («нет интернета»), а не «прокси не пустил»
                if "407" in str(e):
                    raise e2 from None
                raise e from None
            _direct_ok[request.url.host] = time.time() + DIRECT_SEC
            log.info("Прокси не пускает к %s (%s), а напрямую связь есть — хожу напрямую", request.url.host, e or type(e).__name__)
            return r

    def _via_proxy(self, request):
        """Платные и общие прокси нередко отвечают на соединение «502 Bad Gateway» или обрывают его — со второго-третьего
        раза проходит. Повторяем сами, пока запрос не ушёл дальше прокси (до сервера ничего не дошло — повтор безопасен);
        чтение ответа оборвалось — повторяем только запросы без последствий (GET/HEAD)."""
        if self.proxy in _px_alt:                       # тип прокси уже угадан (SOCKS5 ↔ HTTP) — сразу верный
            self.proxy, self.t = _px_alt[self.proxy], None
        if self.t is None:
            self.t = httpx.HTTPTransport(proxy=self.proxy, verify=self.verify, cert=self.cert)
        safe = request.method in ("GET", "HEAD", "OPTIONS")
        for attempt in range(RETRIES + 1):
            try:
                return self.t.handle_request(request)
            except (httpx.ProxyError, httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError, _SocksProto) as e:
                if isinstance(e, _SocksProto):                # socksio не оборачивается в httpx — сами: это ошибка прокси
                    e = httpx.ProxyError(f"SOCKS5: {e}")
                alt = _px_other(self.proxy) if attempt == 0 and _wrong_type(e, self.proxy) else ""
                if alt:
                    # владелец 22.11: Gemini через купленный прокси — «Malformed reply». Продавцы дают SOCKS5 и HTTP на разных
                    # портах, а тип в настройках выбирают наугад: прокси ответил не на своём языке — пробуем тот же адрес
                    # другим типом и, если прошло, дальше ходим им (до сервера ничего не ушло — повтор безопасен)
                    t2 = httpx.HTTPTransport(proxy=alt, verify=self.verify, cert=self.cert)
                    try:
                        r = t2.handle_request(request)
                    except (httpx.ProxyError, httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError, _SocksProto):
                        t2.close()
                    else:
                        log.warning("🌐 Прокси %s отвечает как %s, а не %s — дальше хожу так", hide(self.proxy),
                                    alt.split(":", 1)[0].upper(), self.proxy.split(":", 1)[0].upper())
                        _px_alt[self.proxy] = alt
                        self.proxy, self.t = alt, t2
                        return r
                if str(e).startswith("SOCKS5: "):             # ответ не по протоколу — повтор ничего не изменит
                    raise e from None
                if isinstance(e, httpx.RemoteProtocolError):
                    if not safe or attempt >= RETRIES:
                        raise e
                    log.info("Прокси оборвал ответ (%s) — повтор %d", e or type(e).__name__, attempt + 1)
                    time.sleep(BACKOFF[min(attempt, len(BACKOFF) - 1)])
                    continue
                if "407" in str(e):
                    # владелец 12.11, утренняя сводка: «Не получилось: 407 Proxy Authentication Required» дважды — логин
                    # прокси Dewiar, полученный заранее, устарел; повтор с ним бесполезен — взять свежий и не повторять
                    if on_proxy_auth:
                        try:
                            on_proxy_auth()
                        except Exception:  # noqa: BLE001
                            log.debug("net: on_proxy_auth", exc_info=True)
                    raise e
                if attempt >= (1 if isinstance(e, httpx.ConnectTimeout) else RETRIES):   # молчащий прокси — один повтор (каждый ждёт таймаут)
                    raise e
                log.info("Прокси: %s — повтор %d (%s)", e or type(e).__name__, attempt + 1, request.url.host)
            except httpx.ReadError as e:
                if not safe or attempt >= RETRIES:
                    raise
                log.info("Прокси оборвал ответ (%s) — повтор %d", e or type(e).__name__, attempt + 1)
            time.sleep(BACKOFF[min(attempt, len(BACKOFF) - 1)])

    def close(self):
        for x in (self.t, self.d):
            if x is not None:
                x.close()


class _DirectFirst(httpx.BaseTransport):
    """Запасной путь (27.10, отчёт №362: «облако Dewiar не ответило» весь вечер — провайдер не пускал к dewiar.pro, а
    прокси человек не включал). Сначала напрямую; не соединилось (нет ответа, отказ, имя не находится) — тот же запрос
    через прокси Dewiar, полученный заранее, и RESERVE_SEC сразу через него. До сервера ничего не дошло — повтор безопасен."""

    def __init__(self, proxy, verify, cert):
        self.lazy = _Lazy(proxy, verify, cert)

    def handle_request(self, request):
        h = request.url.host
        if time.time() < _reserve_bad.get(h, 0):
            try:
                return self.lazy._via_proxy(request)
            except (httpx.ProxyError, httpx.ConnectError, httpx.ConnectTimeout):
                _reserve_bad.pop(h, None)                    # запасной тоже не пускает — снова напрямую
                return self.lazy._direct(request)
        try:
            return self.lazy._direct(request)
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            try:
                r = self.lazy._via_proxy(request)
            except (httpx.ProxyError, httpx.ConnectError, httpx.ConnectTimeout):
                raise e from None
            first = h not in _reserve_bad
            _reserve_bad[h] = time.time() + RESERVE_SEC
            log.info("🌐 %s напрямую не открывается (%s) — запасной путь: прокси Dewiar", h, e or type(e).__name__)
            if first and on_reserve:
                try:
                    on_reserve(h)
                except Exception:  # noqa: BLE001
                    log.debug("net: on_reserve", exc_info=True)
            return r

    def close(self):
        self.lazy.close()


_host_px = {"provider": None}


def bind_hosts(provider):
    """provider() -> {имя сервера: прокси} — свой прокси у профиля модели (владелец 21.11: «сервер стоит в стране, где
    запросы к модели заблокированы… возможность ставить свой прокси»). Только к этим адресам; остальное — как было."""
    _host_px["provider"] = provider


def _host_proxies():
    out = {}
    f = _host_px.get("provider")
    if f:
        try:
            out = {h: px for h, px in dict(f() or {}).items() if h and px}
        except Exception:  # noqa: BLE001
            log.debug("net: прокси профилей не прочитались", exc_info=True)
    out.update(getattr(_tl, "host_px", None) or {})
    return out


class profile_proxy:
    """with net.profile_proxy(профиль): запросы этого потока к серверу профиля — через его прокси, ещё до сохранения
    (студия: «Подключить» по ключу через прокси — список моделей и проверка). Нет прокси — ничего не меняет;
    прокси не разобран — NetError с понятным текстом."""

    def __init__(self, prof):
        px = str((prof or {}).get("proxy") or "").strip()
        h = host_of((prof or {}).get("base_url") or "")
        self.map = {h: normalize_proxy(px)} if px and h else {}

    def __enter__(self):
        self.prev = getattr(_tl, "host_px", None)
        _tl.host_px = {**(self.prev or {}), **self.map}
        return self

    def __exit__(self, *exc):
        _tl.host_px = self.prev
        return False


def _patched_init(self, *a, **kw):
    """Замена httpx.Client.__init__: адреса Dewiar (и их поддомены) — через прокси.
    mounts, переданные вызывающим явно, важнее наших."""
    off = getattr(_tl, "off", False)
    px, hosts, rv = _conf() if not off else ("", (), "")
    m = {}
    if px or rv:
        t = _Lazy(px, kw.get("verify", True), kw.get("cert")) if px else _DirectFirst(rv, kw.get("verify", True), kw.get("cert"))
        for h in hosts:
            m[f"all://{h}"] = t
            m[f"all://*.{h}"] = t
    for h, hp in (_host_proxies().items() if not off else ()):      # свой прокси у профиля модели — к его серверу
        m[f"all://{h}"] = _Lazy(hp, kw.get("verify", True), kw.get("cert"), strict=True)   # только через него (26.11)
    lh = host_of(_lan["public"] if _lan["base"] else _ssh["public"]) if (_lan["base"] or _ssh["base"]) and not off else ""
    if lh:                                            # дома — к папке сайта напрямую (остальное — как выше)
        inner = m.get(f"all://{lh}") or _Plain(kw.get("verify", True), kw.get("cert"), kw.get("trust_env", True))
        m[f"all://{lh}"] = _LanFirst(inner, kw.get("verify", True), kw.get("cert"))
    mh = _moved["host"] if not off else ""
    if mh:                                            # сайт переехал: dewiar.pro -> новый адрес тем же путём, что и к нему
        mv = _Moved(m.get(f"all://{mh}") or _Plain(kw.get("verify", True), kw.get("cert"), kw.get("trust_env", True)))
        for h in BASE_HOSTS:
            m[f"all://{h}"] = m[f"all://*.{h}"] = mv
    if kw.get("trust_env", True) and not kw.get("proxy") and "transport" not in kw:
        env = _env_proxies()
        if any(v for v in env.values()):              # прокси системы есть — свои адреса мимо него
            sp = _SysProxy(env, kw.get("verify", True), kw.get("cert"))
            m.setdefault("http://", sp)
            m.setdefault("https://", sp)
            if SOCKS4["seen"]:
                kw["trust_env"] = False               # сам httpx прочитал бы socks4:// и упал — прокси системы уже в _SysProxy
    if m:
        kw["mounts"] = {**m, **dict(kw.get("mounts") or {})}
    _orig_init(self, *a, **kw)


def keylog_guard():
    """Отчёт 656 (0.87.2): у человека в системе задана SSLKEYLOGFILE (её ставят отладчики сети, некоторые VPN и
    антивирусы) с путём, куда писать нельзя (диск без буквы: …Volume{…}/virtual_file.log). Python открывает этот файл при
    каждом защищённом соединении — и вся сеть падала «Permission denied»: облако, синхронизация, «Близкие», модели.
    Файл недоступен — переменную для Dewiar убираем (система и другие программы не затронуты). -> убрали ли."""
    path = os.environ.get("SSLKEYLOGFILE")
    if not path:
        return False
    try:
        with open(path, "a", encoding="utf-8"):
            pass
        return False
    except (OSError, ValueError) as e:
        os.environ.pop("SSLKEYLOGFILE", None)
        log.warning("SSLKEYLOGFILE указывает на файл, куда нельзя писать (%s) — для Dewiar отключена, иначе не работала бы сеть",
                    type(e).__name__)
        return True


def certs_guard():
    """№908 (20.11, Mac): «Близкие», синхронизация и обновление падали каждые 6 с: FileNotFoundError из
    load_verify_locations — у человека в окружении SSL_CERT_FILE (или SSL_CERT_DIR) указывает на файл, которого нет
    (так бывает после удаления Homebrew, conda, старого Python), а httpx берёт сертификаты оттуда. Нет такого файла —
    переменную для Dewiar убираем (сертификаты — из системы и встроенные). -> что убрали."""
    gone = []
    for k in ("SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        v = os.environ.get(k)
        if v and not os.path.exists(v):
            os.environ.pop(k, None)
            gone.append(k)
    if gone:
        log.warning("%s указывает на несуществующий путь — для Dewiar отключено, иначе не работала бы сеть", ", ".join(gone))
    return gone


def install():
    """Подменить httpx.Client.__init__ — один раз при запуске ядра (main.py); повторный вызов ничего не делает.
    И сертификаты — из хранилища системы (trust_system)."""
    global _installed
    if not _installed:
        keylog_guard()
        certs_guard()
        trust_system()
        httpx.Client.__init__ = _patched_init
        _installed = True


def trust_system():
    """Проверять сертификаты сайтов по хранилищу системы (Windows, macOS, Linux), а не только по встроенному списку.
    Антивирусы с проверкой защищённых соединений (Касперский, ESET) и корпоративные шлюзы подменяют сертификат своим —
    его корень есть в системе, но не во встроенном списке Python: «CERTIFICATE_VERIFY_FAILED … self-signed certificate
    in certificate chain», и не работало ничего — вход, облако, обновления, модели (пакеты 22–23.10, №156, №168, №169,
    №207). Проверка не слабеет: доверяем тому же, чему доверяет браузер этого компьютера. -> True, если включено."""
    try:
        import truststore
        truststore.inject_into_ssl()
        return True
    except Exception as e:  # noqa: BLE001 — нет библиотеки (старая установка) — как раньше, встроенный список
        log.info("Сертификаты — встроенный список (хранилище системы недоступно: %s)", e)
        return False


def _probe_once(url, proxy, timeout):
    """Проверка одного пути -> (ок, текст). Через прокси повторяем при его типичных сбоях, как и _Lazy."""
    for attempt in range(RETRIES + 1 if proxy else 1):      # прокси «не с первого раза» — проверка тоже повторяет
        res = _probe_try(url, proxy, timeout)
        if res[0] or not proxy or not res[1].startswith(("прокси не пускает", "соединение отклонено", "ответ 5")):
            return res
        time.sleep(BACKOFF[min(attempt, len(BACKOFF) - 1)])
    return res


def _probe_try(url, proxy, timeout):
    """Одна попытка GET -> (ок, текст для человека). Ок — любой ответ ниже 500: сервер достижим.
    _tl.off отключает наш общий прокси, чтобы «напрямую» значило напрямую. Ошибки переводятся в понятные
    признаки блокировки (DNS не находит адрес, подменённый сертификат)."""
    _tl.off = True
    try:
        kw = {"timeout": timeout, "follow_redirects": True, "headers": {"User-Agent": "Dewiar net check", "Cache-Control": "no-cache"}}
        if proxy:
            kw["mounts"] = {"all://": httpx.HTTPTransport(proxy=proxy)}
        else:
            kw["trust_env"] = False                          # «напрямую» — без системного прокси
        with httpx.Client(**kw) as c:
            r = c.get(url)
        return r.status_code < 500, f"ответ {r.status_code}"
    except httpx.ProxyError as e:
        if "407" in str(e):                              # №526: прокси с логином, а его не вписали (или он неверный)
            return False, ("прокси просит логин и пароль (407)" + (" — логин или пароль не подошли" if "@" in proxy else
                           " — впишите их так: http://логин:пароль@адрес:порт или адрес:порт:логин:пароль"))
        return False, f"прокси не пускает: {e}"
    except httpx.ConnectTimeout:
        return False, "нет ответа (время вышло)"
    except httpx.ConnectError as e:
        s = str(e)
        if "Name or service" in s or "getaddrinfo" in s or "nodename" in s or "No address" in s:
            return False, "адрес не находится (DNS) — похоже на блокировку провайдером"
        if "refused" in s.lower():
            return False, "соединение отклонено"
        if "SSL" in s or "certificate" in s.lower():
            return False, "подменён защищённый канал (сертификат) — похоже на блокировку провайдером"
        return False, s[:160] or "нет соединения"
    except httpx.TimeoutException:
        return False, "нет ответа (время вышло)"
    except ImportError:
        return False, "для SOCKS-прокси не хватает модуля socksio — переустановите Dewiar"
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:160]
    finally:
        _tl.off = False


def check(url, proxy="", timeout=8.0):
    """Проверка связи с сервером Dewiar: напрямую и (если задан) через прокси.
    -> {"direct": [ок, текст], "proxy": [ок, текст] | None, "advice": текст}"""
    d = _probe_once(url, "", timeout)
    p = _probe_once(url, proxy, timeout) if proxy else None
    host = host_of(url) or url
    if d[0] and (p is None or p[0]):
        advice = f"{host} открывается напрямую" + (" и через прокси." if p else ".")
    elif p and p[0]:
        advice = f"Напрямую {host} недоступен ({d[1]}), через прокси — работает. Dewiar ходит к нему через прокси."
    elif p:
        advice = f"Не открывается ни напрямую ({d[1]}), ни через прокси ({p[1]}). Проверьте адрес и порт прокси или включите VPN."
    else:
        advice = (f"{host} не открывается ({d[1]}). Если у вас его блокирует провайдер — укажите прокси (socks5://адрес:порт "
                  "или http://адрес:порт) или включите VPN.")
    return {"direct": list(d), "proxy": list(p) if p else None, "advice": advice}


def blocked_hint():
    """Добавка к сообщению «нет связи с сервером Dewiar»: что делать, если сайт блокирует провайдер."""
    px, _ = current()
    if px and _state.get("px_dewiar"):
        # прокси, выданный Dewiar (28.10, снимок владельца: в «Рефералах» был виден его адрес с логином) — без адреса
        return " Сейчас Dewiar ходит туда через прокси Dewiar — попробуйте ещё раз через минуту; не выйдет — выключите «Использовать прокси Dewiar» (студия → «Dewiar.pro» → «Компьютер, сеть…» → «Сеть»)."
    if px:
        where = host_of(px) + (f":{urlparse(px).port}" if urlparse(px).port else "")   # свой прокси — только адрес и порт, без логина
        return f" Сейчас Dewiar ходит туда через ваш прокси {where} — проверьте, что он работает (студия → «Dewiar.pro» → «Компьютер, сеть…» → «Сеть»)."
    return " Если dewiar.pro у вас блокирует провайдер — укажите прокси: студия → «Dewiar.pro» → «Компьютер, сеть…» → «Сеть»."


LOCAL_HOSTS = ("127.0.0.1", "localhost", "0.0.0.0", "::1")


def my_lan_ip():
    """Адрес этого компьютера в домашней сети (192.168…, 10.…) или "" — без отправки пакетов."""
    import ipaddress
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))                  # пакет не уходит: так система называет адрес основной сети
            ip = s.getsockname()[0]
        return ip if ipaddress.ip_address(ip).is_private and not ip.startswith(("127.", "172.17.")) else ""
    except (OSError, ValueError):
        return ""


def lan_url(url, ip=None):
    """Адрес модели «на этом компьютере» (http://127.0.0.1:1234/v1) — для другого устройства в той же сети:
    http://192.168.1.5:1234/v1. 19.10: телефон по QR получил 127.0.0.1 — это он сам, и 16 раз «Failed to connect».
    -> (адрес, был ли локальный). Не локальный — как есть; локальный, а адреса сети нет — как есть, True."""
    u = urlparse(url or "")
    if (u.hostname or "") not in LOCAL_HOSTS:
        return url, False
    ip = my_lan_ip() if ip is None else ip
    if not ip:
        return url, True
    return u._replace(netloc=ip + (f":{u.port}" if u.port else "")).geturl(), True
