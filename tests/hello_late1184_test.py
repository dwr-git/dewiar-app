"""№1184 (пакет 30.11): студия, открытая из виджета, — пустая лента. Сокет открывается в конструкторе
ui/assets/dewiar.js, и «hello» успевал прийти между двумя <script>: подписчик из следующего файла снимок пропускал.
Теперь поздний подписчик на «hello» получает текущий снимок сразу — один раз; ранний — как раньше, тоже один раз.

Проверяем настоящий dewiar.js в node с поддельным WebSocket. Нет node — проверка пропускается."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


JS = r'''
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
let sock;
global.window = global; global.addEventListener = () => {}; global.document = { addEventListener() {}, querySelector() { return null; } };
global.location = { search: "?token=t&port=1", hostname: "127.0.0.1" };
global.URLSearchParams = URLSearchParams;
global.WebSocket = function (url) { sock = this; this.readyState = 0; this.send = () => {}; this.close = () => {}; };
eval(src);
const core = window.core;
const got = { early: 0, late: 0, gone: 0, during: 0, lateData: null };
core.on("hello", () => got.early++);
sock.readyState = 1; sock.onopen && sock.onopen();
core.on("hello", () => { core.on("hello", () => got.during++); });   // подписка внутри обработчика — тоже поздняя
sock.onmessage({ data: JSON.stringify({ type: "hello", data: { settings: { x: 1 } } }) });
core.on("hello", d => { got.late++; got.lateData = d; });              // следующий <script>: «hello» уже пришёл
const gone = () => got.gone++; core.on("hello", gone); core.off("hello", gone);   // отписался до показа — не зовём
setTimeout(() => { console.log(JSON.stringify(got)); }, 30);
'''


node = shutil.which("node")
if not node:
    print("⏭ нет node — проверка пропущена")
    sys.exit(0)
out = subprocess.run([node, "-e", JS, str(ROOT / "ui/assets/dewiar.js")], capture_output=True, text=True, timeout=30)
try:
    got = json.loads(out.stdout.strip().splitlines()[-1])
except Exception:
    got = {}
    print(out.stdout[-800:], out.stderr[-800:])
ok(got.get("early") == 1, f"ранний подписчик — снимок один раз ({got.get('early')})")
ok(got.get("late") == 1 and (got.get("lateData") or {}).get("settings") == {"x": 1},
   f"поздний подписчик (лента студии) получает текущий снимок ({got.get('late')})")
ok(got.get("during") == 1, f"подписка внутри обработчика «hello» — тоже получает снимок, один раз ({got.get('during')})")
ok(got.get("gone") == 0, "отписавшийся до показа — не вызывается")
src = (ROOT / "ui/assets/dewiar.js").read_text(encoding="utf-8")
ok("№1184" in src, "в коде — почему так")

print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
