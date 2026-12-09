"""«Музыка из любого плеера» в «Образах» (владелец 01.12, 14:46–14:51: «я слушаю музыку в приложении… визуализация
наверное не видит этого?»; «если мы сможем слышать музыку извне, было бы удобно и элементы управления музыкой стильно
добавить… пауза, играть, следующий трек, предыдущий… на Убунте и Виндовс, а по-хорошему и на Мак»).

Два куска, оба — только пока открыт режим «Музыка» (сцена спрашивает раз в ~0,14 с; перестала — через IDLE секунд всё
закрывается само, микрофон и звук никто не держит):
  • vis()  — полосы спектра того, что звучит на компьютере (audio_io.LoopbackCapture: Linux — монитор вывода по
    умолчанию PulseAudio/PipeWire, Windows — WASAPI loopback). Только громкость по частотам: звук не записывается, не
    распознаётся и никуда не уходит. Громкость системы разная — полосы нормируются сами (опора — недавний пик);
  • now()  — что играет и кнопки: Linux — MPRIS (название, исполнитель, плеер, играет/пауза); Windows — медиа-клавиши
    (название Windows сторонним программам без отдельной библиотеки не отдаёт — кнопки без названия); Mac — «Музыка»
    и Spotify через AppleScript (кнопки; название — только если плеер уже открыт), звук компьютера на Mac без
    отдельного драйвера не услышать — частицы там танцуют только под плеер Лиры.
Свой плеер Лиры («Музыка», радио) главнее: играет он — его спектр и его кнопки (engine_mymusic.mm_vis)."""

import logging
import os
import re
import shutil
import subprocess
import threading
import time

log = logging.getLogger("dewiar.sysmusic")

IDLE = 4.0            # сцена не спрашивала столько секунд — закрываем звук компьютера
RETRY = 60.0          # звук компьютера не открылся — не пробуем чаще
QUIET = 0.0035        # ниже этой громкости (≈ −49 дБ) — тишина: «ничего не играет»
WIN = os.name == "nt"
MAC = os.uname().sysname == "Darwin" if hasattr(os, "uname") else False


def bands(x, np, rate=16000, ref=None):
    """Восемь полос спектра (≈60 Гц … 7,5 кГц, по логарифму) из отсчётов float -1..1 -> (полосы 0..1, пик в дБ).
    ref — опорный пик (дБ): громкость системы бывает любой, полосы считаем от него, а не от «полной шкалы»."""
    if x.size < 256:
        return [0.0] * 8, -120.0
    x = x[-2048:] * np.hanning(min(2048, x.size))
    sp = np.abs(np.fft.rfft(x))
    f = np.fft.rfftfreq(x.size, 1.0 / rate)
    edges = [int(np.searchsorted(f, hz)) for hz in np.geomspace(60, 7500, 9)]
    db = []
    for a, b in zip(edges[:-1], edges[1:]):
        e = float(sp[a:max(b, a + 1)].mean()) if b > a else 0.0
        db.append(20 * np.log10(e + 1e-6))
    peak = max(db)
    top = max(peak, ref if ref is not None else peak)
    return [float(max(0.0, min(1.0, (d - (top - 42)) / 46))) for d in db], peak


FINE = 40             # полос для эквалайзера «Музыки» (владелец 01.12: «красивые аккуратные эквалайзеры» — 8 мало)


def fine(x, np, rate=16000, ref=None, n=FINE, top_hz=None):
    """n полос (≈50 Гц … до 7,5–12 кГц, по логарифму) для эквалайзера: с наклоном +3,5 дБ на октаву (у музыки верха
    тише — без наклона правая половина всегда пустая), от опорного пика ref (дБ), 0..1."""
    if x.size < 256:
        return [0.0] * n, -120.0
    x = x[-2048:] * np.hanning(min(2048, x.size))
    sp = np.abs(np.fft.rfft(x))
    f = np.fft.rfftfreq(x.size, 1.0 / rate)
    hz = np.geomspace(50, top_hz or min(12000, rate * 0.47), n + 1)
    edges = np.searchsorted(f, hz)
    out = []
    for i in range(n):
        a, b = int(edges[i]), int(edges[i + 1])
        e = float(sp[a:max(b, a + 1)].mean()) if a < sp.size else 0.0
        c = (hz[i] * hz[i + 1]) ** 0.5
        out.append(20 * np.log10(e + 1e-6) + 3.5 * np.log2(c / 500.0))
    peak = max(out)
    top = max(peak, ref if ref is not None else peak)
    return [round(float(max(0.0, min(1.0, (d - (top - 40)) / 42))), 3) for d in out], peak


class Beat:
    """Удар баса для «Музыки» (02.12, владелец: «динамичная музыка с глубокими басами… визуально не чувствуется»): энергия
    40–160 Гц в коротком окне (≈50 мс) против своей средней за ~1 с. Удар — резкий подъём над средней; beat — счётчик ударов
    (сцена узнаёт новый по смене числа, как бы часто ни спрашивала), kick — сила последнего 0…1, гаснет за ~0,2 с."""

    def __init__(self):
        self.avg = self.prev = None
        self.at, self.beat, self.kick = 0.0, 0, 0.0

    def feed(self, x, np, rate, now=None):
        if x.size < 256:
            return
        now = time.monotonic() if now is None else now
        w = x[-min(x.size, 2048 if rate > 30000 else 1024):]
        sp = np.abs(np.fft.rfft(w * np.hanning(w.size))) ** 2
        f = np.fft.rfftfreq(w.size, 1.0 / rate)
        e = 10 * float(np.log10(float(sp[(f >= 40) & (f <= 160)].sum()) + 1e-9))
        loud = e > 10 * float(np.log10(float(sp.sum()) + 1e-9)) - 12       # бас — заметная часть звука, а не дрожь шума
        if self.avg is None:
            self.avg = self.prev = e
        over, rise = e - self.avg, e - self.prev
        self.prev = e
        self.avg += (e - self.avg) * 0.06
        self.kick *= 0.5
        if loud and over > 3.0 and rise > 2.0 and now - self.at > 0.2:
            self.at, self.beat, self.kick = now, self.beat + 1, min(1.0, (over - 1.5) / 7.5)

    def out(self, playing):
        return {"beat": self.beat, "kick": round(self.kick, 2) if playing else 0.0}


class SysMusic:
    def __init__(self, capture=None):
        self._capture = capture          # фабрика LoopbackCapture (проверки подставляют свою)
        self._lock = threading.Lock()
        self._thread = None
        self._asked = 0.0
        self._fail_at = 0.0
        self.error = ""
        self.bands = [0.0] * 8
        self.fine = [0.0] * FINE
        self._fref = None
        self._beat = Beat()
        self.level = 0.0
        self.playing = False
        self._ref = None
        self._bus = ""                   # плеер MPRIS, который сейчас показан (для перемотки)
        self._track = ""                 # его mpris:trackid (SetPosition требует)
        self._vol = (0.0, None)          # (когда узнали, громкость системы 0…1) — не спрашиваем систему чаще раза в 2 с

    # ---------- звук компьютера ----------

    def available(self):
        return not MAC

    def vis(self):
        """Полосы того, что звучит на компьютере -> {"playing", "bands", "src": "system"} или None (на этой системе нельзя
        или звук не открылся — тогда сцена ждёт плеер Лиры, как раньше)."""
        if not self.available():
            return None
        now = time.monotonic()
        with self._lock:
            self._asked = now
            if self._thread is None and now - self._fail_at > RETRY:
                self._thread = threading.Thread(target=self._run, name="sysmusic", daemon=True)
                self._thread.start()
            if self._thread is None:
                return None
        return {"playing": self.playing, "bands": [round(b, 3) for b in self.bands] if self.playing else [0.0] * 8,
                "fine": list(self.fine) if self.playing else [0.0] * FINE, "src": "system", **self._beat.out(self.playing)}

    def _open(self):
        if self._capture:
            return self._capture()
        from audio_io import LoopbackCapture
        return LoopbackCapture()

    def _run(self):
        import numpy as np
        cap = None
        try:
            cap = self._open()
            what = cap.open()
            log.info("🎵 Образы слушают %s — только громкость по частотам, ничего не записывается", what)
            buf = np.zeros(0, dtype=np.float32)
            quiet_since, n = time.monotonic(), 0
            while time.monotonic() - self._asked < IDLE:
                chunk = cap.read()
                if not chunk:
                    time.sleep(0.03)
                    continue
                x = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0
                buf = np.concatenate([buf, x])[-4096:]
                n += x.size
                if n < 800:                    # ~20 раз в секунду (эквалайзеру — плавно)
                    continue
                n = 0
                rms = float(np.sqrt(np.mean(buf[-1600:] ** 2)))
                self.level = rms
                b, peak = bands(buf, np, ref=self._ref)
                # опора — недавний пик: громкая песня не «зашкаливает», тихая не пропадает; спадает ~1 дБ в секунду
                self._ref = peak if self._ref is None else max(peak, self._ref - 0.05)
                if rms >= QUIET:
                    quiet_since = time.monotonic()
                    self.playing = True
                elif time.monotonic() - quiet_since > 1.5:   # пауза между песнями — не «выключили»
                    self.playing = False
                self.bands = b
                self.fine, fp = fine(buf, np, ref=self._fref)
                self._beat.feed(buf, np, 16000)
                self._fref = fp if self._fref is None else max(fp, self._fref - 0.05)
        except Exception as e:  # noqa: BLE001 — нет монитора вывода, нет soundcard, устройство заняли
            self.error = str(e)[:200]
            self._fail_at = time.monotonic()
            log.info("🎵 Звук компьютера для «Образов» не открылся: %s", self.error)
        finally:
            if cap is not None:
                try:
                    cap.close()
                except Exception:  # noqa: BLE001
                    pass
            self.playing, self.bands, self._ref, self.fine, self._fref = False, [0.0] * 8, None, [0.0] * FINE, None
            with self._lock:
                self._thread = None

    # ---------- что играет и кнопки ----------

    def now(self, env=None):
        """Что играет в чужом плеере -> {"title", "artist", "player", "status", "can": [...]} ; пустые поля — не знаем."""
        out = {"title": "", "artist": "", "player": "", "status": "", "can": ["previous", "play_pause", "next"],
               "vol": self.volume()}
        if WIN or MAC or os.environ.get("DEWIAR_DRY_TOOLS"):
            return out
        if not shutil.which("gdbus"):
            return out
        try:
            from tools_media import _mpris_players, desktop_env
            env = env or desktop_env()
            players = _mpris_players(env)
            best, bus = None, ""
            # играющий — первым; никто не играет — тот, что уже показан (ревью 1.1.60: ⏯ поставил Яндекс на паузу, сцена
            # перескакивала на первый плеер шины — браузер на паузе, и второе ⏯ включало видео, а не Яндекс); иначе — первый
            def rank(pl, m):
                return (m["status"] == "Playing", pl == self._bus)
            for pl in players:
                meta = mpris_meta(env, pl)
                if meta and (best is None or rank(pl, meta) > rank(bus, best)):
                    best, bus = meta, pl
            if not best:
                self._bus, self._track = "", ""
            if best:
                self._bus, self._track = bus, best.pop("track", "")
                out.update(best)
                out["art"] = art_data(out.pop("art_src", ""))
                # ход трека: плеер сказал длину и умеет перематывать — полоса хода в капсуле (владелец 01.12, 17:49)
                if out.get("dur") and self._track and "true" in _gdbus_get(env, bus, "org.mpris.MediaPlayer2.Player", "CanSeek"):
                    m = re.search(r"(-?\d+)", _gdbus_get(env, bus, "org.mpris.MediaPlayer2.Player", "Position") or "")
                    if m:
                        out.update(pos=max(0.0, int(m.group(1)) / 1e6), seek=True)
        except Exception:  # noqa: BLE001
            log.debug("MPRIS: что играет", exc_info=True)
        return out


    def seek(self, t, env=None):
        """Перемотать показанный трек MPRIS на t секунд (SetPosition). -> True, если плеер принял."""
        if not (self._bus and self._track) or WIN or MAC or not shutil.which("gdbus"):
            return False
        from tools_media import desktop_env
        try:
            r = subprocess.run(["gdbus", "call", "--session", "--dest", self._bus, "--object-path", "/org/mpris/MediaPlayer2",
                                "--method", "org.mpris.MediaPlayer2.Player.SetPosition", self._track, str(int(max(0.0, float(t)) * 1e6))],
                               capture_output=True, text=True, env=env or desktop_env(), timeout=3)
            return r.returncode == 0
        except (OSError, subprocess.SubprocessError, ValueError):
            return False

    def key(self, act, env=None):
        """⏮ ⏯ ⏭ — тому плееру MPRIS, что показан на сцене (владелец 09.12: «перестали работать смена трека и пауза, громкость
        работает» — на сцене «YandexMusic», а кнопка уходила первому плееру из списка шины, другому). -> True, если он принял."""
        meth = {"previous": "Previous", "next": "Next", "play_pause": "PlayPause", "play": "Play", "pause": "Pause"}.get(act)
        if not (meth and self._bus) or WIN or MAC or not shutil.which("gdbus"):
            return False
        from tools_media import desktop_env
        try:
            r = subprocess.run(["gdbus", "call", "--session", "--dest", self._bus, "--object-path", "/org/mpris/MediaPlayer2",
                                "--method", f"org.mpris.MediaPlayer2.Player.{meth}"], capture_output=True, text=True,
                               env=env or desktop_env(), timeout=4)
            return r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def volume(self, v=None):
        """Громкость системы 0…1 (то, что человек слышит из любого плеера); v — поставить. None — узнать нельзя."""
        if os.environ.get("DEWIAR_DRY_TOOLS") and v is None:
            return None
        if v is None and time.time() - self._vol[0] < 2.0:
            return self._vol[1]
        pct = None if v is None else round(max(0.0, min(1.0, float(v))) * 100)
        try:
            if WIN:                                  # Core Audio напрямую: winsys.volume без pycaw жмёт клавиши — тут не надо
                import winsys
                try:
                    import comtypes
                    comtypes.CoInitialize()          # поток ядра, где спрашивает сцена, — COM ему ещё не открыт
                except Exception:  # noqa: BLE001
                    pass
                ev = winsys._endpoint()
                if pct is not None:
                    ev.SetMasterVolumeLevelScalar(pct / 100, None)
                got = round(ev.GetMasterVolumeLevelScalar() * 100)
            elif MAC:
                import macsys
                got = macsys.volume(percent=pct) if pct is not None else None
            else:
                import pulse
                got = pulse.volume(percent=pct)
        except Exception as e:  # noqa: BLE001 — нет звуковой службы: ползунка не будет
            log.debug("громкость системы: %s", e)
            self._vol = (time.time() + 58, None)     # не вышло — не пробуем минуту
            return None
        val = None if got is None else round(min(1.5, got / 100), 2)
        self._vol = (time.time(), val)
        return val


def _gdbus_get(env, player, iface, prop):
    try:
        return subprocess.run(["gdbus", "call", "--session", "--dest", player, "--object-path", "/org/mpris/MediaPlayer2",
                               "--method", "org.freedesktop.DBus.Properties.Get", iface, prop],
                              capture_output=True, text=True, env=env, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_meta(meta_out, status_out="", ident_out=""):
    """Ответы gdbus (Metadata, PlaybackStatus, Identity) -> {"title", "artist", "player", "status"}."""
    def s(rx):                                       # gdbus печатает юникод как есть, экранирует только кавычки и «\\»
        m = re.search(rx, meta_out or "")
        return re.sub(r"\\(.)", r"\1", m.group(1)) if m else ""
    title = s(r"'xesam:title': <'((?:[^'\\]|\\.)*)'>") or s(r"'xesam:title': <\"((?:[^\"\\]|\\.)*)\">")
    artist = s(r"'xesam:artist': <\['((?:[^'\\]|\\.)*)'") or s(r"'xesam:artist': <\[\"((?:[^\"\\]|\\.)*)\"")
    st = re.search(r"(Playing|Paused|Stopped)", status_out or "")
    who = re.search(r"<'([^']*)'>", ident_out or "")
    ln = re.search(r"'mpris:length': <(?:u?int64|int32|uint32)?\s*(\d+)>", meta_out or "")
    tid = re.search(r"'mpris:trackid': <(?:objectpath )?'([^']+)'>", meta_out or "")
    return {"title": title.strip(), "artist": artist.strip(), "player": who.group(1) if who else "",
            "status": st.group(1) if st else "", "art_src": s(r"'mpris:artUrl': <'((?:[^'\\]|\\.)*)'>"),
            "dur": round(int(ln.group(1)) / 1e6, 1) if ln else 0, "track": tid.group(1) if tid else ""}


_ART = {}                 # адрес обложки -> data:URL (последние несколько)
_ART_LOCK = threading.Lock()


_ART_BUSY = set()


def art_data(src, wait=False):
    """Обложка из MPRIS (mpris:artUrl: file://… или https://…) -> небольшой data:URL или "". Скачанное — в
    STATE_DIR/covers (по адресу), уменьшает mymusic.art_url; не дольше 4 с и не больше 4 МБ."""
    src = str(src or "").strip()
    if not src:
        return ""
    with _ART_LOCK:
        if src in _ART:
            return _ART[src]
    from mymusic import art_url
    path = ""
    if src.startswith("file://"):
        from urllib.parse import unquote, urlparse
        path = unquote(urlparse(src).path)
    elif src.startswith("https://") and not wait:
        # скачать — в фоне (ответ сцене не ждёт сеть); следующий опрос (через 2,5 с) получит готовую
        with _ART_LOCK:
            if src in _ART_BUSY:
                return ""
            _ART_BUSY.add(src)

        def get():
            try:
                art_data(src, wait=True)
            finally:
                with _ART_LOCK:
                    _ART_BUSY.discard(src)
        threading.Thread(target=get, name="cover", daemon=True).start()
        return ""
    elif src.startswith("https://"):
        import hashlib
        import urllib.request
        from settings import STATE_DIR
        d = STATE_DIR / "covers"
        path = str(d / (hashlib.sha1(src.encode()).hexdigest()[:20] + ".img"))
        if not os.path.exists(path):
            try:
                d.mkdir(parents=True, exist_ok=True)
                with urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "Dewiar"}), timeout=4) as r:
                    body = r.read(4 * 1024 * 1024 + 1)
                if len(body) > 4 * 1024 * 1024:
                    return ""
                with open(path, "wb") as f:
                    f.write(body)
                old = sorted(d.glob("*.img"), key=lambda p: p.stat().st_mtime)[:-40]     # хранить последние 40
                for p in old:
                    p.unlink(missing_ok=True)
            except Exception as e:  # noqa: BLE001
                log.debug("обложка %s: %s", src[:80], e)
                with _ART_LOCK:
                    _ART[src] = ""                     # не скачалась — без обложки, не пробуем каждые 2,5 с
                return ""
    url = art_url(path) if path else ""
    with _ART_LOCK:
        if len(_ART) > 30:
            _ART.clear()
        _ART[src] = url
    return url


def mpris_meta(env, player):
    meta = _gdbus_get(env, player, "org.mpris.MediaPlayer2.Player", "Metadata")
    if not meta:
        return None
    return parse_meta(meta, _gdbus_get(env, player, "org.mpris.MediaPlayer2.Player", "PlaybackStatus"),
                      _gdbus_get(env, player, "org.mpris.MediaPlayer2", "Identity"))
