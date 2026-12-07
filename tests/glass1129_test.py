"""1.0.97 «Цветное стекло» (владелец 29.11: «в стекле таком можно даже несколько цветных градиентных тем… Просто ВАУ!!!»)
и «Тема — каждый день новая» в окне образов («включатель рандомной темы… по умолчанию отключено»): шесть тем группы
«Цветное стекло» со своим фоном и стеклом; выбор дня — один на компьютере и телефоне, ночью не светлая, два отрезка
подряд не повторяются; по умолчанию выключено; свой выбор темы в студии и на телефоне выключает смену; обычный облик
Лиры остаётся в круге «Сама — по времени дня» (владелец: «давно не видел дефолтную Лиру, надеюсь она есть»)."""
import datetime, json, os, re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


js = (ROOT / "ui/assets/skins.js").read_text(encoding="utf-8")
css = (ROOT / "ui/assets/skins.css").read_text(encoding="utf-8")
VIVID = ["skynight", "skyamethyst", "skylagoon", "skyemerald", "skysunset", "skydawn"]
for k in VIVID:
    ok(re.search(r'id: "%s".*group: "Цветное стекло".*vivid: true' % k, js), f"тема {k} — в группе «Цветное стекло»")
    ok(re.search(r"\.skin-%s \{ --sk1:" % k, css), f"у {k} свои цвета неба")
ok("--glass-blur: blur(14px) saturate(1.4)" in css and "--glass: rgb(255 255 255 / 9%)" in css, "стекло как у капсулы показа: 9 %, размытие с насыщением")

if shutil.which("node"):
    probe = r"""
global.window = {}; require(process.argv[1]); const w = window, out = { night_light: 0, repeats: 0, ids: new Set(), sameDay: true };
let prev = null;
for (let d = 0; d < 400; d++) for (const h of [3, 12, 23]) {
  const t = new Date(2026, 0, 1 + d, h), id = w.dewiarSkinAuto(t);
  if (!w.DEWIAR_SKIN_IDS.includes(id)) out.bad = id;
  if ((h >= 22 || h < 7) && w.dewiarSkin(id).light) out.night_light++;
  if (h !== 3) { if (prev === id) out.repeats++; prev = id; }
  out.ids.add(id);
  if (w.dewiarSkinAuto(new Date(2026, 0, 1 + d, h, 40)) !== id) out.sameDay = false;
}
out.after_midnight = w.dewiarSkinAuto(new Date(2026, 10, 30, 2)) === w.dewiarSkinAuto(new Date(2026, 10, 29, 23));
out.pick_fixed = w.dewiarSkinPick("skylagoon", false).id; out.ids = out.ids.size; out.total = w.DEWIAR_SKINS.length; console.log(JSON.stringify(out));
"""
    r = json.loads(subprocess.run(["node", "-e", probe, str(ROOT / "ui/assets/skins.js")], capture_output=True, text=True, timeout=30).stdout)
    ok(not r.get("bad"), "выбор дня — только из списка тем")
    ok(r["night_light"] == 0, "вечером и ночью светлая тема не выпадает")
    ok(r["repeats"] == 0, "день → вечер → следующий день: одна и та же тема два отрезка подряд не повторяется")
    ok(r["ids"] >= r["total"] - 2, f"за год встречаются почти все темы ({r['ids']} из {r['total']}; 1.1.50 — восемь неудачных убраны)")
    ok(r["sameDay"] and r["after_midnight"], "в пределах отрезка тема не скачет; после полуночи — та же, что вечером")
    ok(r["pick_fixed"] == "skylagoon", "выключено — своя тема")

ok(re.search(r'DEWIAR_SKINS = \[\s*(?://[^\n]*\n\s*)*\{ id: "neusky"', js) is not None,
   "«Небесный» — первым в списке тем (владелец 29.11: «самый красивый… первым в списке»)")
from core.settings import DEFAULTS
ok(DEFAULTS["ui"].get("skin_auto") is False, "по умолчанию «каждый день новая» выключена")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok('id="skin-auto"' in hud and "Тема — каждый день новая" in hud, "переключатель — в окне образов виджета")
ok('core.call("settings_save", { patch: { ui: { skin_auto: e.target.checked } } })' in hud, "переключатель сохраняет ui.skin_auto")
ok("dewiarSkinPick(ui.skin, skinAuto)" in hud and 'classList.toggle("vivid"' in hud, "виджет берёт тему дня и включает стекло")
ok("var(--glass-blur, blur(10px))" in hud and "body.vivid #stopb" in hud, "стекло с размытием и светлая «Стоп»")
look = (ROOT / "ui/studio/look.js").read_text(encoding="utf-8")
ok("skin_auto: false" in look, "студия: выбрали тему сами — смена выключается")
ok("dewiarSkinAuto()" in (ROOT / "ui/studio/brain.js").read_text(encoding="utf-8"), "студия — в той же теме дня, что виджет")
app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
ok("S.skin_auto === true && window.dewiarSkinAuto" in app, "телефон: тема дня — тем же правилом")
ok('id="pskin-auto"' in app and "Тема — каждый день новая" in app, "телефон: переключатель — у образа персонажа")
ok("S.skin_auto = false" in app, "телефон: выбрали тему сами — смена выключается")
ok("body.vivid #stopx" in (ROOT / "android/assets/www/app.css").read_text(encoding="utf-8"), "телефон: светлая «Стоп» на цветном стекле")

sys.path.insert(0, str(ROOT / "core"))
ok("function holoFrost(host)" in hud and "body.noblur #card.holo-on.holo-banner #bubble" in hud and 'toggle("noblur", /Linux/' in hud,
   "Linux без ускорения: капсула показа — матовое стекло без backdrop-filter (владелец 29.11, Ubuntu)")
pad = (ROOT / "ui/pad.js").read_text(encoding="utf-8")
ok("dewiarSkinPick(padSkinId, padSkinAuto)" in pad and "u.skin_auto === true" in pad and "&skin_auto=1" in (ROOT / "ui/app.py").read_text(encoding="utf-8"),
   "блокнот рядом с виджетом — в той же теме дня (владелец 29.11: «не меняется текстовый редактор рядом»)")
ok("dewiarSkinPick((ui || {}).skin, (ui || {}).skin_auto === true)" in (ROOT / "ui/prompter.html").read_text(encoding="utf-8"), "суфлёр — тоже")
from core import personas
looks = [{"id": "winter"}, {"id": "office"}, {"id": "home", "when": ["evening"]}]
seen = {personas.look_auto(looks, datetime.datetime(2026, 11, 29, h)) for h in range(7, 22)}
ok("" in seen, "обычная Лира — в дневном круге образов")

print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
