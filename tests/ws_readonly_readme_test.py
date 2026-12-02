"""Пакет 02.12, частый сбой нового выпуска: «dewiar.sync: Синхронизация — PermissionError: [Errno 13] Permission denied:
'…\\Documents\\Dewiar\\README.md'» (2 компьютера). «Контролируемый доступ к папкам» Защитника Windows не даёт писать в
«Документы»: workspace.ensure() падал на подсказке README.md — и с ним вся синхронизация. Теперь README и «Обо мне»
не записались — предупреждение в журнал один раз, папка отдаётся как раньше."""
import logging, os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
os.environ["DEWIAR_WORKSPACE"] = tempfile.mkdtemp()
os.environ.setdefault("DEWIAR_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / "core"))
import workspace  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


w = workspace.Workspace(None)
real = Path.write_text
got = []
h = logging.Handler(); h.emit = lambda r: got.append(r.getMessage()); workspace.log.addHandler(h)


def deny(self, *a, **k):
    if self.name in ("README.md",) or self.name.endswith(".md") and self.parent.name == "Память":
        raise PermissionError(13, "Permission denied", str(self))
    return real(self, *a, **k)


Path.write_text = deny
try:
    r1 = w.ensure(); r2 = w.ensure()
finally:
    Path.write_text = real
ok(r1 == r2 == w.root and (w.root / "Заметки").is_dir(), "папка ассистента отдаётся, главные папки на месте")
ok(sum("не записать" in x for x in got) == 1 and "Контролируемый доступ" in got[0], f"в журнале — одно понятное предупреждение: {got}")
w2 = workspace.Workspace(None); w2.ensure()
ok((w2.root / "README.md").is_file(), "когда писать можно — README как раньше")
print("ИТОГ:", "всё прошло" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
