"""№1477 (14.12, школьный компьютер, прокси в настройках Windows): «Dewiar не запускается» — окна не достучались до своего
ядра: «ядро не ответило (proxy rejected connection: HTTP 403)». websockets с 15-й версии сам берёт прокси системы, и даже
ws://127.0.0.1 шёл через школьный прокси. Слой: связь окон и экзамена со своим ядром — мимо прокси (ui/wslocal.py)."""
import os, re, sys, threading
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "ui"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from websockets.sync.server import serve  # noqa: E402
import wslocal  # noqa: E402

srv = serve(lambda ws: ws.send("hello:" + ws.recv()), "127.0.0.1", 0)
port = srv.socket.getsockname()[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
for k in ("no_proxy", "NO_PROXY"):
    os.environ.pop(k, None)
os.environ.update(http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9", all_proxy="http://127.0.0.1:9")
try:
    with wslocal.connect(f"ws://127.0.0.1:{port}", open_timeout=3, close_timeout=1) as ws:
        ws.send("core"); got = ws.recv()
except Exception as e:  # noqa: BLE001
    got = f"ошибка: {e}"
ok(got == "hello:core", f"прокси в системе (неработающий) — окна всё равно говорят со своим ядром: {got}")
srv.shutdown()
src = "\n".join((ROOT / f).read_text(encoding="utf-8") for f in ("ui/app.py", "ui/winshell.py"))
ok("from websockets.sync.client import connect" not in src and src.count("from wslocal import connect") >= 4,
   "все подключения окон к ядру — через wslocal (мимо прокси)")
ok("proxy=None" in (ROOT / "core/exam.py").read_text(encoding="utf-8"), "экзамен к ядру — тоже мимо прокси")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
