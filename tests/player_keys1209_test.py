"""Владелец 09.12 (10:47, снимок «Музыки» на Пульте): «перестали работать кнопки смены трека и пауза-играть, громкость
работает». На сцене — трек из «YandexMusic» (MPRIS), а ⏮ ⏯ ⏭ уходили первому плееру на шине (браузер с вкладкой на паузе,
другой плеер) — тот, что показан, их не получал; громкость — системная, поэтому работала. Слой: кнопка — тому плееру, что
показан (SysMusic.key по тому же _bus), а голосом «дальше / пауза» при нескольких плеерах — тому, кто играет.
Проверка — с подставным gdbus: два плеера, первый в списке шины молчит на паузе, второй играет."""
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


tmp = Path(tempfile.mkdtemp())
log = tmp / "calls.jsonl"
fake = tmp / "bin" / "gdbus"
fake.parent.mkdir()
fake.write_text(f'''#!{sys.executable}
import json, sys
a = sys.argv[1:]
open({str(log)!r}, "a").write(json.dumps(a) + "\\n")
dest = a[a.index("--dest") + 1] if "--dest" in a else ""
import os
stf = {str(tmp / "state")!r}
st = open(stf).read() if os.path.exists(stf) else "Playing"
if "org.mpris.MediaPlayer2.Player.PlayPause" in a and dest.endswith("YandexMusic"):
    st = "Paused" if st == "Playing" else "Playing"; open(stf, "w").write(st)
if "org.freedesktop.DBus.ListNames" in a:
    print("(['org.freedesktop.DBus', 'org.mpris.MediaPlayer2.chromium.instance7', 'org.mpris.MediaPlayer2.YandexMusic'],)"); sys.exit(0)
if "org.freedesktop.DBus.Properties.Get" in a:
    prop = a[-1]
    yan = dest.endswith("YandexMusic")
    if prop == "Metadata":
        print("(<{{'mpris:trackid': <objectpath '/t/1'>, 'xesam:title': <'%s'>, 'xesam:artist': <['%s']>}}>,)" % (("Rraka Taka", "Bujaa Beats") if yan else ("Видео", "YouTube")))
    elif prop == "PlaybackStatus":
        print("(<'%s'>,)" % (st if yan else "Paused"))
    elif prop == "Identity":
        print("(<'%s'>,)" % ("YandexMusic" if yan else "Chromium"))
    sys.exit(0)
print("()")
''', encoding="utf-8")
fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
os.environ["PATH"] = f"{fake.parent}:{os.environ['PATH']}"
os.environ.pop("DEWIAR_DRY_TOOLS", None)

import sysmusic as SM  # noqa: E402
import tools_base  # noqa: E402,F401
import tools_media as TM  # noqa: E402
import engine_mymusic as EM  # noqa: E402

TM.base.DRY = False
TM.base.WIN = TM.base.MAC = False
SM.WIN = SM.MAC = False


def sent():
    out = []
    for ln in log.read_text().splitlines() if log.exists() else []:
        a = json.loads(ln)
        meth = next((x for x in a if x.startswith("org.mpris.MediaPlayer2.Player.")), "")
        if meth and "--dest" in a:
            out.append((a[a.index("--dest") + 1].rsplit(".", 1)[-1], meth.rsplit(".", 1)[-1]))
    return out


class R:
    station = None; paused = None
    def vis(self): return {"playing": False, "bands": [0.0] * 8}


cls = [c for c in vars(EM).values() if isinstance(c, type) and hasattr(c, "mine_command")][0]
e = cls.__new__(cls)
e.radio = R(); e._sysm = SM.SysMusic(); e.mylib = None
e.s = type("S", (), {"get": lambda self, *a: None})()
np_ = e.mine_command("mm_np", {})
ok(np_.get("title") == "Rraka Taka" and np_.get("player") == "YandexMusic", f"на сцене — тот, кто играет: {np_.get('title')} · {np_.get('player')}")
for act, meth in (("next", "Next"), ("play_pause", "PlayPause"), ("previous", "Previous")):
    log.write_text("")
    r = e.mine_command("mm_key", {"act": act})
    ok(sent() == [("YandexMusic", meth)] and r.get("title") == "Rraka Taka",
       f"кнопка {act} — показанному плееру YandexMusic, а не первому на шине: {sent()}")

# ревью 1.1.60: ⏯, ⏯ — пауза и снова играть тому же плееру (после паузы никто не играет — сцена держит показанный)
(tmp / "state").write_text("Playing")
e.mine_command("mm_np", {})
log.write_text("")
r1 = e.mine_command("mm_key", {"act": "play_pause"})
r2 = e.mine_command("mm_key", {"act": "play_pause"})
ok(sent() == [("YandexMusic", "PlayPause"), ("YandexMusic", "PlayPause")] and r1.get("player") == "YandexMusic"
   and r1.get("status") == "Paused" and r2.get("status") == "Playing",
   f"⏯ ⏯ — пауза и снова играть, оба раза YandexMusic, сцена не перескакивает: {sent()} {r1.get('player')}/{r1.get('status')} → {r2.get('status')}")

# голосом «дальше» / «пауза» без выбранного приложения — тому, кто играет
for act, meth in (("next", "Next"), ("previous", "Previous"), ("play_pause", "PlayPause")):
    log.write_text("")
    TM.t_media({"action": act}, {"radio": None, "music_pref": lambda: ""})
    ok(sent()[-1:] == [("YandexMusic", meth)], f"голосом «{act}» при двух плеерах — играющему: {sent()}")

# показанного нет (плееры закрылись) — кнопка не уходит в никуда по старому имени
fake2 = fake.read_text().replace("'org.mpris.MediaPlayer2.chromium.instance7', 'org.mpris.MediaPlayer2.YandexMusic'", "")
fake.write_text(fake2)
e.mine_command("mm_np", {})
ok(e._sysm._bus == "" and not e._sysm.key("next"), "плееров нет — показанный забыт, кнопка не уходит по старому имени")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
