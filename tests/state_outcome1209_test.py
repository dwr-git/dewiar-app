"""План «Стабильно», шаг 3 (1.1.64): действия возвращают состояние мира (главное правило 07.12: «действия идемпотентны и
возвращают состояние мира»). Итог действия — данными (outcome.Done: cap, op, say, state): что на самом деле стало после
действия, а фразу о сделанном программа строит из этого, а не модель словами.

Класс: заметки (новая, в папку, дописать, через «Заметки» одним действием, память, дневник), плеер (⏭ ⏮ — какой трек теперь,
по плееру; трек не сменился — названия не выдумываем; пауза радио — какая станция), громкость (сколько СТАЛО, а не
«+10%»), списки (сколько теперь в списке — по файлу; компьютер и телефон одной фразой), и быстрый итог без второго круга
модели по этим данным (fast_confirm.confirm_log)."""
import json
import os
import re
import shutil
import stat
import subprocess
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
os.environ["DEWIAR_WORKSPACE"] = str(tmp / "ws")
os.environ.pop("DEWIAR_DRY_TOOLS", None)

from outcome import count, out_of, say_of  # noqa: E402
import fast_confirm as F  # noqa: E402
import tools_base  # noqa: E402,F401
import tools_notes as TN  # noqa: E402
import tools_media as TM  # noqa: E402
import tools_pc as TP  # noqa: E402
from workspace import Workspace  # noqa: E402

ws = Workspace(None)
ws.ensure()
ctx = {"workspace": ws}

# ---------- числа ----------
ok([count(n, "пункт", "пункта", "пунктов") for n in (1, 2, 5, 11, 21, 22, 112)] ==
   ["1 пункт", "2 пункта", "5 пунктов", "11 пунктов", "21 пункт", "22 пункта", "112 пунктов"], "число с формой слова")

# ---------- заметки ----------
r = TN.t_save_note({"title": "Идеи для дачи", "text": "теплица у забора"}, ctx)
o = out_of(r) or {}
ok(o.get("cap") == "notes" and o.get("op") == "new" and say_of(r) == "Записал: «Идеи для дачи»."
   and (tmp / "ws" / o["state"]["path"]).is_file(), f"новая заметка: итог данными, файл на месте — {o}")
r = TN.t_save_note({"title": "Рецепт борща", "text": "свёкла", "folder": "Кухня"}, ctx)
ok(say_of(r) == "Записал в папку «Кухня»: «Рецепт борща»." and (out_of(r) or {}).get("state", {}).get("folder") == "Кухня",
   f"заметка в папку — куда легла на самом деле: {say_of(r)}")
r = TN.t_save_note({"title": "Рецепт борща", "text": "ещё", "folder": "Кухня"}, ctx)
ok(say_of(r) == "Записал в папку «Кухня»: «Рецепт борща (2)».", f"та же заметка второй раз — говорим настоящее имя: {say_of(r)}")
r = TN.t_update_note({"note": "Идеи для дачи", "text": "и малина"}, ctx)
o = out_of(r) or {}
ok(o.get("op") == "add" and say_of(r) == "Дописал в заметку «Идеи для дачи»." and o["state"]["size"] > 20,
   f"дописать: размер заметки после — {o.get('state')}")
r = TN.t_notes({"op": "new", "title": "Список фильмов", "text": "Дюна"}, ctx)
ok(say_of(r) == "Записал: «Список фильмов».", "«Заметки» одним действием (new) — тот же итог")
r = TN.t_save_note({"title": "Нет такой", "text": "x", "append": True}, ctx)
ok(not say_of(r), "дописать в несуществующую — с оговоркой («создал новую»): фразу говорит модель")
r = TN.t_update_note({"note": "Идеи для дачи", "text": "главное", "where": "top"}, ctx)
ok(say_of(r) == "Записал в начало заметки «Идеи для дачи».", f"дописать в начало — так и говорим: {say_of(r)}")
r = TN.t_remember({"fact": "Любимый цвет — зелёный"}, ctx)
ok(not say_of(r) and (out_of(r) or {}).get("state", {}).get("fact") == "Любимый цвет — зелёный", "память: факт данными, фразы нет")
# ревью 1.1.64: «запомни» и дневник модель зовёт и попутно — ход не должен кончаться «Запомнил.» без ответа на вопрос
for ask, name, args in (("у меня заболела собака Бобик, что делать", "remember", {"fact": "Есть собака Бобик"}),
                        ("Меня зовут Олег, а тебя как зовут", "remember", {"fact": "Зовут Олег"}),
                        ("посмотри, на каком автобусе ехать до вокзала. Запомни: я живу на Ленина 5", "remember", {"fact": "Живёт на Ленина 5"}),
                        ("спасибо, ты мне очень помогла сегодня", "write_diary", {"entry": "Тёплый разговор"})):
    r = (TN.t_remember if name == "remember" else TN.t_write_diary)({"entry": args.get("entry"), **args}, ctx)
    ok(F.confirm(ask, [{"name": name, "args": args}], [r], turnlog=True) == "",
       f"попутное действие ({name}) не заканчивает ход фразой программы: «{ask}»")
r = TN.t_write_diary({"entry": "Хороший день"}, ctx)
ok((out_of(r) or {}).get("op") == "diary" and not say_of(r), "дневник — данными, без фразы")

# ---------- списки: сколько теперь (по файлу) ----------
import acts_quick as AQ  # noqa: E402
ws.list_add("Список покупок", ["хлеб"])
ok(AQ._list_now(ws.list_items("Список покупок"), ["хлеб"]) == "", "в списке один пункт — без «теперь там»")
ws.list_add("Список покупок", ["молоко", "яйца"])
p = tmp / "ws" / "Заметки" / "Список покупок.md"
p.write_text(p.read_text(encoding="utf-8") + "- [x] соль\n- [ ] сыр\n", encoding="utf-8")
items = ws.list_items("Список покупок")
ok(items == ["хлеб", "молоко", "яйца", "сыр"], f"открытые пункты (отмеченный «соль» — нет): {items}")
ok(AQ._list_now(items, ["сыр"]) == " Теперь там 4 пункта.", f"после «добавь» — сколько стало: {AQ._list_now(items, ['сыр'])}")
ok(AQ._list_now(items, []) == "", "ничего не добавилось («уже есть») — без «теперь»")
ok(ws.list_items("Нет такого списка") is None, "списка нет — None (решает модель)")

app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
m = re.search(r"function listNow\(n\) \{.*?\n\}", app, re.S)
ok(bool(m), "телефон: listNow в app.js")
if m and shutil.which("node"):
    js = m.group(0) + "\nconsole.log(JSON.stringify([1,2,4,5,11,21,22].map(listNow)));"
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True).stdout)
    want = [AQ._list_now(["x"] * n, ["x"]) for n in (1, 2, 4, 5, 11, 21, 22)]
    ok(got == want, f"телефон и компьютер — одной фразой: {got}")
ok("listNow(lines(n).map(item).filter(Boolean).length)" in app, "телефон: listQuick говорит, сколько стало")

# ---------- громкость: сколько стало ----------
bind = tmp / "bin"
bind.mkdir()
lvl = tmp / "level"
lvl.write_text("50")
(bind / "pactl").write_text(f'''#!{sys.executable}
import re, sys
a = sys.argv[1:]
f = {str(lvl)!r}
v = int(open(f).read())
if a[:1] == ["set-sink-volume"]:
    x = a[2]
    m = re.match(r"([+-]?)(\\d+)%", x)
    v = v + int(m.group(2)) if m.group(1) == "+" else v - int(m.group(2)) if m.group(1) == "-" else int(m.group(2))
    open(f, "w").write(str(max(0, min(150, v))))
elif a[:1] == ["get-sink-volume"]:
    print("Volume: front-left: 39321 /   %d%% / -13,30 dB,   front-right: 39321 /   %d%% / -13,30 dB" % (v, v))
''', encoding="utf-8")
(bind / "pactl").chmod(0o755)
os.environ["PATH"] = f"{bind}:{os.environ['PATH']}"
TP.base.DRY = False
TP.base.WIN = TP.base.MAC = False
r = TP.t_volume({"change": 10}, {})
ok(str(r) == "Громкость 60%" and say_of(r) == "Громкость 60 %." and (out_of(r) or {}).get("state") == {"volume": 60},
   f"«громче» — сколько стало (было «Громкость +10%»): {r}")
r = TP.t_volume({"change": -25}, {})
ok(str(r) == "Громкость 35%", f"«тише на 25» — сколько стало: {r}")
r = TP.t_volume({"percent": 40}, {})
ok(say_of(r) == "Громкость 40 %.", "громкость 40")
ok(F.confirm("сделай громче", [{"name": "set_volume"}], [TP.t_volume({"change": 5}, {})]) == "Громкость 45 %.",
   "быстрый итог без модели (прежний разбор) — тоже по настоящему уровню")

# ---------- плеер: какой трек теперь ----------
title = tmp / "title"
title.write_text("Rraka Taka")
(bind / "gdbus").write_text(f'''#!{sys.executable}
import sys
a = sys.argv[1:]
tf = {str(title)!r}
t = open(tf).read()
mode = open(tf + ".mode").read()
tid = int(open(tf + ".tid").read())
if "org.mpris.MediaPlayer2.Player.Next" in a and "stuck" not in mode:
    tid += 1; open(tf + ".tid", "w").write(str(tid))
    if "repeat" not in mode:
        t = "Bombay Dreams" if t == "Rraka Taka" else "Rraka Taka"; open(tf, "w").write(t)
if "org.freedesktop.DBus.ListNames" in a:
    print("(['org.freedesktop.DBus', 'org.mpris.MediaPlayer2.YandexMusic'],)"); sys.exit(0)
if "org.freedesktop.DBus.Properties.Get" in a:
    prop = a[-1]
    if prop == "Metadata":
        print("(<{{'mpris:trackid': <objectpath '/t/%d'>, 'xesam:title': <'%s'>, 'xesam:artist': <['Bujaa Beats']>}}>,)" % (tid, t))
    elif prop == "PlaybackStatus":
        print("(<'Playing'>,)")
    elif prop == "Identity":
        print("(<'YandexMusic'>,)")
    sys.exit(0)
print("()")
''', encoding="utf-8")
(bind / "gdbus").chmod(0o755)
(tmp / "title.mode").write_text("")
(tmp / "title.tid").write_text("1")
TM.base.DRY = False
TM.base.WIN = TM.base.MAC = False
mctx = {"radio": None, "music_pref": lambda: ""}
r = TM.t_media({"action": "next"}, mctx)
o = out_of(r) or {}
ok(o.get("cap") == "music" and o.get("state", {}).get("title") == "Bombay Dreams"
   and say_of(r) == "Следующий трек: «Bombay Dreams» — Bujaa Beats.", f"⏭ — какой трек теперь, по плееру: {say_of(r)}")
ok(F.confirm("дальше", [{"name": "media_control"}], [r]) == "Следующий трек: «Bombay Dreams» — Bujaa Beats.",
   "быстрый итог (прежний разбор) понимает трек с названием")
ok(F.confirm("дальше", [{"name": "media_control"}], [r], turnlog=True) == say_of(r), "итог по журналу хода — та же фраза")
(tmp / "title.mode").write_text("stuck")
r = TM.t_media({"action": "next"}, mctx)
ok(say_of(r) == "Следующий трек." and "Bombay" not in say_of(r) and "Rraka" not in say_of(r),
   f"трек не сменился — названия не выдумываем: {say_of(r)}")
(tmp / "title.mode").write_text("repeat")
r = TM.t_media({"action": "next"}, mctx)
ok(say_of(r) == "Следующий трек: «Bombay Dreams» — Bujaa Beats.",
   f"тот же трек ещё раз (повтор — другой trackid) — это смена, называем: {say_of(r)}")


class Radio:
    def __init__(self):
        self.playing, self.paused, self.station = True, False, {"name": "Relax FM"}

    def pause(self):
        self.playing, self.paused = False, True
        return self.station

    def resume(self):
        self.playing, self.paused = True, False
        return self.station


rad = Radio()
r = TM.t_media({"action": "pause"}, {"radio": rad, "music_pref": lambda: ""})
ok(say_of(r) == "На паузе: «Relax FM»." and (out_of(r) or {}).get("state") == {"station": "Relax FM", "status": "Paused"},
   f"пауза радио — станция и положение данными: {out_of(r)}")
r = TM.t_media({"action": "play"}, {"radio": rad, "music_pref": lambda: ""})
ok((out_of(r) or {}).get("state", {}).get("status") == "Playing", "продолжить радио — играет")

# ---------- быстрый итог по данным: заметка ----------
r = TN.t_save_note({"title": "Пароль от вайфая", "text": "на роутере"}, ctx)
ok(F.confirm("запиши в заметку пароль от вайфая на роутере", [{"name": "save_note"}], [r], turnlog=True) == "Записал: «Пароль от вайфая».",
   "заметка через модель — итог говорит программа, без второго круга")
ok(F.confirm("запиши в заметку и расскажи, что там", [{"name": "save_note"}], [r], turnlog=True) == "",
   "просьба ждёт и слов — говорит модель")

print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
