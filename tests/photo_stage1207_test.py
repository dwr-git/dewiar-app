"""«Рисунки» (владелец 07.12, 16:56: «ссылку „Нарисовать новую“ нашёл с трудом — искал, наведя курсор на картинку… там же —
„Скачать“, и на маленьких превью не хватает „Скачать“… „до“ и „после“ — как у крутых сервисов: половина старая, половина
новая, разделитель двигаешь»):
— наведение на сцену — «Скачать» и «+» (чистый лист); «+» в «Нарисовать» — новая картинка, в «Переделать фото» — убрать фото;
— «Скачать» — файл целиком (photo_file: обложка ровно своего размера), окно «Сохранить как…» (мост dewiar.download);
  у миниатюр — тоже; мост пропускает только картинки;
— после правки — «до / после» с чертой посередине: тянут мышью, стрелками — с клавиатуры; «До / после» прячет и показывает."""
import base64, io, json, os, re, sys, tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def pic(w, h, c):
    b = io.BytesIO(); Image.new("RGB", (w, h), c).save(b, "JPEG"); return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


A, B = pic(160, 90, (40, 90, 160)), pic(160, 90, (30, 160, 90))
mock = """window.CALLS = []; window.DL = []; const A = %s, B = %s; let k = 0;
window.dewiar = { run: async (tool, a) => { CALLS.push([tool, a]);
  if (tool === "photo_status") return { ok: true, data: { gen: true, edit: true, left: 9 } };
  if (tool === "photo_history") return { ok: true, data: { items: [{ path: "Рисунки/Фото/Горы.png", name: "Горы", thumb: A, w: 1536, h: 864, prompt: "mountains" }] } };
  if (tool === "photo_get") return { ok: true, data: { path: a.path, name: "Горы", src: A, thumb: A, w: 1536, h: 864 } };
  if (tool === "photo_file") return { ok: true, data: { data: "data:image/png;base64,iVBORw0KGgo=", name: a.path.split("/").pop() } };
  if (tool === "photo_edit" || tool === "photo_make") { k++; return { ok: true, data: { seconds: 2, items: [{ path: "Рисунки/Фото/r" + k + ".png", name: "r" + k, src: B, thumb: B, prompt: a.prompt }] } }; }
  return { ok: false, error: "нет" }; }, download: async (d, n) => { DL.push([d.slice(0, 22), n]); return "/home/me/" + n; },
  open: async () => true, ask: async () => true, plugin: { id: "photo" } };""" % (json.dumps(A), json.dumps(B))
ui = (ROOT / "data/plugins/photo/ui.html").read_text(encoding="utf-8")
shots = os.environ.get("DEWIAR_SHOTS")
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_content(ui.replace("<script>", "<script>" + mock + "</script><script>", 1)); pg.wait_for_timeout(500)
    ok(pg.is_hidden("#sacts"), "пустой лист — кнопок на сцене нет")
    pg.click("#strip .fr img"); pg.wait_for_timeout(300)
    op0 = pg.evaluate("getComputedStyle(document.getElementById('sacts')).opacity")
    pg.hover("#stage"); pg.wait_for_timeout(350)
    op1 = pg.evaluate("getComputedStyle(document.getElementById('sacts')).opacity")
    ok(op0 == "0" and op1 == "1" and pg.is_visible("#s-dl") and pg.is_visible("#s-new"), f"навели на картинку — «Скачать» и «+» ({op0} → {op1})")
    pg.click("#s-dl"); pg.wait_for_timeout(300)
    dl = pg.evaluate("DL")
    ok(dl and dl[-1][1] == "Горы.png" and dl[-1][0].startswith("data:image/png") and pg.evaluate("CALLS.some(c => c[0] === 'photo_file')")
       and "Сохранено" in pg.inner_text("#note"), f"«Скачать» — файл целиком через «Сохранить как…»: {dl}")
    pg.hover("#strip .fr"); pg.wait_for_timeout(250)
    ok(pg.is_visible('#strip .fr button[data-a="dl"]'), "у миниатюры — тоже «Скачать»")
    pg.click('#strip .fr button[data-a="dl"]'); pg.wait_for_timeout(250)
    ok(len(pg.evaluate("DL")) == 2, "«Скачать» у миниатюры работает")
    # правка — сразу «до / после»
    pg.fill("#ask", "Платье — зелёным"); pg.click("#go"); pg.wait_for_timeout(500)
    g = pg.evaluate("""() => ({ on: !document.getElementById('cmp').classList.contains('hide'), b: document.getElementById('cmp-b').src.slice(-20),
        x: getComputedStyle(document.getElementById('cmp')).getPropertyValue('--x').trim(), btn: document.getElementById('t-before').classList.contains('on') })""")
    ok(g["on"] and g["btn"] and g["x"] == "50%" and g["b"] == A[-20:], f"после правки — «до / после», черта посередине: {g}")
    if shots:
        pg.hover("#stage"); pg.wait_for_timeout(300); pg.screenshot(path=shots + "/photo-cmp.png")
    box = pg.locator("#cmp").bounding_box()
    pg.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] / 2); pg.mouse.down()
    pg.mouse.move(box["x"] + box["width"] * 0.25, box["y"] + box["height"] / 2, steps=4); pg.mouse.up()
    x = float(pg.evaluate("getComputedStyle(document.getElementById('cmp')).getPropertyValue('--x')").strip().rstrip("%"))
    ok(23 <= x <= 27, f"черту тянут мышью: {x}%")
    pg.focus("#cmp-k"); pg.keyboard.press("ArrowRight"); pg.keyboard.press("ArrowRight")
    x2 = float(pg.evaluate("getComputedStyle(document.getElementById('cmp')).getPropertyValue('--x')").strip().rstrip("%"))
    ok(abs(x2 - x - 4) < 0.6 and pg.get_attribute("#cmp-k", "aria-valuenow") == str(round(x2)), f"стрелками — по 2 %: {x} → {x2}")
    pg.click("#t-before"); pg.wait_for_timeout(150)
    ok(pg.is_hidden("#cmp"), "«До / после» — спрятать сравнение")
    pg.click("#t-before"); pg.wait_for_timeout(150)
    ok(pg.is_visible("#cmp"), "и снова показать")
    # «+» — чистый лист: «Нарисовать», без выбранной картинки
    pg.hover("#stage"); pg.click("#s-new"); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.getElementById('stage').classList.contains('blank')") and pg.inner_text("#go") == "Нарисовать" and pg.is_hidden("#cmp")
       and pg.is_hidden("#sacts"), "«+» на сцене — чистый лист, «Нарисовать»")
    # «Переделать фото»: «+» убирает фото
    pg.click("#m-edit"); pg.set_input_files("#file", files=[{"name": "me.jpg", "mimeType": "image/jpeg", "buffer": base64.b64decode(A.split(",")[1])}])
    pg.wait_for_timeout(500)
    ok(pg.is_visible("#pic") and pg.is_hidden("#s-dl"), "своё фото — без «Скачать» (оно и так у вас)")
    pg.hover("#stage"); pg.click("#s-new"); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelectorAll('#refs .ref').length") == 0 and pg.evaluate("document.getElementById('stage').classList.contains('blank')"),
       "«+» в «Переделать фото» — убрать фото")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    br.close()
# мост студии: только картинки и окно «Сохранить как…»
pj = (ROOT / "ui/studio/plugpage.js").read_text(encoding="utf-8")
ok('download:(data,name)=>q("download",{data,name})' in pj and 'd.op === "download"' in pj and "image\\/(?:png|jpeg|webp|gif)" in pj
   and "save_file_b64" in pj.split('d.op === "download"')[1][:1200], "мост: dewiar.download — только картинки, «Сохранить как…»")
# сервер плагина: файл целиком и только из «Рисунки/Фото»
sys.path.insert(0, str(ROOT / "data/plugins/photo"))
ws = Path(tempfile.mkdtemp()); os.environ["DEWIAR_WORKSPACE"] = str(ws)
import server as SV  # noqa: E402
d = SV.folder(); d.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (2560, 1440), (10, 20, 30)).save(d / "Шапка.png")
rel = (d / "Шапка.png").relative_to(ws).as_posix()
f = SV.original(rel)
im = Image.open(io.BytesIO(base64.b64decode(f["data"].split(",", 1)[1])))
ok(f["name"] == "Шапка.png" and im.size == (2560, 1440), f"photo_file — файл целиком, ровно своего размера: {im.size}")
try:
    SV.original("../../etc/passwd"); ok(False, "чужой путь — отказ")
except ValueError:
    ok(True, "чужой путь — отказ")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
