"""Идея №582 (08.12, телефон 1.0.31, Xiaomi): «Кнопка „назад“ в настройках выкидывает из всех настроек вместо шага назад по
разделам». «Назад» телефона (MainActivity.onBackPressed → N.back) и Esc в веб-версии: в разделе настроек — к списку разделов,
как стрелка в шапке; со списка — закрыть настройки; другие листы и просмотр картинки — как раньше."""
import os, re, subprocess, sys, json
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


src = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
m = re.search(r"const N = window\.N = \{.*?\n\};", src, re.S)
ok(bool(m), "N.back есть в собранном app.js")
JS = r"""
let log = [], open = new Set(), setTab = "menu", state = "idle", noteCur = null, noteMode = "", notePend = [];
const window = {};
const $ = (sel) => {
  if (sel === "#sh-set.on.sub") return open.has("set") && setTab !== "menu" ? {} : null;
  if (sel === ".sheet.on") return open.size ? {} : null;
  return null;
};
const gameOn = () => false, gameClose = () => {}, imgViewClose = () => false, renderNote = () => {};
const closeSheets = () => { log.push("close"); open.clear(); };
const interrupt = () => log.push("interrupt");
const renderSettings = () => log.push("render:" + setTab);
""" + (m.group(0) if m else "const N={back(){return false}};") + r"""
const out = [];
open.add("set"); setTab = "voice";
out.push([N.back(), setTab, open.has("set"), log.slice()]); log = [];
out.push([N.back(), setTab, open.has("set"), log.slice()]); log = [];
out.push([N.back(), setTab, open.has("set"), log.slice()]); log = [];
open.add("note"); out.push([N.back(), open.size, log.slice()]); log = [];
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, timeout=60)
ok(r.returncode == 0, "node: " + (r.stderr.strip()[:200] or "ок"))
if r.returncode == 0:
    a, b, c, d = json.loads(r.stdout)
    ok(a == [True, "menu", True, ["render:menu"]], "в разделе «Голос» — «Назад» ведёт к списку разделов, настройки открыты")
    ok(b[0] is True and b[2] is False and b[3] == ["close"], "со списка разделов — «Назад» закрывает настройки")
    ok(c[0] is False, "всё закрыто — «Назад» сворачивает приложение (как раньше)")
    ok(d == [True, 0, ["close"]], "другой лист — закрывается, как раньше")
ok('data-st="menu" aria-label="Назад, ко всем настройкам"' in src, "стрелка в шапке раздела — тот же шаг назад")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
