#!/bin/bash
# Собрать интерфейс телефона (папка www) в $1: свои файлы android/assets/www + общие с компьютером (облики, темы,
# шифрование «Близких», звонки, сканер, руководство, «Что я умею», «Что нового», радио). Один набор для APK
# (build_apk.sh) и для веб-версии (tools/build_web.sh) — чтобы они не расходились.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
W="$1"; mkdir -p "$W"
[ -e "$W/.git" ] && { echo "нужна отдельная папка, а не репозиторий: $W" >&2; exit 1; }   # 31.12: сборка высыпалась в корень репозитория
python3 "$ROOT/tools/app_join.py" --check >/dev/null || { echo "app.js не совпадает с частями android/www-src/app — соберите: python3 tools/app_join.py" >&2; exit 1; }   # 1.0.18: app.js собран из частей
cp -r "$HERE/assets/www/." "$W/"
cp "$ROOT/ui/assets/entities.js" "$W/entities.js"
cp "$ROOT/ui/assets/holo.js" "$W/holo.js"                  # «Лира показывает» (1.0.95): тот же файл, что в виджете
cp "$ROOT/ui/assets/taskorb.js" "$W/taskorb.js"            # орбита идущей задачи в кружке (06.12): тот же файл, что в виджете
cp "$ROOT/ui/assets/ansmap.js" "$W/ansmap.js"   # схема ответа в кружке (как у виджета)
mkdir -p "$W/holo" && cp "$ROOT/ui/assets/holo/morph-core.js" "$ROOT/ui/assets/holo/lib.js" "$ROOT/ui/assets/holo/figs.js" "$W/holo/"   # движок и библиотека — грузятся, только когда есть что показать
cp "$ROOT/ui/assets/skins.css" "$ROOT/ui/assets/skins.js" "$W/"     # темы оформления — те же, что у виджета
cp "$ROOT/ui/assets/spend.js" "$W/"                       # «Траты»: значки, цвета и категории — те же, что в студии (1.1.52)
cp "$ROOT/ui/assets/privacy.js" "$W/"                    # «Ваши данные» — тот же текст, что в студии
cp "$ROOT/ui/assets/secretpage.js" "$W/"                 # «Сейф»: секретная страница для чтения — тот же код, что в студии
cp "$ROOT/ui/assets/closecrypto.js" "$W/"                # «Близкие»: шифрование — то же, что у компьютера (core/closecrypto.py)
cp "$ROOT/ui/assets/qrcode.js" "$W/"                     # QR-код приглашения в «Близкие»
cp "$ROOT/ui/assets/call.js" "$W/"                       # звонки «Близким» (WebRTC) — тот же код, что у компьютера
cp "$ROOT/ui/assets/codes.js" "$ROOT/ui/assets/vendor/zxing.min.js" "$W/"   # печать Dewiar (Aztec) и сканер кодов
cp "$ROOT/ui/assets/refnet.js" "$W/"                     # «Моё созвездие» — приглашённые друзья картиной
cp "$ROOT/ui/assets/i18n.data.js" "$ROOT/ui/assets/i18n.tx.js" "$ROOT/ui/assets/i18n.js" "$W/"   # языки (0.89): те же словари data/i18n, что у студии
cp "$ROOT/ui/assets/speechnorm.js" "$W/"                 # числа словами для голоса сервера — как core/speechnorm.py
cp "$ROOT/ui/assets/tone.js" "$W/"                       # эмоции в голосе — как core/tone.py
cp "$ROOT/ui/assets/recui.js" "$ROOT/ui/assets/recbrief.js" "$W/"       # диктофон и карточка выжимки (1.1.93) — те же, что у компьютера
python3 -c 'import json,sys; print("window.DEWIAR_BRIEF = " + json.dumps(json.load(open(sys.argv[1], encoding="utf-8")), ensure_ascii=False) + ";")' \
    "$ROOT/data/recbrief.json" > "$W/briefspec.js"     # выжимка записи — то же описание, что у компьютера (core/recbrief.py)
cp "$ROOT/ui/assets/rich.js" "$W/"                       # схемы Mermaid и картинки к рассказу — тот же код, что у компьютера
cp -r "$ROOT/ui/assets/emoji" "$W/emoji"                 # смайлы картинками (Fluent Emoji, MIT) — те же, что в студии
cp -r "$ROOT/ui/assets/arcade" "$W/arcade"               # «Досуг»: игры и полка (arcade/shelf.js) — те же, что у компьютера
mkdir -p "$W/vendor" && cp "$ROOT/ui/assets/vendor/mermaid.min.js" "$ROOT/ui/assets/vendor/mermaid.LICENSE-MIT" "$W/vendor/"
cp "$ROOT/ui/assets/vendor/pdfjs/pdf.min.js" "$ROOT/ui/assets/vendor/pdfjs/pdf.worker.min.js" "$W/vendor/"   # чтение PDF во вложениях (pdf.js 3.11, Apache-2.0) — грузится при первом PDF
cp "$ROOT/ui/assets/vendor/pdfjs/LICENSE-APACHE-2.0" "$W/vendor/pdfjs.LICENSE-APACHE-2.0"
cp "$ROOT/ui/assets/vendor/zxing.LICENSE-APACHE-2.0" "$W/"
cp -r "$ROOT/ui/assets/skins" "$W/skins"
cp -r "$ROOT/ui/assets/live" "$W/live"                # слои живого лица Эвы (entities.js берёт их из live/)
python3 "$HERE/tools/personas_json.py" "$ROOT" > "$W/personas.js"
python3 -c 'import json,sys; print("window.RADIO_LIST = " + json.dumps(json.load(open(sys.argv[1], encoding="utf-8")), ensure_ascii=False) + ";")' \
    "$ROOT/data/radio.json" > "$W/radio.js"         # свой список радиостанций (тот же, что у компьютера)
python3 -c 'import json,sys; print("window.DEWIAR_GUIDE = " + json.dumps(json.load(open(sys.argv[1], encoding="utf-8")), ensure_ascii=False) + ";\nwindow.DEWIAR_APP_ASK = " + json.dumps(json.load(open(sys.argv[2], encoding="utf-8")), ensure_ascii=False) + ";")' \
    "$ROOT/data/guide.json" "$ROOT/data/app_ask.json" > "$W/guide.js"   # руководство — Лира отвечает «как…» по нему (app_help), как на компьютере; «вопрос о приложении» — те же шаблоны (1.1.94)
python3 -c 'import json,sys; print("window.DEWIAR_TRICKS = " + json.dumps(json.load(open(sys.argv[1], encoding="utf-8")), ensure_ascii=False) + ";")' \
    "$ROOT/data/tricks.json" > "$W/tricks.js"       # «Что я умею» — те же фразы, что в студии
python3 -c 'import json,sys; print("window.DEWIAR_NEWS = " + json.dumps(json.load(open(sys.argv[1], encoding="utf-8")), ensure_ascii=False) + ";")' \
    "$ROOT/data/whatsnew.json" > "$W/whatsnew.js"   # «Что нового» после обновления — тот же текст, что у компьютера
