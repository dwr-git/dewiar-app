"""«Рисунки» — один экран, одна логика (08.12; владелец: «нажимаю превью ниже, ожидая, что оно добавится на большой экран для
редактирования, а оно открывает раздел „Нарисовать“… из двух только одно превью… одно изображение не удаляется… кнопки не
помещаются на превью… нет полного экрана… перетаскиваю превью — ничего… NeuroTouch — простая понятная логика, а Ты раздул на
3 раздела»). Его же шаги — классом:
— вкладок нет; пустой холст — «Что нарисовать», картинка на холсте — «Что изменить», образцы, кисть; никаких переходов;
— «Сколько вариантов» 2 — оба в ленте, первый на холсте; нажали второй — он на холсте, первый остался в ленте;
— правка — того, что на холсте; сразу «до / после»; правку можно править дальше;
— своё фото (с компьютера) — в ленту с пометкой «фото» и на холст; к нему можно вернуться;
— перетащили превью на холст — оно в работе; на «Образцы» — образец;
— удалить можно любое, и единственное; удалили то, что на холсте, — встаёт следующее, последнее — чистый лист;
— во весь экран: с превью и с холста, стрелки листают, Esc закрывает;
— кнопки превью — внутри превью; выбранное — рамка внутри, без тени наружу;
— «Для площадки…» — обложка в том же экране; нажали обычную картинку — снова правка картинки."""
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


A, B, C = pic(160, 90, (40, 90, 160)), pic(120, 160, (30, 160, 90)), pic(100, 100, (200, 60, 60))
mock = """window.CALLS = []; window.DL = []; const A = %s, B = %s, C = %s; let k = 0;
window.HIST = [{ path: "Рисунки/Фото/Горы.png", name: "Горы", thumb: A, w: 1536, h: 864, prompt: "горы" },
  { path: "Рисунки/Фото/Шапка.png", name: "Шапка", thumb: C, w: 2560, h: 1440, banner: { fmt: "yt_banner", title: "Готовим", sub: "", font: "bright", place: "center", bg: "Рисунки/Фото/Фоны/a.png", prompt: "кухня" } }];
const FMT = [{ id: "yt_banner", name: "Шапка YouTube", w: 2560, h: 1440, hint: "", safe: [0.2, 0.3, 0.8, 0.7] }, { id: "avatar", name: "Аватар", w: 800, h: 800, hint: "", safe: [0, 0, 1, 1] }];
window.dewiar = { run: async (tool, a) => { CALLS.push([tool, a]);
  if (tool === "photo_status") return { ok: true, data: { gen: true, edit: true, left: 9 } };
  if (tool === "photo_history") return { ok: true, data: { items: HIST.map(x => Object.assign({}, x)) } };
  if (tool === "photo_get") { const h = HIST.find(x => x.path === a.path) || {}; return { ok: true, data: Object.assign({}, h, { src: h.thumb || A }) }; }
  if (tool === "photo_file") return { ok: true, data: { data: "data:image/png;base64,iVBORw0KGgo=", name: a.path.split("/").pop() } };
  if (tool === "photo_formats") return { ok: true, data: { formats: FMT, fonts: [{ id: "bright", name: "Яркий" }] } };
  if (tool === "photo_remove") return { ok: true, data: { ok: true } };
  if (tool === "photo_keep") return { ok: true, data: { items: [{ path: "Рисунки/Фото/Моё.png", name: "Моё", thumb: a.image, uploaded: true, prompt: "Моё" }] } };
  if (tool === "photo_banner") { k++; return { ok: true, data: { seconds: 1, items: [{ path: "Рисунки/Фото/b" + k + ".png", name: "b" + k, src: C, thumb: C,
      banner: { fmt: a.fmt, title: a.title, sub: a.sub, font: a.font, place: a.place, bg: "Рисунки/Фото/Фоны/b.png", prompt: a.prompt } }] } }; }
  if (tool === "photo_edit" || tool === "photo_make") { const n = a.count || 1, out = [];
    for (let i = 0; i < n; i++) { k++; out.push({ path: "Рисунки/Фото/r" + k + ".png", name: "r" + k, src: B, thumb: B, prompt: a.prompt }); }
    return { ok: true, data: { seconds: 2, items: out } }; }
  return { ok: false, error: "нет" }; }, download: async (d, n) => { DL.push(n); return "/home/me/" + n; },
  open: async () => true, ask: async () => true, plugin: { id: "photo" } };""" % (json.dumps(A), json.dumps(B), json.dumps(C))
ui = (ROOT / "data/plugins/photo/ui.html").read_text(encoding="utf-8")
shots = os.environ.get("DEWIAR_SHOTS")
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1280, "height": 980})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_content(ui.replace("<script>", "<script>" + mock + "</script><script>", 1)); pg.wait_for_timeout(500)
    ev, n_fr = pg.evaluate, lambda: pg.locator("#strip .fr").count()
    lbl = lambda: pg.inner_text("#ask-l")
    ok(pg.locator("[id^=m-]").count() == 0 and pg.locator(".seg").count() == 0, "вкладок нет — один экран")
    ok(n_fr() == 2 and lbl() == "Что нарисовать" and pg.is_hidden("#refs-box") and pg.is_visible("#ar-box"), "пустой холст — «Что нарисовать», размер; лента — всё готовое")
    # два варианта
    pg.click('#cnt .chip[data-v="2"]'); pg.fill("#ask", "Девушка в поле"); pg.click("#go"); pg.wait_for_timeout(500)
    mk = [c for c in ev("CALLS") if c[0] == "photo_make"]
    ok(mk and mk[-1][1]["count"] == 2 and n_fr() == 4, f"«Сколько вариантов» 2 — оба в ленте: превью {n_fr()}")
    on = ev("[...document.querySelectorAll('#strip .fr')].map(d => d.classList.contains('on'))")
    ok(on[:2] == [True, False] and pg.is_visible("#pic") and "вариантов: 2" in pg.inner_text("#note"), f"первый — на холсте и отмечен, о втором сказано: {on}")
    pg.click("#strip .fr >> nth=1"); pg.wait_for_timeout(300)
    on = ev("[...document.querySelectorAll('#strip .fr')].map(d => d.classList.contains('on'))")
    ok(on[:2] == [False, True] and n_fr() == 4, "нажали второй — он на холсте, первый остался в ленте")
    ok(lbl() == "Что изменить в картинке" and pg.is_visible("#refs-box") and pg.is_hidden("#ar-box") and pg.inner_text("#go") == "Изменить",
       "на холсте картинка — правим её: «Что изменить», образцы, без размера")
    # правка того, что на холсте
    pg.fill("#ask", "Лицо красивее"); pg.click("#go"); pg.wait_for_timeout(500)
    ed = [c for c in ev("CALLS") if c[0] == "photo_edit"]
    ok(ed and len(ed[-1][1]["images"]) == 1 and ed[-1][1]["count"] == 2 and not pg.is_hidden("#cmp") and lbl() == "Что изменить в картинке" and n_fr() == 6,
       "правка — того, что на холсте; сразу «до / после»; правку можно править дальше")
    # перетащить превью на холст и на образцы
    drag = """([sel, to]) => { const dt = new DataTransfer(); const fr = document.querySelector(sel); fr.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
      document.querySelector(to).dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true })); }"""
    ev(drag, ['#strip .fr[data-i="4"]', "#stage"]); pg.wait_for_timeout(300)
    ok(ev("document.querySelector('#strip .fr[data-i=\"4\"]').classList.contains('on')"), "перетащили превью на холст — оно в работе")
    ev(drag, ['#strip .fr[data-i="0"]', "#refs"]); pg.wait_for_timeout(300)
    ok(pg.locator("#refs .ref").count() == 1, "перетащили превью на «Образцы» — образец")
    pg.fill("#ask", "Платье как на образце"); pg.click("#go"); pg.wait_for_timeout(400)
    ed = [c for c in ev("CALLS") if c[0] == "photo_edit"]
    ok(len(ed[-1][1]["images"]) == 2, "правка с образцом — картинка и образец")
    # своё фото
    tmpf = Path(os.environ.get("TMPDIR", "/tmp")) / "moe.jpg"; Image.new("RGB", (300, 200), (90, 90, 20)).save(tmpf)
    pg.set_input_files("#file", str(tmpf)); pg.wait_for_timeout(700)
    ok([c for c in ev("CALLS") if c[0] == "photo_keep"] and "фото" in pg.inner_text("#strip .fr.on") and lbl() == "Что изменить в картинке",
       "своё фото — в ленту с пометкой «фото» и на холст, его можно править и вернуться к нему")
    # кнопки превью — внутри
    pg.hover("#strip .fr >> nth=0"); pg.wait_for_timeout(250)
    inside = ev("""() => { const d = document.querySelector('#strip .fr').getBoundingClientRect();
      return [...document.querySelectorAll('#strip .fr')[0].querySelectorAll('.acts button')].every(b => { const r = b.getBoundingClientRect();
        return r.left >= d.left && r.right <= d.right && r.top >= d.top && r.bottom <= d.bottom; }); }""")
    ok(inside, "кнопки превью помещаются внутри превью")
    ok(ev("getComputedStyle(document.querySelector('#strip .fr.on')).boxShadow") == "none"
       and "inset" in ev("getComputedStyle(document.querySelector('#strip .fr.on'), '::after').boxShadow"), "выбранное — рамка внутри, без тени наружу")
    # во весь экран
    pg.click('#strip .fr >> nth=1 >> button[data-a="full"]'); pg.wait_for_timeout(300)
    ok(pg.is_visible("#lb") and pg.is_visible("#lb-img"), "во весь экран — с превью")
    i0 = ev("S.lb"); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(250)
    ok(ev("S.lb") == i0 + 1, "стрелка — следующая работа")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
    ok(pg.is_hidden("#lb"), "Esc — закрыть")
    pg.hover("#stage"); pg.click("#s-full"); pg.wait_for_timeout(200)
    ok(pg.is_visible("#lb"), "во весь экран — и с холста"); pg.keyboard.press("Escape")
    # удалить то, что на холсте — следующее
    cur_i = ev("S.items.indexOf(S.cur)"); n0 = n_fr()
    pg.hover("#strip .fr.on"); pg.click("#strip .fr.on button[data-a=del]"); pg.wait_for_timeout(300)
    ok(n_fr() == n0 - 1 and ev("!!S.cur") and ev("S.items.indexOf(S.cur)") == min(cur_i, n0 - 2), "удалили то, что на холсте, — встаёт следующее")
    # обложка в том же экране: новая работа — «Нарисовать новую», в «Размере» — «Для площадки…»
    pg.click("#alt"); pg.wait_for_timeout(200)
    ok(lbl() == "Что нарисовать" and pg.is_hidden("#pic") and pg.is_visible("#ar-box"), "«Нарисовать новую» — чистый холст, лента на месте")
    pg.click('#ar .chip[data-v="fmt"]'); pg.wait_for_selector("#fmts .fm")
    ok(pg.is_visible("#fmt-box") and pg.inner_text("#go") == "Сделать обложку" and pg.locator("[id^=m-]").count() == 0, "«Для площадки…» — обложка в том же экране")
    pg.fill("#b-title", "Готовим с Аней"); pg.fill("#ask", "Кухня"); pg.click("#go"); pg.wait_for_timeout(400)
    ok([c for c in ev("CALLS") if c[0] == "photo_banner"] and "обложка" in pg.inner_text("#strip .fr.on"), "обложка сделана — в ленте с пометкой")
    pg.click('#strip .fr:not(.on) >> nth=0'); pg.wait_for_timeout(300)
    ok(pg.is_hidden("#fmt-box") or ev("isBanner(S.cur)"), "нажали другую работу — её режим, без переходов страницы")
    # удалить всё, и единственное
    while n_fr():
        pg.hover("#strip .fr >> nth=0"); pg.click("#strip .fr >> nth=0 >> button[data-a=del]"); pg.wait_for_timeout(150)
    ok(n_fr() == 0 and not ev("!!S.cur") and pg.is_visible("#empty") and "Пока пусто" in pg.inner_text("#strip"), "удалили всё, и последнее — чистый лист")
    if shots:
        pg2 = br.new_page(viewport={"width": 1280, "height": 980}); pg2.set_content(ui.replace("<script>", "<script>" + mock + "</script><script>", 1))
        pg2.wait_for_selector("#strip .fr"); pg = pg2
        pg.click("#strip .fr >> nth=0"); pg.wait_for_timeout(300); pg.hover("#strip .fr >> nth=0")
        pg.screenshot(path=str(Path(shots) / "photo-one.png"))
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    br.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
