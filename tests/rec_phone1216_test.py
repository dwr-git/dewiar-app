"""1.1.93 «Аудио» на телефоне (26-rec.js; RecService.java, AudioFile.java; общие ui/assets/recui.js и recbrief.js):
скрепка — «Записать звук» и «Аудиофайл»; запись — кольцо волны вокруг Лиры, время, «Пауза» / «Стоп», пока пишет — Лира не
слушает; «Стоп» — «Запись сохранена» и «Расшифровать и сделать выжимку»; расшифровка — сервер распознавания (transcribeFile),
выжимка — модель по data/recbrief.json (window.DEWIAR_BRIEF); лист «Запись»: суть, задачи, «В заметки» (папка «Записи»),
«Напомнить о задачах» (по сроку — напоминания), «Весь текст»; «Аудиофайл» — та же дорога. Сборка: файлы в APK."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


www = Path(tempfile.mkdtemp()) / "www"
shutil.copytree(ROOT / "android/assets/www", www)
for x in ("entities.js", "rich.js", "skins.js", "skins.css", "recui.js", "recbrief.js"):
    if (ROOT / "ui/assets" / x).exists():
        shutil.copy(ROOT / "ui/assets" / x, www / x)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
(www / "briefspec.js").write_text("window.DEWIAR_BRIEF = " + json.dumps(json.loads((ROOT / "data/recbrief.json").read_text(encoding="utf-8")), ensure_ascii=False) + ";", encoding="utf-8")
GOOD = {"title": "Планёрка по запуску", "summary": "Обсудили запуск, перенесли на март.", "points": ["Бюджет утверждён"], "decisions": ["Запуск — в марте"],
        "tasks": [{"what": "Подготовить смету", "who": "Олег", "when": "до пятницы"}, {"what": "Позвонить юристу", "who": "", "when": ""}]}
SETUP = """(good) => {
  window.calls = []; window.alarms = [];
  Object.assign(D, { recStart: () => (calls.push(["start"]), ""), recPause: (on) => calls.push(["pause", on]), recStop: () => calls.push(["stop"]),
    recCancel: () => calls.push(["cancel"]), recStatus: () => "{}", pickAudio: (id) => calls.push(["pick", id]),
    transcribeFile: (id, path, url, key, model) => calls.push(["tr", id, path, url]), fileInfo: () => "{}", fileChunk: () => "" });
  S.stt = Object.assign({}, S.stt, { engine: "server", url: "https://stt.example/v1", key: "k" }); saveS();
  window.llmStream = async (msgs) => { calls.push(["llm", msgs[0].content.slice(0, 40), msgs[1].content.length]); return { text: "```json\\n" + JSON.stringify(good) + "\\n```" }; };
  window.addAlarm = (title, at, kind) => { alarms.push([title, new Date(at).toISOString(), kind]); return { id: "a" + alarms.length, title }; };
  window.ev = (o) => N.ev(JSON.stringify(o));
}"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 390, "height": 844}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(1200)
    ok(pg.evaluate("!!window.DewiarRec && !!window.DewiarBrief && !!window.DEWIAR_BRIEF"), "общие recui.js, recbrief.js и описание выжимки загружены")
    pg.evaluate(SETUP, GOOD)
    pg.evaluate("() => { document.querySelector('#b-att').click(); }"); pg.wait_for_timeout(200)
    items = pg.evaluate("[...document.querySelectorAll('#att-menu button')].map(b => b.textContent.trim())")
    ok(items == ["Сфотографировать", "Фото или файл", "Аудиофайл", "Записать звук"], f"скрепка: {items}")
    pg.evaluate("() => document.querySelector('#att-menu [data-a=rec]').click()"); pg.wait_for_timeout(300)
    st = pg.evaluate("() => ({ rec: document.body.classList.contains('recording'), panel: !!document.querySelector('#recpanel .dwrec-p.on'), ring: !!document.querySelector('#orbwrap .dwrec-ring.on'), file: document.querySelector('#att-file').value })")
    ok(st["rec"] and st["panel"] and st["ring"] and pg.evaluate("calls[0][0]") == "start", f"«Записать звук» — запись, кольцо вокруг Лиры и плашка: {st}")
    pg.evaluate("() => { for (let i = 1; i <= 20; i++) ev({ type: 'rec', state: 'rec', sec: 3600 + i * 0.1, level: (i % 5) / 5 }); }"); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelector('.dwrec-t').textContent") == "1:00:02", "время записи — крупно, с часами")
    pg.evaluate("() => document.querySelector('.dwrec-pz').click()")
    ok(pg.evaluate("calls.some(c => c[0] === 'pause' && c[1] === true)"), "«Пауза» — в службу записи")
    pg.evaluate("() => listen()"); pg.wait_for_timeout(150)
    ok("Идёт запись" in pg.evaluate("document.querySelector('#bot').textContent"), "пока пишет — Лира не слушает и говорит почему")
    pg.evaluate("() => document.querySelector('.dwrec-st').click()")
    pg.evaluate("() => ev({ type: 'rec', state: 'idle', done: { path: '/data/rec/Запись 16.12 15-40.aac', name: 'Запись 16.12 15-40.aac', sec: 754, size: 3100000 } })"); pg.wait_for_timeout(200)
    st = pg.evaluate("() => ({ done: !!document.querySelector('#recpanel .dwrec-p.done'), info: document.querySelector('.dwrec-info').textContent, go: document.querySelector('.dwrec-go').offsetParent !== null })")
    ok(st["done"] and st["go"] and "12:34" in st["info"] and "3,0 МБ" in st["info"], f"«Стоп» — «Запись сохранена» и кнопка выжимки: {st['info']}")
    pg.evaluate("() => document.querySelector('.dwrec-go').click()"); pg.wait_for_timeout(300)
    tr = pg.evaluate("calls.find(c => c[0] === 'tr')")
    ok(tr and tr[2].endswith("Запись 16.12 15-40.aac") and tr[3].endswith("/audio/transcriptions"), f"«Расшифровать и сделать выжимку» — запись на сервер распознавания: {tr}")
    ok(pg.evaluate("document.querySelector('#sh-rec').classList.contains('on') && /Расшифровываю/.test(document.querySelector('#rec-body').textContent)"), "лист «Запись»: «Расшифровываю…»")
    ok(not pg.evaluate("document.body.classList.contains('recording')"), "после записи — обычный экран")
    pg.evaluate("(id) => ev({ type: 'audio_progress', id, part: 1, sec: 300 })", tr[1]); pg.wait_for_timeout(100)
    ok("40 %" in pg.evaluate("document.querySelector('#rec-body').textContent"), "ход расшифровки — в процентах от длины записи")
    pg.evaluate("(id) => ev({ type: 'audio_text', id, text: '[0:00] Начинаем планёрку.\\n[4:50] Смету готовит Олег до пятницы.', sec: 754, name: 'x' })", tr[1])
    pg.wait_for_timeout(500)
    body = pg.evaluate("document.querySelector('#rec-body').textContent")
    llm = pg.evaluate("calls.filter(c => c[0] === 'llm')")
    ok("Планёрка по запуску" in body and "Подготовить смету" in body and "до пятницы" in body and len(llm) == 1 and "JSON" not in body,
       f"выжимка — тем же описанием, что у компьютера (один запрос на короткую): {len(llm)}")
    ok(pg.evaluate("JSON.parse(fileGet('recs.json'))[0].brief.title") == "Планёрка по запуску", "запись и выжимка сохранены (recs.json)")
    pg.evaluate("() => document.querySelector('#sh-rec [data-act=note]').click()"); pg.wait_for_timeout(200)
    n = pg.evaluate("notes().filter(x => x.folder === 'Записи')")
    ok(len(n) == 1 and n[0]["title"] == "Запись: Планёрка по запуску" and "- [ ] Подготовить смету — Олег, до пятницы" in n[0]["text"] and "## Полный текст" in n[0]["text"],
       f"«В заметки» — заметка в папке «Записи»: {n[0]['title'] if n else None}")
    ok("В заметках" in pg.evaluate("document.querySelector('#rec-body').textContent"), "кнопка стала «✓ В заметках — открыть»")
    pg.evaluate("() => document.querySelector('#sh-rec [data-act=note]') || null")
    pg.evaluate("() => document.querySelector('#sh-rec [data-act=remind]').click()"); pg.wait_for_timeout(200)
    al = pg.evaluate("alarms")
    ok(len(al) == 1 and al[0][0] == "Подготовить смету — Олег" and al[0][2] == "reminder", f"«Напомнить о задачах» — задаче со сроком: {al}")
    ok("Без понятного срока: 1" in pg.evaluate("document.querySelector('#rec-body').textContent"), "задача без срока — сказано, что она в заметке")
    pg.evaluate("() => document.querySelector('#sh-rec [data-act=text]').click()"); pg.wait_for_timeout(100)
    ok("Смету готовит Олег" in pg.evaluate("(document.querySelector('#sh-rec .rec-full') || {}).textContent || ''"), "«Весь текст» — расшифровка с метками")
    # аудиофайл
    pg.evaluate("() => { closeSheets(); document.querySelector('#b-att').click(); document.querySelector('#att-menu [data-a=audio]').click(); }"); pg.wait_for_timeout(200)
    pk = pg.evaluate("calls.find(c => c[0] === 'pick')")
    ok(pk and pk[1], "«Аудиофайл» — выбор системы")
    pg.evaluate("(id) => ev({ type: 'audio_picked', id, path: '/data/rec/Голосовое.ogg', name: 'Голосовое.ogg', size: 120000 })", pk[1]); pg.wait_for_timeout(300)
    ok(pg.evaluate("calls.filter(c => c[0] === 'tr').length") == 2 and pg.evaluate("document.querySelector('#sh-rec').classList.contains('on')"), "выбранный файл — та же дорога: расшифровка и лист «Запись»")
    ok("Планёрка по запуску" in pg.evaluate("document.querySelector('#rec-body').textContent"), "в листе — «Другие записи»")
    # ревью 1.1.93: Android пересоздал экран посреди записи — законченная запись не теряется, а ложится в список
    st = pg.evaluate("""() => { const done = { path: '/data/rec/Запись 2.aac', name: 'Запись 2.aac', sec: 61, size: 9000 };
      D.recStatus = () => JSON.stringify({ active: false, done }); const n0 = recJobs().length;
      recCatchUp(); recCatchUp(); const js = recJobs().filter(j => j.path === done.path);
      return { added: recJobs().length - n0, state: js[0] && js[0].state, n: js.length }; }""")
    ok(st["added"] == 1 and st["state"] == "new" and st["n"] == 1, f"запись, законченная без экрана, — в списке один раз: {st}")
    st = pg.evaluate("""() => { fileSave('recs.json', JSON.stringify([{ id: 'r1', name: 'x', path: '/data/rec/x.aac', state: 'done', text: 't', bstate: 'run' },
      { id: 'r2', name: 'y', path: '/data/rec/y.aac', state: 'run' }])); RCX.jobs = null; const j = recJobs();
      return [j[0].bstate, j[1].state, /Ещё раз/.test(j[0].berr)]; }""")
    ok(st == ["err", "err", True], f"приложение закрыли посреди работы — «прервалась», с «Ещё раз»: {st}")
    st = pg.evaluate("""() => { const del = []; D.recDelete = (p) => (del.push(p), true); RCX.jobs = [];
      for (let i = 0; i < 62; i++) RCX.jobs.push({ id: 'q' + i, name: 'q' + i, path: '/data/rec/q' + i + '.aac', state: 'new' });
      recSave(); return { del, n: recJobs().length }; }""")
    ok(st["n"] == 60 and st["del"] == ["/data/rec/q0.aac", "/data/rec/q1.aac"], f"старше 60 записей — и файлы с телефона убраны: {st}")
    pg.evaluate("() => { RCX.jobs = []; recSave(); }")
    # нет распознавания на сервере — понятно, что сделать
    pg.evaluate("() => { S.stt.engine = 'system'; window.cloudEars = () => null; recBrief({ path: '/data/rec/a.aac', name: 'a.aac', sec: 5 }); }"); pg.wait_for_timeout(200)
    ok("распознавание на сервере" in pg.evaluate("document.querySelector('#rec-body').textContent"), "без распознавания на сервере — что включить")
    ok(not errs, f"без ошибок на странице: {errs}")
    b.close()
# сборка: служба в манифесте, файлы в сборке телефона
man = (ROOT / "android/AndroidManifest.xml").read_text(encoding="utf-8")
ok('android:name=".RecService"' in man and 'foregroundServiceType="microphone"' in man and "FOREGROUND_SERVICE_MICROPHONE" in man, "манифест: служба записи с микрофоном")
asm = (ROOT / "android/tools/www_assemble.sh").read_text(encoding="utf-8")
ok("recui.js" in asm and "briefspec.js" in asm, "сборка телефона берёт recui.js, recbrief.js и описание выжимки")
idx = (ROOT / "android/assets/www/index.html").read_text(encoding="utf-8")
ok(idx.index('src="recui.js"') < idx.index('src="app.js"') and idx.index('src="briefspec.js"') < idx.index('src="app.js"'), "скрипты — раньше app.js")
java = (ROOT / "android/src/pro/dewiar/app/Bridge.java").read_text(encoding="utf-8")
ok("getCanonicalFile" in java and "recFile(path)" in java, "мост читает и удаляет только свои записи (files/rec)")
rs = (ROOT / "android/src/pro/dewiar/app/RecService.java").read_text(encoding="utf-8")
ok("MainActivity.live.get()" in rs and "lastDone" in rs and "ACT_START.equals(action)) Context.class" in rs,
   "служба шлёт события в живой экран, помнит последнюю запись, «на переднем плане» — только для начала записи")
ma = (ROOT / "android/src/pro/dewiar/app/MainActivity.java").read_text(encoding="utf-8")
ok("if (f != null) f.delete();" in ma, "не прочиталась копия выбранного файла — недописанное удалено")
print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
