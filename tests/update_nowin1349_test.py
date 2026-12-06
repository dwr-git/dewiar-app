"""№1349 (06.12, Windows, Dewiar 1.1.9): «не получается обновиться». Виджет дважды не загрузился — Dewiar работает без
окон, студия в браузере; плашку «Доступна версия… — нажмите» показывает только виджет, и новая версия 1.1.44 лежала
скачанной, а поставить её было нечем: ни «обнови» в чате (модель отвечала «нажмите плашку»), ни «Обновить» в студии
(«запускается из окна студии»), ни обновление само, когда человека нет (событие update_auto — виджету).
Теперь: интерфейс без окон ставит метку ui.nowin и следит за просьбой updates/install.want; её пишет ядро — на «обнови»
(app_update install=true), на «Обновить» в студии из браузера (update_install) и само, когда человека нет 10 минут."""
import json, os, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path[:0] = [str(ROOT), str(ROOT / "core"), str(ROOT / "ui")]
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import updater as U  # noqa: E402
import tools as T  # noqa: E402
st = Path(tempfile.mkdtemp())
(st / "updates").mkdir()
exe = st / "updates" / "Dewiar-Setup-1.1.46.exe"
exe.write_bytes(b"x")
info = {"version": "1.1.46", "path": str(exe)}
ok(not U.nowin(st), "окна есть — метки нет")
ok(U.want_install(st, info) and json.loads((st / "updates" / U.WANT).read_text())["path"] == str(exe), "просьба поставить — файл с версией и путём")
(st / "updates" / U.WANT).unlink()


class Up:
    def __init__(self):
        self.dir = st / "updates"

    def check(self, **kw):
        return info

    def public(self):
        return {"current": "1.1.9"}


emitted = []
eng = types.SimpleNamespace(updater=Up(), emit=lambda ev, **k: emitted.append((ev, k)))
fn = T.TOOLS["app_update"][3]
r = fn({}, {"engine": eng})
ok("1.1.46" in r and not (st / "updates" / U.WANT).exists() and not emitted, f"«проверь обновления» — только проверка: {r[:70]}")
r = fn({"install": True}, {"engine": eng})
ok("Ставлю Dewiar 1.1.46" in r and emitted and emitted[0][0] == "update_auto" and not (st / "updates" / U.WANT).exists(),
   f"«обнови», окна есть — ставит виджет (update_auto): {r[:60]}")
(st / "ui.nowin").write_text("1")
emitted.clear()
r = fn({"install": True}, {"engine": eng})
ok("Ставлю" in r and (st / "updates" / U.WANT).is_file() and not emitted, "«обнови», окон нет — просьба интерфейсу файлом")
ok("install" in json.dumps(T.TOOLS["app_update"][1], ensure_ascii=False) and "«обнови»" in T.TOOLS["app_update"][0], "у действия есть install — «обнови» ставит")

# интерфейс без окон: видит просьбу — ставит тем же install_update, что кнопка
import app  # noqa: E402
import settings  # noqa: E402
settings.STATE_DIR = st
calls = []
api = types.SimpleNamespace(install_update=lambda p: calls.append(p) or {"ok": True})
app.nowin_updates.on = False
app.nowin_updates(api, every=0.05)
ok((st / "ui.nowin").is_file(), "интерфейс без окон — метка ui.nowin для ядра")
for _ in range(60):
    if calls:
        break
    time.sleep(0.05)
ok(calls == [str(exe)] and not (st / "updates" / U.WANT).exists(), f"просьба замечена — обновление ставится ({calls})")
U.want_install(st, info)
d = json.loads((st / "updates" / U.WANT).read_text()); d["ts"] = time.time() - 3600
(st / "updates" / U.WANT).write_text(json.dumps(d))
time.sleep(0.4)
ok(len(calls) == 1, "старая просьба (больше 15 минут) — не ставим")
app.nowin_mark(False)
ok(not (st / "ui.nowin").exists(), "окна снова есть — метка снята")

# ядро само (вас нет 10 минут) и студия в браузере
em = (ROOT / "core/engine_music.py").read_text(encoding="utf-8")
ok("U.want_install(d.parent, a)" in em.split("def _auto_update_tick")[1].split("def _listen_watchdog")[0], "обновление само — и без окон")
cf = (ROOT / "core/commands_files.py").read_text(encoding="utf-8")
ok('cmd == "update_install"' in cf and "U.want_install" in cf, "студия в браузере: «Обновить» — команда update_install")
tj = (ROOT / "ui/studio/tasks.js").read_text(encoding="utf-8")
ok('core.call("update_install")' in tj, "студия: окна нет — просит ядро")
print("ИТОГ:", "провалов " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
