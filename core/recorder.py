"""Диктофон (1.1.93, владелец 16.12: «режим „диктофон“: в скрепке не только загрузить аудио, но и „записать аудио“ — любой
длины, хоть час, хоть три… аудио уходит в Лиру, доступно в „Облаке Лиры“ и легко транскрибируется»; «чтобы эффектно
смотрелось, а после записи одним нажатием — расшифровка и выжимка»).

Звук берём у того же потока микрофона, что слушает Лиру (ears_listen._listen отдаёт кадры сюда, пока идёт запись), — второй
раз микрофон не открываем (на Windows он бывает монопольным), и слух во время записи молчит: имя Лиры в разговоре — не зов.
Выключенный кнопкой микрофон запись открывает сама (ears_mic._mic_rest_due).

Пишем ffmpeg (imageio-ffmpeg, уже в программе) в «Мои файлы» (= «Облако Лиры»): Opus в .ogg (~11 МБ в час, поток —
оборвись программа на третьем часу, записанное читается), без libopus — AAC в .aac (тоже поток). Уровень голоса — событием
«rec» ~12 раз в секунду (волна вокруг Лиры в виджете). Сама останавливается: 6 часов, на диске меньше 300 МБ, микрофон
молчит дольше минуты — с понятной причиной."""
import logging
import shutil
import subprocess
import threading
import time
from pathlib import Path

log = logging.getLogger("dewiar.recorder")
RATE = 16000
MAX_S = 6 * 3600
DISK_MIN = 300 * 1024 * 1024
_codec = None


def codec():
    """-> (кодек ffmpeg, расширение, доп. ключи): Opus, если ffmpeg его знает, иначе AAC (ADTS — читается и оборванным)."""
    global _codec
    if _codec is None:
        try:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
            enc = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=15).stdout
            _codec = (ff, "libopus", ".ogg", ["-b:a", "24k", "-application", "voip"]) if "libopus" in enc else \
                     (ff, "aac", ".aac", ["-b:a", "40k", "-f", "adts"])
        except Exception as e:  # noqa: BLE001
            log.warning("Диктофон: ffmpeg недоступен: %s", e)
            _codec = (None, "", "", [])
    return _codec


class RecError(Exception):
    pass


class Recorder:
    def __init__(self, host):
        self.h = host
        self.lock = threading.Lock()
        self.active = False
        self.paused = False
        self.proc = None
        self.path = None
        self.sec = 0.0
        self.started = 0.0
        self.last_frame = 0.0
        self._emit_t = 0.0
        self._disk_t = 0.0
        self.why = ""

    # ---------- состояние ----------
    def status(self):
        return {"active": self.active, "paused": self.paused, "sec": round(self.sec, 1), "name": self.path.name if self.path else "",
                "max": MAX_S, "silent": bool(self.active and self.last_frame and time.monotonic() - self.last_frame > 3)}

    def _emit(self, **kw):
        try:
            self.h.emit("rec", **dict(self.status(), **kw))
        except Exception:  # noqa: BLE001
            pass

    # ---------- команды ----------
    def start(self):
        with self.lock:
            if self.active:
                return self.status()
            ff, enc, ext, extra = codec()
            if not ff:
                raise RecError("для записи нужен ffmpeg — он входит в Dewiar; переустановите программу")
            kn = getattr(self.h, "knowledge", None)
            if kn is None:
                raise RecError("«Мои файлы» недоступны")
            root = Path(kn.root)
            root.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(root).free < DISK_MIN:
                raise RecError("на диске меньше 300 МБ — освободите место, и запись начнётся")
            stem = "Запись " + time.strftime("%d.%m %H-%M")
            p, n = root / (stem + ext), 2
            while p.exists():
                p, n = root / f"{stem} ({n}){ext}", n + 1
            self.proc = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1",
                                          "-i", "pipe:0", "-c:a", enc, *extra, str(p)],
                                         stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.path, self.sec, self.paused, self.why = p, 0.0, False, ""
            self.started = self.last_frame = time.monotonic()
            self.active = True
        log.info("🎙 Диктофон: пишу «%s»", p.name)
        kick = getattr(self.h, "_mic_kick_now", None)
        if kick:
            kick()                                    # микрофон выключен кнопкой — открыть сейчас
        try:
            from sleepguard import keep_awake
            keep_awake(True)                          # долгая запись — компьютер не уснёт (снимет цикл Дозора, engine_watch)
        except Exception:  # noqa: BLE001
            pass
        self._emit(state="rec")
        threading.Thread(target=self._watch, daemon=True, name="rec-watch").start()
        return self.status()

    def pause(self, on=True):
        self.paused = bool(on) and self.active
        self._emit(state="pause" if self.paused else "rec")
        return self.status()

    def feed(self, frame):
        """Кадр микрофона (int16, 16 кГц) из ears_listen._listen — в файл; уровень — событием (волна)."""
        if not self.active:
            return
        now = time.monotonic()
        self.last_frame = now
        lvl = 0.0
        if not self.paused:
            try:
                self.proc.stdin.write(frame)
            except (OSError, ValueError, AttributeError) as e:
                log.warning("Диктофон: ffmpeg перестал принимать звук: %s", e)
                threading.Thread(target=self.stop, kwargs={"why": "сбой записи — сохранено, что успели"}, daemon=True).start()
                return
            self.sec += len(frame) / 2 / RATE
            import numpy as np
            a = np.frombuffer(frame, dtype=np.int16).astype(np.float32)
            lvl = min(1.0, float(np.sqrt(np.mean(a * a))) / 3000.0) if a.size else 0.0
        if now - self._emit_t > 0.08:
            self._emit_t = now
            self._emit(state="pause" if self.paused else "rec", level=round(lvl, 3))
        if self.sec >= MAX_S:
            threading.Thread(target=self.stop, kwargs={"why": "запись длится 6 часов — остановила и сохранила"}, daemon=True).start()

    def _watch(self):
        """Раз в 5 с: место на диске и молчащий микрофон (поток закрыт, устройство пропало) — остановить с причиной."""
        told = False
        while self.active:
            time.sleep(5)
            if not self.active:
                return
            try:
                if shutil.disk_usage(self.path.parent).free < DISK_MIN // 3:
                    self.stop(why="на диске заканчивается место — остановила и сохранила")
                    return
            except OSError:
                pass
            gap = time.monotonic() - self.last_frame
            if gap > 8 and not told:
                told = True
                self._emit(state="pause" if self.paused else "rec", warn="микрофон не даёт звук — проверьте, подключён ли он")
            elif gap <= 8:
                told = False
            if gap > 60:
                self.stop(why="микрофон молчит больше минуты — остановила и сохранила, что успели")
                return

    def stop(self, why="", drop=False):
        """Остановить и сохранить (drop — удалить: «Отменить»). -> {path, name, sec, size} или {} (записи нет / короче
        секунды / отменена — удалена)."""
        with self.lock:
            if not self.active:
                return {}
            self.active, self.paused = False, False
            proc, p, sec = self.proc, self.path, self.sec
            self.proc = None
        try:
            proc.stdin.close()
            proc.wait(timeout=30)
        except Exception as e:  # noqa: BLE001
            log.warning("Диктофон: ffmpeg не закрылся: %s", e)
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
        err = (proc.stderr.read() or b"").decode("utf-8", "replace").strip()[-300:] if proc.stderr else ""
        if drop or sec < 1.0 or not p.is_file() or p.stat().st_size < 200:
            try:
                p.unlink()
            except OSError:
                pass
            log.info("🎙 Диктофон: %s%s", "отменено — запись удалена" if drop else "запись короче секунды — не сохраняю", f" ({err})" if err else "")
            self._emit(state="idle", done=None, why="запись удалена" if drop else why or "запись короче секунды — не сохранена")
            return {}
        out = {"path": str(p), "name": p.name, "sec": round(sec, 1), "size": p.stat().st_size}
        log.info("🎙 Диктофон: сохранено «%s» — %d мин %d с, %.1f МБ%s", p.name, sec // 60, sec % 60, out["size"] / 1048576,
                 f" ({why})" if why else "")
        self._emit(state="idle", done=out, why=why)
        for k in ("knowledge", "drive"):                 # «Мои файлы» и «Облако Лиры» — увидеть новый файл сразу
            ev = getattr(getattr(self.h, k, None), "kick", None)
            if ev is not None:
                ev.set()
        return out

    def cancel(self):
        """«Отменить» — остановить и удалить (облако не будим: файла уже нет)."""
        return self.stop(drop=True)


def command(R, T, cmd, a):
    """rec_start · rec_pause {on} · rec_stop {brief} · rec_cancel · rec_status. brief — сразу «Расшифровать и сделать
    выжимку» (T — transcribe.Transcripts). Не своя — NotImplemented."""
    try:
        if cmd == "rec_start":
            return R.start()
        if cmd == "rec_pause":
            return R.pause(bool(a.get("on", True)))
        if cmd == "rec_status":
            return R.status()
        if cmd == "rec_cancel":
            return R.cancel()
        if cmd == "rec_stop":
            r = R.stop()
            if r and a.get("brief") and T is not None:
                r["item"] = T.start(r["path"], Path(r["name"]).stem, brief=True)
            return r
    except RecError as e:
        raise ValueError(str(e)) from e
    return NotImplemented
