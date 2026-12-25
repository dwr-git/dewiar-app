"""«Платежи» (25.12, владелец сверял коммунальные). №1586: в теме дня («Сталь») траты не читались — проверяем все темы; №1587: чек к оплате
открывается из истории; №1588: снимок в «Как платить» — из буфера и перетаскиванием, как и кнопкой."""
import base64, datetime as dt, io, json, os, re, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "tests")]
from contrast_lib import audit  # noqa: E402
SHOT = os.environ.get("DEWIAR_SHOT")
fails, errs = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# ---------- ядро: вложение путём (окно Linux отдаёт перетащенный файл путём) ----------
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(tmp / "c"), DEWIAR_WORKSPACE=str(tmp / "ws"))
from engine_pay import PayMixin  # noqa: E402
from payments import Payments  # noqa: E402
ws = SimpleNamespace(ensure=lambda: (tmp / "ws").mkdir(exist_ok=True) or str(tmp / "ws"), root=tmp / "ws")
pm = Payments(tmp / "payments.json", None); pm.ws = ws
bill = pm.bill_save({"name": "Учёба", "kind": "yearly"}); pm._save = lambda *a, **k: None
buf = io.BytesIO(); Image.new("RGB", (40, 60), "#fff").save(buf, "PNG"); PNG = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
(tmp / "чек.png").write_bytes(buf.getvalue()); (tmp / "x.sh").write_text("rm")
eng = PayMixin.__new__(PayMixin); eng.payments, eng.workspace = pm, ws
cmd = getattr(eng, "pay_command", None) or getattr(eng, "_pay_cmd", None) or getattr(eng, "_cmd_pay", None)
r = cmd("pay_attach", {"target": "bill", "id": bill["id"], "from": str(tmp / "чек.png")})
ok(r["img"] and (tmp / "ws" / r["path"]).read_bytes() == buf.getvalue(), f"вложение по пути файла: {r['name']}")
for bad in (str(tmp / "x.sh"), str(tmp / "нет.png")):
    try:
        cmd("pay_attach", {"target": "bill", "id": bill["id"], "from": bad}); ok(False, f"не вложение: {bad}")
    except ValueError as e:
        ok(True, f"не вложение — понятно сказано: {e}")

now = dt.date.today()
CATS = ["Другое", "Продукты", "Кафе и рестораны", "Дом и связь", "Работа", "Транспорт", "Переводы", "Здоровье", "Красота и спорт", "Развлечения"]
items = [{"id": f"m{i}", "kind": "expense", "amount": 200 - i * 17, "currency": "BYN", "category": c, "cat": c, "note": f"запись {i}", "date": now.isoformat(), "ts": i, "created": 1.79e9 + i} for i, c in enumerate(CATS)]
bills = [{"id": f"b{i}", "name": n, "icon": ic, "kind": "meter" if i < 2 else "fixed", "group": "Дом", "archived": False, "how": "ЕРИП → Газ", "phones": "", "att": [], "year": 500, "now": s, "last": {"date": now.isoformat(), "amount": 72.05, "reading": 28079, "used": 314}}
         for i, (n, ic, s) in enumerate([("Газ", "🔥", {"s": "paid", "amount": 72.05}), ("Вода", "💧", {"s": "overdue", "due": now.isoformat()}), ("Интернет", "🌐", {"s": "soon", "due": now.isoformat()}), ("Кредит", "🏦", {"s": "unpaid"})])]
pays = [{"id": "p1", "bill": "b0", "date": now.isoformat(), "amount": 878, "note": "колледж", "att": [{"id": "a1", "name": "чек.png", "path": "Платежи/чек.png", "img": True}]},
        {"id": "p2", "bill": "b0", "date": now.isoformat(), "amount": 820, "att": [{"id": "a2", "name": "квитанция.pdf", "path": "Платежи/квитанция.pdf", "img": False}, {"id": "a3", "name": "ещё.pdf", "path": "Платежи/ещё.pdf", "img": False}]}, {"id": "p3", "bill": "b0", "date": now.isoformat(), "amount": 5, "att": []}]
FAKE = """(() => { window.calls = []; const D = %s;
  window.pywebview = { api: new Proxy({}, { get: (_, k) => async () => k === "clipboard_image" ? (window.CLIP || "") : true }) };
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "money_list") return D.items; if (c === "calendar_month") return { currency: "BYN" };
      if (c === "money_summary") return { by_currency: [{ currency: "BYN", income: 0, expense: 900, expense_cats: [] }] };
      if (c === "pay_overview") return { bills: D.bills, total_year: 100, year: 2026, kinds: { meter: { title: "По счётчику" }, fixed: { title: "Одна сумма" } }, groups: ["Дом"] };
      if (c === "pay_list") return D.pays; if (c === "pay_file") return { url: D.png };
      if (c === "fam_get") return { active: false }; if (c === "pay_attach") return { id: "n" }; if (c === "ws_open") return {}; throw new Error("нет"); };
    setTimeout(() => core.emit("hello", {}), 200); }; ready(); })();""" % json.dumps({"items": items, "bills": bills, "pays": pays, "png": PNG}, ensure_ascii=False)
skins = re.findall(r'\{ id: "(\w+)", name: "([^"]+)"', (ROOT / "ui/assets/skins.js").read_text(encoding="utf-8"))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(FAKE)
    pg.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); pg.wait_for_timeout(900)
    pg.evaluate("() => { const w = document.querySelector('#wlc'); if (w) w.remove(); document.querySelector('nav button[data-p=\"pay\"]').click(); }"); pg.wait_for_timeout(1500)
    tab = lambda t: (pg.evaluate("(t) => { pyClose(); document.querySelector(`#py-tabs button[data-t=\"${t}\"]`).click(); }", t), pg.wait_for_timeout(350))  # noqa: E731

    # ---------- №1586: читается во всех темах ----------
    ok(len(skins) > 15, f"тем: {len(skins)}")
    for sk, name in skins:
        pg.evaluate("(s) => studioSkin(s)", sk); tab("spend"); pg.wait_for_timeout(700); bad = audit(pg, "#p-pay", 3.3)
        if SHOT:
            pg.screenshot(path=f"{SHOT}/pay-{sk}.png")
        tab("month"); bad += audit(pg, "#p-pay", 3.3)
        ok(not bad, f"«{name}»: траты и обязательные читаются (контраст ≥ 3,3): " + "; ".join(f"{x['sel']} «{x['text'][:18]}» {x['ratio']}" for x in bad[:5]) + (f" …всего {len(bad)}" if len(bad) > 5 else ""))
    pg.evaluate("studioSkin('neusky')")

    # ---------- №1587: чек из истории ----------
    pg.evaluate("pyOpen('b0', 'hist')"); pg.wait_for_timeout(500)
    ok([x.strip() for x in pg.locator("#py-drawer .py-clip").all_inner_texts()] == ["📎 Чек", "📎 Чеки · 2"], f"у оплаты с чеком — кнопка: {pg.locator('#py-drawer .py-clip').all_inner_texts()}")
    pg.locator("#py-drawer .py-clip").first.click(); pg.wait_for_timeout(300)
    ok(pg.locator(".py-light img").count() == 1 and pg.locator(".py-light img").get_attribute("src").startswith("data:image"), "нажали — чек во весь экран")
    if SHOT:
        pg.screenshot(path=f"{SHOT}/pay-check.png")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200); ok(pg.locator(".py-light").count() == 0 and pg.is_visible("#py-drawer"), "Esc закрывает чек, панель на месте")
    pg.locator("#py-drawer .py-clip").nth(1).click(); pg.wait_for_timeout(200)
    ok(["ws_open", {"path": "Платежи/квитанция.pdf"}] in pg.evaluate("calls"), "PDF — программой системы")
    pg.evaluate("document.querySelector('#py-drawer [data-edit=\"p1\"]').click()"); pg.wait_for_timeout(300)
    pg.locator("#pp-files [data-att]").first.click(); pg.wait_for_timeout(300); ok(pg.locator(".py-light img").count() == 1, "и в окне правки оплаты чек открывается"); pg.keyboard.press("Escape")

    # ---------- №1588: вставка и перетаскивание ----------
    att = "() => calls.filter(c => c[0] === 'pay_attach').map(c => c[1])"
    paste = """(f) => { const e = new Event("paste", { bubbles: true, cancelable: true }); const dt = new DataTransfer();
      if (f.file) dt.items.add(new File([new Uint8Array([1, 2])], "снимок.png", { type: "image/png" })); if (f.text) dt.setData("text", f.text);
      Object.defineProperty(e, "clipboardData", { value: dt }); document.querySelector(f.sel).dispatchEvent(e); }"""
    pg.evaluate("window.CLIP = ''"); pg.evaluate(paste, {"sel": ".py-mbox #pp-note", "file": True}); pg.wait_for_timeout(300)
    ok("снимок.png" in pg.inner_text("#pp-files"), "окно оплаты: снимок из буфера"); pg.evaluate("document.querySelector('#pp-no').click()"); pg.wait_for_timeout(300)
    pg.evaluate("pyOpen('b0', 'how')"); pg.wait_for_timeout(500); pg.evaluate("calls.length = 0")
    pg.evaluate(paste, {"sel": "#py-how", "file": True}); pg.wait_for_timeout(500)
    ok([x["name"] for x in pg.evaluate(att)] == ["снимок.png"], f"«Как платить»: снимок из буфера страницы: {pg.evaluate(att)}")
    pg.evaluate("(u) => { calls.length = 0; window.CLIP = u; }", PNG); pg.evaluate(paste, {"sel": "#py-how"}); pg.wait_for_timeout(500)
    got = pg.evaluate(att); ok(len(got) == 1 and got[0]["data"].startswith("data:image/png") and got[0]["name"].startswith("Снимок"), f"страница снимка не получила (Linux) — отдаёт окно: {[x['name'] for x in got]}")
    pg.evaluate("calls.length = 0"); pg.evaluate(paste, {"sel": "#py-how", "text": "ЕРИП"}); pg.wait_for_timeout(300); ok(pg.evaluate(att) == [], "текст — в поле, а не вложением")
    drop = """(f) => { const e = new Event("drop", { bubbles: true, cancelable: true }); const dt = new DataTransfer();
      if (f) dt.items.add(new File([new Uint8Array([1])], "чек.jpg", { type: "image/jpeg" })); Object.defineProperty(e, "dataTransfer", { value: dt }); document.querySelector("#py-how").dispatchEvent(e); }"""
    pg.evaluate("calls.length = 0"); pg.evaluate(drop, True); pg.wait_for_timeout(400); pg.evaluate("dwNativeDrop(['/home/u/чек.jpg'])"); pg.wait_for_timeout(300)
    ok([x["name"] for x in pg.evaluate(att)] == ["чек.jpg"], f"бросили на панель — один раз, даже если окно отдало тот же файл следом: {pg.evaluate(att)}")
    pg.evaluate("calls.length = 0; PY.lastDrop = 0"); pg.evaluate(drop, False); pg.evaluate("dwNativeDrop(['/home/u/Загрузки/квитанция.pdf'])"); pg.wait_for_timeout(400)
    ok([(x["name"], x["from"]) for x in pg.evaluate(att)] == [("квитанция.pdf", "/home/u/Загрузки/квитанция.pdf")], f"файл отдало окно (Linux) — вложен путём: {pg.evaluate(att)}")
    pg.evaluate("calls.length = 0; PY.lastDrop = 0; pyClose()"); pg.evaluate("dwNativeDrop(['/home/u/x.pdf'])"); pg.wait_for_timeout(300); ok(pg.evaluate(att) == [], "панель закрыта — никуда не кладём")
    ok(not errs, f"без ошибок: {errs[:2]}")
    b.close()
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}"); sys.exit(1 if fails else 0)
