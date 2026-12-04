"""№1307 (04.12, Дмитрий: «заходи в Мой день → Сделанное»): Лира рассказывала «Открываю „Напоминания и заметки“… Смотрю
экран… Нажимаю на него», а за ход вызвала только list_reminders — экран не менялся. Просили пройти по экранам, а ответ
говорит «нажимаю / захожу / смотрю экран» без phone_nav, phone_tap, phone_screen — просим сделать; и после просьбы нет —
честно: «ничего на экране не нажимала»."""
import json
import os
import subprocess
import sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "android/www-src/app/11-commands.js").read_text(encoding="utf-8")
i = src.index("const CLAIMS = [")
j = src.index("\n];", i) + 3
k = src.index("function claimedAction(")
e = src.index("\n}\n", k) + 3
ANSWER = ("Открываю «Напоминания и заметки» и смотрю, что там. Смотрю экран. Дмитрий, открыл «Напоминания и заметки» — и здесь я "
          "вижу разделы: «Напоминания», «Заметки», «Сделанное». Нажимаю на него и смотрю, что висит.")
js = ("const HANDS_SET = new Set(['phone_tap','phone_screen','phone_nav','phone_type']);\n" + src[i:j] + "\n" + src[k:e] + "\n"
      "const cases = " + json.dumps([
          [ANSWER, ["list_reminders"], "Во заходи в, напоминание и замётки"],
          [ANSWER, ["list_reminders", "phone_nav"], "Во заходи в, напоминание и замётки"],
          ["Открыла «Сделанное» — там две задачи.", [], "зайди в мой день сделанное"],
          ["Все задачи в «Сделанном»: две на паузе.", ["open_made"], "что в сделанном?"],
          ["Открыла Telegram.", ["open_app"], "открой телеграм"],
      ], ensure_ascii=False) + ";\n"
      "console.log(JSON.stringify(cases.map(([t, c, a]) => { const r = claimedAction(t, new Set(c), a); return r ? r.tool : null; })));")
import re  # noqa: E402
stubs = ""
for _ in range(12):                       # имена из других частей (CAM_ASK_RX…) — заглушки «не совпадает никогда»
    out = subprocess.run(["node", "-e", stubs + js], capture_output=True, text=True)
    m = re.search(r"ReferenceError: (\w+) is not defined", out.stderr)
    if not m:
        break
    stubs += f"const {m.group(1)} = /(?!)/;\n"
ok(out.returncode == 0, "правила проверяются в node: " + out.stderr[-300:])
res = json.loads(out.stdout or "[null, null, null, null, null]")
ok(res[0] and res[0].startswith("phone_nav"), f"рассказ о нажатиях без действий пальцами — просим сделать ({res[0]})")
ok(res[1] is None, "нажимала по-настоящему (phone_nav) — не мешаем")
ok(res[2] and res[2].startswith("phone_nav"), f"«Открыла „Сделанное“» на «зайди…» без действий — просим сделать ({res[2]})")
ok(res[3] is None, "вопрос «что в сделанном?» без просьбы зайти — правило молчит")
ok(res[4] is None, "«открой телеграм» — open_app вызван, «Открыла» правда")
ask = (ROOT / "android/www-src/app/09-brain-ask.js").read_text(encoding="utf-8")
ok("again && again.honest" in ask and "sink.own(window.t(again.honest))" in ask, "и после просьбы не нажала — честно")
for lang in ("ru", "en"):
    ok(bool(json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8")).get("ask.screen_unsaved")), f"текст на {lang}")
ok('honest: "ask.screen_unsaved"' in (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8"), "app.js собран")

if fails:
    sys.exit(1)
