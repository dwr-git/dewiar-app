"""Плагины ходят к сайту тем же путём, что ядро (1.1.53, №1377; владелец 07.12: «Облако не ответило: Connection refused»
в «Фото», а сервер картинок работает). Ядро дома ходит к сайту напрямую (net: «дома — напрямую»), а плагины — отдельные
процессы — шли по имени сайта, и роутер изнутри отказывал. Класс — любой встроенный плагин с облаком, любой путь:
— core/mcp.py даёт плагину адрес по имени и тот же сайт в домашней сети (DEWIAR_CLOUD_LAN), если ядро его знает;
— core/sitecall.py: по имени отказ — идёт домой; дома (подтверждено) — сразу домой; ушли из дома — снова по имени;
— домашний адрес получает ключ только после подписи «это наш сайт»: чужой сервер по тому же адресу ключа не видит;
— ошибка самого сайта (запрос дошёл) — не повторяется другим путём: рисунок не закажется дважды;
— все встроенные плагины с облаком («Фото», «Художник», «Кафе», «Запись») — через sitecall, своих запросов нет."""
import hashlib, hmac, json, os, socket, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


LID = "a1" * 16
seen = {"auth": [], "paths": []}


class Site(BaseHTTPRequestHandler):
    lid = LID

    def log_message(self, *a):
        pass

    def _out(self, code, d):
        b = json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        p = (q.get("p") or [""])[0]
        seen["paths"].append(p); seen["auth"].append(self.headers.get("Authorization") or "")
        if p == "/lan":
            n = (q.get("n") or [""])[0]
            return self._out(200, {"h": hmac.new(self.lid.encode(), n.encode(), hashlib.sha256).hexdigest()})
        if p == "/balance":
            return self._out(200, {"images": {"gen": True, "left": 7}})
        if p == "/boom":
            return self._out(500, {"error": {"message": "сломалось на сайте"}})
        return self._out(404, {"error": {"message": "Нет такого адреса"}})

    do_POST = do_GET


srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=srv.serve_forever, daemon=True).start()
s = socket.socket(); s.bind(("127.0.0.1", 0)); dead = s.getsockname()[1]; s.close()      # «по имени» — роутер отказывает
PUBLIC = f"http://127.0.0.1:{dead}/dwrapp/"
HOME = f"http://127.0.0.1:{srv.server_port}/dwrapp/"

import net  # noqa: E402
import mcp as M  # noqa: E402
net.set_lan(PUBLIC, HOME, LID)
h = net.home_of(PUBLIC + "cloud.php?p=")
ok(h and h["url"] == HOME + "cloud.php?p=" and h["id"] == LID and h["first"] is False, f"ядро знает тот же сайт дома: {h}")
ok(net.home_of("https://other.example/cloud.php?p=") is None, "чужой адрес — без домашнего")
x = M.plugin_expand({"plugin": "photo", "command": "{python}", "args": ["{plugin_dir}/server.py"], "_cloud": {"base": PUBLIC + "cloud.php?p=", "key": "dw-k"}})
lan = json.loads(x["env"].get("DEWIAR_CLOUD_LAN") or "{}")
ok(x["env"].get("DEWIAR_CLOUD_URL") == PUBLIC + "cloud.php?p=" and lan.get("url") == HOME + "cloud.php?p=",
   f"плагин получает и адрес по имени, и домашний: {x['env'].get('DEWIAR_CLOUD_URL')} · {lan.get('url')}")
y = M.plugin_expand({"plugin": "tenders", "command": "{python}", "args": ["{plugin_dir}/server.py"]})
ok("DEWIAR_CLOUD_LAN" not in y["env"] and "DEWIAR_CLOUD_KEY" not in y["env"], "плагину без облака — ничего")

os.environ.update(DEWIAR_CLOUD_URL=x["env"]["DEWIAR_CLOUD_URL"], DEWIAR_CLOUD_KEY="dw-k", DEWIAR_CLOUD_LAN=x["env"]["DEWIAR_CLOUD_LAN"])
import sitecall as SC  # noqa: E402
d = SC.call("/balance", timeout=10)
ok(d.get("images", {}).get("left") == 7, f"№1377: по имени отказ — пошёл домой и получил ответ: {d}")
ok(seen["paths"][:2] == ["/lan", "/balance"] and seen["auth"][0] == "" and seen["auth"][1] == "Bearer dw-k",
   f"дом сначала подтверждён подписью (без ключа), ключ — только потом: {seen['paths'][:2]}")
ok(SC.routes()[0][1] is True, "подтверждён — дальше сразу домой, без лишней попытки по имени")
try:
    SC.call("/boom", timeout=10); err = None
except SC.SiteError as e:
    err = e
ok(err is not None and err.code == 500 and "сломалось на сайте" in str(err), f"ошибка сайта — словами сайта, с кодом: {err}")
n0 = len(seen["paths"])
try:
    SC.call("/boom", timeout=10)
except SC.SiteError:
    pass
ok(seen["paths"][n0:].count("/boom") == 1, "ошибка сайта (запрос дошёл) — не повторяем другим путём")

# чужой сервер по тому же домашнему адресу: подпись не сходится — ключа не видит
SC._home.update(ok_until=0.0, bad_until=0.0)
Site.lid = "ff" * 16
n0 = len(seen["auth"])
try:
    SC.call("/balance", timeout=10); err = None
except SC.SiteError as e:
    err = e
ok(err is not None and err.code == 0 and "нет связи" in str(err), f"дом не подтвердился, по имени отказ — честно «нет связи»: {err}")
ok(not any(a for a in seen["auth"][n0:]), "чужой сервер по домашнему адресу ключа не получил")
Site.lid = LID

# ушли из дома: дома нет, по имени — работает
SC._home.update(ok_until=0.0, bad_until=0.0)
os.environ["DEWIAR_CLOUD_URL"] = HOME + "cloud.php?p="          # «по имени» снова открывается
os.environ["DEWIAR_CLOUD_LAN"] = json.dumps({"url": f"http://127.0.0.1:{dead}/dwrapp/cloud.php?p=", "base": f"http://127.0.0.1:{dead}/dwrapp/", "id": LID, "first": True})
d = SC.call("/balance", timeout=10)
ok(d.get("images", {}).get("left") == 7, "дом не отвечает (ушли) — по имени, без ошибки человеку")

# все встроенные плагины с облаком — через один путь
for p in ("photo", "artist", "cafe", "booking"):
    t = (ROOT / f"data/plugins/{p}/server.py").read_text(encoding="utf-8")
    ok("sitecall.call(" in t and "urlopen(" not in t and "httpx.post(" not in t, f"«{p}» ходит в облако через sitecall, своих запросов нет")
mc = (ROOT / "core/mcp.py").read_text(encoding="utf-8")
ok("net.home_of(" in mc and "net.moved_url(" in mc, "mcp: путь плагина — тот же, что у ядра (дом, переезд сайта)")
srv.shutdown()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
