"""Компьютер, «Дела и напоминания» и «Календарь» (человек 07.12: «я на компьютере» — «если вручную войти в задачу —
изменить можно, а отметить, что выполнена, — нет; если даёшь отсрочку — происходит дублирование, 5 дел сдублировалось»):
— «Отложить» (кнопкой, голосом, из Telegram): разовое переезжает под тем же id, у повторяющегося — одна копия <id>-s;
  сколько ни откладывай — дел не прибавляется (и синхронизация с телефоном сходится по тому же id);
— в правке напоминания (и в «Делах», и в «Календаре») — «✓ Выполнено»."""
import json, os, re, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_remind as TR  # noqa: E402
R = TR.Reminders.__new__(TR.Reminders)                 # без потока: только список
R.items, R._lock, R.on_change = [], __import__("threading").RLock(), None
R.path = tmp / "rem.json"
R._save = lambda: None
now = datetime.now()
x = R.add(now + timedelta(minutes=1), "Купить хлеб")
R.items = [i for i in R.items if i["id"] != x["id"]]   # прозвенело — разовое ушло из списка (как в _loop)
for k in range(3):
    R.snooze(dict(x), now + timedelta(minutes=10 * (k + 1)))
ids = [i["id"] for i in R.items]
ok(ids == [x["id"]], f"разовое, отложенное трижды, — одно дело под тем же id: {ids}")
y = R.add(now + timedelta(minutes=1), "Выпить витамины", repeat="daily")
fired = dict(y)                                         # повторяющееся остаётся в расписании
for k in range(3):
    s = R.snooze(dict(fired, id=fired["id"] if k == 0 else y["id"] + "-s"), now + timedelta(minutes=10 * (k + 1)))
ids = sorted(i["id"] for i in R.items)
ok(ids == sorted([x["id"], y["id"], y["id"] + "-s"]) and not s.get("repeat"), f"повторяющееся: правило на месте и одна отложенная копия: {ids}")
ok(TR.Reminders.ack_base(y["id"] + "-s") == y["id"] and TR.Reminders.ack_base("ab12-s1765000000") == "ab12", "отложенное — то же напоминание («услышали» на всех устройствах)")
acts = (ROOT / "core/acts_alarm.py").read_text(encoding="utf-8")
ok("self.reminders.snooze(item, when)" in acts and "self.reminders.add(when, item[\"text\"]" not in acts, "«Отложить» в ядре — переезд, а не новое дело")

# студия: «✓ Выполнено» в правке
FAKE = """(() => { window.calls = [];
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]); if (c === "month_get" || c === "ideas_list") throw new Error("нет"); return {}; };
    setTimeout(() => core.emit("hello", {}), 200); }; ready(); })();"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); st = b.new_page(viewport={"width": 1300, "height": 900})
    st.on("pageerror", lambda e: errs.append(str(e)))
    st.route(re.compile(r"^https?://"), lambda r: r.abort()); st.add_init_script(FAKE)
    st.goto((ROOT / "ui/settings.html").as_uri() + "?port=1"); st.wait_for_timeout(1200)
    st.evaluate("""() => { const w = document.querySelector('#wlc'); if (w) w.remove(); document.querySelector('nav button[data-p="reminders"]').click();
      RT.tab = 'all'; renderReminders([{ id: 'r1', text: 'Купить хлеб', at: new Date(Date.now() + 3600e3).toISOString(), at_hm: '12:00', when: 'сегодня в 12:00', kind: 'reminder' }]); }""")
    st.wait_for_timeout(300)
    st.evaluate("""() => document.querySelector('#p-reminders .ritem button[title="Изменить"]').click()"""); st.wait_for_timeout(200)
    ok(st.locator("#p-reminders .ritem .ract button:has-text('Выполнено')").count() == 1, "«Дела и напоминания» → «Изменить» — есть «✓ Выполнено»")
    st.evaluate("() => [...document.querySelectorAll('#p-reminders .ritem .ract button')].find(b => /Выполнено/.test(b.textContent)).click()"); st.wait_for_timeout(300)
    ok(["done_reminder", {"id": "r1"}] in st.evaluate("calls"), "«✓ Выполнено» — отмечает сделанным (done_reminder)")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
day = (ROOT / "ui/studio/day.js").read_text(encoding="utf-8")
ok('id="re-done">✓ Выполнено' in day and 'core.call("done_reminder", { id: it.id })' in day, "«Календарь» → правка напоминания — тоже «✓ Выполнено»")
sys.exit(1 if fails else 0)
