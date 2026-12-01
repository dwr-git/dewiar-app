"""«Сообщения Лиры» (владелец 01.12: «иногда Лира показывает полезную информацию — мало памяти и такого рода сообщения;
человек не успевает прочитать — появилось на виджете и исчезло, идёт в переписку посмотреть, а там нет»). Строка под
обликом (Engine.note) — полезная записывается (core/notices.py) и стоит в «Чате» студии по времени, тихой серой строкой;
пустяки («Слушаю…», «Скачиваю… 40%», «чего ждём — «Стоп» — прервать») — нет; одинаковая за 30 минут — одна запись со
счётчиком. Модели эти строки не уходят. В виджете такую строку можно нажать — откроется «Чат»."""
import json, os, re, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
os.environ["DEWIAR_STATE_DIR"] = tempfile.mkdtemp(); os.environ["DEWIAR_CONFIG_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(ROOT / "core"))
import notices  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


MEM = "Компьютеру не хватает памяти: Chrome занимает 6,2 ГБ. Закройте лишние вкладки — я стану быстрее."
ok(notices.keep(MEM, 1000) and notices.keep(MEM, 1300)["n"] == 2 and len(notices.load()) == 1, "та же строка за 30 минут — одна запись, счётчик 2")
ok(notices.keep(MEM, 1000 + 3600).get("n", 1) == 1 and len(notices.load()) == 2, "через час — новая запись")
for junk in ("Слушаю…", "Скачиваю голос Ирина…", "Загружаю GigaAM 40%", "Думаю над ответом. «Стоп» — прервать.", "ок"):
    ok(notices.keep(junk) is None, f"пустяк не пишется: «{junk}»")
for i in range(100):
    notices.keep(f"Сообщение номер {i} — проверка журнала", 5000 + i * 4000)
ok(len(notices.load()) == notices.MAX, f"храним последние {notices.MAX}")
ok(len(notices.since(5000 + 99 * 4000)) == 1, "since — только новее")
# Engine.note: показывает строку, полезную — пишет и шлёт событие notice
import engine  # noqa: E402
ev = []
fake = types.SimpleNamespace(status={}, emit=lambda k, **kw: ev.append((k, kw)), _g=lambda t: t)
engine.Engine.note(fake, "Мало места на диске: осталось 120 МБ. Удалите ненужное — иначе звук перестанет работать.")
engine.Engine.note(fake, "Слушаю…")
ok([k for k, _ in ev].count("notice") == 1 and ev[1][1]["item"]["text"].startswith("Мало места") and fake.status["note"] == "Слушаю…",
   f"Engine.note: строка под обликом как прежде; полезная — ещё и в журнал: {[k for k, _ in ev]}")
src = (ROOT / "core/commands_talk.py").read_text(encoding="utf-8")
ok('cmd == "notices_list"' in src, "команда notices_list для студии")
# студия: «Чат» вставляет сообщения по времени
from playwright.sync_api import sync_playwright  # noqa: E402
items = [{"id": "m1", "ts": 1793300000, "role": "user", "text": "Привет"}, {"id": "m2", "ts": 1793300010, "role": "assistant", "who": "lira", "text": "Здравствуйте!"},
         {"id": "m3", "ts": 1793300500, "role": "user", "text": "Как дела?"}]
notes = [{"id": "n1", "ts": 1793300100, "text": MEM, "n": 2, "last": 1793300400}]
FAKE = """(() => { window.calls = [];
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]); if (c === "chat_list") return { items: %s, more: false }; if (c === "notices_list") return %s; return {}; };
    setTimeout(() => core.emit("hello", {}), 200); };
  ready(); })();""" % (json.dumps(items, ensure_ascii=False), json.dumps(notes, ensure_ascii=False))
with sync_playwright() as p:
    b = p.chromium.launch(); errors = []
    st = b.new_page(viewport={"width": 1300, "height": 900}); st.on("pageerror", lambda e: errors.append(str(e)))
    st.route(re.compile(r"^https?://"), lambda r: r.abort()); st.add_init_script(FAKE)
    st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(1500)
    st.evaluate("document.querySelector('nav button[data-p=\"chat\"]').click()"); st.wait_for_timeout(300)
    st.evaluate("loadChat()"); st.wait_for_timeout(600)
    order = st.evaluate("[...document.querySelectorAll('#ch-msgs .cl-m, #ch-msgs .ch-sys')].map(x => x.classList.contains('ch-sys') ? 'SYS' : x.textContent.trim().slice(0, 12))")
    ok(len(order) == 4 and order[2] == "SYS", f"в «Чате» — по времени, между репликами: {order}")
    ok("2 раза" in st.inner_text(".ch-sys") and "Chrome" in st.inner_text(".ch-sys"), "строка с временем и «2 раза»")
    st.evaluate(f"core.emit('notice', {{ item: {{ id: 'n2', ts: 1793300600, text: 'Своя модель не отвечает — ответила через Dewiar.' }} }})"); st.wait_for_timeout(300)
    ok(st.evaluate("document.querySelectorAll('#ch-msgs .ch-sys').length") == 2, "новое сообщение — сразу в ленте")
    b.close()
ok(not errors, f"без ошибок на странице: {errors[:3]}")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok('classList.toggle("keep", kept)' in hud and 'open_settings("chat")' in hud[hud.index('$("note").addEventListener'):][:300], "виджет: полезную строку можно нажать — откроется «Чат»")
print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
