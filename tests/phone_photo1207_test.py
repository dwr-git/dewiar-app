"""Телефон: «нарисуй кота» (владелец 07.12, 10:09: «пользователь попросил Лиру „Нарисуй кота“ — оно сделало, но
пользователь не понимает, как его скачать»; на снимке — найденная в интернете картинка с magnific.com и одна кнопка
«Источник»):
— действие photo, как на компьютере: только когда облако Dewiar рисует (/balance → images); рисует генератор, готовое —
  под ответом; правка — приложенного фото или только что нарисованного;
— нажали на нарисованную — на весь экран с «Сохранить» (в «Загрузки»), у найденной в интернете — «Источник»;
— найденные (show_images) — честно найденные, не нарисованные; облако не рисует — photo нет, «нарисуй» не подсказывает его."""
import base64, io, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for f in ("entities.js", "rich.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
b = io.BytesIO(); Image.new("RGB", (64, 64), (230, 140, 40)).save(b, "PNG")
PNG = base64.b64encode(b.getvalue()).decode()
SEEN = []


def cloud(route):
    req = route.request
    path = req.url.split("p=")[-1]
    SEEN.append((path, json.loads(req.post_data or "{}") if req.method == "POST" else {}))
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": [{"b64_json": PNG}]}))


with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 400, "height": 820})
    pg.on("pageerror", lambda x: errs.append(str(x)))
    pg.route("**/cloud.php**", cloud)
    pg.route("https://img.example.org/**", lambda r: r.fulfill(status=200, content_type="image/png", body=base64.b64decode(PNG),
                                                                headers={"Access-Control-Allow-Origin": "*"} if "open" in r.request.url else {}))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
    R = pg.evaluate("""async () => {
        S.llm.cloud = true; S.llm.api_key = "dw-test"; S.llm.base_url = "https://dewiar.pro/dwrapp/cloud.php?p=";
        cloudInfo = { percent: 80, images: { gen: true, edit: true, left: 20 } };
        const has = toolSpecs().some(t => t.name === "photo");
        turnMedia = null; turnAtt = [];
        const made = await photoTool({ op: "make", prompt: "a cute ginger cat in headphones", aspect: "1:1" });
        const items = (turnMedia || []).slice();
        turnAtt = [{ kind: "image", url: "data:image/png;base64," + %s }];
        const edited = await photoTool({ op: "edit", prompt: "make the hoodie green" });
        turnAtt = [];
        const again = await photoTool({ op: "edit", prompt: "add snow" });
        return { has, made, n: items.length, own: items[0] && items[0].own, src: items[0] && items[0].src.slice(0, 15), edited, again,
                 hint: orderHint("Нарисуй кота") };
    }""" % json.dumps(PNG))
    gens = [b for pth, b in SEEN if pth.startswith("/images/generations")]
    eds = [b for pth, b in SEEN if pth.startswith("/images/edits")]
    ok(R["has"], "облако рисует — у Лиры на телефоне есть photo")
    ok(gens and gens[0]["size"] == "1024x1024" and "cat" in gens[0]["prompt"], f"«нарисуй кота» — генератор облака Dewiar: {gens[:1] and gens[0]['size']}")
    ok(R["n"] == 1 and R["own"] and R["src"].startswith("data:image/jpeg"), "нарисованное — под ответом (лёгкая копия), помечено своим")
    ok("Сохранить" in R["made"] and "Загрузки" in R["made"], f"Лира подсказывает, как сохранить: {R['made'][:90]}")
    ok(len(eds) == 2 and len(eds[0]["images"]) == 1 and len(eds[1]["images"]) == 1 and "Переделала" in R["edited"],
       "правка — приложенного фото, а без вложения — только что нарисованного")
    ok(R["hint"] == "photo", "«нарисуй…» подсказывает photo")
    # нажали на нарисованную — «Сохранить»
    pg.evaluate("""() => { const d = document.createElement('div'); d.id = 'tst'; d.innerHTML = DewiarRich.gallery(turnMedia.slice(0, 1)); document.body.appendChild(d); wirePics(d); }""")
    pg.evaluate("() => document.querySelector('#tst .dw-pic').click()"); pg.wait_for_timeout(200)
    ok(pg.is_visible("#pv-save") and not pg.is_visible("#pv-src") and "нарисовала Лира" in pg.inner_text("#picview .pv-t"), "на весь экран — «Сохранить», подпись «нарисовала Лира»")
    pg.evaluate("() => document.getElementById('pv-save').click()"); pg.wait_for_timeout(400)
    dl = pg.evaluate("(window._downloads || []).map(x => x[0])")
    ok(dl and dl[-1].endswith(".png"), f"«Сохранить» — картинка в «Загрузки»: {dl[-1:]}")
    # 10:33: «нажал „Скачать“ — „Сохранено: …md“, а картинки в скачанных нет» — у ответа с картинкой «Скачать» — картинка
    A = pg.evaluate("""() => { window._downloads = []; turnMedia = turnMedia.slice(0, 1); const b = document.getElementById('bot'); b.className = ''; b.innerHTML = '';
        frameAnswer('Вот тебе кот — в наушниках, слушает музыку. ' + 'Похоже на тебя, когда работаешь в наушниках. '.repeat(6));
        const s = b.querySelector('[data-a="save"]'); return s ? s.textContent : ''; }""")
    pg.evaluate("() => document.querySelector('#bot [data-a=\"save\"]').click()"); pg.wait_for_timeout(400)
    dl2 = pg.evaluate("(window._downloads || []).map(x => x[0])")
    ok("Скачать картинку" in A and dl2 and dl2[-1].endswith(".png") and not any(x.endswith(".md") for x in dl2),
       f"ответ с картинкой: «Скачать картинку» сохраняет картинку, а не текст: {A!r} {dl2}")
    # найденная в интернете — «Сохранить» (если сайт разрешает) и «Источник», и честность
    pg.evaluate("() => { document.getElementById('picview').classList.remove('on'); picView('https://example.org/cat.jpg', 'Cute cat — magnific.com', 'https://example.org/p', ''); }")
    ok(pg.is_visible("#pv-src") and pg.is_visible("#pv-save"), "найденная в интернете — и «Сохранить», и «Источник»")
    W = pg.evaluate("""async () => { window._downloads = []; const toasts = []; const t0 = window.toast; window.toast = (x) => toasts.push(x);
        await picSave('https://img.example.org/open/cat.png', 'Кот'); await picSave('https://nowhere.invalid/cat.png', 'Кот');
        window.toast = t0; return { dl: window._downloads.map(x => x[0]), toasts }; }""")
    ok(len(W["dl"]) == 1 and W["dl"][0].endswith(".jpg") and "Источник" in W["toasts"][-1],
       f"найденная: сайт отдаёт — сохраняется, не отдаёт — честно «откройте источник»: {W}")
    pg.evaluate("() => { document.getElementById('picview').classList.remove('on'); picView('data:image/png;base64,' + %s, 'Рисунок', 'data:x', ''); }" % json.dumps(PNG))
    ok(not pg.is_visible("#pv-src") and pg.is_visible("#pv-save"), "нарисованная — только «Сохранить»")
    src = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
    ok("это найденные в интернете, не нарисованные тобой" in src and "найденные в интернете (show_images) не выдавай за нарисованные" in src,
       "найденные картинки Лира не выдаёт за нарисованные")
    N = pg.evaluate("""async () => { cloudInfo = { images: { gen: false, edit: false } };
        return { has: toolSpecs().some(t => t.name === "photo"), err: await photoTool({ op: "make", prompt: "a cat" }) }; }""")
    ok(not N["has"] and "не умеет" in N["err"] and "show_images" in N["err"], "облако не рисует — photo нет, и Лира говорит честно")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    br.close()
sys.exit(1 if fails else 0)
