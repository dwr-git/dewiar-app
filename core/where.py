"""«Где сейчас Лира» — запасной адрес сайта (владелец 03.12: «где-то лежит текстовый файлик, и мы в нём просто меняем
домен на другой»; подпись — тем же ключом, что Android: «можно тем же ключом?»). Если dewiar.pro пропадёт совсем
(отобрали, не продлился, заблокирован навсегда), программы прочитают новый адрес из открытого репозитория на GitHub.

Файл where.txt (корень dwr-git/dewiar-app, исходник — where.txt этого репозитория, подписывает tools/where_sign.py):

    Dewiar · где сейчас Лира
    host=dewiar.pro
    since=2026-12-03
    sig=<base64 RSA-SHA256 (PKCS#1 v1.5) по строкам выше, каждая с переводом строки>

Подпись проверяется открытой частью ключа подписи Android (RSA 3072, сертификат CN=Dewiar — тот же, что в каждом APK);
не сошлась — файл не значит ничего, поэтому подменить адрес чужим нельзя. Закрытый ключ — только у владельца.
Здесь — только разбор и проверка (без сети и без сторонних библиотек: проверка RSA — одно возведение в степень)."""
import base64
import hashlib
import hmac
import re

BASE = "dewiar.pro"
URLS = ("https://raw.githubusercontent.com/dwr-git/dewiar-app/main/where.txt",
        "https://github.com/dwr-git/dewiar-app/raw/main/where.txt")
HEAD = "Dewiar · где сейчас Лира"
# открытая часть ключа подписи Android (keytool -exportcert -alias dewiar; e = 65537)
PUB_E = 65537
PUB_N = int(
    "ac94e79404bb576c931c6118110a72abbf8ef19f0c13063799c6ec8de5847c85f9165e0e21f95f2b0d48f3de67b2d9f4"
    "dab1e18900265db5c2ad5b42bafb2283ca929b8f49f4d4f6562f9d2aee4da632499708c717b0417d015bc5be21afc6c2"
    "be95d321036e193191bc3a6f5d003ba27e4cb6bb1d3a97e46706f211866157c426001c2354a56c2fc515f3448eae7906"
    "4756fdd1ff2a036a96a5a405047728488a2f82d2d9b004b83bf5d013b6cd42fe661e745948aab92abc40381857ade0dc"
    "2ab68104fae5c88083db160370e11ae8862398302ff5b1f63065732554303e03651e28d7fefdd0ba7d47b20346a61a89"
    "b388138d4661a89f711b3e0004444d7b443eac34600e047f7ca4b7d20d67d34fd02e257400b0506471ad91c0e3aed237"
    "a113b36208d40e38b1b551d9d33b5dd35abc9846fd4bd6bc8bca0b93a6459a519c831ee09e47b5cc7d460c8bb4812945"
    "9df300738c6d3bf84169fdf43f10fb38db91b61f04c25562cd93913dbb676bf6d93cf492a98b47bcdbf08444951624d9", 16)
_DI = bytes.fromhex("3031300d060960864801650304020105000420")       # DigestInfo SHA-256
HOST_RX = re.compile(r"^(?=.{4,190}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


def rsa_verify(msg: bytes, sig: bytes, n: int = 0, e: int = 0) -> bool:
    """RSASSA-PKCS1-v1_5 с SHA-256: подпись — степень e по модулю n — должна дать ровно 00 01 FF… 00 DigestInfo хэш."""
    n, e = n or PUB_N, e or PUB_E
    k = (n.bit_length() + 7) // 8
    if len(sig) != k:
        return False
    s = int.from_bytes(sig, "big")
    if s >= n:
        return False
    got = pow(s, e, n).to_bytes(k, "big")
    want = b"\x00\x01" + b"\xff" * (k - 3 - len(_DI) - 32) + b"\x00" + _DI + hashlib.sha256(msg).digest()
    return hmac.compare_digest(got, want)


def body(host: str, since: str) -> bytes:
    """Что подписывается: заголовок, адрес и дата — по строке, каждая с переводом строки."""
    return f"{HEAD}\nhost={host}\nsince={since}\n".encode("utf-8")


def parse(text: str, n: int = 0, e: int = 0):
    """Текст where.txt -> {"host", "since"} или None (не тот вид, чужой адрес, подпись не сошлась)."""
    f = {}
    for ln in str(text or "").replace("\r", "").split("\n"):
        k, _, v = ln.partition("=")
        if _ and k.strip() in ("host", "since", "sig"):
            f[k.strip()] = v.strip()
    host, since = f.get("host", "").lower(), f.get("since", "")
    if not HOST_RX.match(host) or not re.match(r"^\d{4}-\d{2}-\d{2}$", since) or HEAD not in str(text):
        return None
    try:
        sig = base64.b64decode(f.get("sig", ""), validate=True)
    except ValueError:
        return None
    return {"host": host, "since": since} if rsa_verify(body(host, since), sig, n, e) else None


# ---------------------------------------------- сеть: раз в сутки ----------------------------------------------
import json  # noqa: E402
import logging  # noqa: E402
import time  # noqa: E402

log = logging.getLogger("dewiar.where")
EVERY = 24 * 3600                          # проверять раз в сутки; не вышло (нет GitHub) — через час
RETRY = 3600


def fetch(get=None, timeout=12.0):
    """Свежий where.txt с GitHub -> {"host", "since"} или None. get(url) -> текст (для проверок); по умолчанию httpx."""
    for u in URLS:
        try:
            if get:
                txt = get(u)
            else:
                import httpx
                r = httpx.get(u, timeout=timeout, follow_redirects=True, headers={"Cache-Control": "no-cache"})
                txt = r.text if r.status_code == 200 else ""
            d = parse(txt)
            if d:
                return d
        except Exception:  # noqa: BLE001 — нет связи с GitHub: следующий адрес, потом — позже
            log.debug("where: %s не прочитался", u, exc_info=True)
    return None


class Watch:
    """Хранит последний проверенный адрес (state/where.json) и раз в сутки сверяет его с GitHub. Новый адрес —
    сразу в сеть (net.set_moved): все запросы к dewiar.pro идут туда; вернули dewiar.pro — обратно."""

    def __init__(self, state_dir, apply, get=None):
        self.path, self.apply, self.get = state_dir / "where.json", apply, get
        self.cur = {}
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and HOST_RX.match(str(d.get("host") or "")):
                self.cur = d
        except (OSError, ValueError):
            pass
        if self.cur.get("host"):
            self.apply(self.cur["host"])

    def check(self):
        d = fetch(self.get)
        if not d:
            return False
        if d.get("since", "") < self.cur.get("since", ""):  # старее того, что уже знаем (кэш GitHub) — не откатываемся
            return True
        if d.get("host") != self.cur.get("host"):
            log.warning("Сайт Лиры теперь: %s (с %s) — по подписанному where.txt", d["host"], d["since"])
            self.apply(d["host"])
        self.cur = dict(d, at=int(time.time()))
        try:
            self.path.write_text(json.dumps(self.cur, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        return True

    def loop(self, stopping, first=90):
        wait = first
        while not stopping.wait(wait):
            wait = EVERY if self.check() else RETRY
