"""Известные папки человека по имени: «Загрузки», «Документы», «Рабочий стол», «Музыка», «Изображения», «Видео» — и их
английские имена. Стенд 08.12 («Почисти мне папку Загрузки от дубликатов» — 0 из 5): модель давала задаче «~/Загрузки», а на
компьютере папка называлась «Downloads» (или её не было) — задача не запускалась, Лира говорила «папка не найдена».
Один слой для всех: имя известной папки → настоящий путь (Windows — SHGetKnownFolderPath, Linux — xdg-user-dir, иначе
~/Имя или ~/Name — какая есть). Используют задачи (tasks.create) и разбор папок из цели (tools_tasks.guess_folders)."""
import os
import re
import subprocess
from pathlib import Path

# имя (русское или английское, в любом падеже по началу слова) -> (имя для Windows, ключ xdg, русское, английское)
_KNOWN = (
    (r"загрузк\w*|загрузок|downloads?", ("Downloads", "DOWNLOAD", "Загрузки", "Downloads")),
    (r"документ\w*|documents?", ("Documents", "DOCUMENTS", "Документы", "Documents")),
    (r"рабоч\w*\s+стол\w*|desktop", ("Desktop", "DESKTOP", "Рабочий стол", "Desktop")),
    (r"музык\w*|music", ("Music", "MUSIC", "Музыка", "Music")),
    (r"изображени\w*|картинк\w*|pictures?", ("Pictures", "PICTURES", "Изображения", "Pictures")),
    (r"видео|videos?", ("Videos", "VIDEOS", "Видео", "Videos")),
)


def _which(name):
    n = re.sub(r"\s+", " ", str(name or "").strip().strip("«»\"'„“”/\\").lower().replace("ё", "е"))
    n = re.sub(r"^(?:~[/\\]|папк\w*\s+)", "", n)
    for rx, v in _KNOWN:
        if re.fullmatch(rx, n):
            return v
    return None


def resolve(name, home=None, create=True):
    """«Загрузки», «~/Загрузки», «Downloads», «папка Загрузки» -> Path настоящей папки, если она есть; не известная или её
    нет на диске -> None. Загрузки создаются, если их нет (их ждут программы и браузер — как export.downloads_dir)."""
    v = _which(name)
    if not v:
        return None
    win, xdg, ru, en = v
    if xdg == "DOWNLOAD" and home is None and os.environ.get("DEWIAR_DOWNLOADS"):
        d = Path(os.environ["DEWIAR_DOWNLOADS"])           # своя папка загрузок (как export.downloads_dir; экзамен — песочница)
        if create:
            d.mkdir(parents=True, exist_ok=True)
        return d if d.is_dir() else None
    home = Path(home or Path.home())
    cands = []
    if os.name == "nt" and home == Path.home():
        try:
            import winsys
            cands.append(Path(winsys.known_folder(win)))
        except Exception:  # noqa: BLE001
            pass
    elif home == Path.home():
        try:
            x = subprocess.run(["xdg-user-dir", xdg], capture_output=True, text=True, timeout=3).stdout.strip()
            if x and Path(x) != home:
                cands.append(Path(x))
        except (OSError, subprocess.SubprocessError):
            pass
    cands += [home / ru, home / en]
    for c in cands:
        if c.is_dir():
            return c
    if xdg == "DOWNLOAD" and create:
        d = cands[0] if cands else home / en
        try:
            d.mkdir(parents=True, exist_ok=True)
            return d
        except OSError:
            return None
    return None


# папка названа как папка: «папку Загрузки», «в загрузках», «на рабочем столе», «почисти загрузки» — а не «загрузки сайта»
_NAMED = re.compile(r"(?<![\w/\\])(?:папк\w*\s+|(?:в|во|из|на|с|со)\s+|(?:почисти|очисти|разбери|разложи|просмотри|проверь|"
                    r"наведи\s+порядок\s+в)\s+(?:мне\s+|мои\s+)?)[«\"„“]?(загрузк(?:и|ах|ам|ами)|загрузок|downloads|рабоч\w*\s+стол\w*|desktop)"
                    r"(?![\w/\\])(?!\s+(?:сайт|страниц|процессор|файл\w*\s+с\s+сайт|на\s+сайте))", re.I)


def named_in(text, home=None):
    """Известные папки, названные в цели словами («почисти Загрузки», «на рабочем столе») -> [пути]. Только загрузки и
    рабочий стол: «документы», «музыка», «видео» в речи чаще значат файлы, а не папку."""
    out = []
    for m in _NAMED.finditer(str(text or "")):
        p = resolve(m.group(1), home, create=False)
        if p is not None and str(p) not in out:
            out.append(str(p))
    return out
