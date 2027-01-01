"""Какой моделью слышать на этом компьютере (1.4.1): GigaAM v3 или v4 — решает программа, человек не замечает перехода.

Правило: слушаем той, что уже есть и работает. v4 скачивается в фоне (в случайное время в течение трёх суток — иначе сотни
компьютеров разом забили бы сайт) и включается при следующем запуске: две модели в памяти сразу не держим. Не загрузилась
или здесь вдвое медленнее прежней — остаёмся на v3 и больше не пробуем до новой версии программы. Раздаёт v4 сайт: пока в latest.json
нет models.gigaam4 (кабинет → «Обновления» → «Скачать модели речи на сайт»), программы сами на неё не переходят.

Замер скорости — только на первом запуске v4 и только пока v3 лежит на диске: занятый компьютер потом не должен отнять исправную
модель. Стоп-кран («Безопасность») — ничего не качаем. Нет связи или места — ждём 1, 3, 7 дней, а не запрещаем.

Состояние — MODELS_DIR/asr.json: {"at": когда качать, "bad": версия программы, где v4 не подошла, "why": почему, "ok": запусков на v4,
"v3_ms", "v4_ms": замер}. Человек выбрал модель сам (stt.gigaam_model) — слушаем выбранную."""
import json
import logging
import random
import shutil
import time

from stt import ASR_V3, ASR_V4, MODELS_DIR, GigaAMSTT
from version import VERSION

log = logging.getLogger("dewiar.asr")
AUTO = ("", "auto", ASR_V3)      # прежнее значение по умолчанию — «сама выберет»; закрепить старую — «v3»
SPREAD_S = 72 * 3600
NEED_MB = 700                    # архив 250 МБ и распакованная модель рядом, с запасом
WAIT_D = (1, 3, 7)               # не вышло скачать — следующая попытка через столько дней
KEEP_V3 = 5                      # столько удачных запусков на v4 — и прежнюю модель можно убрать с диска


def load():
    try:
        d = json.loads((MODELS_DIR / "asr.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def num(d, k):
    try:
        return int(d.get(k) or 0)
    except (TypeError, ValueError):
        return 0


def save(**kw):
    d = {k: v for k, v in dict(load(), **kw).items() if v not in (None, "")}
    try:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        tmp = MODELS_DIR / "asr.json.tmp"
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(MODELS_DIR / "asr.json")
    except OSError as e:
        log.info("asr.json не записан: %s", e)
    return d


def lib_ok():
    """Библиотека распознавания знает v4 (onnx-asr 0.13+). Новую в своей папке подключаем до первой загрузки."""
    import pydeps
    pydeps.add_new()
    return pydeps.version() >= (0, 13)


def name(setting):
    """Имя модели по настройке: выбранная человеком или лучшая из тех, что здесь есть и работают."""
    if setting == "v3":
        return ASR_V3
    if setting not in AUTO:
        return setting
    return ASR_V4 if load().get("bad") != VERSION and GigaAMSTT(ASR_V4).cached() and lib_ok() else ASR_V3


def first(setting, offer):
    """Ничего ещё не скачано (новый компьютер): сразу v4, если сайт её раздаёт. offer — запись models.gigaam4 или None."""
    return bool(setting in AUTO and offer and offer.get("name") == ASR_V4 and load().get("bad") != VERSION
                and not GigaAMSTT(ASR_V3).cached() and lib_ok())


def loaded(g, setting=""):
    """Модель загрузилась: запомнить замер. -> False, если новая v4 здесь слишком медленная (вернуться на v3)."""
    if g.model_name == ASR_V3:
        save(v3_ms=g.warm_ms)
        return True
    if g.model_name != ASR_V4:
        return True
    d = load()
    n, was = num(d, "ok"), num(d, "v3_ms")
    if not n and setting in AUTO and was and g.warm_ms > 600 and g.warm_ms > 2 * was and GigaAMSTT(ASR_V3).cached():
        failed(f"медленнее прежней: {g.warm_ms} мс против {was}")
        return False
    save(ok=n + 1, v4_ms=g.warm_ms, bad=None, why=None)
    return True


def about(setting, offer, using):
    """Строка в «Скачано на этом компьютере» (№1644): слушаем v3 — что с новой v4. Иначе «сама выберет» выглядит поломкой. "" — сказать нечего."""
    if using != ASR_V3 or setting not in (*AUTO, ASR_V4):
        return ""
    if load().get("bad") == VERSION:                       # раньше «перезапустите»: не загрузилась — перезапуск не поможет
        return "Новая v4 этому компьютеру не подошла — слушаю прежней."
    if setting == ASR_V4:
        return "Выбрана v4 — перезапустите Dewiar, чтобы она включилась."
    if GigaAMSTT(ASR_V4).cached():
        return "Новая v4 скачана — включится после перезапуска Dewiar." if lib_ok() else ""
    import egress
    if egress.local_only():                                # стоп-кран: в интернет не ходим — и не обещаем
        return ""
    if offer and offer.get("name") == ASR_V4:
        return "Новая v4 скачается сама в ближайшие дни. Нужна сейчас — выберите выше «v4» и перезапустите Dewiar."
    return ""


def failed(why, lib=False):
    """v4 здесь не подошла. Уже работала раньше или v3 на диске нет — это разовый сбой (память, занятый диск): не запрещаем,
    в следующий раз пробуем снова. lib — не загрузилась сама библиотека. -> True, если v4 запрещена до новой версии программы."""
    if not lib and (num(load(), "ok") or not GigaAMSTT(ASR_V3).cached()):
        log.warning("🎤 GigaAM v4 в этот раз не загрузилась (%s) — попробую при следующем запуске", why)
        return False
    log.warning("🎤 GigaAM v4 здесь не подошла (%s) — слушаю прежней v3", why)
    save(bad=VERSION, why=str(why)[:200], ok=None)
    return True


def tidy(setting):
    """v4 проработала KEEP_V3 запусков — прежняя модель (250 МБ) больше не нужна."""
    d = GigaAMSTT(ASR_V3)
    if setting in AUTO and num(load(), "ok") >= KEEP_V3 and d.cached():
        shutil.rmtree(d.local_dir, ignore_errors=True)
        d._drop_hub()
        log.info("🎤 Прежняя модель распознавания убрана с диска — слышу новой")


def later(why, now):
    """Не вышло не по вине модели (связь, место) — отложить на 1, 3, 7 дней."""
    n = num(load(), "tries")
    save(at=int(now + WAIT_D[min(n, len(WAIT_D) - 1)] * 86400), tries=n + 1)
    log.info("🎤 GigaAM v4 пока не скачалась (%s) — попробую позже", why)
    return why


def upgrade(setting, offer, on_progress=None, now=None, run=None):
    """Фоновая загрузка v4 рядом с работающей v3. -> "ready" (включится при следующем запуске), "wait", "no" или причина неудачи."""
    import egress
    import pydeps
    if setting not in AUTO or not offer or offer.get("name") != ASR_V4 or load().get("bad") == VERSION:
        return "no"
    if egress.local_only():
        return "wait"                                      # стоп-кран: в интернет не ходим, и установщик библиотек тоже
    g = GigaAMSTT(ASR_V4)
    now = now or time.time()
    at = num(load(), "at")
    if not at or at > now + SPREAD_S + 8 * 86400:          # ещё не назначено или сбились часы
        at = int(now + random.uniform(0, SPREAD_S))
        save(at=at)
    if now < at:
        return "wait"
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if not g.cached() and shutil.disk_usage(MODELS_DIR).free < NEED_MB * 1024 * 1024:
        return later("мало места на диске", now)
    ok, why = pydeps.get_new(**({"run": run} if run else {}))
    if not ok:
        if pydeps.NET_RX.search(why):
            return later(why, now)
        failed(f"библиотека не обновилась: {why}", lib=True)
        return why
    if not g.cached():
        g.mirror = offer
        try:
            g._from_mirror(on_progress)
        except Exception as e:  # noqa: BLE001
            return later(str(e), now)
        finally:
            for x in (MODELS_DIR / f"{ASR_V4}.zip", MODELS_DIR / f"{ASR_V4}.zip.part", MODELS_DIR / f"{ASR_V4}.tmp"):
                shutil.rmtree(x, ignore_errors=True) if x.is_dir() else x.unlink(missing_ok=True)
    log.info("🎤 GigaAM v4 скачана — слышать ею начну со следующего запуска")
    return "ready"
