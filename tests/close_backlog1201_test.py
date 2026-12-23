"""«Близкие», владелец 01.12, 21:01: «мне написали в Близкие, и оно начало пересказывать написанное, нажатие никуда не
вело, открыл Пульт — там из Близких сообщений нет… Перешёл в раздел — там в превью видео не видно, только ссылки».
Компьютер включили вечером — из ящика пришли 12 утренних сообщений Арса (на телефоне уже прочитанные и отвеченные), Лира
читала их одно за другим и приняла хвост своего пересказа за вопрос. Проверяем:
  • пачка и старые — одной фразой «Арс: N сообщений, пока вас не было — в «Близких»», отвеченные с телефона — не новые;
  • свежее одно-два — вслух, как раньше;
  • почти дословный повтор только что сказанного — эхо и спустя 3,5 с (до 15 с);
  • видео — кадром-обложкой (ffmpeg), плашка «Открыть переписку» и точка на «Пульте» ведут в переписку с этим человеком;
  • «Пульт»: входящие из «Близких» за 12 ч — точками дня."""
import os, sys, time, types, shutil, subprocess, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import close as CL  # noqa: E402

said, pushed = [], []


def mk():
    c = CL.Close.__new__(CL.Close)
    import threading
    c._lock = threading.RLock()
    c.st = {"hist": {}, "unread": {}, "people": [{"pid": "pA", "name": "Арс"}], "groups": []}
    c._save = lambda: None
    c.state = lambda: {}
    c.host = types.SimpleNamespace(s=types.SimpleNamespace(get=lambda *a, **k: None), announce=lambda t: said.append(t),
                                   push=lambda *a, **k: pushed.append(a), emit=lambda *a, **k: None)
    return c


now = int(time.time() * 1000)
# 1) вечер: 12 утренних сообщений Арса и ваш ответ «Прекрасно!» с телефона — всё одной пачкой
c = mk(); c._batch = []
morning = [{"mid": f"m{i}", "ts": now - 11 * 3600e3 + i * 60e3, "out": False, "t": f"утреннее {i}", "f": []} for i in range(11)]
reply = {"mid": "r1", "ts": now - 10 * 3600e3, "out": True, "t": "Прекрасно!", "f": []}
late = {"mid": "m99", "ts": now - 9 * 3600e3, "out": False, "t": "надо бы связь протестить", "f": []}
c.st["hist"]["pA"] = morning + [reply, late]
c.st["unread"]["pA"] = 12
for m in morning + [late]:
    c._heard("pA", "Арс", m)
c._tell_batch()
ok(len(said) == 1 and "Арс: 1 сообщение, пока вас не было" in said[0], f"пачка вечером: отвеченное на телефоне не считается, одной фразой: {said}")
ok(c.st["unread"].get("pA") == 1, f"непрочитанных — только после вашего ответа: {c.st['unread']}")
ok(not any("утреннее" in t for t in said), "старые сообщения не пересказываются")

# 2) свежее одно — вслух целиком
said.clear(); c = mk(); c._batch = []
m = {"mid": "n1", "ts": now - 20e3, "out": False, "t": "Ты дома?", "f": []}
c.st["hist"]["pA"] = [m]
c._heard("pA", "Арс", m); c._tell_batch()
ok(said == ["Арс пишет: Ты дома?"], f"свежее одно — вслух, как раньше: {said}")

# 3) пять свежих подряд — одной фразой
said.clear(); c = mk(); c._batch = []
ms = [{"mid": f"f{i}", "ts": now - 30e3 + i, "out": False, "t": f"раз {i}", "f": []} for i in range(5)]
c.st["hist"]["pA"] = ms
for x in ms:
    c._heard("pA", "Арс", x)
c._tell_batch()
ok(said == ["Арс: 5 сообщений — в «Близких»."], f"пять свежих — одной фразой: {said}")

# 4) эхо: дословный повтор через 8 с после конца речи
import ears_echo  # noqa: E402
e = types.SimpleNamespace(_said=[(time.monotonic() - 9, "Арс пишет: это по сути самостоятельно, не трогай пока")], state="listening",
                          _spoke_until=time.monotonic() - 8, _barge_snap=None)
echo = ears_echo.EchoMixin._is_self_echo if hasattr(ears_echo, "EchoMixin") else [v for v in vars(ears_echo).values() if isinstance(v, type) and hasattr(v, "_is_self_echo")][0]._is_self_echo
ok(echo(e, "Арс пишет это по сути самостоятельно"), "хвост собственного пересказа через 8 с — эхо, не вопрос")
ok(not echo(e, "Напомни мне завтра позвонить Арсу про договор"), "другая фраза — вопрос человека")
e._spoke_until = time.monotonic() - 20
ok(not echo(e, "Арс пишет это по сути самостоятельно"), "через 20 с — уже не эхо")

# 5) видео — кадр-обложка
src = (ROOT / "core/commands_brain.py").read_text(encoding="utf-8")
ok('t.startswith("video/")' in src and "def _video_poster(" in src, "close_thumb: видео — кадром")
from eyes import ffmpeg_path  # noqa: E402
ff = ffmpeg_path()
if ff:
    import commands_brain as CB  # noqa: E402
    tmp = Path(tempfile.mkdtemp()); v = tmp / "clip.mp4"
    subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10", "-t", "2", "-pix_fmt", "yuv420p", str(v)], check=True, timeout=60)
    os.environ["DEWIAR_STATE_DIR"] = str(tmp / "state")
    d = CB._video_poster(v)
    ok(d.startswith("data:image/jpeg;base64,") and len(d) > 1000, f"кадр из видео: {len(d)} знаков")
    ok(CB._video_poster(tmp / "нет.mp4") == "", "нет файла — пусто, без ошибки")
else:
    print("ffmpeg нет — кадр не проверяю")
js = (ROOT / "ui/studio/close.js").read_text(encoding="utf-8")
ok("clIsVid(f) && f.path" in js and 'class="cl-ph vid"' in js and "noposter" in js, "студия: видео — плиткой с ▶ (кадра нет — плитка с именем)")
dw = (ROOT / "ui/studio/dewiar.js").read_text(encoding="utf-8")
ok("/^close:([\\w-]+)$/" in dw and "clOpen(cp[1])" in dw and "/^#[a-z-]+:[\\w-]+$/.test(location.hash)" in dw, "студия: «close:<кто>» — сразу его переписка (и при открытии окна)")
hud = (ROOT / "ui/hud.html").read_text(encoding="utf-8")
ok('open_settings(CLB.pid ? "close:" + CLB.pid : "close")' in hud, "плашка «Открыть переписку» — в переписку этого человека")
pp = (ROOT / "ui/padpult.js").read_text(encoding="utf-8")
ok('close: ["Близкие", "close"]' in pp and '"close:" + x.pid' in pp, "«Пульт»: точка «Близкие» ведёт в переписку")

# 6) «Пульт»: входящие за 12 ч
import commands_tasks as CT  # noqa: E402
eng = types.SimpleNamespace(persona_name=lambda: "Лира", workspace=types.SimpleNamespace(notes=lambda limit=0: [], memory_get=lambda: "", root=Path(tempfile.mkdtemp())),
                            reminders=types.SimpleNamespace(items=[]),
                            close=types.SimpleNamespace(st={"people": [{"pid": "pA", "name": "Арс"}], "groups": [],
                                                            "hist": {"pA": [{"ts": now - 3600e3, "out": False, "t": "надо бы связь протестить"},
                                                                            {"ts": now - 3000e3, "out": True, "t": "ок"},
                                                                            {"ts": now - 20 * 3600e3, "out": False, "t": "старое"}]}}))
mix = [v for v in vars(CT).values() if isinstance(v, type) and hasattr(v, "_pult_data")][0]
d = mix._pult_data(eng)
cl_ = [x for x in d["day"] if x["k"] == "close"]
ok(len(cl_) == 1 and cl_[0]["t"].startswith("Арс: надо бы") and cl_[0]["pid"] == "pA", f"«Пульт»: входящее из «Близких» за 12 ч: {cl_}")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «Близкие»: без пересказа пачки, эхо не за вопрос, видео кадром, переписка в один клик, на «Пульте»")
