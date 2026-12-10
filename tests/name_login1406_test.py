"""№1406 (10.12, компьютер 1.1.63): имя в настройках не задано, а Лира звала человека «Тифан» — по логину Windows из путей
«C:\\Users\\tifan\\…». Имя — факт из настроек, а не догадка модели: не задано — в подсказке так и сказано (логин и папки — не
имя); задано — как раньше, «Собеседника зовут …»."""
import getpass
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import answer_prompt as AP  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


class S:
    def __init__(self, name):
        self.name = name

    def get(self, *k):
        return self.name if k == ("user_name",) else None


class Any:                                       # остальное в личном куске — пусто
    def __getattr__(self, k):
        return Any()

    def __call__(self, *a, **k):
        return ""

    def __bool__(self):
        return False

    def __iter__(self):
        return iter(())


class E(AP.PromptMixin):
    def __getattr__(self, k):
        return Any()


e = E.__new__(E)
e.memory_core = lambda: ""
e.workspace = type("W", (), {"root": Path("/tmp")})()
for nm, want_in, want_out in (("", "Имя собеседника в настройках не задано", "Собеседника зовут"), ("Наталья", "Собеседника зовут Наталья", "не задано")):
    e.s = S(nm)
    try:
        p = e._personal()
    except Exception as ex:  # noqa: BLE001 — остальные куски личного требуют движка; имя — первым
        p = str(ex)
    ok(want_in in p and want_out not in p, f"имя {'не задано' if not nm else 'задано'}: «{want_in}» — {p[:140]!r}")
e.s = S("")
p = e._personal()
ok("Логин компьютера и имена папок" in p and "не имя" in p and getpass.getuser() not in p and "назвался — оно в памяти" in p,
   "логин и папки — «не имя», самого логина в подсказке нет (оно подталкивало бы); назвался — имя в памяти (ревью 1.1.67)")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
