"""№1459 (12.12, Mac): «подключён по логину и паролю, а вместо талеров заряд в процентах». На компьютере остался прежний
ключ dw-… — вход аккаунтом его не трогает (чужой подаренный ключ не отнимаем), а кнопка «Думать моделями Dewiar» под
«Вы вошли в аккаунт — ключ не нужен» подключала снова тот же ключ. Теперь в «Мозге» сказано, что модели — по ключу
(поэтому проценты), кнопка «Перейти на аккаунт» (use: "account") — ключ уступает аккаунту, баланс в талерах."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import engine_brain  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


class S:
    def __init__(self, d): self.d = d
    def get(self, *k, default=None):
        v = self.d
        for x in k:
            v = v.get(x) if isinstance(v, dict) else None
        return default if v is None else v
    def update(self, patch):
        for k, v in patch.items():
            if isinstance(v, dict):
                self.d.setdefault(k, {}).update(v)
            else:
                self.d[k] = v
    def snapshot(self): return self.d


def eng(key, logged=True):
    e = types.SimpleNamespace()
    e.s = S({"cloud": {"key": key, "account": False}, "llm": {}})
    e.calls = []
    e.account = types.SimpleNamespace(logged_in=lambda: logged)
    e.cloud = types.SimpleNamespace(url="u", connect=lambda k, u, **kw: e.calls.append(("key", k)), status=lambda: {"connected": True})
    e._account_cloud = lambda **kw: e.calls.append(("account", kw.get("force_active")))
    e.emit = lambda *a, **k: None
    e.probe_tools_bg = lambda: None
    return e


use = engine_brain.BrainMixin._cloud_use
e = eng("dw-aaaa-bbbb-cccc-9m3s")
use(e)
ok(e.calls == [("key", "dw-aaaa-bbbb-cccc-9m3s")], f"обычное «Отвечать моделями Dewiar» — свой ключ, как раньше: {e.calls}")
e = eng("dw-aaaa-bbbb-cccc-9m3s")
use(e, account=True)
ok(e.calls == [("account", True)] and e.s.get("cloud", "key") == "", f"«Перейти на аккаунт» — ключ уступает входу, модели — по аккаунту: {e.calls}")
ok(e.s.get("cloud", "prev_key") == "dw-aaaa-bbbb-cccc-9m3s", "прежний ключ — в prev_key (его остаток на сайте можно вернуть или перенести)")
# рецензия 1.1.83: вход не подключился (сеть, сервер) — ключ на месте, ошибка — человеку
e = eng("dw-aaaa-bbbb-cccc-9m3s")
def _fail(**kw): raise RuntimeError("сервер не ответил")
e._account_cloud = _fail
try:
    use(e, account=True); err = ""
except Exception as x:  # noqa: BLE001
    err = str(x)
ok("не ответил" in err and e.s.get("cloud", "key") == "dw-aaaa-bbbb-cccc-9m3s" and ("key", "dw-aaaa-bbbb-cccc-9m3s") in e.calls,
   f"вход аккаунтом не подключился — ключ возвращён и подключён снова: {e.calls}")
e = eng("dw-aaaa-bbbb-cccc-9m3s", logged=False)
try:
    use(e, account=True); err = ""
except Exception as x:  # noqa: BLE001
    err = str(x)
ok("войдите" in err and e.s.get("cloud", "key"), "не вошли — ключ не трогаем, понятная ошибка")
cb = (ROOT / "core/commands_brain.py").read_text(encoding="utf-8")
ok('self._cloud_use(account=a.get("use") == "account")' in cb, "команда cloud_connect {use: \"account\"} — выбор аккаунта")
js = (ROOT / "ui/studio/dewiar.js").read_text(encoding="utf-8")
ok("Перейти на аккаунт" in js and 'cloudUse("account")' in js and "поэтому заряд в процентах" in js,
   "«Мозг»: модели по ключу — так и сказано, кнопка «Перейти на аккаунт»")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
