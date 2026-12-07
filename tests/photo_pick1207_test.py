"""«Рисунки» (владелец 07.12, 14:08: «выбрал сгенерированное широкоэкранное фото, хотел отредактировать — изменить платье и
форму носа, — а оно создало совершенно новое изображение 1:1. Если я выбрал фото, правки должны быть на основе выбранного
фото, с его пропорциями и персонажем»; 14:11: «сработало маслом, но нарисовало совершенно другого персонажа»):
— выбрали готовую картинку внизу — «Что изменить в картинке», кнопка «Изменить картинку», уходит photo_edit с ЭТОЙ картинкой
  (облако правит в её размере), пропорции не предлагаются; результат — дальше правим его же;
— «Нарисовать новую» — чистый лист и photo_make; только что нарисованное — «Нарисовать», под кнопкой «Изменить эту картинку»."""
import base64, io, json, os, sys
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


WIDE, NEW = pic(160, 90, (40, 90, 160)), pic(90, 90, (30, 160, 90))
mock = """window.CALLS = []; const WIDE = %s, NEW = %s; let k = 0;
window.dewiar = { run: async (tool, a) => { CALLS.push([tool, a]);
  if (tool === "photo_status") return { ok: true, data: { gen: true, edit: true, left: 9 } };
  if (tool === "photo_history") return { ok: true, data: { items: [{ path: "Рисунки/Фото/Девушка в горах.png", name: "Девушка в горах", thumb: WIDE, w: 1536, h: 864, prompt: "woman in mountains" }] } };
  if (tool === "photo_get") return { ok: true, data: { path: a.path, name: "Девушка в горах", src: WIDE, thumb: WIDE, w: 1536, h: 864 } };
  if (tool === "photo_make" || tool === "photo_edit") { k++; return { ok: true, data: { seconds: 2, items: [{ path: "Рисунки/Фото/r" + k + ".jpg", name: "r" + k, src: tool === "photo_edit" ? WIDE : NEW, thumb: NEW, prompt: a.prompt }] } }; }
  return { ok: false, error: "нет" }; }, open: async () => true, ask: async () => true, plugin: { id: "photo" } };""" % (json.dumps(WIDE), json.dumps(NEW))
# 14:10, «Маслом», 2 варианта 16:9: «null is not an object (evaluating 'r.items')» — ответ с двумя картинками больше 400 КБ
# обрезался, и JSON не разбирался; данные странице — целиком
sys.path.insert(0, str(ROOT / "core"))
import plugin_pages as PP  # noqa: E402
big = json.dumps({"items": [{"src": "data:image/jpeg;base64," + "A" * 700_000}, {"src": "data:image/jpeg;base64," + "B" * 700_000}]})
sh = PP.shape({"content": [{"type": "text", "text": big}]})
ok(sh["parts"][0]["type"] == "data" and len(sh["parts"][0]["data"]["items"]) == 2, "ответ плагина 1,4 МБ — страница получает данные целиком")
ui = (ROOT / "data/plugins/photo/ui.html").read_text(encoding="utf-8")
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_content(ui.replace("<script>", "<script>" + mock + "</script><script>", 1)); pg.wait_for_timeout(500)
    ok(pg.is_hidden("#alt") and pg.inner_text("#go") == "Нарисовать", "пустой лист — «Нарисовать», без лишних ссылок")
    # 15:14: «прямоугольник „Здесь появится картинка“ то большой, то по центру — неряшливо»: пустая сцена — во всю ширину
    g = pg.evaluate("() => { const s = document.getElementById('stage').getBoundingClientRect(), c = document.getElementById('stage').parentElement.getBoundingClientRect(); return [Math.round(s.width), Math.round(c.width), document.getElementById('stage').classList.contains('blank')]; }")
    ok(g[2] and abs(g[0] - g[1]) <= 2, f"пустая сцена — во всю ширину колонки, пропорции — пунктиром внутри: {g}")
    pg.evaluate("() => document.querySelector('#ar .chip[data-v=\"9:16\"]').click()"); pg.wait_for_timeout(100)
    g2 = pg.evaluate("() => Math.round(document.getElementById('stage').getBoundingClientRect().height)")
    pg.evaluate("() => document.querySelector('#ar .chip[data-v=\"1:1\"]').click()"); pg.wait_for_timeout(100)
    g3 = pg.evaluate("() => Math.round(document.getElementById('stage').getBoundingClientRect().height)")
    ok(g2 == g3, f"смена пропорций не двигает пустую сцену: {g2} и {g3}")
    ok(pg.evaluate("CALLS.some(c => c[0] === 'photo_history')") and pg.locator("#strip .fr").count() == 1, "внизу — готовое (миниатюры), и после повторного входа")
    pg.click("#strip .fr img"); pg.wait_for_timeout(300)
    ok(pg.evaluate("CALLS.some(c => c[0] === 'photo_get')") and pg.is_visible("#pic"), "нажали на миниатюру — большая подгружается по нажатию")
    ok(pg.inner_text("#go") == "Изменить картинку" and "изменить" in pg.inner_text("#ask-l").lower() and pg.is_hidden("#ar-box")
       and pg.inner_text("#alt") == "Нарисовать новую", "выбрали готовую — «Изменить картинку», пропорции не предлагаются")
    pg.fill("#ask", "Сделай платье зелёного цвета, нос аккуратнее"); pg.click("#go"); pg.wait_for_timeout(400)
    c = pg.evaluate("CALLS.filter(c => c[0] === 'photo_edit' || c[0] === 'photo_make')")
    ok(c and c[-1][0] == "photo_edit" and c[-1][1]["images"] == [WIDE] and "aspect" not in c[-1][1],
       f"правка выбранной картинки (photo_edit с ней), а не новая 1:1: {[x[0] for x in c]}")
    ok(pg.inner_text("#go") == "Изменить картинку", "после правки — дальше правим её же («а теперь фон»)")
    pg.click("#alt"); pg.wait_for_timeout(200)
    ok(pg.inner_text("#go") == "Нарисовать" and pg.is_visible("#ar-box") and pg.is_visible("#empty"), "«Нарисовать новую» — чистый лист и пропорции")
    pg.fill("#ask", "Рыжая лиса в лесу"); pg.click("#go"); pg.wait_for_timeout(400)
    c = pg.evaluate("CALLS.filter(c => c[0] === 'photo_edit' || c[0] === 'photo_make')")
    ok(c[-1][0] == "photo_make" and pg.inner_text("#go") == "Нарисовать" and pg.inner_text("#alt") == "Изменить эту картинку",
       "нарисовали новое — «Нарисовать»; под кнопкой — «Изменить эту картинку»")
    pg.click("#alt"); pg.wait_for_timeout(150)
    ok(pg.inner_text("#go") == "Изменить картинку", "«Изменить эту картинку» — правим только что нарисованную")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    br.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
