"""№1226 (01.12, Windows 10, 1.1.13): «автоматический перезапуск после обновления происходит очень долго, минут 5–10…
я раньше не выдерживал и запускал вручную». По журналу: «Останавливаюсь…» 13:28:06 → «запуск ядра» 13:33:57 — всё это
время тихий установщик стирал и заново распаковывал папку python (тысячи файлов библиотек, каждый смотрит антивирус).
Теперь build_win.sh кладёт в python/dewiar-python.stamp отпечаток Python с библиотеками и передаёт его установщику;
тихое обновление с тем же отпечатком и целыми главными файлами python не трогает — только программу (app), и та
распаковывается первой (сжатие одним потоком: пропущенный python не распаковывается зря). Обычная установка и
переустановка — как раньше, целиком (чинит убранное антивирусом). Здесь: устройство сценария, отпечаток в сборке
и, если есть makensis, — что оба установщика (полный и компактный) собираются без предупреждений."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


nsi = (ROOT / "packaging/windows/dewiar.nsi").read_text(encoding="utf-8")
f = nsi[nsi.index("Function PythonSame"):nsi.index("FunctionEnd", nsi.index("Function PythonSame"))]
ok('StrCmp "${PYSTAMP}" "" done' in f and 'StrCmp $IsUpdate "1" 0 done' in f,
   "python оставляем только при тихом обновлении и только если сборка дала отпечаток")
ok(all(x in f for x in ("python\\python.exe", "python\\pythonw.exe", "site-packages\\webview\\__init__.py", "site-packages\\numpy\\__init__.py")),
   "и только если главные файлы на месте (антивирус ничего не убрал)")
ok("dewiar-python.stamp" in f and 'StrCmp $1 "${PYSTAMP}" 0 done' in f, "отпечаток на диске совпал с отпечатком сборки")
sec = nsi[nsi.index('Section "Dewiar" SecMain'):nsi.index("SectionEnd", nsi.index('Section "Dewiar" SecMain'))]
full = sec[sec.index("!else"):sec.index("!endif", sec.index("!else"))]
ok(full.index("Call PythonSame") < full.index('RMDir /r "$INSTDIR\\python"') < full.index('File /r "${STAGE}\\app"') < full.index('File /r "${STAGE}\\python"'),
   "порядок: проверка → стереть python (если нужно) → программа → python (если нужно)")
ok(re.search(r'\$\{If\} \$PyKeep != "1"\s+RMDir /r "\$INSTDIR\\python"', full) and re.search(r'\$\{If\} \$PyKeep != "1"[^\n]*\n\s+File /r "\$\{STAGE\}\\python"', full),
   "python стирается и ставится только когда отпечаток другой")
ok('RMDir /r "$INSTDIR\\app"' in full, "программа (app) — всегда заново")

sh = (ROOT / "tools/build_win.sh").read_text(encoding="utf-8")
ok("dewiar-python.stamp" in sh and '-DPYSTAMP="$PYSTAMP"' in sh and "requirements-win.lock" in sh.split("PYSTAMP=")[1].split("\n")[0]
   and "vcruntime" in sh.split("PYSTAMP=")[1].split("\n")[0] and "$PYSHA" in sh.split("PYSTAMP=")[1].split("\n")[0],
   "сборка: отпечаток — Python, его архив, vcruntime и список библиотек; кладётся в python и передаётся установщику")
line = [l for l in sh.splitlines() if l.strip().startswith("PYSTAMP=")][0].strip()
env = dict(os.environ, ROOT=str(ROOT), PYVER="3.12.14", PYREL="20260929", PYSHA="x" * 64)
r = subprocess.run(["bash", "-c", line + '\necho "$PYSTAMP"'], env=env, capture_output=True, text=True)
st = r.stdout.strip()
ok(re.fullmatch(r"[0-9a-f]{24}", st or ""), f"отпечаток считается: {st!r}")
env2 = dict(env, PYREL="20261231")
st2 = subprocess.run(["bash", "-c", line + '\necho "$PYSTAMP"'], env=env2, capture_output=True, text=True).stdout.strip()
ok(st2 and st2 != st, "другая сборка Python — другой отпечаток (обновление поставит python целиком)")

# №1237 (01.12): обновление из программы ставит КОМПАКТНЫЙ установщик — пропуск python и pip нужен и ему
onl = nsi.split("!ifdef ONLINE\n  Call PythonSame")[1].split("!else")[0] if "!ifdef ONLINE\n  Call PythonSame" in nsi else ""
ok(onl and re.search(r'\$\{If\} \$PyKeep != "1"\s+File /r "\$\{STAGE\}\\python"', onl), "компактный: отпечаток тот же — python не распаковывается")
ok(re.search(r'\$\{If\} \$PyKeep != "1"\s+Call InstallLibs', nsi), "компактный: и pip не зовётся (библиотеки на месте)")
il = nsi.split("Function InstallLibs")[1].split("FunctionEnd")[0]
ok('FileWrite $0 "${PYSTAMP}"' in il and il.index("Библиотеки готовы") < il.index("FileWrite"), "компактный: отпечаток пишется только после удачного pip")
ok('-DONLINE=1 -DPYSTAMP="$PYSTAMP"' in sh, "сборка: компактному тоже передаётся отпечаток")
ok("wheels" in line, "в отпечатке — и колёса компактного установщика")

if shutil.which("makensis"):
    S = Path(tempfile.mkdtemp())
    (S / "python/Lib/site-packages/webview").mkdir(parents=True); (S / "app/ui").mkdir(parents=True)
    for n in ("python.exe", "pythonw.exe"):
        (S / "python" / n).write_bytes(b"")
    shutil.copy(ROOT / "ui/stop_dewiar.py", S / "app/ui/")
    for n in ("dewiar.ico", "welcome.bmp", "header.bmp"):
        shutil.copy(ROOT / "packaging/windows" / n, S / n)
    for extra in (["-DPYSTAMP=abc"], ["-DONLINE=1"], ["-DONLINE=1", "-DPYSTAMP=abc"]):
        r = subprocess.run(["makensis", "-V2", "-DVERSION=9.9.9", f"-DSTAGE={S}", f"-DOUT={S / 'o.exe'}", *extra,
                            str(ROOT / "packaging/windows/dewiar.nsi")], capture_output=True, text=True)
        ok(r.returncode == 0 and "warning" not in (r.stdout + r.stderr).lower(),
           f"makensis {extra[0]}: собирается без предупреждений {(r.stdout + r.stderr).strip()[-300:]}")
else:
    print("makensis нет — сборку установщика не проверяю")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ тихое обновление Windows не переписывает неизменный python")
