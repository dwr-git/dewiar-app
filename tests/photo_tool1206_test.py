"""«Фото» в разговоре (1.1.48; владелец 06.12: «прикрепить фото к Лире и попросить что-то с ним сделать — и получить в ответ
переделанное»; «Лира должна понимать, доступна ли генерация»; «нужно будет всегда переводить на английский»):
— действие photo есть у модели, только когда облако умеет рисовать (cloud.img.gen) — иначе его нет вовсе, и честный отказ;
— make: размер по пропорциям, готовое — в «Рисунки» и сразу на экран (миниатюра и крупно);
— edit: приложенное фото (Входящие/…) и образцы уходят JPEG до 1024 точек, маска — отдельно; правки облако не умеет —
  честно, не делает вид;
— русская подсказка переводится на английский тем же мозгом; английская — как есть;
— «Художник»: «как фото» не предлагается, когда рисует «Фото» ядра (одна функция — одно место)."""
import base64, io, json, os, sys, tempfile, threading, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg"); os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st")
from PIL import Image  # noqa: E402
import tools_photo as P  # noqa: E402
from tools_base import ToolError  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def png(color, size=(64, 48)):
    b = io.BytesIO(); Image.new("RGB", size, color).save(b, "PNG"); return b.getvalue()


SEEN = []


class Cloud(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        SEEN.append((self.path, body, self.headers.get("Authorization")))
        n = body.get("n", 1)
        out = json.dumps({"data": [{"b64_json": base64.b64encode(png((200, 30, 30), (1344, 768))).decode()} for _ in range(n)]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out)))
        self.end_headers(); self.wfile.write(out)


srv = ThreadingHTTPServer(("127.0.0.1", 0), Cloud); threading.Thread(target=srv.serve_forever, daemon=True).start()
import settings as S  # noqa: E402
s = S.Settings(tmp / "cfg" / "settings.json")
s.update({"cloud": {"key": "dw-test-key", "url": f"http://127.0.0.1:{srv.server_port}/cloud.php", "img": {"gen": False, "edit": False}}})


class WS:
    root = tmp / "ws"

    def ensure(self):
        self.root.mkdir(parents=True, exist_ok=True); return self.root


ws = WS(); ws.ensure(); (ws.root / "Входящие").mkdir()
(ws.root / "Входящие" / "я.jpg").write_bytes(png((10, 120, 200), (3000, 2000)))
(ws.root / "Входящие" / "платье.png").write_bytes(png((250, 250, 0)))
(ws.root / "Входящие" / "маска.png").write_bytes(png((255, 255, 255)))
shown = []
eng = types.SimpleNamespace(show_media=lambda items, cap="": shown.append((items, cap)))
ctx = {"settings": s, "workspace": ws, "engine": eng, "_ask": lambda sys_, u: "a red fox in a snowy forest, golden hour"}

# ---------- облако не умеет — действия нет, честный отказ ----------
import tools as T  # noqa: E402
tb = T.Toolbox(s, None)
ok(not tb.policy("photo")[0] and "photo" not in [x["name"] for x in tb.specs("нарисуй лису")], "облако не рисует — действия «Фото» у модели нет")
try:
    P.t_photo({"op": "make", "prompt": "a fox"}, ctx); bad = ""
except ToolError as e:
    bad = str(e)
ok("не умеет" in bad and "не обещай" in bad, f"и если всё же вызвали — честно: {bad[:70]}")

s.update({"cloud": {"img": {"gen": True, "edit": False}}})
ok(tb.policy("photo")[0] and "photo" in [x["name"] for x in tb.specs("нарисуй лису в снегу")], "облако рисует — «Фото» есть, к просьбе «нарисуй»")
ok("photo" not in [x["name"] for x in T.Toolbox(s, None).specs("какая погода завтра")], "в обычном вопросе — не мешает (подбирается по словам)")

# ---------- make ----------
r = P.t_photo({"op": "make", "prompt": "Рыжая лиса в снежном лесу, золотой час", "aspect": "16:9", "title": "Лиса"}, ctx)
path, body, auth = SEEN[-1]
ok(path.endswith("p=/images/generations") and body["size"] == "1344x768" and body["prompt"].startswith("a red fox") and auth == "Bearer dw-test-key",
   f"нарисовать: 16:9, подсказка переведена на английский — {body['prompt'][:40]!r}")
ok((ws.root / "Рисунки" / "Фото" / "Лиса.png").read_bytes()[:4] == b"\x89PNG" and "Рисунки/Фото/Лиса.png" in r and "на экране" in r, f"сохранено в «Рисунки»: {r[:90]}")
items = shown[-1][0]
ok(items and items[0]["src"].startswith("data:image/jpeg;base64,") and items[0]["full"].startswith("data:image/jpeg") and items[0]["path"] == "Рисунки/Фото/Лиса.png",
   "и сразу на экране: миниатюра и крупно")
P.t_photo({"op": "make", "prompt": "a cozy cabin", "title": "Лиса", "count": 2}, ctx)
ok((ws.root / "Рисунки" / "Фото" / "Лиса 1.png").is_file() and (ws.root / "Рисунки" / "Фото" / "Лиса 2.png").is_file() and SEEN[-1][1]["n"] == 2
   and SEEN[-1][1]["prompt"] == "a cozy cabin", "две картинки — две файла, прежние не затёрты; английская подсказка — как есть")

# ---------- edit ----------
try:
    P.t_photo({"op": "edit", "prompt": "make my hair blue", "files": ["Входящие/я.jpg"]}, ctx); bad = ""
except ToolError as e:
    bad = str(e)
ok("Править фото" in bad and "не умеет" in bad, "облако только рисует — правку честно не обещает")
s.update({"cloud": {"img": {"gen": True, "edit": True}}})
r = P.t_photo({"op": "edit", "prompt": "put the dress from the second photo on me", "files": ["Входящие/я.jpg", "платье.png"],
               "mask": "Входящие/маска.png", "title": "Я в платье"}, ctx)
path, body, _ = SEEN[-1]
first = Image.open(io.BytesIO(base64.b64decode(body["images"][0])))
ok(path.endswith("p=/images/edits") and len(body["images"]) == 2 and first.format == "JPEG" and max(first.size) == 1024 and body.get("mask")
   and "size" not in body, f"правка: два фото (первое ужато до 1024, JPEG) и маска — {first.size}")
ok("Переделала фото" in r and (ws.root / "Рисунки" / "Фото" / "Я в платье.png").is_file(), "переделанное — в «Рисунки»")
# №1371 (07.12): «создай на основе прикреплённого изображения логотип» — модель звала make с files; это правка по фото
P.t_photo({"op": "make", "prompt": "industrial company logo based on the attached tower", "files": ["Входящие/я.jpg"], "title": "Логотип"}, ctx)
ok(SEEN[-1][0].endswith("p=/images/edits") and len(SEEN[-1][1]["images"]) == 1, "make с приложенным фото — правка по нему (облако видит фото)")
# галерея «Рисунков» («Художник») видит и картинки из «Рисунки/Фото» — «в галерее ничего нет» (№1371)
import importlib.util  # noqa: E402
_sp = importlib.util.spec_from_file_location("artist_server", ROOT / "data/plugins/artist/server.py")
AS = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(AS)
gal = AS.all_works(ws.root / "Рисунки")
ok(any(w["title"] == "Логотип" and w["file"].startswith("Фото/") for w in gal) and not any("Фоны" in w["file"] for w in gal),
   f"галерея «Рисунков» — и картинки из «Рисунки/Фото»: {[w['title'] for w in gal][:6]}")
try:
    P.t_photo({"op": "edit", "prompt": "x y z", "files": ["Входящие/нет.jpg"]}, ctx); bad = ""
except ToolError as e:
    bad = str(e)
ok("не нашла фото" in bad and "Вложения" in bad, "нет такого фото — подсказка, где взять путь")
(tmp / "secret.txt").write_text("пароль", encoding="utf-8")
ok(P._find(ws, str(tmp / "secret.txt")) is None, "в облако уходят только картинки")

# ---------- перевод ----------
ok(P.to_english("a cat", s, lambda *a: "ignored") == "a cat", "английская подсказка — без перевода")
ok(P.to_english("кот на крыше", s, lambda *a: "English: a cat on a roof") == "a cat on a roof", "русская — переводится")
ok(P.to_english("кот на крыше", s, lambda *a: (_ for _ in ()).throw(RuntimeError("нет мозга"))) == "кот на крыше", "перевод не вышел — как есть")

# ---------- «Художник» ----------
tb.mcp = types.SimpleNamespace(specs=lambda: [{"name": "mcp_artist_art_photo", "description": "", "parameters": {}},
                                              {"name": "mcp_artist_art_draw", "description": "", "parameters": {}}],
                               has=lambda n: n.startswith("mcp_artist"), server_of=lambda n: "artist", needs_confirm=lambda n: False)
names = [x["name"] for x in tb.specs(None)]
ok("mcp_artist_art_photo" not in names and "mcp_artist_art_draw" in names, "«Художник»: «как фото» не предлагается — рисует «Фото» ядра")
tb.mcp.specs = lambda: [{"name": "mcp_artist_art_photo", "description": "", "parameters": {}},
                        {"name": "mcp_artist_art_draw", "description": "", "parameters": {}},
                        {"name": "mcp_artist_art_animate", "description": "", "parameters": {}}]
tb.mcp._index = None
def names_for(t):
    tb.s.update({"tools": {"slim": False}})
    return [x["name"] for x in tb.specs(t)]
n1 = names_for("Нарисуй рыжую лису в снежном лесу")
n2 = names_for("Нарисуй логотип для кофейни")
ok("photo" in n1 and "mcp_artist_art_draw" not in n1, "07.12: «нарисуй лису» — «Фото», не векторный «Художник»")
ok("mcp_artist_art_draw" in n2 and "mcp_artist_art_animate" in n2, "логотип, открытка, анимация — «Художник» как был")
n3 = names_for("Сделай баннер для ютуба с надписью «Готовим с Аней»")
ok("photo" in n3 and "mcp_artist_art_draw" not in n3, "1.1.50: баннер, обложка, надпись — «Рисунки» (photo с format), не SVG «Художника»")
s.update({"cloud": {"img": {"gen": False, "edit": False}}})
names = [x["name"] for x in tb.specs(None)]
ok("mcp_artist_art_photo" in names, "облако не рисует — «Художник» как был")
ok("mcp_artist_art_draw" in names_for("Нарисуй рыжую лису"), "облако не рисует — «нарисуй» рисует «Художник»")
srv.shutdown()
sys.exit(1 if fails else 0)
