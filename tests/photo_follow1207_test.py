"""Картинка — гарантия программы (владелец 07.12):
— 00:4x: картинка на экране, «сделай в полный рост, а платье — зелёным» без вложения — Лира ничего не вызвала и сказала
  «сделала»; потом «Поправлюсь: на самом деле это не сделано — сделала в полный рост…» (каша);
— 00:52: «Сгенерируй фото … девушки в зелёном платье» — «Готово, фото на экране» без единого действия, и поправка
  «…не сделано — Утверждение о том, что фото готово…».
Теперь: просьба нарисовать (или поправить только что нарисованное) + «сделала / сделаю» без photo — рисует программа;
правка без вложения — последняя картинка Лиры; поправка «Каркаса хода» — частью фразы, без «Утверждение о том, что»."""
import base64, io, json, os, sys, tempfile, threading, time, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp())
os.environ.setdefault("DEWIAR_CONFIG_DIR", str(tmp / "cfg")); os.environ.setdefault("DEWIAR_STATE_DIR", str(tmp / "st"))
from PIL import Image  # noqa: E402
import tools_photo as T  # noqa: E402
import ledger as L  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


SEEN = []


class Cloud(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        SEEN.append((self.path.split("p=")[-1], body))
        b = io.BytesIO(); Image.new("RGB", (64, 64), (20, 160, 60)).save(b, "PNG")
        out = json.dumps({"data": [{"b64_json": base64.b64encode(b.getvalue()).decode()}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out)))
        self.end_headers(); self.wfile.write(out)


srv = ThreadingHTTPServer(("127.0.0.1", 0), Cloud); threading.Thread(target=srv.serve_forever, daemon=True).start()
ws = types.SimpleNamespace(root=tmp / "ws", ensure=lambda: tmp / "ws")
(tmp / "ws").mkdir()

# что считается просьбой
GIRL = "Сгенерируй фото очень красивой девушки в облегающем зеленом платье в полный рост"
FOLLOW = "Прошу сделать в полный рост девушку, а платье сделать зеленым!"
ok(T.photo_asked(GIRL, ws) == "make" and T.photo_asked("Нарисуй кота на крыше", ws) == "make", "«сгенерируй фото…», «нарисуй кота» — нарисовать")
ok(T.photo_asked("Можешь нарисовать кота?", ws) == "", "вопрос «можешь нарисовать?» — не просьба")
ok(T.photo_asked(FOLLOW, ws) == "", "«а платье — зелёным» без недавней картинки — не про фото")
ok(all(T.photo_asked(x, ws) == "" for x in ("Поставь будильник на 7", "Сделай заметку про обои", "Сделай напоминание купить фото-рамку")),
   "дела, заметки, напоминания — не картинка")


class S:
    def __init__(self, d):
        self.d = d

    def get(self, sec, key=None):
        v = self.d.get(sec) or {}
        return v if key is None else v.get(key)

    def active_llm(self):
        return None


st = S({"cloud": {"url": f"http://127.0.0.1:{srv.server_port}/cloud.php?p=", "key": "dw-k", "img": {"gen": True, "edit": True}}})
ctx = {"settings": st, "workspace": ws, "_ask": lambda s_, u: "a girl in a green dress, full length"}
T.t_photo({"op": "make", "prompt": "a girl in a red dress", "title": "Девушка"}, ctx)
ok(T.LAST.get("path", "").endswith("Рисунки/Фото/Девушка.png"), "нарисованное запомнено как последняя картинка")
ok(T.photo_asked(FOLLOW, ws) == "edit", "после картинки «а платье — зелёным» — переделать её")
T.t_photo({"op": "edit", "prompt": FOLLOW}, ctx)
ed = [b for p, b in SEEN if p.startswith("/images/edits")]
ok(len(ed) == 1 and len(ed[0]["images"]) == 1, "правка без вложения — берётся последняя картинка Лиры")
T.LAST.clear()
old = time.time() - 2 * 3600
for f in (tmp / "ws/Рисунки/Фото").glob("*.png"):
    os.utime(f, (old, old))
ok(T.last_picture(ws) is None and T.photo_asked(FOLLOW, ws) == "", "картинке больше получаса — «последней» нет")
try:
    T.t_photo({"op": "edit", "prompt": FOLLOW}, ctx); bad = ""
except Exception as e:  # noqa: BLE001
    bad = str(e)
ok("не приложено" in bad and "приложить" in bad, f"нечего править — честно и с подсказкой: {bad[:80]}")

# №1365 (07.12): «создай на основе прикреплённого изображения логотип» — приложенное фото переделать, а не нарисовать новое
ATT = "\n\nВложения:\n[Картинка «IMG_1.jpg» — приложена ниже, сохранена: Входящие/IMG_1 (2).jpg]"
ok(T.attached_images("логотип" + ATT) == ["Входящие/IMG_1 (2).jpg"], "путь приложенного фото — из «Вложения»")
ok(T.photo_asked("создай на основе прикрепленного изображения логотип для промышленной компании" + ATT) == "edit",
   "«логотип на основе приложенного» — переделать приложенное")
ok(all(T.photo_asked(x + ATT) == "" for x in ("Сделай таблицу из этого скриншота", "распознай текст с этой картинки и сделай документ",
                                               "Что на этом фото?")), "таблица, текст, вопрос о фото — не картинка")
src_eb = (ROOT / "core/engine_brain.py").read_text(encoding="utf-8")
ok('args["files"] = tools_photo.attached_images(said)' in src_eb, "программа правит именно приложенное фото")

# «Каркас хода»: утверждение — частью фразы
ok(L.parse('{"unbacked": ["Утверждение о том, что фото готово и находится на экране и в «Рисунках»."]}')
   == ["фото готово и находится на экране и в «Рисунках»"], "«Утверждение о том, что…» убрано, кавычки целы")
ok(L.parse('{"unbacked": ["будильник на 7"]}') == ["будильник на 7"], "обычное утверждение — как было")
ok(L.backed("Нарисовала!", [{"name": "photo", "ok": True}]) or not L.MAYBE.search("Нарисовала!"), "«нарисовала» с photo — подкреплено")

# программа рисует за модель
import engine_brain as EB  # noqa: E402
put = []
emits = []
eng = types.SimpleNamespace(s=st, workspace=ws, emit=lambda *a, **k: emits.append(k), show_media=lambda *a: None,
                            PIC_SAID=EB.BrainMixin.PIC_SAID if hasattr(EB, "BrainMixin") else None)
cls = next(c for c in vars(EB).values() if isinstance(c, type) and hasattr(c, "_photo_for_model"))
eng.PIC_SAID, eng.PIC_NO = cls.PIC_SAID, cls.PIC_NO
q = types.SimpleNamespace(put=put.append)
n0 = len([1 for p, _ in SEEN if p.startswith("/images/generations")])
turn = types.SimpleNamespace(full="Сделаю, но без откровенности — элегантный образ. Готово, фото на экране и в «Рисунках».")
called = set()
r = cls._photo_for_model(eng, GIRL, turn, called, q)
gens = [b for p, b in SEEN if p.startswith("/images/generations")]
ok(len(gens) == n0 + 1 and "photo" in called and not r, "сказала «готово» без photo — нарисовала программа")
ok(any(e.get("name") == "photo" and e.get("status") == "done" for e in emits), "в журнал хода — как действие (рентген, «Каркас хода»)")
ok(turn.full.endswith("«Рисунках»."), "ответ уже говорит «на экране» — лишнего не добавлено")
turn = types.SimpleNamespace(full="Не могу сделать такое фото, давай иначе.")
called = set()
ok(not cls._photo_for_model(eng, GIRL, turn, called, q) and not called, "отказ модели — программа не рисует поверх")
turn = types.SimpleNamespace(full="Какой стиль хочешь — фото или рисунок?")
ok(not cls._photo_for_model(eng, GIRL, turn, set(), q), "переспросила — ждём ответа")
st.d["cloud"]["key"] = ""
turn = types.SimpleNamespace(full="Готово!")
ok(not cls._photo_for_model(eng, GIRL, turn, set(), q) and turn.full == "Готово!", "облако не рисует — не трогаем (скажет «Каркас хода»)")
st.d["cloud"]["key"] = "dw-k"
srv.shutdown(); srv.server_close()
turn = types.SimpleNamespace(full="Готово, нарисовала.")
put.clear()
r = cls._photo_for_model(eng, GIRL, turn, set(), q)
ok(r and put and put[0].startswith("Поправлюсь: картинку я на самом деле не нарисовала —") and put[0].endswith("Попробовать ещё раз?"),
   f"генератор не ответил — одна понятная фраза: {put[:1]}")
src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._photo_for_model(text, turn, called, sentences)" in src and "not pic_failed_" in src, "ход: рисует до «Каркаса хода», поправка — одна")
sys.exit(1 if fails else 0)
