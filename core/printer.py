"""Печать на принтере компьютера (идея №492, 02.12: «мечтаю поставить Лиру своим стареньким родителям. Им часто надо
распечатать документ, а они не умеют…»; владелец: «не только для старших полезно, но и для всех — прикрепил PDF, написал
„распечатай“ — и она отдала документ на печать»).

Без настроек: принтер — тот, что в системе «по умолчанию» (раз он уже печатает у человека, сможет и Лира).
  Linux и Mac — CUPS: `lp` понимает PDF, картинки и текст сам; принтер по умолчанию — `lpstat -d`.
  Windows — у файла есть программа с действием «Печать» (ShellExecute "print": Word, Acrobat, просмотр фото…) — через неё;
  нет — картинки печатает Paint (`mspaint /pt`), текст — Блокнот (`notepad /p`); PDF без такой программы — открываем
  файл, и человек печатает сам (честно говорим «нажмите Ctrl+P»). Принтер по умолчанию — GetDefaultPrinterW.
print_file -> {"ok", "printer", "pages", "how"} или ValueError с понятной причиной."""
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

log = logging.getLogger("dewiar.printer")
WIN, MAC = os.name == "nt", sys.platform == "darwin"
IMAGES = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"}
TEXTS = {".txt", ".md", ".csv", ".log"}
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def default_printer():
    """Имя принтера по умолчанию или "" (принтеров нет или ни один не выбран)."""
    if WIN:
        try:
            import ctypes
            n = ctypes.c_ulong(0)
            ctypes.windll.winspool.GetDefaultPrinterW(None, ctypes.byref(n))
            if not n.value:
                return ""
            buf = ctypes.create_unicode_buffer(n.value)
            return buf.value if ctypes.windll.winspool.GetDefaultPrinterW(buf, ctypes.byref(n)) else ""
        except Exception as e:  # noqa: BLE001
            log.info("Принтер по умолчанию не узнали: %s", e)
            return ""
    if not shutil.which("lpstat"):
        return ""
    try:
        out = subprocess.run(["lpstat", "-d"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    # «system default destination: HP_LaserJet» / «назначение по умолчанию: …» / «no system default destination»
    return out.rsplit(":", 1)[1].strip() if ":" in out and "no system default" not in out.lower() else ""


def pages_of(p):
    """Страниц в PDF (pypdf) или None."""
    if p.suffix.lower() != ".pdf":
        return None
    lg = logging.getLogger("pypdf")
    lv = lg.level
    lg.setLevel(logging.CRITICAL)                          # битый PDF — не беда для печати, не шумим в журнал
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(p)).pages)
    except Exception:  # noqa: BLE001
        return None
    finally:
        lg.setLevel(lv)


def print_file(path, copies=1, run=None):
    """Отправить файл на принтер по умолчанию. run — для проверок: (список аргументов | ("startfile", путь, действие)) -> None."""
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"файла нет: {p.name}")
    copies = max(1, min(20, int(copies or 1)))
    printer = default_printer()
    if not printer:
        raise ValueError("на компьютере не выбран принтер по умолчанию — включите принтер и выберите его в настройках системы "
                         "(«Принтеры и сканеры»)")
    pages, ext = pages_of(p), p.suffix.lower()
    do = run or _run
    if not WIN:
        if not shutil.which("lp") and run is None:
            raise ValueError("в системе нет печати (CUPS) — установите пакет cups")
        do(["lp", "-n", str(copies), str(p)])
        return {"ok": True, "printer": printer, "pages": pages, "how": "lp"}
    try:                                                   # Windows: программа файла с действием «Печать»
        for _ in range(copies):
            do(("startfile", str(p), "print"))
        return {"ok": True, "printer": printer, "pages": pages, "how": "print"}
    except OSError as e:                                   # у типа файла нет действия «Печать» (PDF в Edge и т. п.)
        log.info("Печать «%s» через программу файла не вышла: %s", p.name, e)
    if ext in IMAGES:
        for _ in range(copies):
            do(["mspaint", "/pt", str(p)])
        return {"ok": True, "printer": printer, "pages": 1, "how": "paint"}
    if ext in TEXTS:
        for _ in range(copies):
            do(["notepad", "/p", str(p)])
        return {"ok": True, "printer": printer, "pages": pages, "how": "notepad"}
    do(("startfile", str(p), "open"))                    # печатает человек сам: файл открыт, осталось Ctrl+P
    return {"ok": False, "printer": printer, "pages": pages, "how": "opened"}


def _run(cmd):
    if isinstance(cmd, tuple) and cmd[0] == "startfile":
        os.startfile(cmd[1], cmd[2])                        # noqa: S606 — свой файл человека, действие системы
        return
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, creationflags=NO_WIN if WIN else 0)
    if r.returncode != 0:
        raise ValueError("принтер не принял задание: " + ((r.stderr or r.stdout or "").strip()[-200:] or f"код {r.returncode}"))
