"""Проверка образа Apple Silicon, собранного на Mac с Intel (tools/build_mac.sh, CROSS): запустить его здесь нельзя, поэтому — по
файлам. Все библиотеки из requirements-mac.lock на месте и нужных версий, каждый исполняемый файл и библиотека — для arm64, пускач
и Python есть. Не так — образа нет.   python3 cross_check.py Dewiar.app requirements-mac.lock"""
import re
import struct
import sys
from pathlib import Path

ARM = 0x0100000C
THIN = {b"\xcf\xfa\xed\xfe": "<", b"\xfe\xed\xfa\xcf": ">", b"\xce\xfa\xed\xfe": "<", b"\xfe\xed\xfa\xce": ">"}


def cpus(path):
    """Для каких процессоров файл Mach-O -> множество cputype; не Mach-O -> None."""
    with open(path, "rb") as f:
        head = f.read(4096)
    if head[:4] in THIN and len(head) >= 8:
        return {struct.unpack(THIN[head[:4]] + "I", head[4:8])[0]}
    if head[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf") and len(head) >= 8:
        n, step = struct.unpack(">I", head[4:8])[0], 20 if head[3:4] == b"\xbe" else 32
        if 0 < n < 20:                                       # у классов Java та же подпись — там «число» большое
            return {struct.unpack(">I", head[8 + i * step:12 + i * step])[0] for i in range(n)}
    return None


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def check(app, lock):
    """-> (сколько файлов Mach-O проверено, [что не так])."""
    res, bad, n = Path(app) / "Contents/Resources", [], 0
    have = {}
    for d in res.glob("python/lib/python3*/site-packages/*.dist-info"):
        name, _, ver = d.name[:-len(".dist-info")].rpartition("-")
        have[norm(name)] = ver
    for ln in Path(lock).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([A-Za-z0-9][\w.-]*)(?:\[[^\]]*\])?\s*==\s*([^\s;\\]+)", ln)
        if m and have.get(norm(m.group(1))) != m.group(2):
            bad.append(f"библиотека {m.group(1)} {m.group(2)}: {have.get(norm(m.group(1))) or 'нет'}")
    for p in (Path(app) / "Contents/MacOS/Dewiar", res / "python/bin/python3", res / "python/bin/Dewiar", res / "app/core/main.py"):
        if not p.exists():
            bad.append(f"нет {p.name}")
    for p in Path(app).rglob("*"):
        if p.is_file() and not p.is_symlink():
            c = cpus(p)
            if c is not None:
                n += 1
                if ARM not in c:
                    bad.append(f"не для Apple Silicon: {p.relative_to(app)}")
    if n < 50:
        bad.append(f"подозрительно мало библиотек: {n}")
    return n, bad


if __name__ == "__main__":
    n, bad = check(sys.argv[1], sys.argv[2])
    print(f"Файлов для arm64: {n}" if not bad else "Образ Apple Silicon не прошёл проверку:\n  " + "\n  ".join(bad[:30]))
    sys.exit(1 if bad else 0)
