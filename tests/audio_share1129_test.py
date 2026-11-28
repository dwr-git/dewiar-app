"""1.0.94 (человек 28.11, снимки экрана: «записываю разговоры, потом расшифровываю — чтобы ничего не забыть; файлом записи с
телефона в Dewiar не поделиться, с компьютера можно»). Запись из «Поделиться» (audio/*) — AudioFile.java: декодер телефона,
16 кГц моно, куски по ~4,8 мин с разрезом в тишине, каждый — на сервер распознавания (тот же, что слушает голос). Страница:
расшифровка — заметкой в папку «Разговоры» и вложением в поле ввода с готовой просьбой «Кратко… дела — запиши». Нет
распознавания на сервере — честно, куда нажать."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


man = (ROOT / "android/AndroidManifest.xml").read_text(encoding="utf-8")
act = (ROOT / "android/src/pro/dewiar/app/MainActivity.java").read_text(encoding="utf-8")
br = (ROOT / "android/src/pro/dewiar/app/Bridge.java").read_text(encoding="utf-8")
af = (ROOT / "android/src/pro/dewiar/app/AudioFile.java").read_text(encoding="utf-8")
ok('android:mimeType="audio/*"' in man, "Dewiar — в «Поделиться» для аудио")
ok('startsWith("audio/")' in act and 'put("action", "audio")' in act and "sharedAudio = st" in act, "запись из «Поделиться» — в расшифровку")
ok("public void transcribeShared(" in br and "AudioFile.transcribe(a, u, url, key, model, id)" in br, "мост: transcribeShared")
ok("MediaExtractor" in af and "MediaCodec" in af and "Net.postMultipart(" in af and '"audio/wav"' in af and "quiet(buf, PART, n)" in af,
   "AudioFile: декодер телефона, WAV-куски с разрезом в тишине, на сервер распознавания")
ok(not __import__("re").search(r"\)\s*->\s*\{|\(\)\s*->", af), "без лямбд (сборка Android — javac без MethodHandles)")

tmp = Path(tempfile.mkdtemp()); www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "speechnorm.js", "skins.css", "skins.js"):
    shutil.copy(ROOT / "ui/assets" / x, www / x)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 852}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1200)
    pg.evaluate("() => { document.querySelectorAll('.sheet.on').forEach(s => s.classList.remove('on')); }")
    # нет распознавания на сервере — честно, куда нажать
    pg.evaluate("() => { S.stt.engine = ''; S.llm.cloud = false; S.account = null; window.__calls = []; D.transcribeShared = (...a) => window.__calls.push(a); handleIntent({ action: 'audio', name: 'Саша сб 11.41.m4a' }); }")
    pg.wait_for_timeout(200)
    bot = pg.inner_text("#bot")
    ok("распознавание на сервере" in bot and pg.evaluate("window.__calls.length") == 0, f"нет сервера распознавания — честно, куда нажать: {bot[:90]!r}")
    # свой сервер распознавания — расшифровка, заметка, вложение
    pg.evaluate("() => { S.stt.engine = 'server'; S.stt.url = 'https://stt.example/v1'; S.stt.key = 'k'; handleIntent({ action: 'audio', name: 'Саша сб 11.41.m4a' }); }")
    pg.wait_for_timeout(200)
    call = pg.evaluate("window.__calls[0]")
    ok(call and call[1] == "https://stt.example/v1/audio/transcriptions" and call[2] == "k" and "Расшифровываю" in pg.inner_text("#bot"),
       f"телефон отдаёт запись серверу распознавания: {call}")
    jid = call[0]
    pg.evaluate(f"() => N.ev({{type: 'audio_progress', id: '{jid}', part: 1, sec: 290}})")
    ok("4.8 мин" in pg.inner_text("#bot") or "4,8 мин" in pg.inner_text("#bot"), f"ход расшифровки виден: {pg.inner_text('#bot')!r}")
    pg.evaluate(f"() => N.ev({{type: 'audio_text', id: '{jid}', text: 'Договорились: в субботу в 11 привезти фурнитуру, счёт до пятницы.', sec: 345, name: 'Саша сб 11.41.m4a'}})")
    pg.wait_for_timeout(300)
    r = pg.evaluate("() => ({ note: notes().find(n => n.folder === 'Разговоры'), att: attached.map(a => [a.kind, a.name, a.text]), typed: document.querySelector('#typed').value, bot: document.querySelector('#bot').innerText })")
    ok(r["note"] and r["note"]["title"] == "Разговор: Саша сб 11.41" and "фурнитуру" in r["note"]["text"], f"расшифровка — заметкой в «Разговоры»: {r['note']}")
    ok(r["att"] and r["att"][-1][0] == "text" and "фурнитуру" in r["att"][-1][2] and "Кратко" in r["typed"] and "6 мин" in r["bot"],
       f"и вложением в поле ввода с просьбой «Кратко…»: {r['att'][-1][:2]}, {r['typed'][:40]!r}, {r['bot'][:60]!r}")
    pg.evaluate(f"() => {{ handleIntent({{ action: 'audio', name: 'x.mp3' }}); const id = window.__calls[1][0]; N.ev({{type: 'audio_error', id, error: 'сервер распознавания ответил 402: Талеры закончились'}}); }}")
    ok("Не получилось расшифровать запись: сервер распознавания ответил 402" in pg.inner_text("#bot"), "ошибка — словами сервера")
    ok(not errs, f"без ошибок на странице: {errs[:2]}")
    b.close()
print("ИТОГ:", "все проверки пройдены" if not fails else f"не пройдено {len(fails)}")
sys.exit(1 if fails else 0)
