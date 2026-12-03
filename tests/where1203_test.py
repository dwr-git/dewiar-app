"""«Где сейчас Лира» (владелец 03.12: «где-то лежит текстовый файлик, и мы в нём просто меняем домен на другой»; подпись —
ключом Android). Проверяем: настоящий where.txt проходит проверку на компьютере и телефоне, подменённый — нет; новый
адрес из подписанного файла уводит все запросы к dewiar.pro (и поддоменам, и «Канал Лиры») туда; старый файл из кэша
не откатывает; dewiar.pro в файле — переезда нет."""
import base64, http.server, json, os, re, subprocess, sys, tempfile, threading, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)


import where  # noqa: E402
real = (ROOT / "where.txt").read_text(encoding="utf-8")
ok(where.parse(real) == {"host": "dewiar.pro", "since": where.parse(real)["since"]}, "where.txt в репозитории подписан ключом Android и называет dewiar.pro")
ok(where.parse(real.replace("host=dewiar.pro", "host=evil-lira.com")) is None, "адрес подменили — подпись не сходится, файл ничего не значит")
ok(where.parse(real.replace("since=", "since=1")) is None and where.parse("") is None and where.parse("host=x.com\nsince=2026-01-01\nsig=AAAA") is None,
   "испорченный или пустой файл — ничего")
st = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'core'); import where; print(where.PUB_N.bit_length())"], cwd=ROOT, capture_output=True, text=True)
ok(st.stdout.strip() == "3072", "открытая часть — RSA 3072 (ключ подписи Android)")

# ---------- свой ключ для проверки переезда (настоящий закрытый ключ есть только у владельца) ----------
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402
k = rsa.generate_private_key(public_exponent=65537, key_size=3072)
where.PUB_N = k.public_key().public_numbers().n


def signed(host, since):
    m = where.body(host, since)
    return m.decode() + "sig=" + base64.b64encode(k.sign(m, padding.PKCS1v15(), hashes.SHA256())).decode() + "\n"


import net  # noqa: E402
import httpx  # noqa: E402
net.install()
tmp = Path(tempfile.mkdtemp())
served = {"text": signed("lira-new.example", "2026-12-05")}
w = where.Watch(tmp, net.set_moved, get=lambda u: served["text"])
ok(w.check() and net.moved() == "lira-new.example", f"подписанный файл с новым адресом — сеть идёт туда: {net.moved()!r}")
ok(json.loads((tmp / "where.json").read_text())["host"] == "lira-new.example", "адрес запомнен")
w2 = where.Watch(tmp, lambda h: seen.append(h), get=lambda u: "") if (seen := []) is not None else None
ok(seen == ["lira-new.example"], "после перезапуска — сразу новый адрес, ещё до сети")
served["text"] = signed("dewiar.pro", "2026-12-01")
w.check()
ok(net.moved() == "lira-new.example", "файл старее известного (кэш GitHub) — не откатываемся")
served["text"] = signed("dewiar.pro", "2026-12-09")
w.check()
ok(net.moved() == "", "вернули dewiar.pro — переезда нет")

# ---------- запросы к dewiar.pro уходят на новый адрес (здесь — свой сервер на 127.0.0.1) ----------
hits = []


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        hits.append((self.path, self.headers.get("Host")))
        b = b"ok"; self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
P = srv.server_address[1]
net.set_moved("127.0.0.1")
with httpx.Client(timeout=5) as c:
    r = c.get(f"http://dewiar.pro:{P}/dwrapp/cloud.php?p=/ping")
ok(r.status_code == 200 and hits and hits[-1][0] == "/dwrapp/cloud.php?p=/ping" and hits[-1][1] == f"127.0.0.1:{P}",
   f"https://dewiar.pro/… — тот же путь на новом адресе, заголовок Host новый: {hits[-1:]}")
net.set_moved("lira-new.example")
ok(net.moved_url("https://ivan.dewiar.pro/x?a=1") == "https://ivan.lira-new.example/x?a=1" and net.moved_url("https://github.com/a") == "https://github.com/a",
   "сайты людей (имя.dewiar.pro) — тоже; чужие адреса не трогаем")
import chan  # noqa: E402
ok(chan.relay_url("https://dewiar.pro/dwrapp/cloud.php?p=") == "wss://lira-new.example/dwrapp/relay/chan", "«Канал Лиры» — на новом адресе")
net.set_moved("")
ok(net.moved_url("https://dewiar.pro/x") == "https://dewiar.pro/x", "без переезда — всё как было")
srv.shutdown()

# ---------- телефон: та же проверка подписи (BigInt) и подмена адреса ----------
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
cut = lambda a, b: app[app.index(a):app.index(b, app.index(a))]  # noqa: E731
JS = ("globalThis.window = globalThis; const D = { pref: () => '' };\n" + (ROOT / "ui/assets/closecrypto.js").read_text(encoding="utf-8") + "\n"
      + cut("const WHERE_BASE", "function http(") + "\n" + cut("const WHERE_URLS", "async function whereCheck") + r"""
const real = require('fs').readFileSync(process.argv[1], 'utf8');
const out = { real: whereParse(real), fake: whereParse(real.replace('host=dewiar.pro', 'host=evil-lira.com')) };
whereHost = 'lira-new.example';
out.url = movedUrl('https://dewiar.pro/dwrapp/cloud.php?p=/x'); out.sub = movedUrl('https://ivan.dewiar.pro/'); out.other = movedUrl('https://api.openai.com/v1');
console.log(JSON.stringify(out));""")
r = subprocess.run(["node", "-e", JS, str(ROOT / "where.txt")], capture_output=True, text=True, timeout=60)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:  # noqa: BLE001
    o = {}; print(r.stderr[-600:])
ok((o.get("real") or {}).get("host") == "dewiar.pro" and o.get("fake") is None, f"телефон: настоящий файл проходит, подменённый — нет: {o.get('real')}, {o.get('fake')}")
ok(o.get("url") == "https://lira-new.example/dwrapp/cloud.php?p=/x" and o.get("sub") == "https://ivan.lira-new.example/" and o.get("other") == "https://api.openai.com/v1",
   f"телефон: запросы к dewiar.pro — на новый адрес, чужие — как были: {o}")
ok("url = movedUrl(url);" in app and "whereHost].concat(extra" in app, "телефон: все запросы идут через movedUrl, прокси Dewiar знает новый адрес")
eng = (ROOT / "core/engine.py").read_text(encoding="utf-8")
ok("where.Watch(_SD, net.set_moved).loop" in eng, "ядро проверяет where.txt раз в сутки")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
