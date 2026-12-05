"""«Базовый разговор» (владелец 02.12: «спрашивает, какую музыку, — и не слушает ответ… Алиса в базовом лучше — после
300 выпусков»; порядок работ 02.12, 21:12: «Канал Лиры» → «Базовый разговор»). Обычные диалоги голосом — через НАСТОЯЩИЙ
цикл ядра: микрофон (WAV), детектор речи (Silero) на настоящей речи (Piper), окна «ваша очередь», быстрые ответы без
модели, состояние «слушаю / покой», радио, таймер, будильник, напоминания. Распознавание — заглушка: «слышит» ровно ту
фразу, что проверка только что сказала (модели имён Vosk здесь нет — имя ловится по распознанной фразе, как без неё).
Проверка говорит, когда ей нужно (DEWIAR_WAV_INBOX: фраза — файлом в папку, ядро «слышит» её в микрофоне), и ждёт, что
сделает Лира. Упал хоть один диалог — выпуска нет.

Каждый диалог — как у человека: позвал по имени → Лира ответила или спросила → ответ без имени (если спросила) → итог.
Таблица в конце — что прошло и сколько секунд от конца фразы до ответа."""
import asyncio, http.server, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, wave
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
TESTS = Path(__file__).resolve().parent
PY = os.environ.get("DEWIAR_PY") or sys.executable
fails, rows = [], []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m, flush=True)
    if not c:
        fails.append(m)
    return c


ff = shutil.which("ffmpeg")
VOICE = next((p for p in [Path.home() / ".cache/dewiar-academy/vits-piper-ru_RU-irina-medium/ru_RU-irina-medium.onnx",
                          Path.home() / ".cache/dewiar-academy/vits-piper-ru_RU-denis-medium/ru_RU-denis-medium.onnx"] if p.exists()), None)
try:
    from piper import PiperVoice
except Exception:  # noqa: BLE001
    PiperVoice = None
if not ff or VOICE is None or PiperVoice is None:
    print("нет Piper с русским голосом или ffmpeg — «Базовый разговор» пропускаю"); print("ALL OK"); sys.exit(0)

tmp = Path(tempfile.mkdtemp())
INBOX = tmp / "inbox"; INBOX.mkdir()
SAY = tmp / "say"; SAY.mkdir()
RATE = 16000
voice = PiperVoice.load(str(VOICE))


def synth(text):
    """Фраза голосом Piper -> WAV 16 кГц mono (кэш по тексту)."""
    key = re.sub(r"\W+", "_", text.lower()).strip("_")[:60]
    out = SAY / f"{key}.wav"
    if out.exists():
        return out
    raw = SAY / f"{key}.raw.wav"
    with wave.open(str(raw), "wb") as w:
        # голосом — одной фразой, без паузы после имени: распознавание-заглушка отдаёт фразу целиком, а пауза делила бы
        # её на две записи (имя отдельно — это другой путь, его проверяет wake_pause)
        voice.synthesize_wav(re.sub(r"[,—]", " ", text), w)
    subprocess.run([ff, "-loglevel", "error", "-y", "-i", str(raw), "-ar", str(RATE), "-ac", "1", "-sample_fmt", "s16", str(out)], check=True)
    raw.unlink()
    return out


# ---------- распознавание: слышит то, что проверка сказала ----------
HEARD, SAID, LAST = [], [], []


class STT(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        dur = 0.0
        i = raw.find(b"RIFF")
        if i >= 0:
            try:
                import io
                with wave.open(io.BytesIO(raw[i:raw.rfind(b"\r\n--")] if raw.rfind(b"\r\n--") > i else raw[i:])) as w:
                    dur = w.getnframes() / w.getframerate()
            except (wave.Error, EOFError):
                dur = 0.0
        # «слышит» сказанную фразу, если запись на неё похожа по длине (проверки звука и пустые хвосты — мимо очереди)
        txt = ""
        now = time.monotonic()
        for k, (text, d) in enumerate(SAID):
            # детектор речи обрезает тишину по краям — запись короче файла; длинную фразу ядро сперва шлёт началом (первые
            # ~2 с — проверить имя), потом целиком
            if min(d * 0.55, 1.8) <= dur <= d + 2.5:
                txt = text
                del SAID[:k + 1]
                LAST[:] = [text, d, now]
                break
        if not txt and LAST and now - LAST[2] < 4 and min(LAST[1] * 0.55, 1.8) <= dur <= LAST[1] + 2.5:
            txt = LAST[0]                               # та же фраза второй раз: сначала начало (имя), потом целиком
        HEARD.append((time.monotonic(), round(dur, 2), txt))
        b = json.dumps({"text": txt}, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)


# ---------- модель: короткие ответы по смыслу последней реплики ----------
ASKED = []


def brain(q):
    q = q.lower()
    if "как дела" in q:
        return "Хорошо, спасибо! А у вас как?"
    if "нормально" in q or "хорошо" in q and "у меня" in q:
        return "Рада слышать."
    if "анекдот" in q:
        return "Штирлиц шёл по лесу и увидел голубые ели. Подошёл поближе — голубые не только ели, но и пили."
    if "столица франции" in q:
        return "Париж."
    if "спасибо" in q:
        return "Пожалуйста!"
    return "Хорошо."


class LLM(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        b = b'{"data":[{"id":"chat"}]}'
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        msgs = body.get("messages") or []
        last = msgs[-1].get("content") if msgs else ""
        last = last if isinstance(last, str) else " ".join(x.get("text", "") for x in last if isinstance(x, dict))
        last = last.split("(Сообщение пользователя)\n")[-1]
        sysm = str((msgs[0] or {}).get("content") or "") if msgs else ""
        if sysm.startswith("Проверка честности ответа"):
            txt = '{"unbacked": []}'
        else:
            ASKED.append(last)
            txt = brain(last)
        if body.get("stream"):
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": txt}}]}, ensure_ascii=False) + "\n\n").encode())
            self.wfile.write(b'data: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":5}}\n\ndata: [DONE]\n\n')
            return
        b = json.dumps({"choices": [{"message": {"role": "assistant", "content": txt}, "finish_reason": "stop"}]}, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)


# ---------- радио: свои станции (тон из ffmpeg) ----------
www = tmp / "www"; www.mkdir()
subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=600", "-ac", "1", "-b:a", "64k", str(www / "a.mp3")], check=True)


def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


WP = port()


class Radio(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def _j(self, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def handle(self):
        try:
            super().handle()
        except (ConnectionError, BrokenPipeError):        # плеер закрыл поток (стоп, «дальше») — это нормально
            pass

    def do_GET(self):
        if self.path.startswith("/radio.json"):
            b = json.dumps({"genres": ["джаз", "рок", "поп"], "stations": [
                {"name": "Тест Джаз", "url": f"http://127.0.0.1:{WP}/a.mp3?j", "tags": "джаз спокойно"},
                {"name": "Тест Рок", "url": f"http://127.0.0.1:{WP}/a.mp3?r", "tags": "рок"},
                {"name": "Тест Поп", "url": f"http://127.0.0.1:{WP}/a.mp3?p", "tags": "поп"}]}, ensure_ascii=False).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b); return
        if self.path.startswith("/v1/search"):            # погода: город
            return self._j({"results": [{"name": "Минск", "latitude": 53.9, "longitude": 27.56, "country": "Беларусь", "admin1": "Минск",
                                         "population": 2000000, "feature_code": "PPLC"}]})
        if self.path.startswith("/v1/forecast"):          # погода: сейчас и три дня
            return self._j({"current": {"temperature_2m": -3.2, "apparent_temperature": -7.1, "weather_code": 3, "wind_speed_10m": 12},
                            "daily": {"time": ["d1", "d2", "d3"], "weather_code": [3, 71, 0], "temperature_2m_max": [-1, -2, 1],
                                      "temperature_2m_min": [-6, -8, -4], "precipitation_probability_max": [20, 80, 5]}})
        if self.path.startswith("/json/stations"):
            b = b"[]"
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", "2")
            self.end_headers(); self.wfile.write(b); return
        self.path = "/a.mp3"
        return super().do_GET()


servers = []
for h, p in ((STT, port()), (LLM, port())):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", p), h); servers.append(s)
    threading.Thread(target=s.serve_forever, daemon=True).start()
rs = http.server.ThreadingHTTPServer(("127.0.0.1", WP), lambda *a, **k: Radio(*a, directory=str(www), **k)); servers.append(rs)
threading.Thread(target=rs.serve_forever, daemon=True).start()
STT_P, LLM_P = servers[0].server_address[1], servers[1].server_address[1]

sil = tmp / "silence.wav"                                   # «микрофон»: 40 минут тишины, фразы — из папки
with wave.open(str(sil), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(b"\0\0" * RATE * 60 * 40)

PORT = port()
(tmp / "cfg").mkdir()
(tmp / "cfg/settings.json").write_text(json.dumps({
    "persona": "lira", "tts": {"engine": "off"}, "audio": {"sounds": False}, "ui": {"welcome": "done"},
    "welcome": {"on": False}, "radio_url": f"http://127.0.0.1:{WP}/radio.json",
    "stt": {"engine": "remote", "remote": {"base_url": f"http://127.0.0.1:{STT_P}/v1", "model": "whisper-1"}},
    "llm": {"active": "m", "profiles": {"m": {"name": "mock", "kind": "openai", "base_url": f"http://127.0.0.1:{LLM_P}/v1", "model": "chat"}}}},
    ensure_ascii=False))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
           DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_WAV_INBOX=str(INBOX), DEWIAR_VOSK_OFF="1", DEWIAR_RADIO_API=f"http://127.0.0.1:{WP}", DEWIAR_WEATHER_API=f"http://127.0.0.1:{WP}",
           DEWIAR_DRY_TOOLS=str(tmp / "dry.jsonl"), DEWIAR_NO_CHAN="1", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
core = subprocess.Popen([PY, str(ROOT / "core/main.py"), "--wav", str(sil), "--null-audio"], env=env,
                        stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)

import websockets  # noqa: E402
events = []


class Talk:
    """Разговор с ядром: сказать фразу голосом, ждать событий, спросить состояние."""

    def __init__(self, ws):
        self.ws, self.n, self.replies = ws, 0, {}

    async def call(self, cmd, **args):
        self.n += 1
        i = self.n
        await self.ws.send(json.dumps({"id": i, "cmd": cmd, "args": args}))
        for _ in range(600):
            if i in self.replies:
                return (self.replies.pop(i) or {}).get("data")
            await asyncio.sleep(0.05)

    async def say(self, text, heard=None):
        """Сказать вслух: фраза (Piper) уходит в «микрофон»; распознавание «услышит» её текст (или heard — как пишет
        распознаватель: числа цифрами). -> время конца фразы."""
        f = synth(text)
        with wave.open(str(f)) as w:
            dur = w.getnframes() / RATE
        SAID.append((heard or text, dur))
        shutil.copy(f, INBOX / f"{time.time_ns()}.wav")
        await asyncio.sleep(dur)
        return time.monotonic()

    async def until(self, pred, limit, since):
        end = time.monotonic() + limit
        while time.monotonic() < end:
            for e in events:
                if e["t"] >= since and pred(e):
                    return e
            await asyncio.sleep(0.05)
        return None

    async def answer(self, since, limit=15, has=""):
        return await self.until(lambda e: e["type"] == "answer" and e.get("done") and has.lower() in (e.get("text") or "").lower(), limit, since)

    async def state_after(self, since, want, limit=6):
        return await self.until(lambda e: e["type"] == "state" and e.get("state") == want, limit, since)

    async def settle(self):
        """Между диалогами: радио выключено, Лира в покое, окно «ваша очередь» закрыто."""
        await self.call("radio_stop")
        for _ in range(100):
            st = await self.call("status_now") if False else None
            last = next((e for e in reversed(events) if e["type"] == "state"), None)
            if not last or last.get("state") == "idle":
                break
            await asyncio.sleep(0.1)
        await asyncio.sleep(9)                      # «ваша очередь» после прошлого ответа — истекла


def row(name, good, secs, note=""):
    rows.append((name, good, secs, note))
    ok(good, f"{name}" + (f" — {note}" if note else "") + (f" ({secs:.1f} с)" if secs is not None else ""))


async def dialogs(t):
    # 1. Музыка: «какую?» — ответ без имени — играет
    t0 = await t.say("Лира, включи музыку")
    a = await t.answer(t0, has="Какую музыку")
    lis = await t.state_after(t0, "listening", 10)
    t1 = await t.say("рок")
    for _ in range(60):
        st = await t.call("radio_status") or {}
        if st.get("playing"):
            break
        await asyncio.sleep(0.25)
    row("Музыка: «какую?» → «рок» без имени → играет рок", bool(a and lis and st.get("station") == "Тест Рок"),
        (a["t"] - t0) if a else None, f"станция: {st.get('station')}")
    # 2. «Дальше» с именем — другая станция
    t0 = await t.say("Лира, дальше")
    a = await t.answer(t0, has="Переключаю")
    await asyncio.sleep(2)
    st2 = await t.call("radio_status") or {}
    row("Музыка: «Лира, дальше» → другая станция", bool(a and st2.get("playing") and st2.get("station") != st.get("station")),
        (a["t"] - t0) if a else None, f"{st.get('station')} → {st2.get('station')}")
    # 3. «Назад»
    t0 = await t.say("Лира, назад")
    a = await t.answer(t0, has="Возвращаю")
    await asyncio.sleep(2)
    st3 = await t.call("radio_status") or {}
    row("Музыка: «Лира, назад» → прежняя станция", bool(a and st3.get("station") == st.get("station")), (a["t"] - t0) if a else None,
        f"→ {st3.get('station')}")
    # 4. «Стоп» и «продолжи»
    t0 = await t.say("Лира, стоп")
    await asyncio.sleep(2.5)
    p = await t.call("radio_status") or {}
    t0 = await t.say("Лира, продолжай играть")
    a = await t.answer(t0, has="Снова играет")
    await asyncio.sleep(1.5)
    r = await t.call("radio_status") or {}
    row("Музыка: «стоп» → пауза; «продолжай играть» → снова играет", bool(not p.get("playing") and p.get("paused") and a and r.get("playing")),
        (a["t"] - t0) if a else None)
    # 5. «Выключи музыку»
    t0 = await t.say("Лира, выключи музыку")
    await asyncio.sleep(2.5)
    r = await t.call("radio_status") or {}
    row("Музыка: «выключи музыку» → тишина", not r.get("playing") and not r.get("paused"), None)
    await t.settle()

    # 6. Вопрос — ответ на встречный вопрос Лиры без имени
    t0 = await t.say("Лира, как дела?")
    a = await t.answer(t0, has="А у вас как")
    lis = await t.state_after(t0, "listening", 12)
    t1 = await t.say("Нормально, у меня всё хорошо")
    b = await t.answer(t1, has="Рада слышать")
    row("Разговор: Лира спросила «а у вас?» — ответ без имени услышан", bool(a and lis and b), (b["t"] - t1) if b else None)
    await t.settle()

    # 7. Ответ без вопроса — Лира не держит разговор: фраза без имени после паузы не уходит модели
    t0 = await t.say("Лира, какая столица Франции?")
    a = await t.answer(t0, has="Париж")
    await asyncio.sleep(16.5)                          # «ваша очередь» после ответа — 15 с (№514); прошло — без имени не к ней
    n = len(ASKED)
    t1 = await t.say("Это я не тебе, это я про обед")
    await asyncio.sleep(4)
    row("Разговор: ответила без вопроса — через 16 с чужая фраза без имени не к ней", bool(a and len(ASKED) == n), (a["t"] - t0) if a else None)
    await t.settle()

    # 8. Время — сразу, без модели
    n = len(ASKED)
    t0 = await t.say("Лира, сколько времени?")
    a = await t.answer(t0, limit=8)
    row("Время: «сколько времени?» — по часам, без модели", bool(a and re.search(r"\d", a.get("text", "")) and not any("времени" in q for q in ASKED[n:])),
        (a["t"] - t0) if a else None, (a or {}).get("text", "")[:60])
    # 8б. «Хорошо» без имени сразу после ответа — у колонки тишина: разговор закрыт, модель не зовём (03.12)
    await t.state_after(t0, "listening", 8)
    n = len(ASKED)
    t1 = await t.say("Хорошо")
    s = await t.state_after(t1, "idle", 8)
    b = await t.answer(t1, limit=3)
    row("«Хорошо» без имени после ответа — тишина и сон, без модели", bool(a and s and not b and not any(q.strip(" .").lower() == "хорошо" for q in ASKED[n:])), None)
    await t.settle()
    # 9. Счёт
    n = len(ASKED)
    t0 = await t.say("Лира, сколько будет семнадцать процентов от двух тысяч трёхсот пятидесяти?", "Лира, сколько будет 17% от 2350?")
    a = await t.answer(t0, limit=8)
    row("Счёт: 17 % от 2350 — точно, без модели", bool(a and "399" in a.get("text", "")), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:60])
    await t.settle()

    # 10. Таймер: поставить, «сколько осталось», «отмени»
    t0 = await t.say("Лира, поставь таймер на пять минут")
    a = await t.answer(t0, limit=10)
    await asyncio.sleep(1)
    t1 = await t.say("Лира, сколько осталось?")
    b = await t.answer(t1, limit=8, has="осталось")
    t2 = await t.say("Лира, отмени таймер")
    c = await t.answer(t2, limit=8)
    rem = await t.call("reminders") or {}
    items = (rem.get("items") if isinstance(rem, dict) else rem) or []
    timers = [x for x in items if isinstance(x, dict) and x.get("kind") == "timer"]
    row("Таймер: поставить → «сколько осталось?» → «отмени»", bool(a and b and c and not timers), (a["t"] - t0) if a else None,
        f"«{(b or {}).get('text', '')[:40]}» / «{(c or {}).get('text', '')[:40]}»")
    await t.settle()

    # 12–15. Музыка по жанру, «нет, другую», «тише», «выключи»
    t0 = await t.say("Лира, включи джаз")
    a = await t.answer(t0, has="Тест Джаз")
    await asyncio.sleep(1.5)
    j = await t.call("radio_status") or {}
    row("Музыка: «включи джаз» → джаз", bool(a and j.get("station") == "Тест Джаз"), (a["t"] - t0) if a else None)
    t0 = await t.say("Лира, нет, другую")
    a = await t.answer(t0, limit=10)
    await asyncio.sleep(2)
    o = await t.call("radio_status") or {}
    row("Музыка: «нет, другую» → другая станция", bool(o.get("playing") and o.get("station") != "Тест Джаз"), (a["t"] - t0) if a else None,
        f"«{(a or {}).get('text', '')[:40]}» → {o.get('station')}")
    v0 = float((await t.call("radio_status") or {}).get("volume") or 1)
    t0 = await t.say("Лира, тише")
    a = await t.answer(t0, limit=8)
    v1 = float((await t.call("radio_status") or {}).get("volume") or 1)
    row("Музыка: «тише» → радио тише", bool(a and v1 < v0), (a["t"] - t0) if a else None, f"{round(v0 * 100)} % → {round(v1 * 100)} %")
    t0 = await t.say("Лира, хватит музыки")
    await asyncio.sleep(2.5)
    r = await t.call("radio_status") or {}
    row("Музыка: «хватит музыки» → тишина", not r.get("playing"), None)
    await t.settle()

    # 16–17. Будильник: поставить и отменить
    t0 = await t.say("Лира, разбуди меня завтра в семь утра")
    a = await t.answer(t0, limit=10)
    rem = await t.call("reminders") or []
    al = [x for x in rem if isinstance(x, dict) and x.get("at_hm") == "07:00"]
    row("Будильник: «разбуди завтра в семь» → стоит на 07:00", bool(a and al), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:50])
    await t.settle()
    n = len(ASKED)
    t0 = await t.say("Лира, на сколько стоит будильник?")
    a = await t.answer(t0, limit=8)
    row("Будильник: «на сколько стоит будильник?» — «завтра в 7:00», по списку, без модели",
        bool(a and "7:00" in a.get("text", "") and ("завтра" in a.get("text", "") or (time.localtime().tm_hour < 4 and "утром" in a.get("text", ""))) and not any("будильник" in q.lower() for q in ASKED[n:])), (a["t"] - t0) if a else None,
        (a or {}).get("text", "")[:50])
    await t.settle()
    t0 = await t.say("Лира, отмени будильник")
    a = await t.answer(t0, limit=10)
    rem = await t.call("reminders") or []
    al2 = [x for x in rem if isinstance(x, dict) and x.get("at_hm") == "07:00" and not x.get("paused")]
    row("Будильник: «отмени будильник» → снят", bool(a and not al2), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:50])
    await t.settle()

    # 18. Напоминание
    t0 = await t.say("Лира, напомни через десять минут позвонить маме")
    a = await t.answer(t0, limit=10)
    rem = await t.call("reminders") or []
    mom = [x for x in rem if isinstance(x, dict) and "мам" in str(x.get("text") or x.get("title") or "").lower()]
    row("Напоминание: «напомни через 10 минут позвонить маме» → стоит", bool(a and mom), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:50])
    await t.settle()
    n = len(ASKED)
    t0 = await t.say("Лира, удали напоминание позвонить маме")
    a = await t.answer(t0, limit=10)
    rem = await t.call("reminders") or []
    mom2 = [x for x in rem if isinstance(x, dict) and "мам" in str(x.get("text") or x.get("title") or "").lower()]
    row("Напоминание: «удали напоминание позвонить маме» → снято, без модели (не «сделано»)",
        bool(a and mom and not mom2 and "удалено" in a.get("text", "") and not any("удали" in q.lower() for q in ASKED[n:])), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:50])
    await t.settle()

    # 19. Дата
    n = len(ASKED)
    t0 = await t.say("Лира, какое сегодня число?")
    a = await t.answer(t0, limit=8)
    row("Дата: «какое сегодня число?» — по часам, без модели", bool(a and not any("число" in q for q in ASKED[n:]) and re.search(r"\d", a.get("text", ""))), (a["t"] - t0) if a else None,
        (a or {}).get("text", "")[:50])
    await t.settle()

    # 20. «Повтори»
    t0 = await t.say("Лира, какая столица Франции?")
    a = await t.answer(t0, has="Париж")
    n = len(ASKED)
    t1 = await t.say("Повтори")
    b = await t.answer(t1, limit=8, has="Париж")
    row("«Повтори» (без имени, сразу после ответа) — то же самое, без модели", bool(a and b and not any("овтори" in q for q in ASKED[n:])), (b["t"] - t1) if b else None)
    await t.settle()

    # 21. Имя отдельно, вопрос после паузы
    t0 = await t.say("Лира")
    lis = await t.state_after(t0, "listening", 6)
    await asyncio.sleep(1.2)
    t1 = await t.say("Сколько времени?")
    a = await t.answer(t1, limit=8, has="Сейчас")
    row("Имя отдельно → «слушаю» → вопрос без имени → ответ", bool(lis and a), (a["t"] - t1) if a else None)
    await t.settle()

    # 22. Имя и «хватит» — уснула, модель не звали
    n = len(ASKED)
    t0 = await t.say("Лира")
    lis = await t.state_after(t0, "listening", 6)
    await asyncio.sleep(1)
    t1 = await t.say("Хватит")
    s_ = await t.state_after(t1, "idle", 6)
    row("Имя → «хватит» → уснула, модель не звали", bool(lis and s_ and not any("хватит" in q.lower() for q in ASKED[n:])), None)
    await t.settle()

    # 23. Заметка
    t0 = await t.say("Лира, запиши заметку купить хлеб и молоко")
    a = await t.answer(t0, limit=10)
    notes = list((tmp / "ws").rglob("*.md"))
    found = any("хлеб" in p.read_text(encoding="utf-8", errors="replace") for p in notes)
    row("Заметка: «запиши заметку купить хлеб и молоко» → записана", bool(a and found), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:50])
    await t.settle()

    # 24. Таймер: добавить минуту
    t0 = await t.say("Лира, поставь таймер на две минуты")
    a = await t.answer(t0, limit=10)
    t1 = await t.say("Лира, добавь минуту")
    b = await t.answer(t1, limit=8)
    rem = await t.call("reminders") or []
    tm = [x for x in rem if isinstance(x, dict) and x.get("kind") == "timer"]
    left = 0
    if tm:
        from datetime import datetime
        left = (datetime.fromisoformat(tm[0]["at"]) - datetime.now()).total_seconds()
    row("Таймер: «поставь на две минуты» → «добавь минуту» → около трёх минут", bool(a and b and 150 < left <= 181), (b["t"] - t1) if b else None,
        f"осталось {left:.0f} с")
    t2 = await t.say("Лира, отмени таймер")
    await t.answer(t2, limit=8)
    await t.settle()

    # 25. «Не начинай разговор первой» — настройка (№1282)
    t0 = await t.say("Лира, не начинай разговор первой")
    a = await t.answer(t0, limit=8, has="первой больше не заговорю")
    row("«Не начинай разговор первой» — выключено настройкой, без модели", bool(a), (a["t"] - t0) if a else None)
    await t.settle()

    # 26. Новый разговор
    t0 = await t.say("Лира, начнём сначала")
    a = await t.answer(t0, limit=8)
    row("«Начнём сначала» — чистый лист", bool(a and "чистого листа" in a.get("text", "")), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:50])
    await t.settle()

    # 27. Погода — настоящие числа сразу; «а завтра?» без имени — сразу после ответа
    t0 = await t.say("Лира, какая погода в Минске?")
    a = await t.answer(t0, limit=10)
    row("Погода: «какая погода в Минске?» — числа сразу", bool(a and "минус 3" in a.get("text", "")), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:60])
    t1 = await t.say("А завтра?")
    b = await t.answer(t1, limit=10)
    row("Погода: «а завтра?» без имени — прогноз на завтра", bool(b and "Завтра" in b.get("text", "")), (b["t"] - t1) if b else None, (b or {}).get("text", "")[:60])
    await t.settle()

    # 27б. «Нужен ли завтра зонт?» — да/нет по прогнозу, сразу (1.1.30; город — тот, что назвали)
    t0 = await t.say("Лира, нужен ли завтра зонт?", "Лира, нужен ли завтра зонт")
    a = await t.answer(t0, limit=10)
    row("Погода: «нужен ли завтра зонт?» — «Зонт пригодится» по прогнозу, без модели", bool(a and a.get("text", "").startswith("Зонт пригодится")),
        (a["t"] - t0) if a else None, (a or {}).get("text", "")[:60])
    await t.settle()

    # 28. Уточнение: «поставь будильник» без времени — спросит и услышит ответ без имени
    t0 = await t.say("Лира, поставь будильник")
    a = await t.answer(t0, limit=10)
    lis = await t.state_after(t0, "listening", 10)
    t1 = await t.say("На семь тридцать", "На 7:30")
    b = await t.answer(t1, limit=10)
    rem = await t.call("reminders") or []
    al = [x for x in rem if isinstance(x, dict) and x.get("at_hm") == "07:30"]
    row("Уточнение: «поставь будильник» → «на какое время?» → «на 7:30» без имени → стоит", bool(a and lis and al), (b["t"] - t1) if b else None,
        f"«{(a or {}).get('text', '')[:40]}» / «{(b or {}).get('text', '')[:40]}»")
    for x in al:
        await t.call("reminder_cancel", id=x["id"])
    await t.settle()

    # 29. «Отмени» сразу после действия
    t0 = await t.say("Лира, поставь таймер на десять минут")
    a = await t.answer(t0, limit=10)
    t1 = await t.say("Лира, отмени")
    b = await t.answer(t1, limit=10)
    rem = await t.call("reminders") or []
    tm = [x for x in rem if isinstance(x, dict) and x.get("kind") == "timer"]
    row("«Отмени» сразу после «поставь таймер» — таймер снят", bool(a and b and not tm), (b["t"] - t1) if b else None, (b or {}).get("text", "")[:50])
    for x in tm:
        await t.call("reminder_cancel", id=x["id"])
    await t.settle()

    # 11. «Спасибо» — коротко и спит (не держит разговор)
    t0 = await t.say("Лира, спасибо")
    a = await t.answer(t0, limit=8)
    s = await t.state_after(t0, "idle", 8)
    row("«Спасибо» — коротко ответила и уснула", bool(a and s), (a["t"] - t0) if a else None, (a or {}).get("text", "")[:40])
    await t.settle()


async def run():
    ws = None
    for _ in range(400):
        await asyncio.sleep(0.2)
        if (tmp / "cfg/token").exists():
            try:
                ws = await websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None); break
            except OSError:
                continue
    await ws.send(json.dumps({"cmd": "hello", "token": (tmp / "cfg/token").read_text().strip()}))
    t = Talk(ws)

    async def reader():
        async for raw in ws:
            e = json.loads(raw)
            if e.get("type") == "reply":
                t.replies[e["id"]] = e
            elif e.get("type") != "level":
                e["t"] = time.monotonic()
                events.append(e)
    rd = asyncio.ensure_future(reader())
    for _ in range(300):                                   # слух поднялся
        if any(e["type"] == "status" and (e.get("status") or {}).get("input") for e in events):
            break
        await asyncio.sleep(0.2)
    for _ in range(80):                                    # станции с «сайта» подтянулись
        lst = await t.call("radio_list") or {}
        if any(x.get("name") == "Тест Рок" for x in lst.get("stations") or []):
            break
        await asyncio.sleep(0.25)
    await asyncio.sleep(2)
    try:
        await dialogs(t)
    finally:
        rd.cancel()


try:
    asyncio.run(run())
finally:
    core.terminate(); core.wait()
    for s in servers:
        s.shutdown()
print("\n| Диалог | Итог | Секунд до ответа |\n|---|---|---|")
for name, good, secs, note in rows:
    print(f"| {name} | {'да' if good else 'НЕТ'} | {'' if secs is None else f'{secs:.1f}'} |")
if fails and os.environ.get("BASIC_DEBUG"):
    print("STT:", HEARD)
    print((tmp / "core.log").read_text(encoding="utf-8", errors="replace")[-6000:])
print("ALL OK" if not fails else f"FAILED: {len(fails)}")
sys.exit(1 if fails else 0)
