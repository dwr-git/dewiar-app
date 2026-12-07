"""Обложки и баннеры (1.1.50; владелец 07.12: «люди уже просят — баннеры для соцсетей и YouTube: подготовить пропорции
или шаблоны… чтобы я действительно мог создать обложку для ютуб-канала легко и просто»):
— core/banner.py: форматы площадок (шапка YouTube 2560×1440 с безопасной зоной 1546×423 и др.), ровно нужный размер,
  надпись программой — в безопасной зоне, строки ровные, без одиноких «до»; кириллица и латиница вместе;
— плагин «Фото»: photo_banner — фон генератором без букв, надпись программой; «обновить надпись» — тот же файл, без
  нового фона (облако не зовётся); photo_formats; из плёнки обложка открывается с надписью;
— страница: режим «Обложка и баннер» — форматы карточками, надпись, шрифт, место, рамка «видно везде»."""
import base64, io, json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
from PIL import Image  # noqa: E402
import banner as B  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def noisy(size):
    """Фон «как у генератора»: пёстрый, светлый сверху — надпись должна читаться и на нём."""
    im = Image.linear_gradient("L").resize(size).convert("RGB")
    return Image.merge("RGB", [im.getchannel(0), Image.effect_noise(size, 60).point(lambda v: v // 2 + 90), im.getchannel(0).point(lambda v: 255 - v)])


# форматы
ok(B.FORMATS["yt_banner"]["size"] == (2560, 1440) and B.safe_box("yt_banner", (2560, 1440)) == (507, 508, 2053, 932),
   "шапка YouTube 2560×1440, безопасная зона — середина 1546×424")
ok(all(w % 16 == 0 and h % 16 == 0 and max(w, h) <= 1536 for f in B.FORMATS.values() for w, h in [f["gen"]]),
   "генератору — стороны кратны 16 и не больше 1536")
ok(all(abs(f["gen"][0] / f["gen"][1] - f["size"][0] / f["size"][1]) < .03 for f in B.FORMATS.values()), "пропорции фона — как у формата (обрезка не съест главное)")
# владелец 07.12, 13:41: «для инстаграм ещё нужно обязательно, можно ещё популярные площадки»
ok(B.FORMATS["ig_square"]["size"] == (1080, 1080) and B.FORMATS["ig_post"]["size"] == (1080, 1350) and "TikTok" in B.FORMATS["story"]["name"]
   and B.FORMATS["fb_cover"]["size"] == (1640, 624), "Instagram — квадрат, 4:5, сторис и Reels (и TikTok); обложка Facebook")
ok([B.guess(t)[0] for t in ("квадратный пост в инсту", "пост для инстаграм", "обложку для фейсбука «Кафе»", "видео для тиктока")]
   == ["ig_square", "ig_post", "fb_cover", "story"], "словами: квадрат, инстаграм, фейсбук, тикток")
import json as _j, re as _re  # noqa: E402
_enum = _re.search(r'"format": \{"type": "string", "enum": (\[[^\]]*\])', (ROOT / "core/tools.py").read_text(encoding="utf-8"))
ok(_enum and sorted(_j.loads(_enum.group(1))) == sorted(B.FORMATS), "у действия photo — все форматы")
pub = B.formats_public()
ok([f["id"] for f in pub][:2] == ["yt_banner", "yt_thumb"] and all(f["hint"] and f["w"] for f in pub), "страница получает форматы с подсказками")
ok("no text" in B.bg_prompt("a cozy kitchen", "yt_banner") and "no letters" in B.bg_prompt("x", "avatar"), "фон просим без букв и логотипов")

# надпись: точный размер, только в безопасной зоне, на месте
bg = noisy((1536, 864))
plain = B.compose(bg, "yt_banner")
im = B.compose(bg, "yt_banner", "Готовим с Аней", "Простые рецепты каждую неделю · New", "bright", "center")
ok(im.size == (2560, 1440) and plain.size == (2560, 1440), "готовая шапка — ровно 2560×1440")
dark = Image.new("RGB", (1536, 864), (0, 0, 0))            # на чёрном видно только буквы (затемнение и тень — не в счёт)
bb = B.compose(dark, "yt_banner", "Готовим с Аней", "Простые рецепты каждую неделю · New", "bright", "center").convert("L").point(lambda v: 255 if v > 120 else 0).getbbox()
x0, y0, x1, y1 = B.safe_box("yt_banner", (2560, 1440))
ok(bb and bb[0] >= x0 - 40 and bb[2] <= x1 + 40 and bb[1] >= y0 - 40 and bb[3] <= y1 + 40, f"буквы — в безопасной зоне (видно на телефоне): {bb}")
ok(bb and (bb[2] - bb[0]) > (x1 - x0) * .45, "надпись крупная — не мелкий текст посреди шапки")
left = B.compose(dark, "yt_banner", "Готовим с Аней", "", "strict", "left").convert("L").point(lambda v: 255 if v > 120 else 0).getbbox()
ok(left and left[0] < x0 + 120 and left[0] < bb[0], "«Слева» — надпись у левого края зоны")
ok(B.compose(bg, "avatar", "АН").size == (800, 800) and B.compose(noisy((864, 1536)), "story", "Розыгрыш").size == (1080, 1920), "аватар 800×800, сторис 1080×1920")
fc = B.face("elegant", 120)
lines = B.wrap("Розыгрыш до пятницы", fc, 900, 3)
ok(lines and len(lines) == 2 and lines[0].endswith("Розыгрыш"), f"строки ровные, без одинокого «до»: {lines}")
ok(B.face("bright", 60).width("Dewiar Лира") > B.face("bright", 60).width("Лира") + 100, "кириллица и латиница в одной строке — обе шрифтом студии")
ok(B.compose(bg, "yt_thumb", "Очень длинное название " * 6, "и подпись " * 20).size == (1280, 720), "длинная надпись не ломает — уменьшается")

# плагин «Фото»: обложка, «обновить надпись» без нового фона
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
        if p.startswith("/models"):
            return self.reply({"data": [{"id": "chat"}]})
        return self.reply({"images": {"gen": True, "edit": True, "left": 9}})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        p = self.path.split("p=")[-1]
        SEEN.append((p, body))
        if p.startswith("/chat/completions"):
            return self.reply({"choices": [{"message": {"content": "a cozy kitchen in the morning, fresh vegetables"}}]})
        w, h = map(int, body.get("size", "1024x1024").split("x"))
        b = io.BytesIO(); noisy((w, h)).save(b, "PNG")
        self.reply({"data": [{"b64_json": base64.b64encode(b.getvalue()).decode()}]})


srv = ThreadingHTTPServer(("127.0.0.1", 0), Cloud); threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CLOUD_URL=f"http://127.0.0.1:{srv.server_port}/cloud.php?p=", DEWIAR_CLOUD_KEY="dw-k", DEWIAR_WORKSPACE=str(tmp / "ws"))
sys.path.insert(0, str(ROOT / "data/plugins/photo"))
import server as P  # noqa: E402
names = [t["name"] for t in P.TOOLS]
ok("photo_banner" in names and "photo_formats" in names and all((t.get("_meta") or {}).get("dewiar/page") for t in P.TOOLS),
   "обложки — действия только для страницы")
ok(len(P.run("photo_formats", {})["formats"]) == len(B.FORMATS) and P.run("photo_formats", {})["fonts"][0]["name"] == "Яркий", "форматы и шрифты — странице")
r = P.run("photo_banner", {"fmt": "yt_banner", "prompt": "Уютная кухня утром", "title": "Готовим с Аней", "sub": "Рецепты каждую неделю"})
gen = [b for p, b in SEEN if p.startswith("/images/generations")]
it = r["items"][0]
ok(len(gen) == 1 and gen[0]["size"] == "1536x864" and "no text" in gen[0]["prompt"] and "kitchen" in gen[0]["prompt"],
   f"фон — генератором 16:9, без букв, подсказка по-английски: {gen[0]['size'] if gen else None}")
ok(it["w"] == 2560 and it["h"] == 1440 and it["path"].startswith("Рисунки/Фото/") and r["bg"].startswith("Рисунки/Фото/Фоны/"),
   f"шапка 2560×1440 в «Рисунки/Фото», фон отдельно в «Фоны»: {it['path']}, {r['bg']}")
ok(it.get("banner", {}).get("title") == "Готовим с Аней" and it["banner"]["bg"] == r["bg"], "у обложки в плёнке — её надпись и фон (откроется снова)")
r2 = P.run("photo_banner", {"fmt": "yt_banner", "title": "Готовим с Машей", "bg": r["bg"], "replace": it["path"], "font": "narrow"})
ok(len([1 for p, _ in SEEN if p.startswith("/images/generations")]) == 1 and r2["items"][0]["path"] == it["path"],
   "надпись поменяли — тот же файл, облако не звали")
meta = json.loads((tmp / "ws" / it["path"]).with_suffix(".json").read_text(encoding="utf-8"))
ok(meta["title"] == "Готовим с Машей" and meta["font"] == "narrow" and meta["op"] == "banner", "в описании файла — новая надпись")
ok(any((x.get("banner") or {}).get("title") == "Готовим с Машей" for x in P.run("photo_history", {})["items"]), "история знает обложку")
ok(not any(x["path"].startswith("Рисунки/Фото/Фоны/") for x in P.run("photo_history", {})["items"]), "фоны в плёнку не попадают")
# владелец 07.12, 15:14: «вышел, снова зашёл — внизу пусто»: в истории — только миниатюры (30 картинок целиком не пролезали),
# большая — по нажатию (photo_get); чужое не отдаёт
hs = P.run("photo_history", {})["items"]
g = P.run("photo_get", {"path": it["path"]})
ok(hs and all("src" not in x and x["thumb"] for x in hs) and g["src"].startswith("data:image/jpeg") and g["banner"]["title"] == "Готовим с Машей",
   "история — миниатюры, большая картинка — по нажатию, с надписью обложки")
try:
    P.run("photo_get", {"path": "../../etc/passwd"}); e = ""
except ValueError as x:
    e = str(x)
ok("нет" in e, "photo_get — только свои картинки")
for bad, why in (({"fmt": "nope", "prompt": "x y z"}, "формат"), ({"fmt": "yt_banner", "bg": "../../etc/passwd"}, "фон"), ({"fmt": "yt_banner"}, "фон")):
    try:
        P.run("photo_banner", bad); e = ""
    except ValueError as x:
        e = str(x)
    ok(why in e, f"ошибка словами: {e}")

ok(B.guess("Сделай шапку для ютуб канала «Готовим с Аней»") == ("yt_banner", "Готовим с Аней") and B.guess("нарисуй превью для видео")[0] == "yt_thumb"
   and B.guess("Нарисуй кота") == ("", "") and B.guess("картинку для сторис")[0] == "story",
   "программа узнаёт обложку и надпись в кавычках (если модель сказала «готово», не нарисовав)")
eb = (ROOT / "core/engine_brain.py").read_text(encoding="utf-8")
ok("banner.guess(ask)" in eb, "гарантия программы рисует обложку нужного формата, а не просто картинку")

# в разговоре: «сделай шапку для ютуб-канала «Готовим с Аней»» — действие photo с format и text
import types  # noqa: E402
import tools_photo as TP  # noqa: E402


class St:
    def __init__(self, d):
        self.d = d

    def get(self, sec, key=None):
        v = self.d.get(sec) or {}
        return v if key is None else v.get(key)

    def active_llm(self):
        return None


ws = types.SimpleNamespace(root=tmp / "ws2", ensure=lambda: tmp / "ws2")
(tmp / "ws2").mkdir()
st = St({"cloud": {"url": f"http://127.0.0.1:{srv.server_port}/cloud.php?p=", "key": "dw-k", "img": {"gen": True, "edit": True}}})
ok(TP.photo_asked("Сделай шапку для ютуб канала про кулинарию", ws) == "make" and TP.photo_asked("Сделай обложку для видео", ws) == "make",
   "«шапка для ютуб-канала», «обложка» — просьба нарисовать (гарантия программы)")
n0 = len(SEEN)
res = TP.t_photo({"op": "make", "prompt": "cozy kitchen, morning light", "format": "yt_banner", "text": "Готовим с Аней"},
                 {"settings": st, "workspace": ws, "_ask": lambda s_, u: u})
g = [b for p, b in SEEN[n0:] if p.startswith("/images/generations")]
out = sorted((tmp / "ws2/Рисунки/Фото").glob("*.png"))
ok(g and g[0]["size"] == "1536x864" and "no text" in g[0]["prompt"] and out and Image.open(out[0]).size == (2560, 1440),
   f"в разговоре — шапка 2560×1440, фон без букв: {[x.name for x in out]}")
m = json.loads(out[0].with_suffix(".json").read_text(encoding="utf-8")) if out else {}
ok(m.get("op") == "banner" and m.get("title") == "Готовим с Аней" and (tmp / "ws2" / m.get("bg", "-")).is_file(),
   "сделанное в разговоре открывается на странице «Рисунков» с надписью (фон сохранён)")
ok("Шапка YouTube" in res and "2560×1440" in res and "без нового фона" in res, f"Лире — что сделано и где поменять надпись: {res[:120]}")
spec = (ROOT / "core/tools.py").read_text(encoding="utf-8")
ok('"format": {"type": "string", "enum": ["yt_banner"' in spec and "text — надпись дословно" in spec, "действие photo знает форматы и надпись")

# страница: режим «Обложка и баннер» (мост — заглушка)
ui = (ROOT / "data/plugins/photo/ui.html").read_text(encoding="utf-8")
ok('id="m-banner"' in ui and "Обложка и баннер" in ui and 'id="safe"' in ui, "на странице — режим «Обложка и баннер» и рамка")
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
if sync_playwright:
    b = io.BytesIO(); B.compose(noisy((1536, 864)), "yt_banner", "Готовим с Аней").resize((1280, 720)).save(b, "JPEG")
    pic = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
    mock = """window.CALLS = []; const FM = %s, PIC = %s;
window.dewiar = { run: async (tool, a) => { CALLS.push([tool, a]);
  if (tool === "photo_status") return { ok: true, data: { gen: true, edit: true, left: 9 } };
  if (tool === "photo_formats") return { ok: true, data: FM };
  if (tool === "photo_history") return { ok: true, data: { items: [] } };
  if (tool === "photo_banner") return { ok: true, data: { seconds: 4, items: [{ path: "Рисунки/Фото/Готовим с Аней.png", name: "Готовим с Аней", w: 2560, h: 1440,
    thumb: PIC, src: PIC, banner: { fmt: a.fmt, title: a.title, sub: a.sub, font: a.font, place: a.place, bg: a.bg || "Рисунки/Фото/Фоны/фон.png", prompt: a.prompt } }] } };
  return { ok: false, error: "нет" }; }, open: async () => true, ask: async (x) => { CALLS.push(["ask", x]); return true; }, plugin: { id: "photo", artist: true } };""" % (json.dumps(P.run("photo_formats", {}), ensure_ascii=False), json.dumps(pic))
    with sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1100, "height": 900})
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.set_content(ui.replace("<script>", "<script>" + mock + "</script><script>", 1)); pg.wait_for_timeout(300)
        pg.click("#m-banner"); pg.wait_for_selector("#fmts .fm")
        ok(pg.locator("#fmts .fm").count() == len(B.FORMATS) and "2560×1440" in pg.inner_text("#fmts .fm.on"), "форматы — карточками с размером")
        ok(not pg.is_hidden("#safe") and "телефоне" in pg.inner_text("#safe"), "рамка «видно на телефоне, компьютере и ТВ» — сразу")
        ok(pg.inner_text("#go") == "Сделать обложку" and pg.is_hidden("#cnt-box") and not pg.is_hidden("#b-title"), "надпись, без «сколько вариантов»")
        pg.fill("#b-title", "Готовим с Аней"); pg.fill("#ask", "Уютная кухня утром"); pg.click("#go")
        pg.wait_for_function("document.querySelector('#go').textContent === 'Новый фон'")
        call = [c for c in pg.evaluate("CALLS") if c[0] == "photo_banner"]
        ok(call and call[0][1]["fmt"] == "yt_banner" and call[0][1]["title"] == "Готовим с Аней" and not call[0][1].get("bg"), "«Сделать обложку» — новый фон с надписью")
        pg.fill("#b-title", "Готовим с Машей"); pg.wait_for_timeout(900)
        call = [c for c in pg.evaluate("CALLS") if c[0] == "photo_banner"]
        ok(len(call) == 2 and call[1][1]["bg"] and call[1][1]["replace"] and call[1][1]["title"] == "Готовим с Машей", "надпись меняется сама — тот же фон, тот же файл")
        pg.click('#b-place .chip[data-v="left"]'); pg.wait_for_timeout(900)
        ok([c for c in pg.evaluate("CALLS") if c[0] == "photo_banner"][-1][1]["place"] == "left", "«Слева» — сразу на обложке")
        pg.click('#fmts .fm[data-f="avatar"]')
        ok(pg.inner_text("#go") == "Сделать обложку" and "круг" in pg.inner_text("#safe"), "другой формат — новая обложка; аватар — круг")
        pg.click('#fmts .fm[data-f="yt_banner"]'); pg.wait_for_timeout(200)
        # 1.1.51: «Художник» — внутри «Рисунков»: режим «Анимация» отдаёт просьбу Лире
        ok(pg.is_visible("#m-anim"), "стоит «Художник» — есть режим «Анимация»")
        pg.click("#m-anim"); pg.wait_for_timeout(200)
        ok(pg.inner_text("#go") == "Сделать анимацию" and pg.is_hidden("#fmt-box") and pg.is_hidden("#cnt-box") and pg.locator("#anim-ex .chip").count() >= 3,
           "«Анимация»: что оживить, примеры, без форматов и числа вариантов")
        pg.click("#anim-ex .chip >> nth=0"); pg.click("#go"); pg.wait_for_timeout(200)
        asks = [c for c in pg.evaluate("CALLS") if c[0] == "ask"]
        ok(asks and asks[-1][1].startswith("Сделай анимацию: Падает снег"), f"«Сделать анимацию» — просьба Лире в разговор: {asks[-1:]}")
        pg.click("#m-make"); pg.wait_for_timeout(100)
        ok(pg.is_visible("#magic") and pg.inner_text("#go") == "Нарисовать", "назад в «Нарисовать» — всё на месте")
        out = os.environ.get("DEWIAR_SHOT_DIR")
        if out:
            pg.screenshot(path=str(Path(out) / "banner_page.png"))
        ok(not errs, f"без ошибок на странице: {errs[:2]}")
        br.close()
srv.shutdown(); srv.server_close()
sys.exit(1 if fails else 0)
