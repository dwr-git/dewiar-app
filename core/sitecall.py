"""Запрос встроенного плагина к облаку Dewiar — один на все плагины (1.1.53, №1377).

Раньше у каждого плагина был свой: «Фото» и «Художник» — urllib, «Кафе» и «Запись» — httpx, и все шли по имени сайта.
Ядро же дома ходит к сайту напрямую (core/net.py: «дома — напрямую»), потому что роутер не пускает изнутри по внешнему
адресу. Итог (владелец 07.12): «Облако не ответило: Connection refused» в «Фото», хотя сервер картинок работает.

Теперь путь один и тот же, что у ядра:
  • DEWIAR_CLOUD_URL — адрес по имени (с учётом переезда сайта), DEWIAR_CLOUD_KEY — ключ (даёт core/mcp.py);
  • DEWIAR_CLOUD_LAN — тот же сайт в домашней сети {"url", "base", "id", "first"} (net.home_of), если он известен.
Дома (first) — сначала напрямую, иначе по имени; не соединилось — другой путь. Домашний адрес получает ключ только после
проверки «это наш сайт» (подпись метки, как в net._lan_ok): чужой сервер по тому же 192.168.x.x ключа не увидит.
Повтор — только если соединение не состоялось (запрос не ушёл): рисунок не закажется дважды.
Только стандартный Python: плагин запускается отдельным процессом."""
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

HOME_OK_SEC = 300
_home = {"ok_until": 0.0, "bad_until": 0.0}
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # домашняя сеть — без прокси, как у ядра


class SiteError(ValueError):
    """Ошибка облака словами; code — код ответа сайта (0 — не соединились)."""

    def __init__(self, msg, code=0):
        super().__init__(msg)
        self.code = code


def ready():
    return bool(os.environ.get("DEWIAR_CLOUD_URL") and os.environ.get("DEWIAR_CLOUD_KEY"))


def _lan():
    try:
        d = json.loads(os.environ.get("DEWIAR_CLOUD_LAN") or "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) and d.get("url") and d.get("base") and d.get("id") else {}


def _home_ok(lan):
    """Домашний адрес отвечает и это наш сайт (подпись метки). Кэш: да — HOME_OK_SEC, нет — минута."""
    now = time.time()
    if now < _home["ok_until"]:
        return True
    if now < _home["bad_until"]:
        return False
    n = secrets.token_hex(16)
    try:
        with _direct.open(str(lan["base"]) + f"cloud.php?p=/lan&n={n}", timeout=4) as r:
            h = str((json.loads(r.read().decode() or "{}") or {}).get("h") or "")
        ok = hmac.compare_digest(h, hmac.new(str(lan["id"]).encode(), n.encode(), hashlib.sha256).hexdigest())
    except (OSError, ValueError, AttributeError):
        ok = False
    _home.update(ok_until=now + HOME_OK_SEC, bad_until=0.0) if ok else _home.update(ok_until=0.0, bad_until=now + 60)
    return ok


def routes():
    """Адреса облака по порядку: [(адрес, домашний ли)]."""
    url, lan = os.environ.get("DEWIAR_CLOUD_URL", ""), _lan()
    out = [(url, False)] if url else []
    if lan and lan["url"] != url:
        home_first = time.time() < _home["ok_until"] or (lan.get("first") and _home["ok_until"] == 0 and time.time() >= _home["bad_until"])
        out.insert(0 if home_first else len(out), (str(lan["url"]), True))
    return out


def _where(url):
    u = urlparse(url)
    px = next((os.environ[k] for k in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy") if os.environ.get(k)), "")
    return f"{u.hostname or '?'}{':' + str(u.port) if u.port else ''}" + (f", через прокси {urlparse(px).hostname}" if px and u.scheme == "https" else "")


def call(path, body=None, timeout=30):
    """Запрос к облаку от имени владельца -> dict. SiteError — словами (что ответил сайт или куда не достучались)."""
    key = os.environ.get("DEWIAR_CLOUD_KEY", "")
    rs = routes()
    if not (rs and key):
        raise SiteError("облако Dewiar не подключено — студия → «Мозг» → «Облако Dewiar»")
    tried = []
    for url, home in rs:
        if home and not _home_ok(_lan()):
            continue
        req = urllib.request.Request(url + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            with (_direct.open if home else urllib.request.urlopen)(req, timeout=timeout) as r:
                d = json.loads(r.read().decode() or "{}")
            return d if isinstance(d, dict) else {}
        except urllib.error.HTTPError as e:
            try:
                msg = (json.loads(e.read().decode()).get("error") or {}).get("message", "")
            except (ValueError, AttributeError):
                msg = ""
            raise SiteError(msg or f"облако ответило {e.code}", e.code) from e
        except urllib.error.URLError as e:              # соединение не состоялось — запрос не ушёл, можно другим путём
            tried.append(f"{_where(url)}: {e.reason}")
            if home:
                _home.update(ok_until=0.0, bad_until=time.time() + 60)
        except (OSError, ValueError) as e:              # ушёл, но ответ не дошёл — не повторяем (не заказать дважды)
            raise SiteError(f"облако не ответило вовремя ({_where(url)}): {e}") from e
    raise SiteError("нет связи с облаком Dewiar (" + "; ".join(tried or ["домашний адрес не подтвердился"]) + ")")
