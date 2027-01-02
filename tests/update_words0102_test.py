"""Окно пароля при обновлении в Linux (владелец 02.01.2027: «При обновлении появилась странная запись… что за фигня!»): система писала «Authentication is
needed to run `/usr/bin/apt-get install -y --allow-do … deb' as the super user». Теперь ставит своя программа, и у окна есть слова по-русски и по-английски.
Права не шире: пароль нужен всегда, программа ставит только пакет Dewiar и один видеокодек. Нет правила в системе — как раньше, через apt-get."""
import os, re, shutil, subprocess, sys, tempfile   # noqa: E401
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


pol = ET.parse(ROOT / "packaging/polkit/pro.dewiar.update.policy").getroot()
L = "{http://www.w3.org/XML/1998/namespace}lang"
acts = {}
for a in pol.iter("action"):
    an = {x.get("key").rsplit(".", 1)[-1]: x.text for x in a.iter("annotate")}
    acts[a.get("id").rsplit(".", 1)[-1]] = (an["path"], {m.get(L, "en"): m.text for m in a.iter("message")}, [x.text for x in a.find("defaults")])
ok(set(acts) == {"update", "codec"} and {k: v[0] for k, v in acts.items()} == {"update": "/opt/dewiar/dewiar-update", "codec": "/opt/dewiar/dewiar-codec"} and "argv1" not in (ROOT / "packaging/polkit/pro.dewiar.update.policy").read_text(encoding="utf-8"), "у каждого окна своя программа (Ubuntu 22.04 различает только по пути), слова есть и для обновления, и для кодека")
ok(all(re.search("[а-я]", m["ru"]) and "парол" in m["ru"] and "password" in m["en"] for _, m, _ in acts.values()), f"по-русски и по-английски: {acts['update'][1]['ru']}")
ok(all(d == ["auth_admin"] * 3 for _, _, d in acts.values()), "пароль нужен всегда, как и раньше")
app = (ROOT / "ui/app.py").read_text(encoding="utf-8")
ok('["pkexec", ROOT_TOOL, str(p)]' in app and '["pkexec", CODEC_TOOL]' in app and '"/opt/dewiar/dewiar-update", "/opt/dewiar/dewiar-codec"' in app, "программа зовёт именно её")
ok('"pkexec", "apt-get", "install", "-y", "--allow-downgrades"' in app, "правила нет (запуск из папки) — прежний путь")
T = ROOT / "packaging/dewiar-update"
run = lambda *a: subprocess.run(["bash", str(T), *a], capture_output=True, text=True, timeout=30)   # noqa: E731
tmp = Path(tempfile.mkdtemp())
(tmp / "x.deb").write_bytes(b"not a deb")
ok(all(run(*a).returncode == 2 for a in ((), ("x.deb",), ("/etc/passwd",), (str(tmp / "no.deb"),), (str(tmp / "x.deb"),), (str(tmp / "x.deb"), "-o", "x"))),
   "лишние слова, не пакет — отказ")
ok(subprocess.run(["bash", str(ROOT / "packaging/dewiar-codec"), "vim"]).returncode == 2, "кодек — без выбора пакета")
if shutil.which("dpkg-deb"):
    d = tmp / "p"; (d / "DEBIAN").mkdir(parents=True)
    (d / "DEBIAN/control").write_text("Package: evil\nVersion: 1\nArchitecture: all\nMaintainer: x <x@x>\nDescription: x\n")
    subprocess.run(["dpkg-deb", "--build", str(d), str(tmp / "evil.deb")], check=True, capture_output=True)
    r = run(str(tmp / "evil.deb")); ok(r.returncode == 2 and "не пакет Dewiar" in r.stdout, "чужой пакет — отказ")
    subprocess.run(["bash", str(ROOT / "tools/build_deb.sh"), str(tmp / "out")], check=True, capture_output=True)
    deb = next((tmp / "out").glob("dewiar-assistant_*.deb")); ls = subprocess.run(["dpkg-deb", "-c", str(deb)], capture_output=True, text=True).stdout
    ok(re.search(r"-rwxr-xr-x root/root .* \./opt/dewiar/dewiar-update\n", ls) and re.search(r"-rw-r--r-- root/root .* \./usr/share/polkit-1/actions/pro\.dewiar\.update\.policy\n", ls), "в пакете: программа и правило, владелец — root")
    # настоящий пакет, поддельный apt-get: ставится своя копия, код ошибки доходит, временная папка убрана
    fake = tmp / "bin"; fake.mkdir(); (fake / "apt-get").write_text('#!/bin/bash\necho "APT $*"; eval "f=\\${$#}"; stat -c %a "$(dirname "$f")" "$f"; exit 7\n'); (fake / "apt-get").chmod(0o755)
    t2 = tmp / "upd"; t2.write_text(T.read_text(encoding="utf-8").replace("export PATH=", f"export PATH={fake}:"))
    sp = tmp / "с пробелом"; sp.mkdir(); shutil.copy(deb, sp / deb.name)
    r = subprocess.run(["bash", str(t2), str(sp / deb.name)], capture_output=True, text=True); m = re.search(r"APT install -y --allow-downgrades -o APT::Status-Fd=1 (/\S+\.deb)", r.stdout)
    ok(r.returncode == 7 and m and str(tmp) not in m[1] and m[1].endswith(deb.name) and not Path(m[1]).exists() and "755\n644" in r.stdout, f"ставится своя копия, её видит apt, потом убрана; код ошибки дошёл: {r.returncode}")
shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "провалов: " + str(len(fails)) if fails else "всё прошло")
sys.exit(1 if fails else 0)
