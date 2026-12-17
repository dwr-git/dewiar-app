"""№1513 (17.12, Manjaro, Wayland, NVIDIA, WebKitGTK без DMABUF): «ужасно залагивает Студия после запуска музыки —
наведение на кнопки лагает, буквы в форме жалобы появляются по одной». Класс — «тяжёлая анимация на компьютере, который
рисует без видеокарты»: живой фон плеера, стекло-размытие поверх него и образы из частиц (WebGL).
- фон плеера сам упрощается, если окно не успевает давать кадры (или кадр дорог): без пятен, без стекла, без «Образов»;
  на быстром компьютере остаётся полным; не чаще 30 кадров в секунду;
- раздел закрыт — холст освобождается и не рисуется;
- образы из частиц (Holo) не запускаются на программном WebGL (llvmpipe, SwiftShader…) — ни в студии, ни в виджете."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


holo = (ROOT / "ui/assets/holo.js").read_text(encoding="utf-8")
ok("UNMASKED_RENDERER_WEBGL" in holo and "llvmpipe|softpipe|swiftshader" in holo and "if (soft && !root.HOLO_SOFT) return false" in holo,
   "образы: на программном WebGL — не показываем")
css = (ROOT / "ui/studio/studio.css").read_text(encoding="utf-8")
ok(re.search(r"\.mm-now\.lite [^{]*\{[^}]*backdrop-filter: none", css) is not None, "упрощённый плеер — без стекла поверх холста")

from playwright.sync_api import sync_playwright
# свой requestAnimationFrame и свои часы (проверка не зависит от загрузки машины): кадры подаём сами — «быстрый» компьютер (33 мс) и «не успевает» (120 мс между кадрами)
RAF = r"""window.FR = { q: [], t: 1000 }; window.requestAnimationFrame = (cb) => { FR.q.push(cb); return FR.q.length; };
window.cancelAnimationFrame = () => {}; Object.defineProperty(performance, "now", { value: () => FR.t, configurable: true });
window.feed = (dt, n) => { for (let k = 0; k < n; k++) { FR.t += dt; const q = FR.q; FR.q = []; q.forEach(cb => { try { cb(FR.t); } catch (e) {} }); } };"""
CORE = r"""(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
  core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; try { core.ws.close(); } catch (e) {} } core.connected = true;
  core.call = async (c) => c === "mm_vis" ? { playing: true, bands: [.9, .8, .7, .6, .5, .4, .3, .2] } : ({});
  setTimeout(() => { core.emit("hello", { settings: { ui: { welcome: "done", news_seen: "99.0.0" }, llm: { active: "m" }, features: {}, tts: { text_only: true } },
    status: {}, persona: "lira", personas: [{ id: "lira", name: "Лира", color: "#9BD4FF" }], reminders: [], state: "idle" }); }, 120); }; ready(); })();"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1200, "height": 860}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(RAF); pg.add_init_script(CORE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1500)
    pg.click('nav button[data-p="music"]'); pg.wait_for_timeout(400)
    pg.evaluate("feed(16.7, 200)")
    r = pg.evaluate("({ lite: MMV.lite || 0, cls: document.getElementById('mm-now').classList.contains('lite'), w: document.getElementById('mm-vis').width })")
    ok(r["lite"] == 0 and not r["cls"] and r["w"] > 0, f"быстрый компьютер — полный фон: {r}")
    n0 = pg.evaluate("(() => { window.DRAWS = 0;"
                     " const c = document.getElementById('mm-vis'), o = c.getContext.bind(c); c.getContext = (k) => (DRAWS++, o(k)); feed(16.7, 60); return DRAWS; })()")
    ok(25 <= n0 <= 35, f"не чаще 30 кадров в секунду: за 1 с — {n0}")
    pg.evaluate("feed(900, 1); feed(16.7, 120); feed(600, 1); feed(16.7, 120)")
    ok(pg.evaluate("MMV.lite || 0") == 0, "одна заминка (пауза, окно спало) — фон не упрощается (ревью 1.1.98)")
    pg.click('nav button[data-p="about"]'); pg.evaluate("feed(16.7, 3)"); pg.click('nav button[data-p="music"]'); pg.wait_for_timeout(300)
    pg.evaluate("feed(400, 1); feed(16.7, 120)")
    ok(pg.evaluate("MMV.lite || 0") == 0, "ушли из раздела и вернулись — не считается медленным кадром")
    pg.evaluate("feed(120, 80)")
    r = pg.evaluate("({ lite: MMV.lite || 0, cls: document.getElementById('mm-now').classList.contains('lite') })")
    ok(r["lite"] >= 1 and r["cls"], f"окно не успевает (кадр раз в 120 мс) — фон упрощается: {r}")
    ok(pg.evaluate("getComputedStyle(document.querySelector('.mm-ctl button')).backdropFilter") in ("none", ""), "и кнопки без стекла")
    pg.evaluate("feed(16.7, 200)")
    ok(pg.evaluate("MMV.lite || 0") >= 1, "назад не прыгает (не мигает туда-сюда)")
    pg.click('nav button[data-p="about"]'); pg.wait_for_timeout(200); pg.evaluate("feed(16.7, 5)")
    r = pg.evaluate("({ raf: MMV.raf, w: document.getElementById('mm-vis').width })")
    ok(r["raf"] == 0 and r["w"] == 0, f"раздел закрыт — не рисуем, холст освобождён: {r}")
    b.close()
ok(not errs, f"без ошибок на странице: {errs[:2]}")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
