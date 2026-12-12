"""Идея №547 (04.12, Сергей): «Чат в студии — переписка занимает четверть экрана: пояснение сверху висит всегда,
плашка „Текстовый режим“ — панель на всю ширину». Теперь пояснение — пока беседа пустая; в беседе лента поднимается
на его место; строка текстового режима — тонкая, с той же кнопкой «Включить голос»."""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def fake(items):
    return """(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => c === "chat_list" ? { items: %s, more: false } : {};
    setTimeout(() => core.emit("hello", {}), 200); }; ready(); })();""" % json.dumps(items, ensure_ascii=False)


items = [{"id": f"m{i}", "ts": 1793300000 + i, "role": "user" if i % 2 == 0 else "assistant", "who": "lira", "text": f"Сообщение {i}"} for i in range(12)]
shots = Path(os.environ.get("TMPDIR", "/tmp"))
with sync_playwright() as p:
    b = p.chromium.launch(); errors = []
    H = {}
    for name, its in (("empty", []), ("busy", items)):
        st = b.new_page(viewport={"width": 1300, "height": 900}); st.on("pageerror", lambda e: errors.append(str(e)))
        st.route(re.compile(r"^https?://"), lambda r: r.abort())
        st.add_init_script(fake(its))
        st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(1500)
        st.evaluate("document.querySelector('nav button[data-p=\"chat\"]').click()"); st.wait_for_timeout(300)
        st.evaluate("loadChat()"); st.wait_for_timeout(600)
        H[name] = st.evaluate("""() => ({ lead: getComputedStyle(document.querySelector('#p-chat > .lead')).display,
            box: document.getElementById('ch-box').getBoundingClientRect().height, top: document.getElementById('ch-box').getBoundingClientRect().top,
            gap: innerHeight - document.getElementById('ch-box').getBoundingClientRect().bottom,
            scroll: document.querySelector('main').scrollHeight - document.querySelector('main').clientHeight })""")
        if name == "busy":
            st.evaluate("S = Object.assign(S || {}, { ui: Object.assign((S && S.ui) || {}, { text_mode: true }) }); chatTmSync()"); st.wait_for_timeout(100)
            bar = st.evaluate("(() => { const r = document.getElementById('ch-tmbar').getBoundingClientRect(); return [r.height, document.querySelector('#ch-tmbar button').textContent]; })()")
            st.screenshot(path=str(shots / "chat_busy.png"))
            zg = []
            for z in ("1.25", "0.8"):                  # рецензия 1.1.80: «Масштаб интерфейса» — zoom на <html>
                zg.append(st.evaluate(f"""() => {{ document.documentElement.style.zoom = '{z}'; const m = document.querySelector('main'), b = document.getElementById('ch-box').getBoundingClientRect();
                  return [Math.round(m.getBoundingClientRect().bottom - b.bottom), m.scrollHeight - m.clientHeight]; }}"""))
            st.evaluate("document.documentElement.style.zoom = ''")
            H["zoom"] = zg
        st.close()
    b.close()
ok(H["empty"]["lead"] != "none", "пустая беседа — пояснение на месте (с чего начать)")
ok(H["busy"]["lead"] == "none", "в беседе — пояснения нет")
ok(H["busy"]["top"] < H["empty"]["top"] - 30 and H["busy"]["box"] > H["empty"]["box"] + 40,
   f"лента поднялась и выросла: верх {H['empty']['top']:.0f} → {H['busy']['top']:.0f}, высота {H['empty']['box']:.0f} → {H['busy']['box']:.0f}")
ok(0 <= H["busy"]["gap"] <= 24 and H["busy"]["scroll"] <= 1,
   f"№1450: беседа — до низа окна, без пустого поля под ней и без прокрутки страницы (снизу {H['busy']['gap']:.0f} px)")
ok(all(0 <= g <= 40 and sc <= 1 for g, sc in H["zoom"]), f"и при масштабе интерфейса 1,25 и 0,8 — до низа, без прокрутки: {H['zoom']}")
ok(bar[0] <= 40 and "Включить голос" in bar[1], f"текстовый режим — тонкая строка ({bar[0]:.0f} px) с кнопкой «Включить голос»")
ok(not errors, f"без ошибок на странице: {errors[:3]}")
if fails:
    sys.exit(1)
print("ALL OK")
