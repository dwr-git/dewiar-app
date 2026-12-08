"""Плагин «Фото» (1.1.49; владелец 06.12: «плагин нужно обязательно сделать красивым и удобным», образец — NeuroTouch:
холст, пропорции и число, подсказка, «Волшебные команды», кисть-маска, несколько образцов, плёнка результатов):
— сервер плагина: что умеет облако, нарисовать (пропорции → размер, русская подсказка → английская мозгом облака),
  переделать (до 4 фото JPEG ≤ 1024, маска из прозрачности кисти; пустая маска — по всему кадру), история с подсказками,
  убрать — только свои картинки; все действия — только для страницы (помощнице не показываются);
— ядро даёт плагину вход в облако (CLOUD_PLUGINS); страница — только свои действия и файлы."""
import base64, io, json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
from PIL import Image  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def png(color, size=(32, 24), mode="RGB"):
    b = io.BytesIO(); Image.new(mode, size, color).save(b, "PNG"); return b.getvalue()


SEEN = []


class Cloud(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("p=")[-1]
        if p.startswith("/balance"):
            return self.reply({"percent": 90, "images": {"gen": True, "edit": True, "left": 27}})
        if p.startswith("/models"):
            return self.reply({"data": [{"id": "chat"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        p = self.path.split("p=")[-1]
        SEEN.append((p, body))
        if p.startswith("/chat/completions"):
            return self.reply({"choices": [{"message": {"content": "<think>hm</think>a red fox in a snowy forest at sunset"}}]})
        n = body.get("n", 1)
        self.reply({"data": [{"b64_json": base64.b64encode(png((200, 40, 40), (1152, 864))).decode()} for _ in range(n)]})


srv = ThreadingHTTPServer(("127.0.0.1", 0), Cloud); threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CLOUD_URL=f"http://127.0.0.1:{srv.server_port}/cloud.php?p=", DEWIAR_CLOUD_KEY="dw-k", DEWIAR_WORKSPACE=str(tmp / "ws"))
sys.path.insert(0, str(ROOT / "data/plugins/photo"))
sys.path.append(str(ROOT / "core"))   # ядро — в PYTHONPATH плагина, как в core/mcp.py (sitecall)
import server as P  # noqa: E402

ok(all((t.get("_meta") or {}).get("dewiar/page") for t in P.TOOLS), "все действия — только для страницы (у помощницы своё «Фото»)")
ok(P.status() == {"gen": True, "edit": True, "left": 27, "error": ""}, "что умеет облако — из /balance")
r = P.make("Рыжая лиса в снежном лесу на закате", "4:3", 2, "Лиса")
gen = [b for p, b in SEEN if p.startswith("/images/generations")][-1]
ok(gen["size"] == "1152x864" and gen["n"] == 2 and gen["prompt"] == "a red fox in a snowy forest at sunset", f"нарисовать: 4:3, два варианта, по-английски: {gen['prompt']}")
ok(len(r["items"]) == 2 and (tmp / "ws/Рисунки/Фото/Лиса 1.png").is_file() and r["items"][0]["thumb"].startswith("data:image/jpeg")
   and r["items"][0]["path"] == "Рисунки/Фото/Лиса 1.png", "готовое — в «Рисунки/Фото», с миниатюрой для плёнки")
meta = json.loads((tmp / "ws/Рисунки/Фото/Лиса 1.json").read_text(encoding="utf-8"))
ok(meta["prompt"].startswith("Рыжая лиса") and meta["prompt_en"].startswith("a red fox"), "рядом — подсказка (история)")
P.make("a calm lake", "1:1", 1, "Озеро")
ok([b for p, b in SEEN if p.startswith("/images/generations")][-1]["prompt"] == "a calm lake" and SEEN[-2][0] != "/chat/completions",
   "английская подсказка — без перевода")

big = "data:image/png;base64," + base64.b64encode(png((10, 120, 200), (3000, 2000))).decode()
ref = "data:image/png;base64," + base64.b64encode(png((250, 250, 0))).decode()
m = Image.new("RGBA", (300, 200), (0, 0, 0, 0)); m.paste((124, 140, 255, 140), (100, 50, 200, 150))
b = io.BytesIO(); m.save(b, "PNG"); mask = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
r = P.edit("Надень на меня платье со второго фото", [big, ref], mask, 1)
ed = [b for p, b in SEEN if p.startswith("/images/edits")][-1]
first = Image.open(io.BytesIO(base64.b64decode(ed["images"][0])))
mk = Image.open(io.BytesIO(base64.b64decode(ed["mask"])))
ok(len(ed["images"]) == 2 and first.format == "JPEG" and max(first.size) == 1024, f"переделать: два фото, первое ужато до 1024 — {first.size}")
ok(mk.mode == "L" and mk.getpixel((150, 100)) > 0 and mk.getpixel((10, 10)) == 0, "маска — из прозрачности кисти: отмеченное белое, остальное чёрное")
e = Image.new("RGBA", (30, 20), (0, 0, 0, 0)); b = io.BytesIO(); e.save(b, "PNG")
P.edit("make it brighter", [big], "data:image/png;base64," + base64.b64encode(b.getvalue()).decode(), 1)
ok("mask" not in [b for p, b in SEEN if p.startswith("/images/edits")][-1], "пустая маска — правка по всему кадру")
(tmp / "secret.txt").write_text("x", encoding="utf-8")
try:
    P.edit("x y z", [str(tmp / "secret.txt")]); bad = ""
except ValueError as e:
    bad = str(e)
ok("только из папки ассистента" in bad, "файл вне папки ассистента — нельзя")
h = P.history(10)["items"]
ok(len(h) == 5 and h[0]["name"].startswith("Правка") and any(x.get("prompt", "").startswith("Рыжая") for x in h), f"история: {len(h)} картинок, с подсказками")
ok(P.remove("Рисунки/Фото/Озеро.png")["ok"] and not (tmp / "ws/Рисунки/Фото/Озеро.png").exists(), "убрать свою картинку")
try:
    P.remove("../secret.txt"); bad = ""
except ValueError as e:
    bad = str(e)
ok("только свои" in bad, "чужое — не убирается")
os.environ["DEWIAR_CLOUD_KEY"] = ""
try:
    P.make("a cat"); bad = ""
except ValueError as e:
    bad = str(e)
ok("не подключено" in bad, "облака нет — понятные слова")

mcp = (ROOT / "core/mcp.py").read_text(encoding="utf-8")
ok('"photo")' in mcp.split("CLOUD_PLUGINS =")[1].split("\n")[0], "ядро даёт «Фото» вход в облако (только встроенному)")
ui = (ROOT / "data/plugins/photo/ui.html").read_text(encoding="utf-8")
calls = set(__import__("re").findall(r'run\("(\w+)"', ui))
ok(calls <= {t["name"] for t in P.TOOLS} and "fetch(" not in ui and "XMLHttpRequest" not in ui, f"страница — только свои действия, без сети: {sorted(calls)}")
ok(all(x in ui for x in ("Волшебные команды", "Размер", "Сколько вариантов", "Кисть", "Готовое", "Образцы", "Во весь экран")),
   "на странице (один экран, 08.12): команды, размер, число, кисть, образцы, лента, во весь экран")
manifest = json.loads((ROOT / "data/plugins/photo/plugin.json").read_text(encoding="utf-8"))
ok(manifest["ui"]["folder"] == "Рисунки/Фото" and not manifest["words"], "папка плагина — «Рисунки/Фото»; слов нет — в разговоре рисует действие ядра")

# облако научилось рисовать — кабинет «Фото» ставится сам, один раз
sys.path.insert(0, str(ROOT / "core"))
os.environ.setdefault("DEWIAR_CONFIG_DIR", str(tmp / "cfg")); os.environ.setdefault("DEWIAR_STATE_DIR", str(tmp / "st"))
import types  # noqa: E402
import settings as S  # noqa: E402
import engine as E  # noqa: E402
st = S.Settings(tmp / "cfg" / "s.json")
cmds = []
eng = types.SimpleNamespace(s=st, plugins=types.SimpleNamespace(items={"photo": {}}), command=lambda c, a: cmds.append((c, a)))
E.Engine._photo_auto(eng, {"gen": False})
ok(not cmds, "облако не рисует — «Фото» не ставим")
E.Engine._photo_auto(eng, {"gen": True, "edit": True})
ok(cmds == [("plugin_install", {"id": "photo"})] and st.get("cloud", "photo_auto") is True, "облако рисует — «Фото» поставлен сам")
E.Engine._photo_auto(eng, {"gen": True})
ok(len(cmds) == 1, "удалили — сам не вернётся (один раз)")
cl = (ROOT / "core/cloud.py").read_text(encoding="utf-8")
ok('getattr(self, "on_img", None)' in cl and "self.cloud.on_img = self._photo_auto" in (ROOT / "core/engine.py").read_text(encoding="utf-8"),
   "узнаёт с каждым зарядом облака")
srv.shutdown()
sys.exit(1 if fails else 0)
