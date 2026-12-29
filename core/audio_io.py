"""Звук: эхоподавление (EchoCancel), микрофон (Capture), воспроизведение (Player), сигналы (tone, alarm_tone).

Linux: слушаем не сырой микрофон, а виртуальный dewiar_mic с эхоподавлением WebRTC (module-echo-cancel в
PipeWire/PulseAudio), а голос играем в парный dewiar_out. Система знает, что звучит из колонок, и вычитает это из
микрофона — ассистент не слышит сам себя, и его можно перебить. Модуль живёт только на время работы.
Без эхоподавления (и всегда в Windows) — полудуплекс: пока ассистент говорит, микрофон не слушаем.
Способы доступа к звуку (_backend): libpulse (pulse.py) → утилиты parec/pacat → sounddevice; кадры — 16 кГц int16.
"""

import logging
import math
import os
import sys
import shutil
import subprocess
import queue
import re
import threading
import time
import wave

import numpy as np

import pulse

log = logging.getLogger("dewiar.audio")

RATE = 16000
FRAME = 512                         # 32 мс — родной размер кадра Silero VAD
AEC_SOURCE = "dewiar_mic"
AEC_SINK = "dewiar_out"
# Аналоговая АРУ WebRTC сама крутит громкость микрофона в системе и часто опускает её до 30 % —
# ассистент перестаёт слышать имя. Выключаем её, оставляя мягкое цифровое усиление тихой речи.
AEC_ARGS = 'aec_args="analog_gain_control=0 digital_gain_control=1"'


def _run(cmd, timeout=5):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)


WIN = os.name == "nt"
MAC = sys.platform == "darwin"


def _backend():
    """libpulse напрямую (есть в любой Ubuntu) → утилиты pulseaudio-utils → sounddevice (Windows)."""
    forced = os.environ.get("DEWIAR_AUDIO_BACKEND", "")
    if forced:
        return forced
    if WIN or MAC:                      # macOS: PulseAudio из Homebrew бывает наполовину (пакет 20.10: «dlopen libpulse.so.0») —
        return "sounddevice"            # CoreAudio через sounddevice надёжнее
    if pulse.available():
        return "libpulse"
    return "cli" if shutil.which("parec") and shutil.which("pacat") else "sounddevice"


def _pulsectl_ok():
    """Управлять устройствами через pulsectl, а не pactl: есть пакет и способ доступа не переопределён вручную."""
    if WIN or MAC:
        return False
    try:
        import pulsectl  # noqa: F401
        return os.environ.get("DEWIAR_AUDIO_BACKEND", "libpulse") == "libpulse"
    except ImportError:
        return False


# PortAudio (Windows) читает список устройств один раз — при первом import sounddevice. Микрофон, подключённый позже,
# не виден, а номер отключённого даёт «device ID out of range» (MME 2) или «Undefined external error» (MME 1) —
# отчёты 21.10 (№165, сбои аудиопотока). sd_refresh перечитывает список, когда ни один наш поток PortAudio не открыт.
_SD_LOCK, _SD_OPEN, _SD_AT = threading.RLock(), [0], [0.0]
_DEF_REFRESHED = [None]   # отпечаток микрофона по умолчанию при последнем перезапуске PortAudio (№1311)


def _sd_open(n):
    with _SD_LOCK:
        _SD_OPEN[0] = max(0, _SD_OPEN[0] + n)


def sd_refresh(force=False):
    """Перечитать устройства PortAudio. -> True, если перечитали. Не чаще раза в 3 с и только без открытых потоков:
    Pa_Terminate оборвал бы их."""
    import sounddevice as sd
    with _SD_LOCK:
        if _SD_OPEN[0] or (not force and time.monotonic() - _SD_AT[0] < 3):
            return False
        try:
            sd._terminate()
            sd._initialize()
        except Exception as e:  # noqa: BLE001
            log.warning("Список звуковых устройств не обновлён: %s", e)
            return False
        _SD_AT[0] = time.monotonic()
        return True


def _sd_devices():
    """Windows: устройства одного звукового API (того, что у микрофона по умолчанию — обычно MME: он сам приводит
    частоту к 16 кГц, а одно устройство в разных API иначе показалось бы несколько раз). Имя — его id в настройках."""
    import sounddevice as sd
    devs = sd.query_devices()
    try:
        api = devs[sd.default.device[0]]["hostapi"] if sd.default.device[0] >= 0 else 0
    except Exception:  # noqa: BLE001
        api = 0
    out = []
    for i, d in enumerate(devs):
        if d["hostapi"] != api:
            continue
        name = d["name"].strip()
        if d["max_input_channels"] > 0:
            out.append({"name": name, "description": name, "kind": "source", "index": i})
        if d["max_output_channels"] > 0:
            out.append({"name": name, "description": name, "kind": "sink", "index": i})
    return out


# Виртуальные микрофоны (звук программ, а не голос) и «переназначение» Windows (Sound Mapper — не устройство, а ссылка на
# устройство по умолчанию). №520 (04.11): гарнитура выключена — брали микрофон Windows по умолчанию, а им бывает Steam
# Streaming Microphone: «почти тишина» и подсказка без толку. Запасным берём настоящий микрофон.
VIRTUAL_MIC_RX = re.compile(
    r"virtual|vb-audio|cable output|voicemod|hitpaw|stereo mix|стерео ?микшер|what u hear|loopback|steam streaming|"
    r"voicemeeter|manycam", re.I)
MAPPER_RX = re.compile(r"sound mapper|переназначение звук|первичный драйвер", re.I)


def fallback_source(devs, default_name=""):
    """Выбранный микрофон недоступен — какой взять вместо него. devs — [{name, kind, index}] (_sd_devices),
    default_name — микрофон Windows по умолчанию. -> номер устройства или None (брать по умолчанию): по умолчанию —
    если он настоящий; виртуальный (Steam Streaming, VB-Cable…) — первый настоящий из списка."""
    if default_name and not VIRTUAL_MIC_RX.search(default_name) and not MAPPER_RX.search(default_name):
        return None
    real = [d for d in devs if d.get("kind") == "source" and not VIRTUAL_MIC_RX.search(d.get("name") or "")
            and not MAPPER_RX.search(d.get("name") or "")]
    return real[0].get("index") if real and default_name else None


def _sd_fallback():
    """Windows: номер микрофона взамен недоступного (fallback_source) или None — микрофон по умолчанию."""
    try:
        import sounddevice as sd
        di = sd.default.device[0]
        default_name = sd.query_devices(di)["name"] if di is not None and di >= 0 else ""
        return fallback_source(_sd_devices(), default_name)
    except Exception:  # noqa: BLE001
        return None


def win_default_input():
    """Windows: какой микрофон сейчас «по умолчанию» -> (сколько микрофонов, имя по умолчанию) или None (не Windows, ошибка).
    Через winmm (waveIn*, без COM — можно из любого потока, дёшево). Идея №134 (04.11): Bluetooth-гарнитура — выбрано
    «Системный по умолчанию», гарнитуру переподключили, Windows снова сделала её главной, а Dewiar «не слышит, пока не
    поменяешь микрофон туда-обратно»: поток остался на прежнем устройстве. По смене этого отпечатка слух переоткрывается.
    DEWIAR_FAKE_DEFMIC — «число|имя» для проверок не в Windows."""
    fake = os.environ.get("DEWIAR_FAKE_DEFMIC")
    if fake is not None:
        n, _, name = fake.partition("|")
        return (int(n or 0), name)
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class WAVEINCAPSW(ctypes.Structure):
            _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                        ("szPname", wintypes.WCHAR * 32), ("dwFormats", wintypes.DWORD), ("wChannels", wintypes.WORD),
                        ("wReserved1", wintypes.WORD)]
        mm = ctypes.windll.winmm
        n = int(mm.waveInGetNumDevs())
        dev, flags = wintypes.DWORD(0), wintypes.DWORD(0)
        name = ""
        # WAVE_MAPPER (-1), DRVM_MAPPER_PREFERRED_GET (0x2015): номер устройства, которое Windows считает главным
        if mm.waveInMessage(ctypes.c_void_p(-1 & 0xFFFFFFFFFFFFFFFF), 0x2015, ctypes.byref(dev), ctypes.byref(flags)) == 0 \
                and dev.value != 0xFFFFFFFF:
            caps = WAVEINCAPSW()
            if mm.waveInGetDevCapsW(ctypes.c_size_t(dev.value), ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                name = caps.szPname
        return (n, name)
    except Exception:  # noqa: BLE001
        return None


# Идея №165 (08.11): веб-камера с микрофоном — одно USB-устройство («HK 1080P Cam» и «Микрофон (4- HK 1080P Cam)»).
# Общие слова в именах ничего не значат: совпасть должно своё — модель, марка
_CAM_GENERIC = {"usb", "audio", "camera", "cam", "webcam", "web", "hd", "full", "fullhd", "microphone", "mic", "микрофон",
                "device", "video", "array", "input", "digital", "pro", "the", "for", "and", "integrated", "default",
                "по", "умолчанию", "камера", "веб", "встроенный", "встроенная", "набор", "микрофонов", "high", "definition"}


def _cam_tokens(name):
    s = re.sub(r"^\s*(?:микрофон|microphone|mic|headset|гарнитура)\s*\(", "(", name or "", flags=re.I)
    s = re.sub(r"(?<![\w-])\d+-\s+", " ", s)                 # «4- HK…» — номер экземпляра у Windows, не имя
    return {t for t in re.findall(r"[a-zа-яё0-9]+", s.lower()) if len(t) >= 2 and t not in _CAM_GENERIC}


def mic_shares_camera(mic, cam):
    """Микрофон — из той же веб-камеры? -> True, если в именах есть общее своё слово (модель, марка): «HK 1080P Cam» и
    «Микрофон (4- HK 1080P Cam)», «HD Pro Webcam C920» и «alsa_input.usb-046d_HD_Pro_Webcam_C920…»."""
    a, b = _cam_tokens(mic), _cam_tokens(cam)
    return bool(a and b and a & b)


def _sd_index(name, kind):
    """Имя из настроек → номер устройства (None — по умолчанию)."""
    if not name:
        return None
    try:
        for d in _sd_devices():
            if d["kind"] == kind and d["name"] == name:
                return d["index"]
    except Exception:  # noqa: BLE001
        pass
    warn_rare("missing:" + kind + name, "Устройство «%s» не найдено — беру устройство по умолчанию", name)
    return None


_WARN_AT = {}


def warn_rare(key, msg, *args, every=600):
    """Предупреждение в журнал, но одно и то же (key) — не чаще раза в every секунд: микрофон переоткрывается каждые 5 с,
    и без этого строка вытесняет весь журнал (пакеты 27.10 и 04.11)."""
    now = time.monotonic()
    if now - _WARN_AT.get(key, -1e9) > every:
        _WARN_AT[key] = now
        log.warning(msg, *args)


def list_devices():
    """-> [{"name", "description", "kind": "source" | "sink"}] — микрофоны и выходы, без наших dewiar_* и мониторов.
    Mac — тоже через PortAudio (CoreAudio): №840 (17.11) — список был пуст, в «Звук и поведение» — только «по умолчанию»."""
    if WIN or MAC:
        try:
            sd_refresh()                        # подключили микрофон после запуска — студия его увидит
            with _SD_LOCK:
                return [{k: d[k] for k in ("name", "description", "kind")} for d in _sd_devices()]
        except Exception as e:  # noqa: BLE001
            log.warning("Список звуковых устройств не получен: %s", e)
            return []
    if _pulsectl_ok():
        try:
            return pulse.list_devices()
        except Exception as e:  # noqa: BLE001
            log.warning("Список устройств через libpulse не получен: %s", e)
    out = []
    for kind in ("sources", "sinks"):
        code, text, _ = _run(["pactl", "list", kind])
        if code:
            continue
        name = None
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("Name:"):
                name = s.split(":", 1)[1].strip()
            elif s.startswith("Description:") and name:
                desc = s.split(":", 1)[1].strip()
                is_monitor = name.endswith(".monitor")
                if not name.startswith("dewiar_") and not is_monitor:
                    out.append({"name": name, "description": desc, "kind": kind[:-1]})
                name = None
    return out


class EchoCancel:
    """Загрузка и выгрузка module-echo-cancel. setup() -> True, если эхоподавление работает (своё или оставшееся
    от прошлого запуска, если тот завершился аварийно); False — работаем в полудуплексе."""

    def __init__(self):
        self.module_id = None
        self.active = False
        self.bt = False                     # звук идёт в Bluetooth-наушники: эха нет, модуль не грузим (№339)

    @staticmethod
    def _defaults():
        """-> (выход, вход) по умолчанию сервера звука или ("", "")."""
        try:
            if _pulsectl_ok():
                return pulse.defaults()
            code, text, _ = _run(["pactl", "info"])
            if code == 0:
                sink = re.search(r"^Default Sink:\s*(\S+)", text, re.M)
                src = re.search(r"^Default Source:\s*(\S+)", text, re.M)
                return (sink.group(1) if sink else ""), (src.group(1) if src else "")
        except Exception:  # noqa: BLE001
            pass
        return "", ""

    @staticmethod
    def _set_defaults(sink="", source=""):
        try:
            if _pulsectl_ok():
                pulse.set_defaults(sink, source)
                return
            if sink:
                _run(["pactl", "set-default-sink", sink])
            if source:
                _run(["pactl", "set-default-source", source])
        except Exception as e:  # noqa: BLE001
            log.warning("Не вернул звук по умолчанию (%s): %s", sink or source, e)

    def _keep_defaults(self, was):
        """№339 (19.11, Debian, Bluetooth): после загрузки модуля эхоподавления сервер звука иногда делает его выход и вход
        «по умолчанию» (module-switch-on-connect) — весь звук компьютера шёл через Dewiar и пропадал, когда наушники меняли
        профиль. Лира играет в свой выход по имени, поэтому общий выход и вход возвращаем как были."""
        sink0, src0 = was
        sink1, src1 = self._defaults()
        back_sink = sink0 if sink0 and sink1 == AEC_SINK and sink0 != AEC_SINK else ""
        back_src = src0 if src0 and src1 == AEC_SOURCE and src0 != AEC_SOURCE else ""
        if back_sink or back_src:
            self._set_defaults(back_sink, back_src)
            log.info("Эхоподавление: звук компьютера по умолчанию оставлен прежним (%s)", ", ".join(x for x in (back_sink, back_src) if x))

    def setup(self, source_master="", sink_master=""):
        if MAC:
            if not getattr(EchoCancel, "_said", False):
                log.info("Mac: эхоподавления для программ нет — пока ассистент говорит, микрофон не слушаем "
                         "(в наушниках включите «Я в наушниках»)")
                EchoCancel._said = True
            return False
        if WIN:
            if not getattr(EchoCancel, "_said", False):     # один раз, а не при каждом переподключении микрофона
                log.info("Windows: системного эхоподавления нет — пока ассистент говорит, микрофон не слушаем "
                         "(в наушниках включите «Я в наушниках»)")
                EchoCancel._said = True
            return False
        was = self._defaults()
        if "bluez" in (sink_master or was[0]).lower():
            # №339: Bluetooth-наушники — эха нет, а модуль поверх них при смене профиля (микрофон наушников) оставлял
            # компьютер без звука. Слушаем как в наушниках: можно перебивать, модуль не грузим
            if not self.bt:
                log.info("Звук — в Bluetooth-наушники (%s): эхоподавление не нужно, звук компьютера не трогаю", sink_master or was[0])
            self.bt = True
            return False
        self.bt = False
        if _pulsectl_ok():
            try:
                if pulse.has_source(AEC_SOURCE):
                    log.info("Эхоподавление уже загружено (остался модуль от прошлого запуска) — использую его")
                    self.active = True
                    return True
                args = (f"aec_method=webrtc source_name={AEC_SOURCE} sink_name={AEC_SINK} "
                        "source_properties=device.description=Dewiar-mic sink_properties=device.description=Dewiar-voice")
                if source_master:
                    args += f" source_master={source_master}"
                if sink_master:
                    args += f" sink_master={sink_master}"
                try:
                    self.module_id = str(pulse.load_module("module-echo-cancel", args + " " + AEC_ARGS))
                except Exception:  # noqa: BLE001 — сервер не понял настройки усиления (AEC_ARGS): загружаем без них
                    self.module_id = str(pulse.load_module("module-echo-cancel", args))
                self.active = True
                self._keep_defaults(was)
                log.info("Эхоподавление WebRTC включено (модуль %s)", self.module_id)
                return True
            except Exception as e:  # noqa: BLE001
                log.warning("Не удалось включить эхоподавление (%s) — работаю в полудуплексе", e)
                return False
        if not shutil.which("pactl"):
            log.warning("Нет pactl (pulseaudio-utils) — работаю без эхоподавления")
            return False
        code, text, _ = _run(["pactl", "list", "short", "sources"])
        if code == 0 and AEC_SOURCE in text:
            log.info("Эхоподавление уже загружено (остался модуль от прошлого запуска) — использую его")
            self.active = True
            return True
        args = ["pactl", "load-module", "module-echo-cancel", "aec_method=webrtc",
                f"source_name={AEC_SOURCE}", f"sink_name={AEC_SINK}",
                "source_properties=device.description=Dewiar-микрофон",
                "sink_properties=device.description=Dewiar-голос"]
        if source_master:
            args.append(f"source_master={source_master}")
        if sink_master:
            args.append(f"sink_master={sink_master}")
        code, text, err = _run(args + [AEC_ARGS], timeout=10)
        if code != 0:
            code, text, err = _run(args, timeout=10)
        if code != 0:
            log.warning("Не удалось включить эхоподавление (%s) — работаю в полудуплексе", err or text)
            return False
        self.module_id = text.strip()
        self.active = True
        self._keep_defaults(was)
        log.info("Эхоподавление WebRTC включено (модуль %s)", self.module_id)
        return True

    def _left(self):
        """Модуль остался от прошлого запуска (программу закрыли аварийно): номера у нас нет — найти по имени источника, иначе
        «обновить эхоподавление» после сна ничего не обновляло (рецензия 1.2.26)."""
        if WIN or MAC or not self.active:
            return ""
        code, text, _ = _run(["pactl", "list", "short", "modules"]) if shutil.which("pactl") else (1, "", "")
        rows = [x.split("\t") for x in text.splitlines()] if code == 0 else pulse.modules() if _pulsectl_ok() else []
        return next((r[0] for r in rows if len(r) > 2 and r[1] == "module-echo-cancel" and f"source_name={AEC_SOURCE}" in r[2].split()), "")

    def teardown(self, left=False):
        """left — обновление звука: выгрузить и модуль от прошлого запуска. При выходе — только свой: он может быть у второй копии."""
        if left and not self.module_id:
            self.module_id = self._left()
        if self.module_id:
            try:
                if _pulsectl_ok():
                    pulse.unload_module(self.module_id)
                else:
                    _run(["pactl", "unload-module", self.module_id])
            except Exception as e:  # noqa: BLE001
                log.warning("Модуль эхоподавления не выгружен: %s", e)
            log.info("Эхоподавление выключено")
        self.module_id, self.active = None, False


class _Resample:
    """Кадры int16 любой частоты и числа каналов → 16 кГц моно, кусками по FRAME сэмплов (№1132: микрофон, который
    открывается только в родном формате). Сглаживание (скользящее среднее на шаг) перед прореживанием — чтобы высокие
    частоты не подмешивались в речь; линейная интерполяция с переносом дробной позиции между кусками."""

    def __init__(self, rate, channels):
        self.r, self.ch = float(rate) / RATE, max(1, int(channels))
        self.k = max(1, int(round(self.r)))
        self.buf = np.zeros(0, np.float32)
        self.tail = np.zeros(self.k - 1, np.float32)
        self.pos = 0.0
        self.out = b""

    def feed(self, data):
        x = np.frombuffer(data, np.int16).astype(np.float32)
        if self.ch > 1:
            x = x[: len(x) // self.ch * self.ch].reshape(-1, self.ch).mean(axis=1)
        if self.k > 1:
            y = np.concatenate([self.tail, x])
            self.tail = y[-(self.k - 1):]
            x = np.convolve(y, np.ones(self.k, np.float32) / self.k, "valid")
        self.buf = np.concatenate([self.buf, x])
        n = int((len(self.buf) - 1 - self.pos) // self.r) + 1 if len(self.buf) > self.pos + 1 else 0
        if n > 0:
            idx = self.pos + np.arange(n) * self.r
            y = np.interp(idx, np.arange(len(self.buf)), self.buf)
            nxt = self.pos + n * self.r
            drop = min(int(nxt), len(self.buf))
            self.buf, self.pos = self.buf[drop:], nxt - drop
            self.out += np.clip(np.round(y), -32768, 32767).astype(np.int16).tobytes()
        need, chunks = FRAME * 2, []
        while len(self.out) >= need:
            chunks.append(self.out[:need])
            self.out = self.out[need:]
        return chunks


def _sd_native(name, put):
    """Windows: тот же микрофон через WASAPI (или DirectSound) в его родном формате -> (поток, подпись) или None.
    name — имя из списка MME («» — микрофон по умолчанию этого API); put(bytes) — куда отдавать кадры 16 кГц."""
    import sounddevice as sd
    try:
        apis, devs = sd.query_hostapis(), sd.query_devices()
    except Exception:  # noqa: BLE001
        return None
    base = (name or "").strip()
    # №1497 (16.12, Windows 10): выбранного микрофона (веб-камера Creative) нет, а «по умолчанию» MME не открывал («MME
    # error 11») — и запасного пути не было: выбранного нет и в WASAPI. Нет выбранного — микрофон по умолчанию этого API
    # (как и MME берёт «по умолчанию», когда выбранного нет)
    for want in ("wasapi", "directsound"):
        for ai, api in enumerate(apis):
            if want not in str(api.get("name", "")).lower():
                continue
            ins = [i for i, d in enumerate(devs) if d.get("hostapi") == ai and d.get("max_input_channels", 0) > 0]
            cands = [i for i in ins if base and (devs[i]["name"].strip().startswith(base) or base.startswith(devs[i]["name"].strip()))]
            # выбранный по имени есть в каком-то API — сначала он (DirectSound по имени раньше WASAPI «по умолчанию», ревью 1.1.91)
            named_any = base and any(d.get("max_input_channels", 0) > 0 and (d["name"].strip().startswith(base) or base.startswith(d["name"].strip()))
                                     for j, d in enumerate(devs) if any(w in str(apis[d.get("hostapi", 0)].get("name", "")).lower() for w in ("wasapi", "directsound")))
            if not cands and not named_any:
                cands = [i for i in ins if i == api.get("default_input_device")]
            for i in cands:
                d = devs[i]
                rate = int(d.get("default_samplerate") or 48000)
                for ch in dict.fromkeys((1, min(2, int(d["max_input_channels"])), int(d["max_input_channels"]))):
                    rs = _Resample(rate, ch)

                    def cb(data, *_, rs=rs):
                        for c in rs.feed(bytes(data)):
                            put(c)
                    try:
                        st = sd.RawInputStream(samplerate=rate, blocksize=0, channels=ch, dtype="int16", callback=cb, device=i)
                    except Exception:  # noqa: BLE001 — другой формат или устройство
                        continue
                    log.info("Микрофон «%s» открыт через %s: %d Гц, каналов %d — привожу к 16 кГц", d["name"], api["name"], rate, ch)
                    return st, d["name"].strip() + f" ({api['name']})"
    return None


class Capture:
    """Поток кадров int16 по 512 сэмплов 16 кГц. Источник — libpulse напрямую, запасные —
    parec и sounddevice, для тестов — WAV-файл."""

    def __init__(self, device="", wav_path=None, realtime=True):
        self.device, self.wav_path, self.realtime = device, wav_path, realtime
        self.proc = None
        self.stream = None
        self._sd_q = None
        self.pa = None
        self._pa_lock = threading.Lock()
        self.def_sig = None              # №134: какой микрофон Windows был «по умолчанию», когда открыли (win_default_input)

    def open(self):
        if self.wav_path:
            w = wave.open(str(self.wav_path), "rb")
            assert w.getframerate() == RATE and w.getnchannels() == 1 and w.getsampwidth() == 2
            self._wav = w
            self._t0 = time.monotonic()
            self._n = 0
            return "файл " + str(self.wav_path)
        backend = _backend()
        if backend == "libpulse":
            try:
                self.pa = pulse.SimpleStream(RATE, True, device=self.device, name="Dewiar: слушаю", latency_ms=30)
                return self.device or "микрофон по умолчанию"
            except (OSError, pulse.PulseError) as e:
                log.warning("libpulse: микрофон не открылся (%s), пробую запасные способы", e)
                if self.device:                 # выбранный микрофон не подменяем другим — ошибку видно в окне
                    raise
        if backend in ("libpulse", "cli") and shutil.which("parec"):
            cmd = ["parec", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1",
                   "--latency-msec=30", "--client-name=Dewiar"]
            if self.device:
                cmd.append(f"--device={self.device}")
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
            return self.device or "микрофон по умолчанию"
        import queue
        import sounddevice as sd
        self._sd_q = queue.Queue(maxsize=200)

        def cb(data, *_):
            try:
                self._sd_q.put_nowait(bytes(data))
            except queue.Full:                  # ядро не успевает — старый кадр не нужен
                pass
        mk = lambda i: sd.RawInputStream(samplerate=RATE, blocksize=FRAME, channels=1, dtype="int16", callback=cb, device=i)
        label = self.device or "микрофон по умолчанию"
        if not self.device and (os.name == "nt" or os.environ.get("DEWIAR_FAKE_DEFMIC") is not None):
            # №134: «по умолчанию» — каждый раз заново спросить Windows, какой он сейчас (PortAudio помнит список с запуска:
            # переподключённая гарнитура для него — не главная, и поток вставал на прежний микрофон).
            # №1311 (04.12, Windows 10, «нет связи с ядром»): ядро падало с 0xC0000374 (порча памяти) — 25 раз за три дня,
            # в последний раз на «удержании»: микрофон выключен, и каждое нажатие открывало его заново, а открытие каждый раз
            # перезапускало PortAudio (Pa_Terminate/Pa_Initialize). Перезапуск — только когда Windows сменила микрофон по
            # умолчанию (отпечаток winmm), а не на каждое открытие
            sig = win_default_input()
            if sig is None or sig != _DEF_REFRESHED[0]:
                if sd_refresh(force=True) or sig is None:
                    _DEF_REFRESHED[0] = sig
            self.def_sig = sig
        with _SD_LOCK:
            try:
                idx = _sd_index(self.device, "source")
                if idx is None and self.device:        # выбранного нет в списке — не виртуальный «по умолчанию» (№520)
                    idx = _sd_fallback()
                self.stream = mk(idx)
            except sd.PortAudioError as e:     # номер устарел (микрофон отключили, переподключили) — перечитать список
                # пакет 27.10 (№293, №307): без микрофона эта строка шла каждые 5 с — 1400 строк вытесняли весь журнал.
                # Одна и та же ошибка — раз в 10 минут
                warn_rare("open:" + str(e), "Микрофон не открылся (%s) — перечитываю список устройств", e)
                sd_refresh(force=True)
                idx = _sd_index(self.device, "source")
                try:
                    self.stream = mk(idx)
                except sd.PortAudioError:
                    if idx is None:                     # по умолчанию тоже не открылся — тот же микрофон в родном формате
                        got = _sd_native(self.device, cb)
                        if not got:
                            raise
                        self.stream, label = got
                        self.stream.start()
                        _sd_open(1)
                        return label
                    # №520 (04.11): гарнитура выключена — и эта строка шла каждые 5 с: раз в 10 минут; взамен — настоящий
                    # микрофон, а не виртуальный Steam Streaming, если он стоит в Windows по умолчанию
                    alt = _sd_fallback()
                    warn_rare("fallback:" + str(self.device), "«%s» недоступен — беру %s", self.device,
                              "другой настоящий микрофон" if alt is not None else "микрофон по умолчанию")
                    try:
                        self.stream = mk(alt)
                        label = "микрофон по умолчанию (выбранный недоступен)"
                    except sd.PortAudioError:
                        # №1132 (27.11, Windows 11, Logitech C525): MME не открывает микрофон веб-камеры с 16 кГц
                        # («MME error 11» — неверный параметр), а Chrome его слышит — через WASAPI в родном формате
                        # устройства. Так же: WASAPI, родная частота и каналы, к 16 кГц моно приводим сами (_Resample)
                        got = _sd_native(self.device, cb)
                        if not got:
                            raise
                        self.stream, label = got
            self.stream.start()
            _sd_open(1)
        return label

    def _inbox(self, d, data):
        """Проверки (DEWIAR_WAV_INBOX): вместо тишины WAV — фразы, которые проверка кладёт в папку (*.wav, 16 кГц mono)
        по ходу разговора; сыграв фразу, файл убираем. Так проверка говорит, когда ей нужно, а не по часам заранее."""
        cur = getattr(self, "_say", None)
        if cur is None:
            try:
                names = sorted(n for n in os.listdir(d) if n.endswith(".wav"))
            except OSError:
                names = []
            if not names:
                return data
            p = os.path.join(d, names[0])
            try:
                w = wave.open(p, "rb")
                cur = self._say = (w.readframes(w.getnframes()), 0)
                w.close()
            except (OSError, EOFError, wave.Error):
                cur = None
            try:
                os.remove(p)
            except OSError:
                pass
            if cur is None:
                return data
        pcm, i = cur
        chunk = pcm[i:i + len(data)]
        self._say = (pcm, i + len(data)) if i + len(data) < len(pcm) else None
        return chunk + data[len(chunk):]

    def read(self) -> bytes:
        """Блокирующее чтение одного кадра. b"" — источник закончился/упал."""
        need = FRAME * 2
        if self.wav_path:
            data = self._wav.readframes(FRAME)
            if len(data) < need:
                return b""
            inbox = os.environ.get("DEWIAR_WAV_INBOX")
            if inbox:                                     # проверки «Базовый разговор»: фраза человека — когда её положили
                data = self._inbox(inbox, data)
            self._n += FRAME
            if self.realtime:
                lag = self._t0 + self._n / RATE - time.monotonic()
                if lag > 0:
                    time.sleep(lag)
            return data
        if self.pa is not None:
            with self._pa_lock:
                if self.pa is None:
                    return b""
                try:
                    return self.pa.read(need)
                except pulse.PulseError as e:
                    log.warning("libpulse: %s", e)
                    return b""
        if self.proc:
            buf = b""
            while len(buf) < need:
                chunk = self.proc.stdout.read(need - len(buf))
                if not chunk:
                    return b""
                buf += chunk
            return buf
        import queue
        try:
            return self._sd_q.get(timeout=2)
        except queue.Empty:                     # микрофон отключили — пусть ядро переоткроет
            log.warning("Микрофон молчит больше 2 секунд")
            return b""

    def close(self):
        if self.pa is not None:
            with self._pa_lock:          # ждём конца текущего чтения (≤ 32 мс)
                pa, self.pa = self.pa, None
                if pa:
                    pa.close()
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc = None
        with _SD_LOCK:                                   # ревью 1.1.61: обмен — под замком (закрывают двое — не дважды)
            s, self.stream = self.stream, None
        if s:
            # №1397 (09.12, тот же компьютер, что №1311: 0xC0000374 после «удержания» — закрыли микрофон, и через секунду
            # заговорил ответ): PortAudio не терпит открытия одного потока, пока другой закрывается в другом потоке.
            # Открытия уже шли под _SD_LOCK, закрытия — нет; теперь и они
            with _SD_LOCK:
                try:
                    getattr(s, "abort", s.stop)()    # не stop: хвост микрофона не нужен, а stop на выдернутом устройстве висит
                    s.close()
                finally:
                    _sd_open(-1)


class LoopbackCapture:
    """Звук компьютера — то, что играет в колонках или наушниках (голос собеседника в онлайн-встрече), для суфлёра
    (core/prompter.py). Те же кадры, что у Capture: 512 сэмплов 16 кГц int16. Linux — монитор устройства вывода по
    умолчанию (@DEFAULT_MONITOR@ в PulseAudio/PipeWire) через Capture; Windows — WASAPI loopback (библиотека soundcard);
    для проверок — WAV-файл (wav_path). open() -> что слушаем; нет способа — RuntimeError с понятным текстом."""

    def __init__(self, wav_path=None):
        self.wav_path = wav_path
        self._cap = None
        self._rec = None
        self._ctx = None

    def open(self):
        if self.wav_path or os.name != "nt":
            self._cap = Capture(device="" if self.wav_path else "@DEFAULT_MONITOR@", wav_path=self.wav_path)
            got = self._cap.open()
            return got if self.wav_path else "звук компьютера"
        try:
            import soundcard as sc
        except Exception as e:  # noqa: BLE001
            raise RuntimeError("для звука компьютера нужна библиотека soundcard — обновите Dewiar") from e
        spk = sc.default_speaker()
        mic = sc.get_microphone(id=str(spk.name), include_loopback=True)
        self._ctx = mic.recorder(samplerate=RATE, channels=1, blocksize=FRAME)
        self._rec = self._ctx.__enter__()
        return "звук компьютера: " + spk.name

    def read(self) -> bytes:
        if self._cap is not None:
            return self._cap.read()
        if self._rec is None:
            return b""
        try:
            a = self._rec.record(numframes=FRAME)
        except Exception as e:  # noqa: BLE001 — устройство вывода сменили или отключили
            log.warning("Звук компьютера: %s", e)
            return b""
        a = np.asarray(a, dtype=np.float32).reshape(-1)
        return (np.clip(a, -1.0, 1.0) * 32767).astype(np.int16).tobytes()

    def close(self):
        if self._cap is not None:
            self._cap.close()
            self._cap = None
        if self._ctx is not None:
            try:
                self._ctx.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
            self._ctx = self._rec = None


class AudioOutError(Exception):
    """Вывод звука не открылся: нет устройства, занято, выключено."""


# №521, №523 (04.11, Windows, звук на HDMI монитора): ядро падало без строчки в журнале сразу после «первые слова модели» —
# в тот миг, когда начинал звучать голос; падение внутри драйвера звука не поймать из Python. Пока звучит голос через
# PortAudio, лежит файл-метка с именем устройства; ядро упало — метка осталась, и следующий запуск это видит
# (engine_audio._out_crash_check: дважды подряд — звук на устройство по умолчанию). OUT_MARK задаёт ядро; None — не пишем.
OUT_MARK = [None]
_OUT_LIVE = [0]


def _mark_out(n, device=""):
    p = OUT_MARK[0]
    if p is None:
        return
    with _SD_LOCK:
        _OUT_LIVE[0] = max(0, _OUT_LIVE[0] + n)
        try:
            if n > 0 and _OUT_LIVE[0] == 1:
                p.write_text(device or "-", encoding="utf-8")
            elif _OUT_LIVE[0] == 0:
                p.unlink(missing_ok=True)
        except OSError:
            pass


def out_crash_marker(path):
    """Метка прошлого запуска (_mark_out) -> устройство вывода, через которое звучал голос, когда ядро оборвалось
    ("" — по умолчанию), или None — метки нет (прошлый запуск закончился нормально). Метку убирает."""
    try:
        dev = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        path.unlink()
    except OSError:
        pass
    return "" if dev == "-" else dev


class Player:
    """Воспроизведение PCM s16le mono с мгновенной остановкой: start(rate) → write()… → finish(); stop() — из
    другого потока. Пишем с опережением не больше AHEAD — поэтому «стоп» срабатывает сразу, а уровень громкости
    для анимации (on_level) совпадает со звуком. null=True — без звука, куски копятся в captured
    (тесты, запуск с --null-audio)."""

    AHEAD = 0.25
    LEAD = 0.25          # тишина перед ответом: устройство вывода (и эхоподавление) «просыпается» на первых долях секунды —
                         # без неё пропадала первая буква («Я Лира» звучало «лира», отзыв 17.10)

    def __init__(self, device="", on_level=None, null=False):
        self.device, self.on_level, self.null = device, on_level, null
        self.proc = None
        self.rate, self.ch = 22050, 1
        self._lock = threading.Lock()
        self._stopped = False
        self._t0 = 0.0
        self._written = 0
        self.captured = []           # для тестов (null=True)
        self.gain = 1.0              # приглушить, пока пользователь начинает говорить поверх ответа
        self._pause_at = 0.0         # голос поверх ответа (ears_turns): стоим на том же месте, пока не ясно, мне ли это
        self.far_sink = None         # своё эхоподавление (soft_aec.SoftAEC.far): что и когда зазвучит

    def start(self, rate, channels=1):
        """channels=2 — стерео (радио и своя музыка, №374: «звук моно везде»); голос — моно."""
        with self._lock:
            self._kill()
            self.rate, self.ch, self._stopped, self.gain = rate, max(1, int(channels)), False, 1.0
            self._t0, self._written = time.monotonic(), 0
            self._lead = 0 if self.null else int(rate * self.LEAD) * 2 * self.ch
            if self.null:
                return
            backend = _backend()
            if backend == "libpulse":
                try:
                    self.proc = _PulseOut(rate, self.device, self.ch)
                    return
                except (OSError, pulse.PulseError) as e:
                    log.warning("libpulse: вывод звука не открылся (%s), пробую запасные способы", e)
            if backend in ("libpulse", "cli") and shutil.which("pacat"):
                cmd = ["pacat", "--playback", "--raw", "--format=s16le", f"--rate={rate}", f"--channels={self.ch}",
                       "--latency-msec=80", "--client-name=Dewiar"]
                if self.device:
                    cmd.append(f"--device={self.device}")
                self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
            else:
                try:
                    import sounddevice as sd
                    with _SD_LOCK:
                        self.proc = sd.RawOutputStream(samplerate=rate, channels=self.ch, dtype="int16",
                                                       device=_sd_index(self.device, "sink"))
                        self.proc.start()
                        _sd_open(1)
                        _mark_out(1, self.device)
                except Exception as e:  # noqa: BLE001 — PortAudioError, нет библиотеки: нет устройства вывода или оно занято
                    self.proc = None
                    raise AudioOutError(f"вывод звука не открылся (нет устройства или оно занято): {e}") from e

    def write(self, pcm: bytes) -> bool:
        """Пишет кусками по 40 мс, выдерживая опережение AHEAD. -> False — остановлено (перебили) или вывод упал."""
        ch = getattr(self, "ch", 1)
        step = int(self.rate * 0.04) * 2 * ch
        if getattr(self, "_lead", 0):
            pcm, self._lead = b"\x00" * self._lead + pcm, 0
        for i in range(0, len(pcm), step):
            while self._pause_at and not self._stopped and time.monotonic() - self._pause_at < self.PAUSE_MAX:
                time.sleep(0.02)
            if self._stopped:
                return False
            chunk = pcm[i:i + step]
            if self.gain != 1.0:
                chunk = (np.frombuffer(chunk, dtype=np.int16).astype(np.float32) * self.gain).astype(np.int16).tobytes()
            ahead = self._t0 + self._written / self.rate - time.monotonic()
            if ahead > self.AHEAD:
                time.sleep(ahead - self.AHEAD)
            if self._written == 0 or ahead < 0:
                # догоняем реальное время (после паузы между фразами)
                self._t0 = time.monotonic() - self._written / self.rate
            try:
                if self.null:
                    self.captured.append(chunk)
                elif hasattr(self.proc, "stdin"):
                    self.proc.stdin.write(chunk)
                    self.proc.stdin.flush()
                else:
                    # №311, №315 (пакет 27.10): «access violation» в sounddevice.close — stop() из другого потока закрывал
                    # поток PortAudio посреди write. Запись и закрытие — под одним замком (кусок ≤ 40 мс)
                    with self._lock:
                        if self._stopped or self.proc is None:
                            return False
                        self.proc.write(chunk)
            except (BrokenPipeError, OSError, AttributeError):   # AttributeError: stop() обнулил self.proc на ходу
                return False
            fs = getattr(self, "far_sink", None)
            if fs is not None:
                try:
                    fs(chunk, self.rate, ch, self._t0 + self._written / self.rate)
                except Exception:  # noqa: BLE001 — эхоподавление не должно мешать голосу
                    pass
            self._written += len(chunk) // (2 * ch)            # кадры (на канал), не отсчёты
            if self.on_level:
                a = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
                self.on_level(min(1.0, float(np.sqrt(np.mean(a * a))) / 6000.0) if a.size else 0.0)
        return not self._stopped

    def finish(self):
        """Дождаться, пока доиграет хвост (и буфер сервера или звуковой карты, не дольше 1.5 с), и закрыть вывод."""
        rest = self._t0 + self._written / self.rate - time.monotonic()
        end = time.monotonic() + max(0.0, rest) + 0.15
        while time.monotonic() < end and not self._stopped:
            time.sleep(0.03)
        lat = 0.0
        if isinstance(self.proc, _PulseOut):          # хвост ещё в буфере сервера — доиграть
            lat = self.proc.latency()
        elif self.proc is not None and hasattr(self.proc, "latency") and not hasattr(self.proc, "stdin"):
            try:
                lat = float(self.proc.latency)        # sounddevice: буфер звуковой карты
            except (TypeError, ValueError):
                lat = 0.0
        if lat:
            end = time.monotonic() + min(1.5, lat)
            while time.monotonic() < end and not self._stopped:
                time.sleep(0.03)
        with self._lock:
            self._kill()
        if self.on_level:
            self.on_level(0.0)

    PAUSE_MAX = 20.0             # дольше на паузе не стоим, что бы ни случилось с решением

    def pause(self, on):
        """Пауза на том же месте (True) и продолжение (False). Уже отданное системе (до AHEAD, 0,25 с) доиграет."""
        self._pause_at = time.monotonic() if on else 0.0
        self.gain = 1.0

    def stop(self):
        self._stopped, self._pause_at = True, 0.0
        with self._lock:
            self._kill()
        if self.on_level:
            self.on_level(0.0)

    def _kill(self):
        p, self.proc = self.proc, None
        if p is None:
            return
        try:
            if isinstance(p, _PulseOut):
                p.close()
            elif hasattr(p, "stdin"):
                p.kill()
                p.wait(timeout=2)
            else:
                with _SD_LOCK:                         # №1397: закрытие вывода — под тем же замком, что открытия
                    try:
                        p.abort()
                        p.close()
                    finally:
                        _sd_open(-1)
                        _mark_out(-1)
        except Exception:  # noqa: BLE001
            pass


class _PulseOut:
    """Выход через libpulse. Запись и закрытие — под одним замком: libpulse-simple не потокобезопасен,
    а «стоп» приходит из другого потока."""

    def __init__(self, rate, device, channels=1):
        # Буфер сервера (2×200 мс) больше, чем Player пишет наперёд (0.25 с), — запись никогда не
        # блокируется, поэтому «стоп» из другого потока не ждёт; незвучавший хвост сбрасывается при закрытии.
        self.s = pulse.SimpleStream(rate, False, device=device, name="Dewiar: музыка" if channels > 1 else "Dewiar: голос",
                                    latency_ms=200, channels=channels)
        self.lock = threading.Lock()

    def write(self, data):
        with self.lock:
            if self.s is None:
                raise OSError("закрыт")
            self.s.write(data)

    def latency(self):
        with self.lock:
            try:
                return self.s.latency() if self.s is not None else 0.0
            except Exception:  # noqa: BLE001
                return 0.0

    def close(self):
        with self.lock:
            s, self.s = self.s, None
        if s:
            s.close()           # незвучавший хвост сбрасывается сервером


def _fm_note(out, rate, start, f, dur, amp, ratio=3.5, index=2.2, decay=0.55, glide=0.0):
    """FM-колокол (как в tools/alarm_sounds.py): стеклянно-металлический тембр фирменного мотива."""
    i0 = int(rate * start)
    n = min(int(rate * dur), len(out) - i0)
    if n <= 0:
        return
    t = np.arange(n) / rate
    env = np.minimum(1, t / 0.003) * np.exp(-t / decay)
    ff = f * (1 - glide * np.exp(-t / 0.035))
    ph = 2 * math.pi * np.cumsum(ff) / rate
    out[i0:i0 + n] += (amp * env * np.sin(ph + index * np.exp(-t / (decay * 0.35)) * np.sin(ph * ratio))).astype(np.float32)


def _room(x, rate, seconds=1.4, decay=0.5, wet=0.24):
    """Мягкий «зал» без scipy: свёртка с затухающим шумом через FFT."""
    n = int(rate * seconds)
    rng = np.random.default_rng(7)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / rate / decay)
    ir = np.convolve(ir, np.ones(4) / 4, mode="same")              # чуть темнее
    ir /= np.sqrt(np.sum(ir ** 2))
    size = 1 << int(np.ceil(np.log2(len(x) + n)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)]
    return ((1 - wet) * x + wet * 0.9 * y).astype(np.float32)


def signature_tone(rate=22050):
    """«Фирменный» звонок Dewiar — тот же мотив, что на телефоне (android/res/raw/alarm_signature.ogg):
    вверх на квинту, мягко вниз на терцию, искра; затем ответ выше."""
    hz = {"G5": 783.99, "D6": 1174.66, "B5": 987.77, "D7": 2349.32, "G6": 1567.98}
    out = np.zeros(int(rate * 3.4), dtype=np.float32)
    for st, nt, a, g in [(0.04, "G5", 0.7, 0.03), (0.2, "D6", 0.75, 0.02), (0.42, "B5", 0.65, 0.0)]:
        _fm_note(out, rate, st, hz[nt], 1.8, a, glide=g)
    _fm_note(out, rate, 0.62, hz["D7"], 1.0, 0.18, ratio=2.0, index=1.2, decay=0.35)
    for st, nt, a, g in [(1.55, "G5", 0.5, 0.03), (1.71, "D6", 0.55, 0.02), (1.93, "G6", 0.5, 0.0)]:
        _fm_note(out, rate, st, hz[nt], 1.4, a, glide=g)
    out = _room(out, rate)
    f = int(rate * 0.25)
    out[-f:] *= np.linspace(1, 0, f) ** 2
    out = out / max(1e-6, float(np.max(np.abs(out)))) * 0.6
    return (out * 32767).astype(np.int16).tobytes()


# Звонки (28.10, владелец выбрал пять из двенадцати): data/sounds/alarm_<id>.wav — моно 32 кГц; источник — звуки Android
# Open Source Project (Apache License 2.0, см. NOTICE): signature «Пульс» (Machina), noon «Полдень» (Solarium), night
# «Ночной город» (Sceptrum, первые 15 с), wave «Волна» (Zeta), sparks «Искры» (Perseus); громкость выровнена (loudnorm).
BRAND_SOUNDS = ("signature", "noon", "night", "wave", "sparks")
ALARM_RATE = 32000


def _wav_tone(name, rate):
    """Готовый звонок из data/sounds (моно 16 бит); другая частота — пересчёт линейной интерполяцией. Нет файла — None."""
    import wave
    from settings import DATA_DIR
    p = DATA_DIR / "sounds" / f"alarm_{name}.wav"
    try:
        with wave.open(str(p), "rb") as w:
            sr, ch, data = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    except (OSError, EOFError, wave.Error):
        return None
    a = np.frombuffer(data, dtype=np.int16).astype(np.float32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != rate:
        n = int(len(a) * rate / sr)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a)
    return np.clip(a, -32768, 32767).astype(np.int16).tobytes()


def alarm_tone(style="signature", rate=ALARM_RATE) -> bytes:
    """Звонок будильника — один из BRAND_SOUNDS (data/sounds). Прежние звуки (chasha, kolodec, hor, glubina, motif,
    bells, soft, classic — до 0.52) владелец убрал: у тех, кто их выбирал, звенит фирменный «Пульс». Нет файла — старый
    синтезированный мотив (signature_tone), чтобы будильник не молчал; synth:<bells|soft|classic> — синтез ниже (проверки)."""
    if not str(style or "").startswith("synth:"):
        pcm = _wav_tone(style if style in BRAND_SOUNDS else "signature", rate)
        return pcm or signature_tone(rate)
    style = style[6:]
    pats = {"bells": [(1046.5, 0.0), (1318.5, 0.18), (1568.0, 0.36), (2093.0, 0.54), (1568.0, 1.2), (2093.0, 1.38)],
            "soft": [(659.3, 0.0), (783.99, 0.3), (987.8, 0.6), (783.99, 1.2), (987.8, 1.5)],
            "classic": [(1760.0, x * 0.12) for x in range(8)] + [(1760.0, 1.2 + x * 0.12) for x in range(8)]}
    seq = pats.get(style, pats["bells"])
    total = 2.4
    out = np.zeros(int(rate * total), dtype=np.float32)
    for f, start in seq:
        dur = 0.09 if style == "classic" else 1.0
        n = int(rate * dur)
        t = np.arange(n) / rate
        env = np.exp(-t * (30 if style == "classic" else 4.5)) * np.minimum(1, t / 0.004)
        w = (np.sin(2 * math.pi * f * t) + 0.35 * np.sin(2 * math.pi * 2 * f * t) + 0.12 * np.sin(2 * math.pi * 3.01 * f * t))
        i = int(rate * start)
        seg = (0.28 * w * env)[: len(out) - i]
        out[i:i + len(seg)] += seg
    out = np.clip(out, -0.95, 0.95)
    return (out * 32767).astype(np.int16).tobytes()


def tone(kind: str, rate=22050) -> bytes:
    """Короткие сигналы состояний — синтезируются, без звуковых файлов. Колокольчиком: основной тон и мягкие обертоны,
    быстрая атака и затухание, ноты слегка наслаиваются. «Слушаю» — вверх и звонко, «не слушаю» / «сплю» — вниз и ниже,
    «ваша очередь» (ответ закончен, можно говорить без имени) — тихо и мягко, чтобы не надоедал в долгом разговоре.
    Отличаются на слух, не глядя на экран."""
    seq = {"wake": [(1046.5, 0.0), (1568.0, 0.07)],          # до → соль, вверх
           "turn": [(1318.5, 0.0), (1046.5, 0.11)],          # ми → до, мягко: «я договорила, ваша очередь»
           "done": [(1318.5, 0.0), (1760.0, 0.06)],
           "sleep": [(784.0, 0.0), (523.3, 0.08)],           # соль → до октавой ниже: «перестала слушать»
           "dismiss": [(1568.0, 0.0), (1046.5, 0.09)],       # соль → до, вниз — зеркало «слушаю»: «это было не мне» (отбой)
           "error": [(440.0, 0.0), (349.2, 0.12)]}.get(kind, [(1000.0, 0.0)])
    total = max(t for _, t in seq) + 0.26
    n = int(rate * total)
    a = np.zeros(n, dtype=np.float32)
    for f, start in seq:
        i0 = int(rate * start)
        t = np.arange(n - i0) / rate
        env = np.minimum(1.0, t / 0.004) * np.exp(-t / 0.075)            # щелчка нет, хвост — короткий
        wave = np.sin(2 * math.pi * f * t) + 0.28 * np.sin(2 * math.pi * 2 * f * t) + 0.08 * np.sin(2 * math.pi * 3.01 * f * t)
        a[i0:] += ((0.11 if kind in ("turn", "dismiss") else 0.17) * env * wave).astype(np.float32)   # частые — тише
    fade = min(n, int(rate * 0.01))
    a[-fade:] *= np.linspace(1, 0, fade)
    return (np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()


class ToneOut:
    """Вывод для сигналов: открывается на первый сигнал и держится открытым ещё IDLE секунд — следующий звучит сразу
    (открытие звука занимает десятки–сотни миллисекунд). Свой Player — сигнал не мешает голосу ассистента."""

    IDLE = 30.0

    def __init__(self, device="", null=False):
        self.device, self.null = device, null
        self.pl, self.last, self._lock = None, 0.0, threading.Lock()
        self.q = queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()

    def play(self, pcm: bytes):
        self.q.put(pcm)

    def _run(self):
        while True:
            try:
                pcm = self.q.get(timeout=5)
            except queue.Empty:
                if self.pl is not None and time.monotonic() - self.last > self.IDLE:
                    self.pl.stop()
                    self.pl = None
                continue
            try:
                if self.pl is None:
                    self.pl = Player(device=self.device, null=self.null)
                    self.pl.start(22050)
                if not self.pl.write(pcm):                  # вывод упал (устройство пропало) — откроем заново
                    self.pl.stop()
                    self.pl = None
                self.last = time.monotonic()
            except Exception as e:  # noqa: BLE001 — сигнал не важнее работы: не вышло — тихо
                log.debug("сигнал не прозвучал: %s", e)
                self.pl = None
