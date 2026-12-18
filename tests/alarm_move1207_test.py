"""Идея 07.12 (Алина, на компьютере): «когда есть уведомление — нет возможности перенести сразу на другой день или время,
просто предлагает отложить на… до 1 часа»:
— окно-будильник: «10 мин», «1 час», «Завтра» (в то же время; у повторяющегося — «30 мин»), «Другое…» — когда словами,
  под полем — как поняли, «Перенести»; пропущенное — новое напоминание на тот же день и время;
— ядро: alarm_snooze { when } — то же напоминание переезжает на день и время (как «Отложить», без копий);
— голосом, пока звенит: «перенеси на завтра в 9», «отложи на вечер» — на день и время, а не на 10 минут."""
import os, re, sys, tempfile, threading, urllib.parse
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


import acts_alarm as AA  # noqa: E402
import tools_remind as TR  # noqa: E402
S = AA.AlarmMixin._snooze_at
now = datetime.now()
# ночью, до 4 утра, «завтра» — наступающее утро (№1253): ожидания считаем от «логических суток»
day0 = now - timedelta(hours=4)
t = S("завтра в 9:00")
ok(t and t.date() == (day0 + timedelta(days=1)).date() and (t.hour, t.minute) == (9, 0), f"«завтра в 9:00» — завтра в 9: {t}")
t = S("в пятницу в 18:00")
ok(t and t.weekday() == 4 and t.hour == 18, f"«в пятницу в 18:00»: {t}")
ok(S("перенеси на послезавтра утром") and S("перенеси на послезавтра утром").date() == (day0 + timedelta(days=2)).date(), "«перенеси на послезавтра утром»")
ok(S("") is None and S("абракадабра") is None and S("каждый день в 9") is None, "непонятное и повтор — не перенос")
import types  # noqa: E402
fake = types.SimpleNamespace(reminders=None)
# 18.12: в пятницу в 17:32 «в пятницу в 18:00» показывалось «через 28 мин» — день, который никогда не «через час»
pr = AA.AlarmMixin._reminder_cmd(fake, "reminder_parse", {"phrase": "послезавтра в 18:00", "when_only": True})
ok(pr and "18:00" in pr["when"] and not pr["repeat_text"], f"подсказка под полем: только «когда» понимается: {pr}")
ok(not AA.AlarmMixin.MOVE_RX.search("отложи на 10 минут") and AA.AlarmMixin.MOVE_RX.search("отложи на вечер"), "минуты — по-прежнему «отложить», день и время — «перенести»")


import engine_tools as ET  # noqa: E402


class Eng(AA.AlarmMixin):                       # только то, что нужно alarm_finish и голосу
    SNOOZE_RX, ACK_WORDS = ET.ToolsMixin.SNOOZE_RX, ET.ToolsMixin.ACK_WORDS

    def __init__(self):
        self._alarm_lock = threading.Lock(); self.alarm = None; self.state = "idle"; self.turn = None; self.said = []; self.ev = []
        R = TR.Reminders.__new__(TR.Reminders)
        R.items, R._lock, R.on_change, R.path, R._save = [], threading.RLock(), None, tmp / "rem.json", (lambda: None)
        R.ack = lambda *a, **k: None
        self.reminders = R

    def cancel_turn(self): pass
    def _care_after(self, item, result): pass
    def _care_item(self, item): return False
    def emit(self, kind, **kw): self.ev.append((kind, kw))
    def announce(self, text): self.said.append(text)
    def set_state(self, s): self.state = s
    def play_tone(self, *a): pass

    def ring(self, item):
        self.alarm = {"item": item, "done": threading.Event(), "fired": 0}


e = Eng()
x = e.reminders.add(now + timedelta(minutes=1), "Полить цветы")
e.reminders.items = [i for i in e.reminders.items if i["id"] != x["id"]]          # прозвенело — разовое ушло из списка
e.ring(dict(x))
r = e._reminder_cmd("alarm_snooze", {"id": x["id"], "when": "завтра в 10:00"})
it = [i for i in e.reminders.items if i["id"] == x["id"]]
ok(r and r.get("snooze_id") == x["id"] and len(e.reminders.items) == 1 and it and it[0]["at"].startswith((day0 + timedelta(days=1)).strftime("%Y-%m-%dT10:00")),
   f"окно «Завтра»/«Другое…» — то же напоминание переехало на завтра в 10:00: {r} {[i['at'] for i in e.reminders.items]}")
e.ring(dict(it[0]))
r = e._reminder_cmd("alarm_snooze", {"id": x["id"], "minutes": 30})
ok(r and len(e.reminders.items) == 1, "минуты — как раньше, без копий")
e.ring(dict(e.reminders.items[0]))
ok(e._alarm_voice("перенеси на завтра в 9") and e.said and ("завтра" in e.said[-1] or (now.hour < 4 and "утром" in e.said[-1])) and e.alarm is None
   and e.reminders.items[0]["at"].startswith((day0 + timedelta(days=1)).strftime("%Y-%m-%dT09:00")),
   f"голосом «перенеси на завтра в 9» — на завтра в 9, а не на 10 минут: {e.said[-1:]} {[i['at'] for i in e.reminders.items]}")

# окно-будильник
FAKE = """(() => { window.calls = []; window.CLOSED = 0; window.pywebview = { api: { close_alarm() { window.CLOSED++; }, open_note() {} } };
  const ready = () => { if (!window.core) return setTimeout(ready, 5);
    core.retry = () => {}; core.connect = () => {}; if (core.ws) { core.ws.onclose = null; core.ws.onerror = null; try { core.ws.close(); } catch (e) {} }
    core.call = async (c, a) => { calls.push([c, a]);
      if (c === "reminder_parse") return /пятниц/.test(a.phrase) ? { when: "в пятницу в 18:00", repeat_text: "" } : null;
      if (c === "alarm_snooze") return window.MISSED ? null : { when: a.when ? "завтра в 12:40" : "в 12:50" };
      if (c === "reminder_add") return { when: "завтра в 12:40" };
      if (c === "reminder_files") return { files: [] }; return null; }; }; ready(); })();"""
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    def page(q):
        pg = b.new_page(viewport={"width": 420, "height": 520}); pg.on("pageerror", lambda x: errs.append(str(x)))
        pg.route(re.compile(r"^https?://"), lambda r: r.abort()); pg.add_init_script(FAKE)
        pg.goto((ROOT / "ui/alarm.html").as_uri() + "?" + q); pg.wait_for_timeout(500)
        return pg

    pg = page("id=r1&text=" + urllib.parse.quote("полить цветы"))
    labels = pg.evaluate("[...document.querySelectorAll('#snooze button')].map(b => b.textContent)")
    ok(labels == ["10 мин", "1 час", "Завтра", "Другое…"], f"кнопки: {labels}")
    hm = pg.evaluate("document.getElementById('time').textContent")
    pg.click("#snooze button:has-text('Завтра')"); pg.wait_for_timeout(300)
    sn = [a for c, a in pg.evaluate("calls") if c == "alarm_snooze"]
    ok(sn and sn[-1].get("when") == "завтра в " + hm and "Напомню завтра" in pg.inner_text("#sub"), f"«Завтра» — в то же время: {sn[-1:]}")

    pg = page("id=r2&text=" + urllib.parse.quote("позвонить в банк"))
    pg.click("#snooze button:has-text('Другое')"); pg.wait_for_timeout(150)
    ok(pg.is_visible("#mv-in") and not pg.is_visible("#snooze") and pg.evaluate("document.activeElement.id") == "mv-in", "«Другое…» — поле «когда», в нём курсор")
    pg.fill("#mv-in", "абв"); pg.wait_for_timeout(450)
    ok(pg.is_disabled("#mv-go") and "Не поняла" in pg.inner_text("#hint"), "непонятное — «Перенести» недоступна, подсказка как сказать")
    pg.fill("#mv-in", "в пятницу в 18:00"); pg.wait_for_timeout(450)
    ok(not pg.is_disabled("#mv-go") and "Напомню в пятницу в 18:00" in pg.inner_text("#hint"), "понятное — «Напомню в пятницу в 18:00» под полем")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    sn = [a for c, a in pg.evaluate("calls") if c == "alarm_snooze"]
    ok(sn and sn[-1] == {"id": "r2", "when": "в пятницу в 18:00"} and pg.evaluate("document.getElementById('kind').textContent") == "Готово", f"Enter — перенесено: {sn[-1:]}")

    pg = page("id=r3&text=x")
    pg.click("#snooze button:has-text('Другое')"); pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
    ok(pg.is_visible("#snooze") and not pg.is_visible("#mv-in") and not [c for c, a in pg.evaluate("calls") if c == "alarm_ack"],
       "Esc в поле — назад к кнопкам, а не «Готово»")

    pg = page("id=r4&text=" + urllib.parse.quote("витамины") + "&rep=" + urllib.parse.quote("каждый день"))
    ok(pg.evaluate("[...document.querySelectorAll('#snooze button')].map(b => b.textContent)")[2] == "30 мин", "повторяющееся завтра и так прозвенит — вместо «Завтра» полчаса")

    pg = page("id=r5&text=" + urllib.parse.quote("забрать посылку") + "&late=1&at=2026-12-07T09:15:00")
    pg.evaluate("window.MISSED = true"); pg.click("#snooze button:has-text('Завтра')"); pg.wait_for_timeout(300)
    add = [a for c, a in pg.evaluate("calls") if c == "reminder_add"]
    ok(add and add[-1]["phrase"] == "завтра в 09:15" and add[-1].get("when_only") and add[-1]["text"] == "забрать посылку", f"пропущенное — новое на завтра в его время: {add[-1:]}")
    ok(not errs, f"без ошибок JavaScript: {errs[:2]}")
    b.close()
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
