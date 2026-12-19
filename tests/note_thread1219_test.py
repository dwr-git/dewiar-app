"""№1522–1523 (18.12, телефон, @Domiteli): «Просто сохрани и свяжи как маркер» — записала; через три минуты «Ты link с
заметкой сделала или нет?????», «В итоге что??», «Где результат?» — программа ШЕСТЬ раз подряд отказала («Записывать не нужно:
пользователь не просил сохранять» — судила по одной последней фразе), модель трижды сказала «делаю». Слой (компьютер и
телефон): 1) просьба записать — по нити: переспрос о сделанном продолжает просьбу из трёх прошлых фраз за 20 минут
(acts_base.note_asked ↔ noteAsked); 2) тот же отказ по кругу — второй раз прямо «не вызывай, скажи честно», третий — действие
из хода убрано. Класс переспросов: «сделала или нет?», «в итоге что?», «где результат?», «ну что?», «link», «связала?»;
без недавней просьбы — по-прежнему не пишем."""


import os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def free():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


LLM = free()
tmp = Path(tempfile.mkdtemp())
www = tmp / "www"
shutil.copytree(ROOT / "android/assets/www", www)
shutil.copy(ROOT / "ui/assets/entities.js", www / "entities.js")
for f in ("i18n.data.js", "i18n.tx.js", "i18n.js"):
    shutil.copy(ROOT / "ui/assets" / f, www / f)
shutil.copytree(ROOT / "ui/assets/live", www / "live", dirs_exist_ok=True)
(www / "personas.js").write_text(subprocess.run([sys.executable, str(ROOT / "android/tools/personas_json.py"), str(ROOT)],
                                                capture_output=True, text=True, check=True).stdout, encoding="utf-8")
mock = subprocess.Popen([sys.executable, str(TESTS / "mock_llm.py"), str(LLM)])
time.sleep(1)


def proxy(route):
    req = route.request
    if req.method == "OPTIONS":
        return route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"})
    try:
        r = urllib.request.urlopen(urllib.request.Request(req.url, data=req.post_data_buffer, method=req.method,
                                                          headers={"Content-Type": "application/json"}), timeout=20)
        body, status, ctype = r.read(), r.status, r.headers.get("Content-Type", "application/json")
    except urllib.error.HTTPError as e:
        body, status, ctype = e.read(), e.code, "application/json"
    route.fulfill(status=status, body=body, headers={"Access-Control-Allow-Origin": "*", "Content-Type": ctype})



sys.path.insert(0, str(ROOT / "core"))
from acts_base import note_asked  # noqa: E402
prev = ["Наблюдение: Астро ФОН Луна в Овне", "Просто сохрани и свяжи как маркер", "Лира ты чего??? Это Астро ФОН прежде всего"]
for a in ("Ты 🔗 link с заметкой сделала или нет?????", "В итоге что ??", "Где результат сделанного?", "ну что, связала?", "так что, сделала?"):
    ok(note_asked(a, prev), f"компьютер: «{a}» после «сохрани и свяжи» — продолжение просьбы записать")
for a in ("В итоге что ??", "ну что?"):
    ok(not note_asked(a, ["Расскажи сказку про кота", "А дальше?"]), f"компьютер: «{a}» без недавней просьбы записать — не запись")
ok(not note_asked("Напиши четверостишие про осень", prev[:1]), "стихи без просьбы записать — по-прежнему в чат")
# ревью 1.2.2: переспрос о другом деле и обычная речь — не продолжение записи
for a in ("Сделала напоминание?", "В итоге будильник поставила?", "Свяжись с Олегом", "Ну что, как дела?", "Так что там с погодой?",
          "Это связано с Луной?", "Готово, я дома"):
    ok(not note_asked(a, prev), f"компьютер: «{a}» — не переспрос о записи")
for a in ("Ты почти всё сделала?", "А стратегию в итоге сделала?"):
    ok(note_asked(a, prev), f"компьютер: «{a}» — переспрос о записи («почти», «стратегия» — не почта и не траты)")
ok(not note_asked("Сделала встречу в календаре?", prev), "компьютер: «сделала встречу в календаре?» — другое дело")
from engine_base import REFUSE_RX  # noqa: E402
ok(REFUSE_RX.match("Не записано: пользователь не просил") and not REFUSE_RX.match("Не отправлено повторно: письмо уже ушло"),
   "отказ — по началу ответа, «…повторно» (уже сделано) — не отказ")
# 20 минут — от самой просьбы: болтовня после неё не продлевает
import types  # noqa: E402
from engine_tools import ToolsMixin  # noqa: E402
fake = types.SimpleNamespace(last_turn_time=time.monotonic(), history=[
    {"role": "user", "content": "Просто сохрани и свяжи как маркер", "t": time.time() - 3600}, {"role": "assistant", "content": "Записала."},
    {"role": "user", "content": "Как погода?", "t": time.time() - 60}, {"role": "assistant", "content": "Солнечно."}])
ok(not ToolsMixin._note_asked(fake, "В итоге что ??"), "компьютер: просьба час назад, потом болтовня — переспрос уже не о ней")
fake.history[0]["t"] = time.time() - 300
ok(ToolsMixin._note_asked(fake, "В итоге что ??"), "компьютер: просьба 5 минут назад — переспрос о ней")
eng_src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("REFUSE_RX.match(r_raw)" in eng_src and "turn.refused[nm_] >= 3" in eng_src, "компьютер: третий тот же отказ — действие из хода убрано")
blk = eng_src[eng_src.index("turn.refused[nm_] >= 3"):][:700]
ok("specs = []" in blk and "c_run is c" in blk and "{c.get('name')}" in eng_src,
   "компьютер: крупное («Заметки» op=save) — третий отказ заканчивает действия хода, в приписке — имя, которое видит модель")
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 393, "height": 820}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(f"http://127.0.0.1:{LLM}/**", proxy)
        pg.route("https://**", lambda r: r.abort())
        pg.goto((www / "index.html").as_uri()); pg.wait_for_timeout(900)
        ev = lambda js, *a: pg.evaluate(js, *a)
        r = ev("""() => { history.length = 0;
            history.push({ role: "user", content: "Просто сохрани и свяжи как маркер" }, { role: "assistant", content: "Записала.", t: Date.now() - 120000 });
            return ["Ты 🔗 link с заметкой сделала или нет?????", "В итоге что ??", "Где результат сделанного. Что я отправил как запрос тебе????"].map(noteAsked); }""")
        ok(r == [True, True, True], f"телефон: переспросы после «сохрани и свяжи» — продолжение просьбы: {r}")
        r = ev("""() => { history.length = 0;
            history.push({ role: "user", content: "Просто сохрани и свяжи как маркер" }, { role: "assistant", content: "Записала.", t: Date.now() - 3600000 });
            return noteAsked("В итоге что ??"); }""")
        ok(r is False, "телефон: час спустя — уже не продолжение")
        r = ev("""() => { history.length = 0;
            history.push({ role: "user", content: "Просто сохрани и свяжи как маркер", t: Date.now() - 3600000 }, { role: "assistant", content: "Записала.", t: Date.now() - 3590000 },
              { role: "user", content: "Как погода?", t: Date.now() - 60000 }, { role: "assistant", content: "Солнечно.", t: Date.now() - 50000 });
            return [noteAsked("В итоге что ??"), noteAsked("Сделала напоминание?"), noteAsked("Свяжись с Олегом"), REFUSE_RX.test("Не отправлено повторно"),
              FOLLOW_OTHER_PH.test("Ты почти всё сделала?"), FOLLOW_OTHER_PH.test("А стратегию в итоге сделала?"), FOLLOW_OTHER_PH.test("Сделала встречу в календаре?")]; }""")
        ok(r == [False, False, False, False, False, False, True], f"телефон: просьба час назад + болтовня, другое дело, «свяжись», «…повторно» — не запись и не отказ: {r}")
        # весь ход: модель шесть раз зовёт save_note на «В итоге что?» без просьбы — отказ, второй — прямо, третий — без действий
        ev(f"""() => {{ Object.assign(S.llm, {{ kind: "openai", base_url: "http://127.0.0.1:{LLM}/v1", model: "chat", name: "тест" }}); saveS(); }}""")
        ev("""() => { history.length = 0; window.__rounds = []; window.__res = [];
            window.llmStream = async (msgs, tools, onText) => {
              const sys = String((msgs[0] || {}).content || '');
              if (sys.startsWith('Проверка честности')) return { text: '{"unbacked": []}', calls: [] };
              __rounds.push((tools || []).map(t => t.function ? t.function.name : t.name));
              const last = msgs[msgs.length - 1]; if (last && last.role === 'tool') __res.push(String(last.content));
              if ((tools || []).length && __rounds.length < 8) return { text: '', calls: [{ id: 'c' + __rounds.length, name: 'save_note', args: JSON.stringify({ title: 'Маркер ' + __rounds.length, text: 'Луна в Овне' }) }] };
              const t = 'Не записала: ты не просил сохранять — скажи, что записать.'; if (onText) onText(t); return { text: t, calls: [] }; };
            window.say = () => {}; }""")
        ev("(t) => ask(t)", "Расскажи, что такое Луна в Овне?")
        for _ in range(60):
            pg.wait_for_timeout(250)
            if not ev("busy"):
                break
        rounds, res = ev("__rounds"), ev("__res")
        ok(len(rounds) <= 5 and any("save_note" not in x for x in rounds[-1:]), f"телефон: тот же отказ по кругу — третий раз без действий (кругов {len(rounds)})")
        ok(any("2-й такой отказ" in x for x in res), "телефон: второй отказ — «больше не вызывай, скажи честно»")
        ok(not errs, f"без ошибок страницы: {errs[:2]}")
        b.close()
finally:
    mock.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print("\nИТОГ:", "все проверки пройдены" if not fails else f"провалов: {len(fails)}")
sys.exit(1 if fails else 0)
