"""№1321 (05.12, Windows 10, 1.1.40): «Ошибка в виджете: [WinError 2] Не удается найти указанный файл:
'…\\Documents\\Dewiar\\Входящие'» — и задача не создалась ('…\\Dewiar\\Задачи\\…'), и «Напоминания.md не обновлён: [Errno 9]
Bad file descriptor». Папка Dewiar на месте — Windows не даёт в ней создавать и записывать («Контролируемый доступ к
папкам»). Теперь человек видит не «не найден файл», а что случилось и где разрешить."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
os.environ["DEWIAR_FAKE_WIN_BLOCK"] = "1"
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from engine_base import folder_blocked, folder_blocked_note  # noqa: E402
d = Path(tempfile.mkdtemp()) / "Dewiar"; d.mkdir()
inbox = d / "Входящие"
e = FileNotFoundError(2, "Не удается найти указанный файл", str(inbox))
ok(folder_blocked(e) == str(inbox), "папка Dewiar есть, а «Входящие» создать «не найдено» — это запрет записи")
n = folder_blocked_note(folder_blocked(e))
ok(str(d) in n and "Контролируемый доступ к папкам" in n and "«Мои файлы»" in n, "подсказка: где, почему и что сделать: " + n[:90])
ok(folder_blocked(FileNotFoundError(2, "нет", str(d / "Нет такой" / "файл.md"))) == "", "нет и папки над файлом — обычная ошибка пути, не запрет")
ok(folder_blocked(OSError(9, "Bad file descriptor", str(d / "Напоминания.md"))) != "", "Errno 9 при записи в папку — запрет записи")
ok(folder_blocked(OSError(13, "Permission denied", str(d / "README.md"))) != "", "Errno 13 — тоже")
ok(folder_blocked(ValueError("x")) == "" and folder_blocked(OSError(2, "нет")) == "", "без пути или не ошибка файла — не трогаем")
src = (ROOT / "core/bridge.py").read_text(encoding="utf-8")
ok("folder_blocked(e)" in src and "folder_blocked_note(" in src, "ошибка команды (виджет, студия) — этим текстом, а не «не найден файл»")
if fails:
    sys.exit(1)
print("ALL OK")
