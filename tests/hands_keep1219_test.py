"""19.12 (человек, через владельца): «с десяток раз ставил версию с руками — после обновлений „у тебя не установлена версия
с руками“, управление пропадает». Слой: сборку с «руками» приложение узнаёт по метке pro.dewiar.hands в манифесте, а не по
ответу Android о службе (сразу после обновления он отвечал «службы нет», выключенную не отдаёт) — три таких запуска, и
телефон забывал руки (S.handsOk), следующее обновление ставило обычную сборку. Метка — только в сборке с руками
(build_apk.sh убирает её вместе со службой); выключенную службу приложение включает обратно само."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


man = (ROOT / "android/AndroidManifest.xml").read_text(encoding="utf-8")
ok('<meta-data android:name="pro.dewiar.hands" android:value="1"/>' in man, "манифест: метка сборки с «руками»")
sh = (ROOT / "android/tools/build_apk.sh").read_text(encoding="utf-8")
py = sh[sh.index("<<'PY'") + 6:sh.index("\nPY\n")]
tmp = Path(os.environ.get("TMPDIR", "/tmp")) / f"hk{os.getpid()}"
tmp.mkdir(exist_ok=True)
ns = {"__name__": "x"}
sys_argv = sys.argv
sys.argv = ["x", str(ROOT / "android/AndroidManifest.xml"), str(tmp / "base.xml"), str(tmp / "store.xml")]
try:
    exec(compile(py, "build_apk.sh", "exec"), ns)
finally:
    sys.argv = sys_argv
base, store = (tmp / "base.xml").read_text(encoding="utf-8"), (tmp / "store.xml").read_text(encoding="utf-8")
ok("pro.dewiar.hands" not in base and ".Hands" not in base, "основная сборка: ни службы, ни метки «руки»")
ok("pro.dewiar.hands" not in store and "pro.dewiar.store" in store, "сборка для магазинов: без «рук», с меткой магазина")
ok(base.count("<application") == 1 and base.count("</application>") == 1 and "<!-- 19.12" not in base, "манифест основной сборки цел")
br = (ROOT / "android/src/pro/dewiar/app/Bridge.java").read_text(encoding="utf-8")
hs = br[br.index("public String handsState()"):]
hs = hs[:hs.index("\n    }\n")]
ok('metaData.get("pro.dewiar.hands")' in hs and hs.index('"pro.dewiar.hands"') < hs.index("getServiceInfo"),
   "handsState: сборка — по метке, ответ Android о службе — вторым")
ok("COMPONENT_ENABLED_STATE_DEFAULT" in hs and "0x200" in hs, "выключенная служба: узнаём (MATCH_DISABLED_COMPONENTS) и включаем обратно")
ok(hs.count('return "none"') == 1 and re.search(r'if \(!built\) \{\s*try \{ pm\.getServiceInfo\(cn, 0x200', hs), "«нет в этой сборке» — только когда нет ни метки, ни службы")
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
