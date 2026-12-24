#!/bin/bash
# Сборка Dewiar для Google Play — Dewiar-X.Y.Z-play.aab (24.12: Play принимает новые приложения только в AAB и под Android 16).
# Код и интерфейс берутся из готовой сборки для магазинов (Dewiar-X.Y.Z-store.apk, build_apk.sh) — тот же dex и те же файлы;
# здесь — другой манифест: без «рук», самообновления, постоянной службы «на связи» и просьбы не усыплять; метка pro.dewiar.play
# (по ней приложение прячет оплату и «Встречи» — 03-settings.js, PLAY). Подпись — тем же ключом (он же ключ загрузки в Play).
# Использование: android/tools/build_aab.sh <папка с Dewiar-X.Y.Z-store.apk> <bundletool.jar>
#   bundletool — github.com/google/bundletool/releases (32 МБ, в репозитории его нет)
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(cd "$1" && pwd)"; BJ="$(readlink -f "$2")"
BT=/usr/lib/android-sdk/build-tools/debian; FR=/usr/share/android-framework-res/framework-res.apk
KS="${DEWIAR_KEYSTORE:-/home/claude/dewiar-keys/dewiar-release.jks}"; export KP="${DEWIAR_KEYPASS:-}"
[ -z "$KP" ] && [ -f "$KS.pass" ] && KP=$(cat "$KS.pass")
[ -n "$KP" ] || { echo "нет пароля ключа подписи" >&2; exit 1; }
VER=$(sed -n 's/.*static final String VERSION = "\([0-9.]*\)".*/\1/p' "$HERE/src/pro/dewiar/app/BuildInfo.java")
CODE=$(echo "$VER" | awk -F. '{print $1*10000+$2*100+$3}')
SRC="$OUT/Dewiar-$VER-store.apk"; [ -f "$SRC" ] || { echo "нет $SRC — сначала build_apk.sh" >&2; exit 1; }
B=$(mktemp -d); trap 'rm -rf "$B"' EXIT
python3 - "$HERE/AndroidManifest.xml" "$B/M.xml" <<'PY'
import re, sys
t = open(sys.argv[1], encoding="utf-8").read()
def cut(rx, what):
    global t
    t, n = re.subn(rx, "", t, flags=re.S)
    assert n == 1, f"в манифесте не нашлось: {what}"
cut(r'\s*<service android:name="\.Hands".*?</service>', "служба .Hands")
cut(r'\s*<meta-data android:name="pro\.dewiar\.hands"[^>]*/>', "метка hands")
cut(r'\s*<provider android:name="\.UpdateProvider"[^>]*/>', "UpdateProvider")
cut(r'\s*<service android:name="\.CloseLive"[^>]*/>', "служба .CloseLive")
for p in ("REQUEST_INSTALL_PACKAGES", "FOREGROUND_SERVICE_REMOTE_MESSAGING", "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
          "ACCESS_FINE_LOCATION"):                                       # точное место Play просит обосновать анкетой; «Рядом» хватает приблизительного
    cut(r'\s*<uses-permission android:name="android\.permission\.%s"/>' % p, p)
t = t.replace("</application>", '    <meta-data android:name="pro.dewiar.store" android:value="1"/>\n        <meta-data android:name="pro.dewiar.play" android:value="1"/>\n    </application>', 1)
open(sys.argv[2], "w", encoding="utf-8").write(t)
PY
"$BT/aapt2" compile --dir "$HERE/res" -o "$B/res.zip"
"$BT/aapt2" link --proto-format -I "$FR" --manifest "$B/M.xml" -o "$B/base.zip" \
  --min-sdk-version 24 --target-sdk-version 36 --version-code "$CODE" --version-name "$VER" "$B/res.zip"
mkdir -p "$B/base/manifest" "$B/base/dex"
unzip -q "$B/base.zip" -d "$B/base"; mv "$B/base/AndroidManifest.xml" "$B/base/manifest/"
unzip -q "$SRC" classes.dex 'assets/*' -d "$B/base"; mv "$B/base/classes.dex" "$B/base/dex/"
J=(env -u JAVA_TOOL_OPTIONS java)
"${J[@]}" -cp "$BJ" "$HERE/tools/PlayManifest.java" "$B/base/manifest/AndroidManifest.xml" 2>/dev/null || { echo "манифест: PlayManifest не сработал" >&2; exit 1; }
(cd "$B/base" && zip -qr "$B/mod.zip" .)
AAB="$OUT/Dewiar-$VER-play.aab"; rm -f "$AAB"
"${J[@]}" -jar "$BJ" build-bundle --modules="$B/mod.zip" --output="$AAB" 2>/dev/null
env -u JAVA_TOOL_OPTIONS jarsigner -sigalg SHA256withRSA -digestalg SHA-256 -keystore "$KS" -storepass:env KP "$AAB" dewiar >/dev/null 2>&1
env -u JAVA_TOOL_OPTIONS jarsigner -verify "$AAB" 2>/dev/null | grep -q "jar verified" || { echo "подпись AAB не прошла проверку" >&2; exit 1; }
"${J[@]}" -jar "$BJ" validate --bundle="$AAB" >/dev/null 2>&1 || { echo "bundletool: AAB не прошёл проверку" >&2; exit 1; }
ls -la "$AAB"
