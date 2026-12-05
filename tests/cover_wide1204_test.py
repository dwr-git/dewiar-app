"""Владелец 04.12: «обложки отлично работают с браузером — вижу обложку видео YouTube… можно для видео показывать
квадратную? круглая обрезает края». Решает форма картинки, а не источник: широкая обложка (кадр видео, 16:9) — целиком,
в рамке по кадру («просто обложка»); квадратная (альбом) — выбранный вид, как раньше."""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


PAGE = """<!doctype html><html><body style="margin:0;background:#000"><div id="h" style="position:relative;width:900px;height:560px"></div>
<style>#h canvas{position:absolute;inset:0;width:100%;height:100%}</style>
<script>__JS__</script><script>
function img(w, h, col) { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d');
  g.fillStyle = col; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.fillRect(0, 0, 40, h); g.fillRect(w - 40, 0, 40, h); return c.toDataURL(); }
window.sc = SceneViz.create(document.getElementById('h'));
sc.view('cover'); sc.data({ playing: true, fine: Array(40).fill(0.4), beat: 1 });
</script></body></html>""".replace("__JS__", (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8"))

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 900, "height": 560})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_content(PAGE); pg.wait_for_timeout(300)
    cs = pg.evaluate("sc.coverStyle")
    pg.evaluate("sc.track(img(1280, 720, '#c03030'), 'Видео')"); pg.wait_for_timeout(1700)
    # края кадра (белые полосы слева и справа) видны: середина по высоте у левого края рамки — светлая
    edge = pg.evaluate("""(() => { const c = document.querySelectorAll('#h canvas')[1], g = c.getContext('2d'), k = c.width / c.clientWidth;
      let best = 0; for (let x = 150; x < 450; x += 2) { const d = g.getImageData(Math.round(x * k), Math.round(560 * 0.44 * k), 1, 1).data; best = Math.max(best, d[0] + d[1] + d[2]); } return best; })()""")
    pg.screenshot(path=str(Path(os.environ.get("TMPDIR", "/tmp")) / "cover_wide.png"))
    ok(edge > 600, f"кадр видео 16:9 — целиком, края кадра видны (яркость края {edge})")
    ok(pg.evaluate("sc.coverStyle") == cs, "выбранный вид не перезаписан — вернётся с квадратной обложкой")
    pg.evaluate("sc.track(img(600, 600, '#3050c0'), 'Альбом')"); pg.wait_for_timeout(1700)
    ok(pg.evaluate("sc.coverStyle") == cs, "квадратная обложка — снова выбранный вид")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
src = (ROOT / "ui/assets/sceneviz.js").read_text(encoding="utf-8")
ok("w / h >= 1.3" in src and 'pal.art && pal.art.wide ? "still"' in src, "решает форма картинки (≥ 1,3 : 1), а не сайт")
if fails:
    sys.exit(1)
print("ALL OK")
