"""Пакет 27.12: пустая заметка (№1594), файл в мессенджер (№1593), папка в виджете (№1601), промахи не складываются повторно."""
import os, subprocess, sys, threading, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import tools_notes as TN  # noqa: E402
from tools_base import ToolError  # noqa: E402
saved = []
ws = types.SimpleNamespace(save_note=lambda *a: saved.append(a) or "Заметки/x.md", note_same=False)
TN._ws = lambda ctx: ws
for a in ({"title": "Викторина"}, {"title": "", "text": "  "}, {"folder": "TRAIEX"}):
    try:
        TN.t_save_note(a, {})
        ok(False, f"без текста записалась: {a}")
    except ToolError as e:
        ok("нет текста" in str(e) and not saved, f"без текста — ошибка с подсказкой: {a}")
TN.t_save_note({"title": "Викторина", "content": "Вопрос 1"}, {})
ok(saved and saved[0][1] == "Вопрос 1", "текст назван content — записан")

src = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
i = src.index("const nx = a.text || a.content")
body = src[i:src.index("const att = noteAttSave(turnAtt)", i)]
JS = "const clip=(s,n)=>String(s).slice(0,n);const run=(a,turnAtt)=>{" + body + "return a;};" \
     "console.log(JSON.stringify([run({title:'В',folder:'T'},[]),run({content:'# Вопрос один\\nтекст'},[]),run({title:'К',text:'да'},[]),run({title:'Фото'},[1]).title]))"
r = subprocess.run(["node", "-e", JS], capture_output=True, text=True)
out = r.stdout.strip()
ok(out.startswith('["Ошибка: заметка не записана') and '"title":"Вопрос один"' in out and '"title":"К"' in out and out.endswith('"Фото"]'), f"телефон: то же, название — из первой строки, фото без текста можно: {out[:120] or r.stderr[-200:]}")

import health as H  # noqa: E402
cls = next(v for v in vars(H).values() if isinstance(v, type) and hasattr(v, "pulse_send"))
h = {"turns": 5, "miss_mail_fresh": 450, "miss_promise": 3}
o = types.SimpleNamespace(_h=h, _health_lock=threading.Lock(), s=types.SimpleNamespace(get=lambda *a: None), _cloud_base=lambda: "http://x", _health_save=lambda *a, **k: None,
                          pulse_payload=lambda: {"turns": 5, "net_why": {}, "problems": [], "starts": [], "misses": {"mail_fresh": 450, "promise": 2}})
import httpx  # noqa: E402
httpx.post = lambda *a, **k: types.SimpleNamespace(status_code=200, json=lambda: {}, text="{}")
try:
    cls.pulse_send(o)
except Exception as e:  # noqa: BLE001 — дальше настоящие поля движка: счётчики к этому месту уже вычтены
    print("   (дальше:", type(e).__name__, str(e)[:80] + ")")
ok("miss_mail_fresh" not in h and h.get("miss_promise") == 1, f"отправленные промахи вычтены, новый остался: { {k: v for k, v in h.items() if k.startswith('miss_')} }")

ea = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
k = ea.index('| {"telegram"}')
ok("if turn.via and not" in ea[k - 330:k] and k < ea.index("specs = (self.toolbox.specs(slim_text"), "ход из мессенджера — send_telegram в наборе")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok("webkitGetAsEntry" in hud and "x.isDirectory" in hud and "— папка. Перетащите сами файлы" in hud, "папка в виджете — подсказка, а не ошибка")
print("ИТОГ:", "всё прошло" if not fails else f"не пройдено {len(fails)}")
sys.exit(1 if fails else 0)
