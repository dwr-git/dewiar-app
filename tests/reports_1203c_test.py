"""Пакет 03.12 (13:55), №1292 «погода в виджете сдвинута влево, справа пустая полоса» — у человека уменьшен масштаб
интерфейса (CSS zoom): размеры на экране меньше размеров в разметке, и область образа ставилась по экранным — при 80 %
она занимала 80 % ширины. Теперь всё переводится в пиксели карточки. И просьба владельца 03.12, 13:54: «Обложка» —
обложка в рамке (круг, квадрат, соты, восьмиугольник), вокруг — эффекты под музыку; десять видов и прежний «из частиц»."""
import base64, io, json, os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)


from playwright.sync_api import sync_playwright  # noqa: E402
CORE = re.search(r'CORE = r"""(.*?)"""', (ROOT / "tests/holo1129_test.py").read_text(encoding="utf-8"), re.S).group(1)
vz = (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8")
sj = (ROOT / "ui/assets/scene.js").read_text(encoding="utf-8")
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    # ---------- №1292: экран образа во всю ширину при любом масштабе ----------
    pg = b.new_page(viewport={"width": 300, "height": 540}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/hud.html").as_uri() + "?port=1&mode=card"); pg.wait_for_timeout(1200)
    for z in ("0.8", "1", "1.25"):
        r = pg.evaluate("""(z) => { document.documentElement.style.zoom = z; const card = document.getElementById('card'), h = document.createElement('div');
          h.style.position = 'absolute'; card.appendChild(h); holoPlace(h, holoLayout('banner'));
          const a = card.getBoundingClientRect(), c = h.getBoundingClientRect(); h.remove(); document.documentElement.style.zoom = '';
          return { card: a.width, host: c.width, l: c.left - a.left }; }""", z)
        ok(abs(r["host"] - r["card"]) <= 3 and abs(r["l"]) <= 2, f"масштаб {z}: образ от края до края карточки ({r})")
    # ---------- «Обложка»: виды и холст ----------
    ok(re.search(r"COVERS = \{ still: \"просто обложка\", halo: \"круги\", edge: \"квадрат\", hex: \"соты\", orbit: \"орбиты\", liquid: \"капля\", dots: \"точки\",\s*"
                 r"petals: \"цветок\", neon: \"неон\", echo: \"эхо\", dust: \"из частиц\" \}", vz) is not None,
       "«Обложка»: просто обложка и девять рамок с эффектами + прежний «из частиц»")
    ok('NO_AUTO_C = new Set(["dust"])' in vz, "«из частиц» — только кнопкой, сама обложка его не выбирает")
    ok('viz.nextCover(true)' in sj and 'const cvOn = () => msub === "cover" && !!viz && viz.coverStyle !== "dust"' in sj,
       "сцена: ещё нажатие «Обложки» — следующий вид; «из частиц» — по-прежнему на сцене")
    from PIL import Image  # noqa: E402
    im = Image.new("RGB", (300, 300), (240, 60, 40)); buf = io.BytesIO(); im.save(buf, "PNG")
    art = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    pg2 = b.new_page(viewport={"width": 800, "height": 500}); pg2.on("pageerror", lambda e: errs.append(str(e)))
    pg2.set_content('<div id=h style="position:relative;width:800px;height:500px"></div><style>#h canvas{position:absolute;inset:0;width:100%;height:100%}</style>')
    pg2.add_script_tag(path=str(ROOT / "ui/assets/sceneviz.js"))
    pg2.evaluate("""(art) => { window.V = SceneViz.create(document.getElementById('h')); V.track(art, 'Песня');
      let n = 0; setInterval(() => { n++; const f = []; for (let i = 0; i < 40; i++) f.push(0.5 + 0.4 * Math.sin(n * 0.3 + i)); V.data({ playing: true, fine: f, beat: n >> 3, kick: 0.7 }); }, 50);
      V.view('cover'); }""", art)
    pg2.wait_for_timeout(800)
    seen = {}
    for _ in range(11):
        st = pg2.evaluate("V.coverStyle"); pg2.wait_for_timeout(1800)
        # середина холста — обложка (красная), кроме «из частиц» — там холст пуст, рисует сцена
        px = pg2.evaluate("() => { const c = document.querySelector('#h .sc-viz'), g = c.getContext('2d'), d = g.getImageData(c.width / 2 - 10, Math.round(c.height * 0.46) - 30, 1, 1).data; return [d[0], d[1], d[2]]; }")
        seen[st] = px
        pg2.evaluate("V.nextCover(true)")
    ok(len(seen) == 11, f"все одиннадцать видов по кнопке: {sorted(seen)}")
    red = [k for k, v in seen.items() if k != "dust" and v[0] > 170 and v[1] < 120 and v[2] < 110]
    ok(len(red) == 10, f"в середине каждой рамки — сама обложка: {red} / {seen}")
    pg2.evaluate("V.track('', 'Другая песня')"); pg2.wait_for_timeout(1500)
    px = pg2.evaluate("() => { const c = document.querySelector('#h .sc-viz'), d = c.getContext('2d').getImageData(c.width / 2 + 20, Math.round(c.height * 0.46) + 20, 1, 1).data; return [d[0], d[1], d[2]]; }")
    ok(not (px[0] > 170 and px[1] < 120 and px[2] < 110), f"трек без обложки — пластинка в цветах трека, а не прошлая обложка: {px}")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:2]}")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
