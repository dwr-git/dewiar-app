"""№1585 (25.12, владелец): «каждый месяц вношу коммунальные… где делся раздел „Платежи“?» Набор меню «Для работы» включила сама программа и
спрятала раздел с его счетами. Теперь: 1) есть счета, а раздела нет — один раз возвращаем; спрятали потом сами — не спорим; 2) набор не прячет
«Платежи» со счетами; 3) «Компания» у того, кто уже пользуется, ничего не прячет; новой установке — набор «Для работы», как был; 4) поиск меню
находит раздел по «оплаты», «коммунальные», даже скрытый."""
import json, os, re, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
tmp = Path(tempfile.mkdtemp()); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from settings import Settings  # noqa: E402
from engine_pay import nav_pay_back  # noqa: E402
WORK = ["team", "clients", "insight", "sites", "chat", "reminders", "calendar", "notes", "docs", "tasks", "close", "vault"]
gas, old = {"id": "b1", "name": "Газ"}, {"id": "b2", "name": "Старый", "archived": True}


def st(name, ui, **k):
    (tmp / name).write_text(json.dumps(dict({"ui": ui}, **k)), encoding="utf-8")
    return Settings(tmp / name)


s = st("a.json", {"home_apps": WORK, "home_at": 5.0})
ok(nav_pay_back(s, SimpleNamespace(bills=[gas])) and s.get("ui", "home_apps") == WORK[:8] + ["pay"] + WORK[8:], f"счета есть, раздела нет — вернулся, рядом с заметками: {s.get('ui', 'home_apps')}")
ok(s.get("ui", "home_at") == 5.001, "чуть новее прежнего: дойдёт до других компьютеров, а меню, настроенное там позже, останется главнее")
s.update({"ui": {"home_apps": WORK}})
ok(not nav_pay_back(s, SimpleNamespace(bills=[gas])) and "pay" not in s.get("ui", "home_apps"), "спрятал потом сам — второй раз не возвращаем")
s = st("b.json", {"home_apps": WORK, "home_at": 5.0})
ok(not nav_pay_back(s, SimpleNamespace(bills=[old])) and s.get("ui", "home_at") == 5.0, "счетов нет (или в архиве) — меню не трогаем")
s = st("c.json", {"home_apps": ["pay"] + WORK, "home_at": 5.0}); nav_pay_back(s, SimpleNamespace(bills=[gas]))
ok(s.get("ui", "home_apps") == ["pay"] + WORK and s.get("ui", "home_at") == 5.0, "раздел на месте — порядок и время меню прежние")
s = st("d.json", {"home_apps": ["chat"]}, senior={"on": True}); ok(not nav_pay_back(s, SimpleNamespace(bills=[gas])), "«Для старших» — свой набор, не трогаем")
eng = (ROOT / "core/engine.py").read_text(encoding="utf-8")
ok(eng.index("self.payments = Payments(") < eng.index("nav_pay_back(self.s"), "ядро возвращает раздел при запуске")

from playwright.sync_api import sync_playwright  # noqa: E402
FAKE = """(() => { window.calls = []; window.BILLS = [{ id: "b1", name: "Газ" }];
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "settings_save") return Object.assign({}, S, a.patch, { ui: Object.assign({}, S.ui, (a.patch || {}).ui || {}), features: Object.assign({}, S.features, (a.patch || {}).features || {}) });
      if (c === "pay_overview") return { bills: BILLS };
      return {}; };
  };
  ready(); })();"""
VIS = "(ps) => ps.filter(p => { const b = document.querySelector(`nav button[data-p=\"${p}\"]`); return b && !b.hidden && !b.classList.contains('nh'); })"
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []

    def page(ui, bills=True):
        pg = b.new_page(viewport={"width": 1360, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(FAKE)
        pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(1200)
        pg.evaluate("""([ui, bills]) => { if (!S) S = {}; S.ui = Object.assign({ preset: "done", welcome: "done" }, ui); S.features = {}; if (!bills) BILLS = [];
          if (typeof featuresApply === "function") featuresApply(); hmNav(); }""", [ui, bills]); pg.wait_for_timeout(200)
        return pg

    pg = page({}); pg.evaluate("shPreset('work')"); pg.wait_for_timeout(500)
    ok(pg.evaluate(VIS, ["pay", "music", "team"]) == ["pay", "team"] and pg.evaluate("shCurSet()") == "work", f"набор «Для работы» руками: «Платежи» со счетами на месте: {pg.evaluate(VIS, ['pay', 'music', 'team'])}")
    pg.evaluate("shSet('pay', false)"); pg.wait_for_timeout(300)
    ok(pg.evaluate(VIS, ["pay"]) == [], "сам раздел скрыть можно")
    for q in ("оплаты", "коммунальные", "платежи"):
        pg.fill("#fd-q", q); pg.wait_for_timeout(500)
        ok("Платежи" in pg.inner_text("#fd-res"), f"поиск меню: «{q}» находит скрытые «Платежи»: {pg.inner_text('#fd-res')[:80]!r}")
    pg.close()
    pg = page({}, bills=False); pg.evaluate("shPreset('work')"); pg.wait_for_timeout(500)
    ok(pg.evaluate(VIS, ["pay"]) == [], "счетов нет — набор прячет, как раньше"); pg.close()
    pg = page({"home_at": 1700000000.5}); pg.evaluate("shApplyWork()"); pg.wait_for_timeout(500)
    ok(pg.evaluate(VIS, ["pay", "music", "team", "clients"]) == ["pay", "music", "team", "clients"], f"компания у того, кто уже пользуется: ничего не спрятано, рабочее включено: {pg.evaluate(VIS, ['pay', 'music', 'team', 'clients'])}"); pg.close()
    pg = page({}, bills=False); pg.evaluate("shPreset('self')"); pg.wait_for_timeout(400); pg.evaluate("S.ui.home_at = 0; shApplyWork()"); pg.wait_for_timeout(500)
    ok(pg.evaluate(VIS, ["pay", "music", "team"]) == ["team"], f"новая установка (меню ставила программа) — набор «Для работы»: {pg.evaluate(VIS, ['pay', 'music', 'team'])}"); pg.close()
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
