"""Пульт и Радар (владелец 06.12: «насколько полезно то, что мне здесь показывается… показывать только то, что важно, или с
обработкой — что важно из новостей на этот час»; «если в Радаре что-то обновляется — показывать красиво, как для длительных
задач»). Проверяем: на круг и в «Сегодня» из Радара — только важное (сигнал ≥ 6, не больше шести); «главное за час» —
одна фраза моделью Радара раз в час и только при новом важном (без нового — модель не зовём); сверху «Сегодня» — эта фраза
и источники; пока Радар разбирает — живой экран радара на карточке."""
import json, os, re, sys, tempfile, time, urllib.parse
from pathlib import Path
from types import SimpleNamespace
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT), str(ROOT / "core")]
import insight as I  # noqa: E402
import engine_insight as EI  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


now = time.time()
tmp = Path(tempfile.mkdtemp())
emits = []
eng = SimpleNamespace(emit=lambda *a, **k: emits.append(k.get("what")), s=SimpleNamespace(active_llm=lambda: {"name": "x"}, get=lambda *a, **k: None, lang=lambda: "ru"))
R = EI.Radar(eng, root=tmp)
items = []
for i, sg in enumerate([9.0, 7.5, 6.0, 5.9, 3.0, 2.0, 8.0, 6.5, 7.0]):
    items.append({"id": f"i{i}", "title": f"Материал {i}", "src_name": f"Источник {i}", "url": f"https://e.x/{i}", "ts": now - (i + 1) * 900,
                  "seen": now - (i + 1) * 900, "a": {"signal": sg, "summary": f"суть {i}"}})
R.st.save("items", items)
calls = []
R._ask = lambda system, user, max_tokens=700: (calls.append(user), "Главное: материал 0 меняет правила ниши, а материал 6 это подтверждает. Лишнее.")[1]
h = R.hour_line()
ok(len(calls) == 1 and h.get("text", "").startswith("Главное: материал 0") and h["text"].endswith("подтверждает."), f"«главное за час» — одна фраза: {h.get('text')!r}")
ok(h.get("ids") == ["i0", "i6", "i1"], f"источники — три сильнейших: {h.get('ids')}")
ok("Материал 4" not in calls[0] and "Материал 3" not in calls[0], "в фразу идёт только важное (сигнал ≥ 6)")
R.hour_line()
ok(len(calls) == 1, "через минуту — модель не зовём (раз в час)")
R.st.save("hour", dict(R.st.load("hour", {}), at=now - 4000))
R.hour_line()
ok(len(calls) == 1, "час прошёл, но нового важного нет — модель не зовём")
items.append({"id": "new", "title": "Свежее важное", "src_name": "S", "ts": now - 60, "seen": now - 60, "a": {"signal": 8.8, "summary": "x"}})
R.st.save("items", items)
R.hour_line()
ok(len(calls) == 2 and "hour" in emits, "появилось новое важное — новая фраза, Пульт узнаёт")

# ---------- pult_data ----------
import commands_tasks as CT  # noqa: E402
fake = SimpleNamespace(insight=R, persona_name=lambda: "Лира", workspace=SimpleNamespace(notes=lambda limit=0: [], memory_get=lambda: "", root=tmp),
                       reminders=SimpleNamespace(items=[]), sitechat=None, close=None, plugwatch=None)
R.running = {"k": "analyze", "x": "Разбираемый заголовок"}
R.st.save("items", items + [{"id": "q1", "title": "В очереди", "ts": now, "seen": now}, {"id": "q2", "title": "Ещё", "ts": now, "seen": now}])
d = CT.CommandsTasksMixin._pult_data(fake) if hasattr(CT, "CommandsTasksMixin") else None
if d is None:
    cls = next(v for v in vars(CT).values() if isinstance(v, type) and hasattr(v, "_pult_data"))
    d = cls._pult_data(fake)
rd = [x for x in d["day"] if x["k"] == "radar"]
ok(len(rd) == 6 and all(x["s"] >= 6 for x in rd), f"на круге из Радара — только важное, не больше шести: {[x['s'] for x in rd]}")
ok(d["radar"]["items"][0]["title"] == "Материал 0", f"на карточке — сильнейшее, а не последнее: {d['radar']['items'][0]['title']}")
ok(d["radar"].get("hour", {}).get("t", "").startswith("Главное") and len(d["radar"]["hour"]["items"]) == 3, "«главное за час» уходит Пульту с источниками")
ok(d["radar"].get("run", {}).get("x") == "Разбираемый заголовок", "Радар разбирает — Пульт знает что")

# ---------- Пульт ----------
FAKE = """window.pywebview = { api: new Proxy({}, { get: (_, k) => (...a) => k === 'pad_size' ? Promise.resolve([840, 560]) : Promise.resolve(true) }) };"""
CORE = r"""
(() => { const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.connected = true;
    core.call = async (c, a) => { if (c === "pad_tabs") return { tabs: [{ name: "Главное", mtime: 1 }], active: "Главное" };
      if (c === "pad_read") return { name: a.name, text: "", mtime: 1 }; if (c === "pult_data") return DATA; return {}; };
    setTimeout(() => core.emit("hello", { settings: { ui: { pult_seen: true }, features: {} } }), 250); };
  ready(); })();
"""
URL = (ROOT / "ui/pad.html").as_uri() + "?skin=neusky&cfg=" + urllib.parse.quote(json.dumps({"side": "left", "gap": 14, "clips": []}))
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 840, "height": 560}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"^https?://"), lambda q: q.abort())
    pg.add_init_script(FAKE); pg.add_init_script(CORE.replace("DATA", json.dumps(d, ensure_ascii=False)))
    pg.goto(URL); pg.wait_for_timeout(1100)
    pg.evaluate("document.getElementById('pt-tab').click()"); pg.wait_for_timeout(700)
    r = pg.evaluate("""() => { const h = document.querySelector('#pu-feed .pu-hour'), sw = document.querySelector('.pu-card.radar .pu-sw');
      return { hour: h ? h.innerText : '', src: h ? [...h.querySelectorAll('.pu-hs button')].map(x => x.dataset.go) : [],
               sw: sw ? sw.innerText : '', beam: !!document.querySelector('.pu-sw .beam'), blips: document.querySelectorAll('.pu-sw .bl').length,
               feed: [...document.querySelectorAll('#pu-feed li')].length }; }""")
    ok("Главное за час" in r["hour"] and "материал 0 меняет" in r["hour"], f"сверху «Сегодня» — «главное за час»: {r['hour'][:80]!r}")
    ok(r["src"] == ["insight:i0", "insight:new", "insight:i6"], f"источники открывают статьи в Радаре: {r['src']}")
    ok("Разбираю «Разбираемый заголовок»" in r["sw"] and "в очереди 2" in r["sw"] and r["beam"] and r["blips"] == 6, f"Радар разбирает — живой экран: луч, отметки, что и сколько ({r['sw']!r}, {r['blips']})")
    os.environ.get("PULT_SHOTS") and pg.screenshot(path=os.environ["PULT_SHOTS"] + "/pult-radar.png")
    ok(not errs, f"без ошибок страницы: {errs[:2]}")
    b.close()
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
