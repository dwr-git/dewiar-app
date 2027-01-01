"""Синтез речи. У каждого движка synth(text, voice_cfg, speed) — генератор (частота, кусок PCM s16le mono).

VoskTTS — локально, на CPU, русские голоса с ударениями; одна модель (~0,2 ГБ) на несколько дикторов.
PiperTTS — локально, быстро; каждый голос качается отдельно (~60 МБ).
RemoteTTS — любой OpenAI-совместимый /audio/speech: Qwen3-TTS в vLLM-Omni (клонирование голоса, потоковый PCM), OpenAI…
EspeakTTS — аварийный, без скачивания (робот); в Windows вместо него — голоса системы (SapiTTS).
voice_cfg — голос персонажа (piper, vosk, remote, length_scale) и служебные _gender, _slot, _pid из _voice_cfg.
Цепочка движков, _voice_cfg и обработка голоса — engine_remote.py (_engines_for_speech, _speak_worker); эффекты — voicefx.py.
"""

import base64
import os
import contextlib
import json
import logging
import re
import shutil
import subprocess
import threading
import time
import zipfile
from pathlib import Path

import numpy as np

from settings import VOICES_DIR

log = logging.getLogger("dewiar.tts")

PIPER_URL = ("https://huggingface.co/rhasspy/piper-voices/resolve/main/{lang}/{loc}/{name}/{quality}/"
             "{loc}-{name}-{quality}{ext}?download=true")
# английские фразы — английским голосом Piper (пакет 22.10, №194: «произношение на английском — жесть, хуже школьника»:
# русский голос читал их по буквам русскими звуками). Женский и мужской — под голос персонажа.
EN_VOICES = {"female": "en_US-amy-medium", "male": "en_US-ryan-medium"}
_EN_RUN = re.compile(r"[A-Za-z][A-Za-z'’]*(?:-[A-Za-z]+)*(?:[ \t]*[,;:]?[ \t]+[A-Za-z][A-Za-z'’]*(?:-[A-Za-z]+)*)+[.!?]?")


# отдельное слово строчными; часть имени модели, адреса или файла (deepseek-chat, gpt-4o, site.ru, a/b) — не слово
_EN_WORD = re.compile(r"(?<![A-Za-z\-/_.\d])[a-z][a-z'’]+(?![A-Za-z\-/_\d])(?!\.[A-Za-z\d])")


# форматы файлов и техника — в русской речи это не английский, а названия (№213: «PDF, DOCX» читал другой голос)
_EN_TECH = {"pdf", "doc", "docx", "txt", "rtf", "odt", "xls", "xlsx", "csv", "ppt", "pptx", "jpg", "jpeg", "png", "gif", "webp",
            "svg", "mp3", "mp4", "wav", "ogg", "zip", "rar", "exe", "deb", "apk", "json", "xml", "html", "md", "http", "https",
            "www", "api", "url", "usb", "wifi", "ok", "okay", "email", "e-mail", "id", "vpn", "gpu", "cpu"}
_EN_TOKEN = re.compile(r"[A-Za-z][A-Za-z'’]*(?:-[A-Za-z]+)*")


def _real_english(run, known):
    """Оборот латиницей — настоящий английский, а не названия подряд? Не считаем аббревиатуры (PDF, DOCX), известные
    программы (Telegram) и форматы; из остального нужно два слова и хотя бы одно строчное или «I» (I live, Drag and
    drop). «Telegram Desktop», «Google Chrome», «PDF, DOCX» — названия: их читает голос персонажа (№213, 23.10: «когда
    Лира говорит, слышен какой-то ещё голос на английском»)."""
    words = [w for w in _EN_TOKEN.findall(run) if not (w.isupper() and len(w) > 1) and w.lower() not in known
             and w.lower() not in _EN_TECH]
    return len(words) >= 2 and any(w[0].islower() or w == "I" for w in words)


def _en_spans(text):
    """Где в тексте английское: настоящие обороты (_real_english) и отдельные слова строчными (apple, weather) — кроме
    известных программ и сервисов (их русское чтение — speechnorm._KNOWN) и форматов (_EN_TECH). Слово с большой буквы
    (Linux, Telegram) и аббревиатуры — по-русски."""
    from speechnorm import _KNOWN, EN_NAMES
    spans, names = [], []
    for n in sorted(EN_NAMES, key=len, reverse=True):          # №1170: имена из музыки — английским голосом целиком
        for m in re.finditer(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", text):
            if not any(a < m.end() and m.start() < b for a, b in spans):
                spans.append((m.start(), m.end()))
    named = list(spans)
    for m in _EN_RUN.finditer(text):
        if any(a < m.end() and m.start() < b for a, b in named):   # внутри или вокруг имени из музыки — уже решено
            continue
        (spans if _real_english(m.group(0), _KNOWN) else names).append((m.start(), m.end()))
    for m in _EN_WORD.finditer(text):
        w = m.group(0).lower()
        if w not in _KNOWN and w not in _EN_TECH and not any(a <= m.start() < b for a, b in spans + names):
            spans.append((m.start(), m.end()))
    return sorted(spans)


def split_en(text):
    """Фраза → [(язык, кусок)]: английское (см. _en_spans) — "en", остальное — "ru"."""
    out, pos = [], 0
    for m in [_Span(a, b, text) for a, b in _en_spans(text or "")]:
        if m.start() > pos and text[pos:m.start()].strip(" ,;:—-«»\"()"):
            out.append(("ru", text[pos:m.start()]))
        out.append(("en", m.group(0)))
        pos = m.end()
    if pos < len(text or "") and text[pos:].strip(" ,;:—-«»\"().!?"):
        out.append(("ru", text[pos:]))
    return out or [("ru", text or "")]


# немецкие обороты — немецким голосом Piper (№367, 28.10: «немецкий голосом — коряво»: русский голос читал по буквам)
DE_VOICES = {"female": "de_DE-kerstin-low", "male": "de_DE-thorsten-medium"}
LANG_VOICES = {"en": EN_VOICES, "de": DE_VOICES}
_DE_CH = "A-Za-zÄÖÜäöüß"
_LAT_RUN = re.compile(rf"[{_DE_CH}][{_DE_CH}'’]*(?:-[{_DE_CH}]+)*(?:[ \t]*[,;:]?[ \t]+[{_DE_CH}][{_DE_CH}'’]*(?:-[{_DE_CH}]+)*)+[.!?]?")
_DE_WORDS = set("""ich du er sie es wir ihr und oder nicht ist sind bin bist war das der die den dem des ein eine einen einem
mit auf für fur zu von aus bei nach über uber auch noch schon sehr gut guten tag morgen abend nacht danke bitte ja nein wie
was wo warum wer heute mein meine dein deine kann können konnen möchte mochte haben habe hat geht gibt wie geht's
entschuldigung tschüss tschuss hallo herr frau sprechen deutsch""".split())
_EN_SMALL = set("the a an is are was i you he she it we they and or not of to in on with for this that what how my your".split())


def _german(run):
    """Оборот латиницей — немецкий: есть умлауты или ß, или немецких частых слов хотя бы два и больше, чем английских."""
    if re.search("[äöüßÄÖÜ]", run):
        return True
    ws = [w.lower() for w in re.findall(f"[{_DE_CH}]+", run)]
    de, en = sum(w in _DE_WORDS for w in ws), sum(w in _EN_SMALL for w in ws)
    return de >= 2 and de > en


def split_lang(text):
    """Фраза → [(язык, кусок)]: немецкие обороты — "de", английские — "en" (split_en), остальное — "ru"."""
    text = text or ""
    out, pos = [], 0
    junk = " ,;:—-«»\"().!?"
    for m in _LAT_RUN.finditer(text):
        if not _german(m.group(0)):
            continue
        if m.start() > pos and text[pos:m.start()].strip(junk):
            out += [x for x in split_en(text[pos:m.start()]) if x[1].strip(junk)]
        out.append(("de", m.group(0)))
        pos = m.end()
    if not out:
        return split_en(text)
    if text[pos:].strip(junk):
        out += [x for x in split_en(text[pos:]) if x[1].strip(junk)]
    return out


class _Span:
    """Найденный кусок — как re.Match (start, end, group) для split_en."""
    __slots__ = ("a", "b", "t")

    def __init__(self, a, b, t):
        self.a, self.b, self.t = a, b, t

    def start(self):
        return self.a

    def end(self):
        return self.b

    def group(self, _=0):
        return self.t[self.a:self.b]


def resample(pcm, src, dst):
    """PCM s16le mono из частоты src в dst (линейно; голоса Piper и Vosk обычно и так 22050 Гц)."""
    if src == dst or not pcm:
        return pcm
    a = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    n = max(1, int(round(len(a) * dst / src)))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.int16).tobytes()


def _download(url, path, on_progress=None):
    from updater import download                     # докачка при обрыве, одно скачивание на файл, повтор переименования
    download(url, path, None, on_progress)


_PIPER_LOCK = threading.Lock()          # eSpeak (фонемы Piper) — один на процесс и не любит параллельных вызовов


def espeak_dir():
    """Словари eSpeak голоса Piper по пути, который eSpeak откроет. №895 (19.11, Windows, «постоянно отваливается ЯДРО»):
    имя пользователя кириллицей — eSpeak не находит словари в C:\\Users\\Екатерина\\…, а при неудачном запуске сам
    завершает весь процесс (exit(1) в espeak_Initialize) — ядро падало на каждом ответе голосом, без строчки в журнале.
    Путь не ASCII — короткое имя 8.3 или копия в ASCII-папку (как модели Vosk, listen.kaldi_path); не вышло — PiperError:
    лучше другой голос, чем падение. DEWIAR_KALDI_NT=1 — проверка «как в Windows»."""
    from piper.phonemize_espeak import ESPEAK_DATA_DIR
    d = Path(ESPEAK_DATA_DIR)
    if (os.name != "nt" and os.environ.get("DEWIAR_KALDI_NT") != "1") or str(d).isascii():
        return d
    from listen import kaldi_path
    try:
        from importlib.metadata import version
        ver = version("piper-tts")
    except Exception:  # noqa: BLE001
        ver = "x"
    out = kaldi_path(d, f"espeak-ng-data-piper{ver}")
    if not str(out).isascii():
        raise PiperError(f"словари eSpeak лежат по пути с не латинскими буквами ({d}) и не скопировались — голос Piper "
                         "недоступен на этом компьютере")
    if out != d:
        log.info("Piper: словари eSpeak — %s (путь %s не открылся бы)", out, d)
    return out


class PiperError(RuntimeError):
    """Piper на этом компьютере не запустится (eSpeak не откроет словари) — взять другой голос."""


CLOUD_WAIT_S = 15            # №1635 (31.12): «Готово» из 21 буквы голос сервера отдал через 58,3 с. Обычная фраза — 1–5 с, длинная до 12: дольше — говорит запасной


class VoiceDown(RuntimeError):
    """Голос упал целиком (его процесса больше нет): эту же фразу говорит следующий голос, а не «пропускаем фразу»."""


class PiperTTS:
    name = "Piper"

    def __init__(self):
        self.voices = {}
        self.mirror = None              # {"url": ".../models/piper/", "files": {имя: sha256}} — свой сайт
        self._lock = threading.Lock()
        self.proc = None                # PiperProc — на Windows синтез в отдельном процессе
        self.keep = False               # Piper — основной голос: процесс держим наготове
        self.falls = 0                  # сколько раз он упал за этот запуск

    @staticmethod
    def apart():
        """Синтез — отдельным процессом? Windows — да (№1570); DEWIAR_PIPER_PROC=1/0 — проверки."""
        return os.environ.get("DEWIAR_PIPER_PROC", "1" if os.name == "nt" else "0") == "1"

    def usable(self, voice_id):
        """Голос скачан и не роняет свой процесс: упал дважды — до перезапуска говорит другой голос."""
        return self.falls < 2 and self.has(voice_id)

    def _apart_synth(self, voice_id, text, scale):
        try:
            with self._lock:
                if self.proc is None:
                    self.proc = PiperProc()
            return self.proc.say(*self.paths(voice_id), text, scale, keep=self.keep)
        except RuntimeError as e:
            if self.proc is not None and self.proc.p is not None:
                raise                                  # процесс жив — не справился с одной этой фразой
            self.falls += 1
            log.warning("Голос Piper (%s) упал: %s — фразу скажет другой голос%s", voice_id, e,
                        "; до перезапуска Piper не беру" if self.falls > 1 else "")
            raise VoiceDown(str(e)) from e

    def paths(self, voice_id):
        return VOICES_DIR / f"{voice_id}.onnx", VOICES_DIR / f"{voice_id}.onnx.json"

    def has(self, voice_id):
        m, c = self.paths(voice_id)
        return m.exists() and c.exists()

    def ensure(self, voice_id, on_progress=None):
        """Скачать голос «ru_RU-<имя>-<качество>», если его нет: со своего сайта (с проверкой sha256),
        иначе с Hugging Face. Конфиг — первым: голос считается скачанным, только когда есть оба файла."""
        if self.has(voice_id):
            return True
        if not re.match(r"^[a-z]{2,3}_[A-Z]{2}-[\w]+-[\w]+$", voice_id or ""):
            raise ValueError(f"нет такого голоса Piper: «{voice_id}»")      # №611: пустое имя голоса — понятной ошибкой
        loc, name, quality = voice_id.split("-", 2)
        VOICES_DIR.mkdir(parents=True, exist_ok=True)
        m, c = self.paths(voice_id)
        log.info("Скачиваю голос %s ...", voice_id)
        files = (self.mirror or {}).get("files") or {}
        if self.mirror and m.name in files:
            from updater import download
            base = self.mirror["url"].rstrip("/") + "/"
            try:
                download(base + c.name, c, files.get(c.name))
                download(base + m.name, m, files.get(m.name), on_progress)
                return True
            except Exception as e:  # noqa: BLE001
                log.warning("Голос %s со своего сайта не скачался (%s) — беру с Hugging Face", voice_id, e)
        lang = loc.split("_")[0]
        _download(PIPER_URL.format(lang=lang, loc=loc, name=name, quality=quality, ext=".onnx.json"), c)
        _download(PIPER_URL.format(lang=lang, loc=loc, name=name, quality=quality, ext=".onnx"), m, on_progress)
        return True

    def _voice(self, voice_id):
        with self._lock:
            if voice_id not in self.voices:
                from piper import PiperVoice
                m, c = self.paths(voice_id)
                try:
                    self.voices[voice_id] = PiperVoice.load(str(m), config_path=str(c), espeak_data_dir=espeak_dir())
                except TypeError:                       # старый piper-tts (до 1.3) — без своего пути к словарям
                    self.voices[voice_id] = PiperVoice.load(str(m), config_path=str(c))
            return self.voices[voice_id]

    def synth(self, text, voice_cfg, speed=1.0, norm=True):
        vid = voice_cfg.get("piper", "ru_RU-denis-medium")
        scale = float(voice_cfg.get("length_scale", 1.0)) / max(0.5, speed)
        if norm:                                                # английскому голосу числа по-русски не нужны (norm=False)
            from speechnorm import speech_norm
            text = speech_norm(text, latin=False) or text      # 1437,50 руб. → «тысяча … рублей пятьдесят копеек»
        else:                                                   # №561: и английскому — без кавычек и разметки вслух
            from speechnorm import speech_clean
            text = speech_clean(text) or text
        # 29.10, отчёт №400 (Windows, 0.45.3): «Windows fatal exception: access violation» в piper/phonemize_espeak — eSpeak
        # не переносит двух фраз сразу (ответ, заготовка следующей фразы, напоминание, «послушать» — из разных потоков), и
        # ядро падало целиком. Синтез — по очереди; фраза короткая, ждать соседу — доли секунды.
        if self.apart():
            yield self._apart_synth(vid, text, scale)
            return
        from piper import SynthesisConfig
        v, cfg = self._voice(vid), SynthesisConfig(length_scale=scale)
        with _PIPER_LOCK:
            chunks = [(c.sample_rate, c.audio_int16_bytes) for c in v.synthesize(text, syn_config=cfg)]
        yield from chunks


VOSK_TTS_LIST = "https://alphacephei.com/vosk/models/model-list.json"
VOSK_TTS_DEFAULT = "vosk-model-tts-ru-0.9-multi"
VOSK_TTS_URL = "https://alphacephei.com/vosk/models/{name}.zip"


def estimate_f0(audio, rate):
    """Средняя высота голоса (Гц, 60…400) по автокорреляции звонких кусков — чтобы понять, мужской голос или женский.
    -> 0.0, если звонких кусков нет."""
    x = audio.astype(np.float32) / 32768.0
    win, hop = int(0.04 * rate), int(0.02 * rate)
    lo, hi = int(rate / 400), int(rate / 60)
    f0s = []
    energy_thr = 0.25 * float(np.sqrt(np.mean(x * x)) or 1e-4)
    for i in range(0, len(x) - win, hop):
        fr = x[i:i + win] - x[i:i + win].mean()
        if np.sqrt(np.mean(fr * fr)) < energy_thr:
            continue
        ac = np.correlate(fr, fr, "full")[win - 1:]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi]
        k = int(np.argmax(seg)) + lo
        if ac[k] / ac[0] > 0.35:
            f0s.append(rate / k)
    return float(np.median(f0s)) if f0s else 0.0


LAT = {"a": "а", "b": "б", "c": "к", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "х", "i": "и", "j": "дж", "k": "к",
       "l": "л", "m": "м", "n": "н", "o": "о", "p": "п", "q": "к", "r": "р", "s": "с", "t": "т", "u": "у", "v": "в",
       "w": "в", "x": "кс", "y": "й", "z": "з"}


def cyr_only(text):
    """Грубая замена для повторной попытки, когда Vosk TTS не справился с текстом после speech_norm:
    латиница — русскими буквами по одной, лишние символы — прочь."""
    t = "".join(LAT.get(ch.lower(), ch) if "a" <= ch.lower() <= "z" else ch for ch in text)
    t = re.sub(r"[^А-Яа-яЁё0-9 ,.!?:;—-]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


class VoskProc:
    """Синтез Vosk TTS в отдельном процессе (core/tts_worker.py) — тот же вызов synth_audio, что у vosk_tts.Synth.
    Загрузка модели и синтез держат GIL десятками секунд: в процессе ядра они замораживали ответы студии и виджета.
    Конструктор ждёт, пока модель загрузится (вызывать в фоне). Процесс упал — следующий вызов поднимет его снова."""
    title = "Vosk TTS"
    heavy = True                 # загрузка тяжёлая — по очереди со слухом (ortcfg.HEAVY)
    limit = None                 # сколько секунд ждать ответа; дольше — процесс завис, закрываем

    def __init__(self, path, timeout=600):
        self.path, self.timeout, self.p = str(path), timeout, None
        self._lock = threading.Lock()
        with self._lock:
            self._start()

    def _start(self):
        import sys
        # CREATE_NO_WINDOW: без чёрного окна; Linux/macOS — голоса уступают процессор другим программам (nice +5):
        # загрузка и синтез тяжёлые, а курсор и окна у человека не должны дёргаться
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {"preexec_fn": lambda: os.nice(5)}
        try:
            import ortcfg                               # не одновременно с загрузкой слуха (GigaAM): по очереди
            heavy = ortcfg.HEAVY if self.heavy else contextlib.nullcontext()
        except Exception:  # noqa: BLE001
            heavy = contextlib.nullcontext()
        with heavy:
            self.p = subprocess.Popen([sys.executable, str(Path(__file__).with_name("tts_worker.py")), self.path],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **kw)
            try:
                with self._watch():
                    r = self._read_json()
            except Exception:                       # упал, не успев загрузиться
                self.close()
                raise
        if not r.get("ok"):
            self.close()
            raise RuntimeError(r.get("error") or "процесс голосов не запустился")

    @contextlib.contextmanager
    def _watch(self):
        """Завис, а не упал: через limit секунд закрываем процесс — чтение оборвётся, дальше как при падении."""
        if not self.limit:
            yield
            return
        t = threading.Timer(self.limit, self.p.kill)
        t.daemon = True
        t.start()
        try:
            yield
        finally:
            t.cancel()

    def _code(self):
        """С каким кодом упал процесс — в журнал и отчёт (0xC0000374 — порча памяти внутри библиотеки)."""
        try:
            c = self.p.wait(2)
        except Exception:  # noqa: BLE001
            return ""
        return f" (код {c & 0xFFFFFFFF:#x})" if c else ""

    def _read(self):
        h = self.p.stdout.read(4)
        if len(h) < 4:
            raise RuntimeError(f"процесс голосов {self.title} завершился" + self._code())
        n = int.from_bytes(h, "big")
        b = self.p.stdout.read(n)
        if len(b) < n:
            raise RuntimeError(f"процесс голосов {self.title} оборвал ответ" + self._code())
        return b

    def _read_json(self):
        return json.loads(self._read())

    def synth_audio(self, text, speaker_id=0, speech_rate=None):
        return self._ask({"text": text, "speaker_id": speaker_id, "speech_rate": speech_rate})[1]

    def _ask(self, q):
        """Один запрос процессу. -> (ответ JSON, звук int16)."""
        q = json.dumps(q, ensure_ascii=False).encode()
        with self._lock:
            for attempt in (0, 1):
                if self.p is None or self.p.poll() is not None:
                    if self.p is not None:
                        log.info("Процесс голосов %s перезапускаю", self.title)
                    self.close()
                    self._start()
                try:
                    self.p.stdin.write(len(q).to_bytes(4, "big") + q)
                    self.p.stdin.flush()
                except OSError:                        # процесс умер, а poll() ещё не заметил — поднимаем и повторяем раз
                    self.close()
                    if attempt:
                        raise RuntimeError(f"процесс голосов {self.title} не отвечает")
                    continue
                try:
                    with self._watch():
                        r = self._read_json()
                        if not r.get("ok"):
                            raise ValueError(r.get("error") or "синтез не удался")
                        return r, np.frombuffer(self._read(), dtype=np.int16)
                except ValueError as e:                # ошибка синтеза этой фразы — процесс жив, отвечаем исключением
                    raise RuntimeError(str(e)) from e
                except (OSError, RuntimeError) as e:   # процесс упал посреди фразы — следующая поднимет его заново
                    self.close()
                    raise RuntimeError(f"процесс голосов {self.title}: {e}") from e

    def close(self):
        p, self.p = self.p, None
        if p is not None:
            try:
                p.kill()
            except OSError:
                pass


class PiperProc(VoskProc):
    """Piper в отдельном процессе (Windows). №1570 (23.12): у нового человека ядро падало с 0xC0000374 через 7 секунд после
    каждого запуска — на приветствии голосом Piper, — и он видел только «нет связи с ядром»; раньше на том же месте — №400,
    №895. Голос Windows и Vosk уже вынесены (№323); теперь сбой и здесь — только у маленького процесса.
    Без работы IDLE секунд процесс закрывается: Piper чаще запасной, и память держать незачем."""
    title = "Piper"
    heavy = False                # он и нужен, пока грузятся слух и основной голос: очередь к ним — тишина вместо приветствия
    limit = 90
    IDLE = 300

    def __init__(self, timeout=600):
        self._t, self._last, self._keep = None, 0.0, False
        super().__init__("--piper", timeout)

    def say(self, model, config, text, length_scale, keep=False):
        """keep — Piper здесь основной голос: процесс не закрываем, иначе после паузы первая фраза ждёт загрузки."""
        try:
            r, pcm = self._ask({"model": str(model), "config": str(config), "text": text, "length_scale": length_scale})
            return int(r["rate"]), pcm.tobytes()
        finally:
            self._last, self._keep = time.monotonic(), keep
            if not keep and (self._t is None or not self._t.is_alive()):
                self._arm(self.IDLE)

    def _arm(self, sec):
        self._t = threading.Timer(sec, self._rest)
        self._t.daemon = True
        self._t.start()

    def _rest(self):
        with self._lock:
            left = self.IDLE - (time.monotonic() - self._last)
            if self._keep:
                return
            if left > 0.01:                        # с тех пор говорили — ждём дальше
                self._arm(left)
            else:
                self.close()


class VoskTTS:
    """Vosk TTS (Alpha Cephei, Apache 2.0): русские нейросетевые голоса с правильными ударениями, на CPU.
    Модель одна на несколько дикторов (~0,2 ГБ, скачивается один раз). Мужской/женский голос определяем
    сами — по высоте голоса на пробной фразе, и раздаём персонажам по полу."""
    name = "Vosk TTS"

    def __init__(self, models_dir):
        self.dir = models_dir
        self.synth_ = None
        self.speakers = []                  # [{"id", "gender", "f0"}]
        self.error = None
        self._lock = threading.Lock()
        self.path = None
        self.mirror = ""                    # свой адрес архива модели (например, на dewiar.pro) — пробуем первым
        self.mirror_sha = ""                # sha256 архива на своём сайте (из latest.json)

    @property
    def ready(self):
        return self.synth_ is not None

    def installed(self):
        """-> папка самой свежей скачанной модели (по номерам в имени) или None."""
        cands = [p for p in self.dir.glob("vosk-model-tts-ru*") if (p / "model.onnx").exists()] if self.dir.exists() else []
        return sorted(cands, key=lambda p: [int(n) for n in re.findall(r"\d+", p.name)])[-1] if cands else None

    def _choose(self):
        """Самая свежая русская модель из списка на сайте; нет связи — известная нам."""
        try:
            import httpx
            items = httpx.get(VOSK_TTS_LIST, timeout=10).json()
            ru = [m for m in items if "tts-ru" in m.get("name", "") and str(m.get("obsolete", "false")) != "true"]
            if ru:
                ru.sort(key=lambda m: [int(n) for n in re.findall(r"\d+", m["name"])])
                m = ru[-1]
                return m["name"], m.get("url") or VOSK_TTS_URL.format(name=m["name"]), m.get("md5")
        except Exception as e:  # noqa: BLE001
            log.info("Список моделей Vosk TTS недоступен (%s) — беру %s", e, VOSK_TTS_DEFAULT)
        return VOSK_TTS_DEFAULT, VOSK_TTS_URL.format(name=VOSK_TTS_DEFAULT), None

    def ensure(self, on_progress=None, on_status=None):
        """Скачать (если нет) и загрузить модель. Долго — вызывать в фоне. Источники по очереди: свой сайт
        (mirror — адрес .zip или папки с ним; проверка sha256), затем каталог alphacephei (md5 из каталога).
        RuntimeError — не скачалась ни откуда."""
        with self._lock:
            if self.ready:
                return True
            path = self.installed()
            if path is None:
                sources = []
                if self.mirror:
                    m = self.mirror.rstrip("/")
                    nm = m.rsplit("/", 1)[-1].removesuffix(".zip") if m.endswith(".zip") else VOSK_TTS_DEFAULT
                    sources.append((nm, m if m.endswith(".zip") else f"{m}/{VOSK_TTS_DEFAULT}.zip", "sha256:" + self.mirror_sha if self.mirror_sha else None))
                sources.append(self._choose())
                self.dir.mkdir(parents=True, exist_ok=True)
                last = None
                for name, url, md5 in sources:
                    z = self.dir / f"{name}.zip"
                    try:
                        if on_status:
                            on_status("Скачиваю новые русские голоса (Vosk TTS, один раз)…")
                        log.info("Скачиваю %s", url)
                        if md5 and md5.startswith("sha256:"):             # свой сайт — строгая проверка
                            from updater import download
                            download(url, z, md5[7:], on_progress)
                            md5 = None
                        else:
                            _download(url, z, on_progress)
                        with zipfile.ZipFile(z) as zz:
                            bad = zz.testzip()
                            if bad:
                                raise RuntimeError(f"архив повреждён ({bad})")
                            if md5:
                                import hashlib
                                h = hashlib.md5()
                                with open(z, "rb") as f:
                                    for b in iter(lambda: f.read(1 << 20), b""):
                                        h.update(b)
                                if h.hexdigest() != md5:   # каталог бывает не в ладу с архивом; целость уже проверил testzip
                                    log.warning("md5 архива %s не совпал с каталогом — архив цел, продолжаю", name)
                            zz.extractall(self.dir)
                        z.unlink()
                        break
                    except Exception as e:  # noqa: BLE001
                        last = e
                        log.warning("Голоса из %s не скачались: %s", url, e)
                        z.unlink(missing_ok=True)
                path = self.installed()
                if path is None:
                    raise RuntimeError(f"модель голосов не скачалась: {last}")
            self._load(path)
            return True

    def _load(self, path, synth=None):
        """Загрузить модель; synth — готовая заглушка (тесты). Пол дикторов определяется один раз и хранится
        в dewiar-speakers.json рядом с моделью: прослушивание всех дикторов занимает секунды."""
        if synth is None:
            if os.environ.get("DEWIAR_TTS_INPROC"):                       # по-старому, в процессе ядра (отладка)
                from vosk_tts import Model, Synth
                synth = Synth(Model(model_path=str(path)))
            else:
                import time as _t
                t0 = _t.monotonic()
                synth = VoskProc(path)
                self.load_s = _t.monotonic() - t0          # движок решает: не слишком ли тяжёл голос для этого компьютера
                log.info("Vosk TTS загружен в отдельном процессе за %.1f с", self.load_s)
        self.synth_, self.path = synth, path
        cache = path / "dewiar-speakers.json" if path else None
        if cache and cache.exists():
            try:
                self.speakers = json.loads(cache.read_text())
                return
            except ValueError:
                pass
        self.speakers = self.probe()
        if cache:
            cache.write_text(json.dumps(self.speakers))
        log.info("Vosk TTS: дикторы %s", self.speakers)

    def probe(self, limit=12):
        """Озвучить пробную фразу каждым диктором и определить пол по высоте (ниже 165 Гц — мужской).
        Число дикторов модель не сообщает — перебираем, пока синтез не откажет."""
        out = []
        for sid in range(limit):
            try:
                a = self.synth_.synth_audio("Здравствуйте! Чем могу помочь?", speaker_id=sid)
            except Exception:  # noqa: BLE001 — дикторов меньше
                break
            a = np.asarray(a)
            if a.size < 2000:
                break
            f0 = estimate_f0(a, 22050)
            out.append({"id": sid, "gender": "male" if 0 < f0 < 165 else "female", "f0": round(f0, 1)})
        return out

    def pick(self, voice_cfg):
        """Диктор для персонажа: заданный вручную или по полу (разным персонажам — разные)."""
        sid = voice_cfg.get("vosk")
        ids = [s["id"] for s in self.speakers]
        if isinstance(sid, int) and sid in ids:
            return sid
        g = "male" if voice_cfg.get("_gender") == "male" else "female"
        sp = [s for s in self.speakers if s["gender"] == g]
        if g == "female":                               # героиням — по высоте голоса: первой (Лире) самый звонкий и молодой
            sp = sorted(sp, key=lambda s: -float(s.get("f0") or 0))
        same = [s["id"] for s in sp] or ids or [0]
        n = voice_cfg.get("_slot")
        if not isinstance(n, int):
            n = sum(ord(c) for c in str(voice_cfg.get("_pid", "")))
        return same[n % len(same)]

    def synth(self, text, voice_cfg, speed=1.0):
        """Фраза целиком одним куском, 22 050 Гц. Последние ~40 фраз — в памяти (образцы голосов, частые ответы)."""
        if not self.ready:
            raise RuntimeError("голоса Vosk TTS ещё не готовы")
        rate = float(speed) / max(0.5, float(voice_cfg.get("length_scale", 1.0)))
        spk = self.pick(voice_cfg)
        key = (text, spk, round(rate, 3))
        cache = self.__dict__.setdefault("_cache", {})         # образцы и частые фразы — мгновенно со второго раза
        if key not in cache:
            with self.__dict__.setdefault("_synth_lock", threading.Lock()):   # ответ, напоминание и «послушать» — по очереди
                from speechnorm import speech_norm
                said = speech_norm(text) or text              # числа словами, латиница русскими буквами
                try:
                    audio = self.synth_.synth_audio(said, speaker_id=spk, speech_rate=rate)
                except Exception:  # noqa: BLE001 — редкие символы и слова: упрощаем и пробуем ещё раз тем же голосом
                    simple = cyr_only(said)
                    simple = re.sub(r"\d+", " ", simple).strip()
                    if not simple or simple == said:
                        raise
                    audio = self.synth_.synth_audio(simple, speaker_id=spk, speech_rate=rate)
            if len(cache) > 40:
                cache.pop(next(iter(cache)))
            cache[key] = np.asarray(audio, dtype=np.int16).tobytes()
        yield 22050, cache[key]


class EspeakTTS:
    """espeak-ng: аварийный голос, если другие не скачаны. WAV из stdout — разбираем заголовок сами."""
    name = "eSpeak (аварийный)"

    @staticmethod
    def available():
        return bool(shutil.which("espeak-ng"))

    def synth(self, text, voice_cfg, speed=1.0):
        female = voice_cfg.get("_gender") == "female"
        from speechnorm import speech_norm
        text = speech_norm(text, latin=False) or text
        r = subprocess.run(["espeak-ng", "-v", "ru+f3" if female else "ru", "-s", str(int(165 * speed)),
                            "--stdout", text], capture_output=True, timeout=30)
        data = r.stdout
        idx = data.find(b"data")
        rate = int.from_bytes(data[24:28], "little") if data[:4] == b"RIFF" else 22050
        yield rate, data[idx + 8:] if idx >= 0 else data


# Голос Windows (SAPI) — в своём процессе. №323 (пакет 27.10): ядро молча падало на первом же ответе голосом — пока
# Piper и Vosk TTS ещё качались, говорил SAPI через comtypes прямо в процессе ядра, и сбой COM ронял всё (как с
# громкостью раньше — WIN_MUTE_PY в engine_remote). Теперь сбой — только у маленького процесса, ядро живо.
SAPI_PY = r"""
import base64, json, sys
import comtypes, comtypes.client
comtypes.CoInitialize()
a = json.loads(sys.stdin.read() or "{}")
ONECORE = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices"
sp = comtypes.client.CreateObject("SAPI.SpVoice")
out = []
try:
    cat = comtypes.client.CreateObject("SAPI.SpObjectTokenCategory"); cat.SetId(ONECORE, False)
    t = cat.EnumerateTokens(); out += [t.Item(i) for i in range(t.Count)]
except Exception:
    pass
t = sp.GetVoices(); out += [t.Item(i) for i in range(t.Count)]
ru = []
for tk in out:
    try:
        if "419" in str(tk.GetAttribute("Language") or "").lower().split(";"):
            ru.append((tk, str(tk.GetAttribute("Gender") or "").lower()))
    except Exception:
        continue
if a.get("check"):
    print("ok" if ru else "none"); sys.exit(0)


def nm_of(tk):
    try:
        return str(tk.GetDescription())
    except Exception:
        return ""


if a.get("list"):                    # №1264: русские голоса системы — выбрать персонажу в студии
    seen, lst = set(), []
    for tk, g in ru:
        n = nm_of(tk)
        if n and n not in seen:
            seen.add(n); lst.append({"name": n, "gender": g})
    print(json.dumps(lst, ensure_ascii=True)); sys.exit(0)
if not ru:
    print("none"); sys.exit(3)
want = "female" if a.get("gender") == "female" else "male"
# №1260: голос по полу и по номеру персонажа — разным героиням разные голоса системы (Ирина, Светлана…); один голос
# бывает и в SAPI, и в OneCore — считаем по имени один раз
seen, same = set(), []
for v in ru:
    try:
        nm = str(v[0].GetDescription())
    except Exception:
        nm = str(len(seen))
    if nm in seen:
        continue
    seen.add(nm)
    if v[1] == want:
        same.append(v)
same = same or ru
pick = [v for v in ru if a.get("name") and nm_of(v[0]) == a.get("name")]     # №1264: выбран в карточке персонажа
sp.Voice = pick[0][0] if pick else same[int(a.get("slot") or 0) % len(same)][0]
sp.Rate = int(a.get("rate") or 0)
fmt = comtypes.client.CreateObject("SAPI.SpAudioFormat"); fmt.Type = 22
ms = comtypes.client.CreateObject("SAPI.SpMemoryStream"); ms.Format = fmt
sp.AudioOutputStream = ms
sp.Speak(a.get("text") or "", 0)
sys.stdout.write(base64.b64encode(bytes(bytearray(ms.GetData()))).decode())
"""


def _sapi_run(args, timeout):
    import subprocess
    import sys
    exe = sys.executable.replace("pythonw.exe", "python.exe")
    # №592, №611 (06–07.11): голос Windows читал «ЭСССР ноль градусов», «РРР сССС … градусов». Текст уходил в процесс
    # SAPI в UTF-8, а Python в Windows читает стандартный ввод в кодировке системы (cp1251): «а» (D0 B0) становилась
    # «Р°» — «эр градусов», «с» — «С‘»… Теперь только ASCII (\uXXXX) — никакая кодировка его не исказит
    return subprocess.run([exe, "-c", SAPI_PY], input=json.dumps(args, ensure_ascii=True), capture_output=True, text=True,
                          timeout=timeout, encoding="utf-8", errors="replace",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"),
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))


_SAPI_LIST = None


def sapi_voices():
    """№1264 (02.12): «выбор голоса Windows в персонаже» — русские голоса системы [{name, gender}] (один раз за сеанс;
    не Windows или голосов нет — [])."""
    global _SAPI_LIST
    if os.name != "nt":
        return []
    if _SAPI_LIST is None:
        try:
            r = _sapi_run({"list": True}, 20)
            _SAPI_LIST = [v for v in json.loads((r.stdout or "").strip() or "[]") if isinstance(v, dict) and v.get("name")]
        except Exception as e:  # noqa: BLE001
            log.info("Список голосов Windows: %s", e)
            return []
    return _SAPI_LIST


class SapiTTS:
    """Windows: встроенные голоса системы (SAPI 5 и голоса OneCore — «Ирина», «Павел» в русской Windows). №1260 (02.12):
    «в настройках персонажа голос изменить нельзя — на всех персонажах один голос»: брали первый голос нужного пола.
    Теперь — по номеру персонажа (_slot, как у Vosk): героиням по очереди разные женские голоса системы, героям — мужские.
    Аварийный вариант, как eSpeak в Linux: без скачивания. Берём только русские голоса (язык 0x419). Всё общение
    с COM — в отдельном процессе (SAPI_PY)."""
    name = "Голос Windows"
    _ok = None

    def available(self):
        import os
        if os.name != "nt":
            return False
        if SapiTTS._ok is None:
            try:
                r = _sapi_run({"check": True}, 20)
                SapiTTS._ok = (r.stdout or "").strip() == "ok"
                if not SapiTTS._ok:
                    log.warning("В Windows нет русского голоса: «Параметры» → «Время и язык» → «Речь» → «Управление голосами» → «Добавить голоса» (в Windows 10 — «Речь» → «Добавить голоса»)"
                                + (f" ({(r.stderr or '').strip()[-160:]})" if r.returncode not in (0, 3) else ""))
            except Exception as e:  # noqa: BLE001
                log.info("Голоса Windows недоступны: %s", e)
                SapiTTS._ok = False
        return SapiTTS._ok

    def synth(self, text, voice_cfg, speed=1.0):
        import base64
        from speechnorm import speech_norm
        n = voice_cfg.get("_slot")
        if not isinstance(n, int):
            n = sum(ord(c) for c in str(voice_cfg.get("_pid", "")))
        args = {"text": speech_norm(text, latin=False) or text, "gender": voice_cfg.get("_gender") or "", "slot": n,
                "name": str(voice_cfg.get("sapi") or ""),
                "rate": max(-10, min(10, round((float(speed) - 1.0) * 10)))}
        r = _sapi_run(args, 60)
        if r.returncode != 0 or not (r.stdout or "").strip():
            raise RuntimeError("голос Windows не сработал" + (f": {(r.stderr or '').strip()[-200:]}" if r.stderr else ""))
        yield 22050, base64.b64decode(r.stdout.strip())


class MacSayTTS:
    """Mac: голос системы (`say`, русские голоса Milena, Yuri…) — аварийный, как eSpeak в Linux и голос Windows: без
    скачивания. WAV во временный файл (say не пишет в stdout). Русского голоса нет — недоступен (его добавляют:
    Системные настройки → Универсальный доступ → Устная речь → Системный голос → «Управлять голосами»)."""
    name = "Голос Mac"

    def available(self):
        import sys
        if sys.platform != "darwin":
            return False
        import macsys
        return bool(macsys.say_voices())

    def synth(self, text, voice_cfg, speed=1.0):
        import tempfile
        import macsys
        from speechnorm import speech_norm
        text = speech_norm(text, latin=False) or text
        d = tempfile.mkdtemp()
        out = Path(d) / "say.wav"
        try:
            cmd = macsys.say_cmd(text, out, voice_cfg.get("_gender") or "", speed)
            if not cmd:
                raise RuntimeError("на этом Mac нет русского голоса системы")
            r = subprocess.run(cmd, capture_output=True, timeout=60)
            data = out.read_bytes() if out.exists() else b""
            if r.returncode != 0 or len(data) < 64:
                raise RuntimeError("голос Mac не сработал" + (f": {r.stderr.decode(errors='replace')[-200:]}" if r.stderr else ""))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        idx = data.find(b"data")
        rate = int.from_bytes(data[24:28], "little") if data[:4] == b"RIFF" else 22050
        yield rate, data[idx + 8:] if idx >= 0 else data


_RATE_SEEN = {}          # №600: какую частоту на самом деле отдаёт свой сервер голоса (адрес|модель|голос → Гц или 0)
_AUDIO_MAGIC = (b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"OggS", b"fLaC")


def _rate_from_headers(headers):
    """Частота звука из ответа сервера: «audio/pcm; rate=48000», «audio/L16;rate=48000», X-Sample-Rate… -> Гц или None."""
    ct = headers.get("content-type", "") or ""
    m = re.search(r"(?:^|;)\s*(?:rate|samplerate|sample_rate|sample-rate)\s*=\s*(\d{4,6})", ct, re.I)
    if m:
        return int(m.group(1))
    for h in ("x-sample-rate", "sample-rate", "x-audio-sample-rate", "x-samplerate"):
        v = (headers.get(h) or "").strip()
        if v.isdigit() and 4000 <= int(v) <= 192000:
            return int(v)
    return None


class _NeedWav(Exception):
    """Сервер не умеет PCM (400 «Only wav and mp3») или прислал mp3/ogg вместо PCM — повторить запрос с форматом WAV."""


def voice_gender(voice_cfg):
    """Пол голоса персонажа: явно выбранный мужской или женский голос Piper (человек выбирал голос — это его выбор) —
    иначе пол персонажа. -> "male" | "female" | ""."""
    vc = voice_cfg or {}
    pv = str(vc.get("piper") or "")
    try:
        from personas import PIPER_VOICES
        title = PIPER_VOICES.get(pv, "")
    except Exception:  # noqa: BLE001
        title = ""
    if "мужск" in title:
        return "male"
    if "женск" in title:
        return "female"
    g = vc.get("_gender")
    return g if g in ("male", "female") else ""


class RemoteTTS:
    """OpenAI-совместимый /audio/speech (base_url — с /v1) с потоковым PCM. Понимает три формы ответа: сырой PCM
    (частота — из заголовков ответа, иначе из настройки sample_rate, по умолчанию 24 кГц, как у OpenAI), WAV (частота
    из заголовка) и SSE с base64-кусками (vLLM-Omni и шлюзы). cfg["extra"] дописывается в тело запроса как есть.
    №600 (07.11, свой сервер голоса, Silero «kseniya»/«aidar»): «озвучка делает крайне низкий голос, будто pitch 0,5».
    Сервер отдавал сырой PCM 48 кГц, а мы играли его как 24 кГц — вдвое медленнее и на октаву ниже. Теперь: частота из
    заголовков; нет её — свой сервер один раз спрашиваем тот же текст в WAV и берём частоту из его заголовка; сервер не
    умеет PCM или прислал mp3 — сами просим WAV."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.name = f"Удалённый ({cfg.get('base_url', '')})"

    def _own_server(self):
        """Свой сервер человека (не служба голосов Dewiar) и частота в настройке не менялась — её стоит проверить."""
        c = self.cfg
        if self._cloud():
            return False
        return int(c.get("sample_rate") or 24000) == 24000 and "response_format" not in (c.get("extra") or {})

    def _cloud(self):
        c = self.cfg
        return bool(c.get("cloud") or c.get("from_account") or "dewiar.pro" in str(c.get("base_url") or ""))

    def _wait(self, body):
        """Сколько ждать голос сервера: фраза — 15 с, длинный текст (голосовое в Telegram одним куском) — дольше; запасного голоса нет (alone) — минуту."""
        return 60 if getattr(self, "alone", False) else min(60, CLOUD_WAIT_S + len(str(body.get("input") or "")) / 25)

    def _post(self, body):
        import httpx
        c = self.cfg
        headers = {"Content-Type": "application/json"}
        if c.get("api_key"):
            headers["Authorization"] = f"Bearer {c['api_key']}"
        from llm import api_base                       # №1325: адрес сайта сервиса -> его API (как в «Слухе» и «Мозге»)
        return httpx.stream("POST", api_base(c["base_url"]) + "/audio/speech", json=body, headers=headers,
                            timeout=httpx.Timeout(10, read=self._wait(body)) if self._cloud() else httpx.Timeout(30, read=60))

    def _learn_rate(self, body, key):
        """Один раз на сервер и голос: тот же текст в WAV — частота из его заголовка (0 — не узнали)."""
        got = 0
        try:
            with self._post(dict(body, response_format="wav", stream=False)) as r:
                if r.status_code < 400:
                    head = b""
                    for chunk in r.iter_bytes(4096):
                        head += chunk
                        if len(head) >= 44:
                            break
                    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
                        got = int.from_bytes(head[24:28], "little")
        except Exception as e:  # noqa: BLE001 — не узнали — играем с частотой из настройки
            log.debug("частота голоса сервера: %s", e)
        _RATE_SEEN[key] = got if 4000 <= got <= 192000 else 0
        if _RATE_SEEN[key] and _RATE_SEEN[key] != int(self.cfg.get("sample_rate") or 24000):
            log.info("🗣 Сервер голоса отдаёт звук %d Гц (в настройке %s) — играю с его частотой", got,
                     self.cfg.get("sample_rate") or 24000)
        return _RATE_SEEN[key]

    def synth(self, text, voice_cfg, speed=1.0):
        c = self.cfg
        g = voice_gender(voice_cfg)
        own = c.get("voice_f") if g == "female" else c.get("voice_m")   # голос героинь / героев с сервера
        # русский (или одни цифры: ответ «14:10» целиком — без букв, отзыв 16.10 «ствисе»): числа словами и здесь — служба голосов старой
        if re.search(r"[А-Яа-яЁё]", text or "") or (re.search(r"\d", text or "") and not re.search(r"[A-Za-z]", text or "")):
            from speechnorm import speech_norm                   # версии читала цифры странными звуками (отзыв 15.10)
            text = speech_norm(text, latin=False) or text
        else:                                                    # №561: кавычки, «!!!» и разметку голос не читает
            from speechnorm import speech_clean
            text = speech_clean(text) or text
        # владелец 22.11: «голос выбирал мужской, а слышу женский» — поле «Голос на сервере» пустое, и уходил «alloy»
        # (у службы голосов — женский). Пусто — голос по полу: мужской персонаж или выбран мужской Piper — мужской
        body = {"model": c.get("model") or "tts-1", "input": text,
                "voice": own or voice_cfg.get("remote") or ("onyx" if g == "male" else "nova"),
                "response_format": "pcm", "stream": True, "speed": speed}
        if g in ("male", "female"):
            body["gender"] = g
        if voice_cfg.get("_pid"):                         # служба голосов Dewiar даёт персонажу его собственный голос
            body["persona"] = voice_cfg["_pid"]
        tn = voice_cfg.get("_tone")
        if tn and self._cloud():
            from tone import INSTRUCT                     # эмоции (19.11): манера на эту фразу — только службе голосов Dewiar
            if tn in INSTRUCT:
                body["instruct"] = INSTRUCT[tn]
        extra = dict(c.get("extra") or {})
        # 0.96: «language: Russian» в настройках по умолчанию — а фраза английская (программа по-английски или английская
        # вставка): служба голосов читала бы её как русскую. Английский текст — английским
        if str(extra.get("language") or "").lower() in ("russian", "ru") and re.search(r"[A-Za-z]", text or "") \
                and not re.search(r"[А-Яа-яЁё]", text or ""):
            extra["language"] = "English"
        body.update(extra)
        key = f"{c.get('base_url')}|{body.get('model')}|{body.get('voice')}"
        if _RATE_SEEN.get(key) == -1:                      # этот сервер PCM не умеет — сразу WAV
            body["response_format"] = "wav"
        import httpx
        try:
            yield from self._stream(body, key, retry=body["response_format"] == "pcm")
        except httpx.TimeoutException as e:
            if not self._cloud():
                raise
            raise VoiceDown(f"голос сервера молчит дольше {self._wait(body):.0f} с") from e
        except _NeedWav:
            _RATE_SEEN[key] = -1
            log.info("🗣 Сервер голоса не отдаёт PCM — прошу WAV")
            yield from self._stream(dict(body, response_format="wav"), key, retry=False)

    def _stream(self, body, key, retry):
        rate = int(self.cfg.get("sample_rate") or 24000)
        sent = False
        with self._post(body) as r:
            if r.status_code >= 400:
                r.read()
                if retry and r.status_code in (400, 415, 422) and re.search(r"format|wav|pcm", r.text or "", re.I):
                    raise _NeedWav()
                raise RuntimeError(f"TTS-сервер ответил {r.status_code}: {r.text[:200]}")
            ctype = r.headers.get("content-type", "")
            told = _rate_from_headers(r.headers)
            if told:
                rate = told
            if "event-stream" in ctype:
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload in ("", "[DONE]"):
                        continue
                    try:
                        obj = json.loads(payload)
                        b64 = obj.get("audio") or obj.get("delta") or obj.get("data") or ""
                    except ValueError:
                        b64 = payload
                    if b64:
                        yield rate, base64.b64decode(b64)
                return
            head, carry = b"", b""
            for chunk in r.iter_bytes(4096):
                if head is not None:
                    head += chunk
                    if len(head) < 44:
                        continue
                    if head[:4] == b"RIFF":
                        rate = int.from_bytes(head[24:28], "little")
                        i = head.find(b"data")
                        chunk = head[i + 8:] if i >= 0 else head[44:]
                    elif retry and head.startswith(_AUDIO_MAGIC) and not sent:
                        raise _NeedWav()                   # mp3/ogg вместо PCM — играть его как PCM нельзя (шум)
                    else:
                        if not told and self._own_server():
                            seen = _RATE_SEEN.get(key)
                            if seen is None:
                                seen = self._learn_rate(body, key)
                            if seen and seen > 0:
                                rate = seen
                        chunk = head
                    head = None
                chunk = carry + chunk
                if len(chunk) % 2:                     # куски сети режут сэмпл пополам — нечётный байт ждёт следующего
                    carry, chunk = chunk[-1:], chunk[:-1]
                else:
                    carry = b""
                if chunk:
                    sent = True
                    yield rate, chunk
            if head:
                yield rate, head[:len(head) // 2 * 2]


class ElevenTTS(RemoteTTS):
    """ElevenLabs своим ключом: потоковый PCM 24 кГц (/v1/text-to-speech/{голос}/stream, заголовок xi-api-key). Голос — героини
    или героя (cfg voice_f / voice_m, по умолчанию Sarah и George из стандартных голосов ElevenLabs). Платит человек сам по
    своему тарифу; не отвечает — цепочка переходит на Piper (engine_remote._engines_for_speech)."""
    VOICES = {"female": "EXAVITQu4vr4xnSDxMaL", "male": "JBFqnCBsd6RMkjVDRZzb"}
    URL = "https://api.elevenlabs.io/v1/text-to-speech/{vid}/stream"

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.name = "ElevenLabs"

    def synth(self, text, voice_cfg, speed=1.0):
        import httpx
        from urllib.parse import quote
        c = self.cfg
        fem = voice_cfg.get("_gender") == "female"
        vid = (c.get("voice_f") if fem else c.get("voice_m")) or self.VOICES["female" if fem else "male"]
        from speechnorm import speech_clean                      # №561: кавычки, «!!!» и разметку голос не читает
        text = speech_clean(text) or text
        body = {"text": text, "model_id": c.get("model") or "eleven_flash_v2_5",
                "voice_settings": {"speed": max(0.7, min(1.2, float(speed or 1.0)))}}
        with httpx.stream("POST", self.URL.format(vid=quote(vid, safe="")), params={"output_format": "pcm_24000"}, json=body,
                          headers={"xi-api-key": c.get("api_key", ""), "Content-Type": "application/json"},
                          timeout=httpx.Timeout(30, read=60)) as r:
            if r.status_code >= 400:
                r.read()
                raise RuntimeError(f"ElevenLabs ответил {r.status_code}: {r.text[:200]}")
            carry = b""
            for chunk in r.iter_bytes(4096):
                chunk = carry + chunk
                if len(chunk) % 2:                     # сэмпл разрезан сетью пополам — нечётный байт ждёт следующего
                    carry, chunk = chunk[-1:], chunk[:-1]
                else:
                    carry = b""
                if chunk:
                    yield 24000, chunk
