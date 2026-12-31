"""Общая основа движка: импорты, константы и помощники, которые видят все части Engine (engine_*.py)
через `from engine_base import *` — поэтому всё нужное частям импортируется здесь (см. __all__ в конце).

Устройство движка: состояния idle → listening → thinking → speaking → (listening на время «продолжения
разговора») → idle, плюс muted. Потоки: audio — микрофон кадрами по 32 мс, VAD и слово запуска, нарезка фраз;
stt — очередь фраз → текст (GigaAM / удалённый / Vosk); turn — на каждый вопрос: токены модели → фразы →
синтез → динамик; новый вопрос или «стоп» сразу отменяет текущий ход.
Здесь же: поиск имени в начале фразы (find_name), фразы «замолчи» (is_sleep_phrase), скрытие паролей в журнале."""

import collections
import difflib
import json
import subprocess
import logging
import os
import queue
import re
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

import voicefx
from workspace import Workspace, WorkspaceError
from tasks import TaskManager
from updater import Updater
from version import VERSION
from audio_io import AEC_SINK, AEC_SOURCE, AudioOutError, Capture, EchoCancel, FRAME, RATE, Player, ToneOut, list_devices, tone
from listen import MEDIA_WORDS, RESUME_S, RESUME_WORDS, STOP_WORDS, SileroVAD, WakeSpotter, ensure_vosk, kaldi_path, missing_words
from llm import (CodeFilter, LLMError, SentenceSplitter, discover_local, list_models, say_parts, speakable, stream_chat, stream_events,
                 test_profile, tool_turn_messages, user_message, probe_tools, drop_profile)
from personas import PIPER_VOICES, pronounce
from settings import DATA_DIR, LLM_PRESETS, MODELS_DIR, OS_NAME, STATE_DIR
from stt import GigaAMSTT, RemoteSTT, VoskSTT
import provision
from mcp import MCPError, MCPManager
from skills import SkillError, Skills
from plugins import Plugins
from pad import Pad, PadError  # noqa: F401
from tools import Reminders, ToolError, Toolbox, desktop_notify
from tts import ElevenTTS, EspeakTTS, MacSayTTS, PiperTTS, RemoteTTS, SapiTTS, VoskTTS

log = logging.getLogger("dewiar.engine")
_report_tls = threading.local()

FRAME_S = FRAME / RATE
_WORD = re.compile(r"[\wёЁ]+(?:-[\wёЁ]+)*")
WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
          "октября", "ноября", "декабря"]


def _norm(w):
    return w.lower().replace("ё", "е")


INTERJECTIONS = {"эй", "ну", "слушай", "привет", "окей", "ок", "хей", "алло", "так", "а"}


def find_name(text, aliases_by_pid, strict=False):
    """Ищет обращение по имени в начале фразы -> (pid, конец имени в тексте) или (None, 0).

    Обычный режим — имя уже подтвердил Vosk, достаточно похожести (≥ 0.75) среди первых трёх слов.
    Строгий режим — для имён, которых нет в словаре Vosk (например «Девиар»), имя ищется в каждой
    фразе, поэтому: только первое слово (или после «эй», «слушай»…), имена до 4 букв — только точно,
    длинные — очень близко (≥ 0.86). Иначе «игра» будила бы Лиру, а «дева» — Эву.
    Распознаватель рвёт имя («Де Виар») — два соседних слова пробуем и склеенными."""
    words = list(_WORD.finditer(text))
    if strict:
        start = 1 if words and _norm(words[0].group()) in INTERJECTIONS else 0
        positions = range(start, min(start + 1, len(words)))
    else:
        positions = range(min(3, len(words)))
    best = (0.0, None, 0)
    for i in positions:
        cands = [(_norm(words[i].group()), words[i].end(), False)]
        if i + 1 < len(words):                  # «Де виар», «деви ар» — склеиваем
            cands.append((_norm(words[i].group() + words[i + 1].group()), words[i + 1].end(), True))
        for w, end, joined in cands:
            if len(w) < 3:
                continue
            for pid, aliases in aliases_by_pid.items():
                for a in aliases:
                    a = _norm(a).replace(" ", "").replace("-", "")
                    if strict and len(a) <= 4:
                        r = 1.0 if w == a else 0.0
                    elif len(a) <= 4 and w != a and w[:1] != a[:1] and w != a[1:]:
                        # короткое имя: одна буква решает всё — «мира», «пира», «тира» не «Лира» (отчёт 11.10: «открылась
                        # для мира» из видео будила Лиру). Свои формы («лиру», «лирой») и потерянная первая («ира») — можно
                        r = 0.0
                    else:
                        r = difflib.SequenceMatcher(None, w, a).ratio()
                        if joined and r < 0.9 and strict:
                            r = 0.0
                    if r > best[0]:
                        best = (r, pid, end)
    need = 0.86 if strict else 0.75
    return (best[1], best[2]) if best[0] >= need else (None, 0)


def name_inside(text, aliases_by_pid):
    """Имя не в начале, а внутри фразы: «Я так и начал. Лира, расскажи…» (отчёт 18.10 — длинную фразу с именем во
    втором предложении приняли за разговор людей рядом). -> pid или None. Имя в начале каждого предложения (как
    find_name) или само имя и его падежи отдельным словом где угодно («…спроси у Лиры…»)."""
    for part in re.split(r"[.!?;:\n]+", text or "")[1:]:
        pid, _ = find_name(part.strip(" ,—-"), aliases_by_pid)
        if pid:
            return pid
    words = {_norm(w.group()) for w in _WORD.finditer(text or "")}
    for pid, aliases in aliases_by_pid.items():
        for a in aliases:
            a = _norm(a).replace(" ", "").replace("-", "")
            if len(a) < 3:
                continue
            forms = {a}
            if a[-1] in "аяь":
                forms |= {a[:-1] + e for e in ("у", "ы", "е", "ой", "ою", "и", "ю", "ей")}
            elif a[-1] not in "аеёиоуыэюя":
                forms |= {a + e for e in ("а", "у", "ом", "е")}
            if words & forms:
                return pid
    return None


# Просьба к ассистенту в начале фразы: «Хорошо, давай расскажи мне, что…» (отчёт 18.10: длинный вопрос сразу после
# ответа без имени терялся — «засыпает на половине фразы»). Только повелительные формы, обращённые к помощнику.
_TO_ME = re.compile(r"(?<![\w-])(?:расскажи|скажи|подскажи|объясни|покажи|найди|поищи|посмотри|проверь|включи|выключи|"
                    r"поставь|напомни|запиши|запомни|сделай|создай|помоги|посоветуй|придумай|напиши|открой|посчитай|"
                    r"переведи|составь|перескажи|прочитай|прочти|озвучь|сравни|опиши|предложи|подбери|набросай|добавь|сохрани|удали|переключи|запусти|отправь|позвони|узнай)(?![\w-])", re.I)


def to_me(text):
    """Похоже на просьбу ко мне: повелительный глагол среди первых восьми слов."""
    head = " ".join(_WORD.findall(text or "")[:8]).lower().replace("ё", "е")
    return bool(_TO_ME.search(head))


# №514: «Смотри, я делал систему…», «Смотри, смотри, я говорю тебе…» — длинный рассказ в продолжении разговора, обращённый
# ко мне, отбрасывался как «разговор рядом». Рецензия 0.82: «знаешь», «понимаешь», «тебе», «подожди» люди говорят и друг
# другу («ты знаешь, вчера мы с Машей…, я тебе говорю…») — это откатывало жалобу 11.10 «вклинивается в беседу». Обращение —
# только повелительное и только в самом начале фразы (первые три слова).
_ADDR = re.compile(r"(?<![\w-])(?:смотри|слушай|послушай|представь|ответь|продолжай|расскажи)(?![\w-])", re.I)

# Сам журнал №514: «Я даю тебе все карт-бланши… ты можешь заходить куда хочешь, на диске F» — разрешение и поручение мне
# («даю/разрешаю/доверяю/поручаю/прошу тебе|тебя») в начале фразы — моё; «я тебе сейчас объясню» — нет.
_GRANT = re.compile(r"(?<![\w-])(?:даю|разрешаю|доверяю|поручаю|прошу)\s+(?:тебе|тебя)(?![\w-])", re.I)


def addressed(text):
    """Обращение ко мне: просьба среди первых восьми слов (to_me) или «смотри», «слушай», «представь»… в первых трёх."""
    head3 = " ".join(_WORD.findall(text or "")[:3]).lower().replace("ё", "е")
    return bool(to_me(text) or _ADDR.search(head3) or _GRANT.search(head3))


# №1421 (пакет 10.12, «ты выскакиваешь тогда, когда тебя не вызывают»): окно «говорить без имени» бывает до 60 с, и в его
# конце фраза без имени — чаще разговор людей рядом или шум, чем продолжение со мной. Первые FOLLOW_FREE_S после ответа —
# как было (любая фраза моя); позже — только то, что похоже на обращение ко мне: просьба (addressed), вопрос, короткий ответ.
FOLLOW_FREE_S = 20.0
STT_SLACK_S = 3.0          # сколько после конца фразы может идти распознавание — не в счёт опоздания
_QHEAD = re.compile(r"^(?:(?:а|и|ну|так|слушай)\s+)?(?:что|чего|чем|как|где|когда|почему|зачем|сколько|кто|кого|кому|какой|какая|"
                    r"какое|какие|каким|какую|чей|чья|куда|откуда|можно|можешь|сможешь|ещ[её]|а\s+если|правда|точно|разве|неужели)"
                    r"(?![\w-])")
_INTRO = r"^(?:(?:ну|а|и|но|нет|не|да|так|слушай)\s+){0,2}"
_NOT_X_BUT_Y = re.compile(r"^(?:нет\s+)?не\s+\S+(?:\s+\S+)?\s+а\s+\S+(?:\s+\S+){0,2}$")   # «не в четверг, а в пятницу»
# просьбы к программе в продолжении разговора со мной — шире, чем to_me (там — проверка ослышанного имени, ревью 1.1.71)
_LATE_ASK = re.compile(r"(?<![\w-])(?:перенеси|отмени|убери|измени|поменяй|закрой|останови|продолжи|повтори|отметь|пришли|скинь|"
                       r"сыграй|спой|прибавь|убавь|верни|выбери|сократи|исправь|поправь|нарисуй|заведи|засеки|отложи|распиши|"
                       r"спланируй|переименуй|скопируй|перемести|установи|обнови|подключи|отключи|зайди|дай|давай)(?![\w-])")
_AND_MORE = re.compile(r"^(?:и|а|ещ[её])\s+\S+(?:\s+\S+)?$")      # «и молоко», «а хлеб» — дописать к сказанному мне
_REPLY = re.compile(_INTRO + r"(?:да|нет|неа|не|ага|угу|конечно|не\s+надо|не\s+нужно|давай|хорошо|ладно|отлично|верно|именно|"
                    r"согласен|согласна|окей|ок|спасибо|потом|теперь|лучше|только|тоже|еще|ещё)(?![\w-])")
# ревью 1.1.71: продолжение со мной без вопроса и просьбы — команды плееру и ответу («громче», «дальше», «подробнее»),
# поправки («не то», «неправильно», «ты не поняла»), уточнение дня и времени («в пятницу», «в семь вечера», «по-английски»)
_LATE_ME = re.compile(_INTRO + r"(?:громче|погромче|тише|потише|дальше|следующ\w*|предыдущ\w*|пропусти|паузу?|на\s+паузу|"
                      r"продолж\w*|подробнее|покороче|короче|понятнее|медленнее|быстрее|заново|повтори|сначала|"
                      r"не\s+то|это\s+не\s+то|не\s+так|неправильно|ошиблась|ошибся|ты\s+(?:не\s+поняла|ошиблась|ошибся)|"
                      r"(?:не\s+)?(?:в|во|на|к|до|через|с|со|после)\s+\S+|по-\w+|по\s+\S+)")


def late_follow_ok(text):
    """Фраза без имени в позднем продолжении разговора — мне? Просьба ко мне, вопрос («?» или вопросительное слово в начале)
    или короткий ответ («да», «нет, не надо»). Рассказ и обрывки речи рядом («сонная абсолютно где все…») — не мне."""
    words = _WORD.findall(text or "")
    if not words:
        return False
    t = " ".join(words).lower().replace("ё", "е")
    return bool(addressed(text) or "?" in text or _QHEAD.search(t) or _LATE_ASK.search(" ".join(t.split()[:4]))
                or (len(words) <= 5 and (_REPLY.search(t) or _LATE_ME.search(t))) or _AND_MORE.search(t) or _NOT_X_BUT_Y.search(t))


_PW_PIPE = re.compile(r"((?:echo|printf)\s+)(['\"]?)([^'\"|;&\s]+)\2(\s*\|\s*sudo)")
_PW_WORD = re.compile(r"(парол\w*|password|passwd|pass)([^.\n]{0,60})", re.I)


# Что инструменты узнали — коротко в истории разговора (отзывы: «забывает IP» — узнала адрес командой, а на «а какой у
# него провайдер?» искала заново или выдумывала: в истории оставался только её ответ словами, без найденного).
FACT_TOOLS = {"web_search", "weather", "read_webpage", "find_notes", "read_file", "files_list", "calc", "list_reminders", "calendar_list",
              "money_report", "payments", "read_emails", "read_email", "search_documents", "ask_knowledge", "system_status", "task_status",
              "look_at_screen", "look_through_camera", "app_update", "ocr", "run_command", "server_run", "world_time", "close_read",
              "save_screenshot"}   # экзамен 1.0.22 (№573): «сделай снимок» → «открой эту папку» — путь снимка в истории, а не догадка
FACT_LEN, FACTS_PER_TURN, FACT_TURNS = 280, 3, 4
# №1445 (12.12): «сколько свободной памяти» — второй раз модель отвечала старой цифрой из истории («узнано инструментами —
# не ищи заново»). Состояние, которое меняется само (память и процессор, погода, время, почта и сообщения, дела и задачи,
# итоги денег, экран), в истории — со временем, когда узнано, и пометкой «меняется — для «сейчас» узнай
# заново». Вывод команд (run_command) — нет: внешний IP и список файлов не меняются сами (facts1022). Время — часы и дата, а не «5 минут назад»: строка не меняется от хода к ходу и не ломает кэш подсказки.
LIVE_TOOLS = {"system_status", "weather", "world_time", "task_status", "list_reminders", "calendar_list", "money_report",
              "payments", "read_emails", "close_read", "look_at_screen", "look_through_camera", "app_update", "done_report",
              "month_summary", "smart_home", "tv", "team_status", "mailing_status", "client_list", "client_deals", "writing_today",
              "insight_ask"}
# крупные (вызов без хода — под своим именем) — живое по op
_LIVE_OPS = {"dela": {"list"}, "money": {"report"}, "mail": {"list"}, "tasks": {"status", "list"}}
# команды, вывод которых меняется сам (память, место, нагрузка, процессы); внешний IP, файлы — нет (facts1022)
_LIVE_CMD = re.compile(r"(?<![\w-])(?:free|df|du|uptime|top|htop|ps|vmstat|iostat|nvidia-smi|sensors|systemctl\s+status|"
                       r"docker\s+(?:ps|stats)|tasklist|wmic|get-process|get-psdrive|battery|acpi)(?![\w-])", re.I)
# поиск о том, что меняется: курс, цена, новости, счёт матча, «сейчас», «сегодня»
_LIVE_ASK = re.compile(r"курс|цен[аыу]|стоит|стоимост|котировк|новост|сч[её]т матча|результат матча|сейчас|сегодня|пробк|"
                       r"rate|price|news|today|now\b", re.I)


def is_live(name, args=None):
    """Результат — состояние, которое меняется само (№1445): по имени, по op крупного, по команде, по словам поиска."""
    a = args if isinstance(args, dict) else {}
    if name in LIVE_TOOLS:
        return True
    if name in _LIVE_OPS:
        return str(a.get("op") or "") in _LIVE_OPS[name]
    if name in ("run_command", "server_run"):
        return bool(_LIVE_CMD.search(str(a.get("command") or a.get("cmd") or "")))
    if name in ("web_search", "read_webpage"):
        return bool(_LIVE_ASK.search(str(a.get("query") or a.get("url") or "")))
    return False


def live_stamp(t=None):
    """Когда узнано — «12.12 в 10:41» (для LIVE_TOOLS в истории)."""
    import time as _t
    return _t.strftime("%d.%m в %H:%M", _t.localtime(t))


def fact_line(name, args, out):
    """Одна строка «что узнала»: имя(главное из аргументов) → начало результата; пароли — ***."""
    a = ""
    if isinstance(args, dict):
        a = next((str(v) for k, v in args.items() if isinstance(v, (str, int, float)) and str(v).strip()), "")
        a = " ".join(a.split())[:80]
    res = " ".join(str(out or "").split())
    if len(res) > FACT_LEN:
        res = res[:FACT_LEN].rstrip() + "…"
    at = f" [на {live_stamp()}]" if is_live(name, args) else ""
    return redact(f"{name}({a}){at} → {res}")


# Ключи и токены (отчёт 256, 25.10: токен умного дома, вставленный в команду, попал в журнал и в отчёт целиком).
_TOKENS = [
    (re.compile(r"\beyJ[\w-]{6,}\.[\w-]{6,}\.[\w-]{6,}"), "eyJ***"),                                    # JWT (Home Assistant и др.)
    (re.compile(r"(Bearer\s+)[\w.~+/=-]{8,}", re.I), r"\1***"),
    (re.compile(r"\b(sk-(?:ant-|proj-)?|ghp_|gho_|github_pat_|xox[abpr]-|glpat-|hf_|AIza)[\w-]{12,}"), r"\1***"),
    (re.compile(r"\bbot\d{5,}:[\w-]{20,}"), "bot***"),
    # №1619 (29.12): секретная ссылка календаря ушла в отчёт целиком — по ней календарь читает кто угодно
    (re.compile(r"\b((?:https?|webcals?)://[^/\s\"'<>,]{1,200})(?=/)[^\s\"'<>,]{0,2000}?(?:\.ics\b(?!\.\w)|private_token=|/private-[0-9a-f]{6}|/public-calendars/|/published/\d/)"
                r"[^\s\"'<>,]{0,2000}", re.I), r"\1/***"),
    (re.compile(r"\b\d{6,12}:AA[\w-]{30,}"), "***:***"),                                                 # токен Telegram без «bot»
    (re.compile(r"((?:токен\w*|token|api[_ -]?key|ключ\w*(?:\s+api)?|secret|секрет\w*)[\"']?\s*(?:api\s*)?[:=]?\s*[\"'«]?)"
                r"(?=[\w.+/=-]*\d)(?=[\w.+/=-]*[A-Za-z])[\w.+/=-]{20,}", re.I), r"\1***"),
]


# 1.0.29 (Политика конфиденциальности: «почта и телефоны в журнале скрываются»): адрес почты — первая буква и домен
# (n***@yandex.com: видно, какая почта сломалась, но не чья); телефон — номер с «+» или с разделителями, 10–15 цифр,
# последние две остаются. Время, даты, версии и номера записей (без разделителей) не трогаем.
_EMAIL_RX = re.compile(r"(?<![\w.+-])([A-Za-z0-9])[A-Za-z0-9._%+-]*@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
_PHONE_RX = re.compile(r"(?<![\w.+/:-])(\+\d[\d ()-]{8,18}\d|\(?\d{1,4}\)?(?:[ -]\(?\d{2,4}\)?){2,5})(?![\w.:/])")
# строки журнала с текстом человека и ответами (для отчёта «без фраз разговора»): вопрос, услышанное, быстрый ответ,
# ответ, действие с аргументами и результатом, вспомненные записи, передача вопроса персонажу
TALK_LINE_RX = re.compile(r"[❓📝⚡💬🔧📎🗣]|👥 \S+ передаёт вопрос|Разговор записан")


def mask_personal(text):
    """Почта и телефоны → n***@домен, +*** ** 67. Для отчётов и текстов сбоев в пульсе."""
    t = _EMAIL_RX.sub(lambda m: m.group(1) + "***@" + m.group(2), str(text or ""))

    def ph(m):
        d = re.sub(r"\D", "", m.group(0))
        return m.group(0) if not 10 <= len(d) <= 15 else "+*** ** " + d[-2:]
    return _PHONE_RX.sub(ph, t)


def mask_tokens(text):
    """Ключи API, JWT, токены ботов и «токен: <длинная строка>» → ***. Для журнала и отчётов."""
    t = str(text or "")
    for rx, rep in _TOKENS:
        t = rx.sub(rep, t)
    return t


def redact(text):
    """Пароли и токены — не в журнал: «echo 'пароль' | sudo -S», «пароль администратора 1234abcd», JWT, ключи API → ***."""
    t = _PW_PIPE.sub(lambda m: m.group(1) + m.group(2) + "***" + m.group(2) + m.group(4), mask_tokens(text))
    return _PW_WORD.sub(lambda m: m.group(1) + re.sub(r"(?<![\w/])(?=\S*\d)\S{4,}", "***", m.group(2)), t)


def _spoken_question(q):
    """Вопрос «выполнить?» вслух — коротко: длинную команду не диктуем, она показана в виджете целиком."""
    q = (q or "").strip()
    if len(q) <= 90 and not re.search(r"[|;$`{}<>=\\&]|\s-{1,2}\w", q):
        return q
    code = re.compile(r"[|;$`{}<>=\\&/]|\s-{1,2}\w|^\s*(sudo|echo|cd|ls|cat|grep)\b")
    parts = q.split(": ")
    head = parts[0]
    for part in parts[1:]:
        if code.search(part) or len(head) + len(part) > 90:
            break
        head += ": " + part
    head = head.strip().rstrip("?")
    if len(head) > 90:
        head = head[:80].rsplit(" ", 1)[0]
    return f"{head}? Подробности — на экране."


def _tool_detail(name, args):
    """Что именно делает инструмент — одной строкой для «хода работы» (команда, запрос, файл, адрес)."""
    a = args if isinstance(args, dict) else {}
    for k in ("command", "query", "question", "url", "path", "file", "name", "text", "city", "title"):
        v = a.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()[:240]
    for v in a.values():
        if isinstance(v, str) and v.strip():
            return v.strip()[:240]
    return ""


# Ответ, который будут читать с экрана (владелец 20.11: «если большие сложные ответы — сказала, что лучше прочитать… само
# чтение бледное, единообразное — сделать живее, как в текстовом редакторе»): вопрос набран текстом, а просят разбор, анализ,
# сравнение, план — или к вопросу приложен/вставлен большой текст. Тогда можно оформить для чтения, а вслух — только суть
READ_ASK_RX = re.compile(r"проанализ|анализ|разбер|разбор|сравни|сравнен|оцени|оценк|проверь|рецензи|ревью|аудит|"
                         r"план\b|спланир|опиши подробно|подробно|распиши|структур|отч[её]т|вывод|слабост|противореч|ошибк|"
                         r"плюсы и минусы|за и против|review|analy[sz]e|compare", re.I)
READ_HINT = ("Этот ответ будут ЧИТАТЬ с экрана (вопрос набран текстом, ответ большой). Здесь, в отличие от обычного "
             "разговора, оформи для чтения: первым абзацем — суть в 2–3 предложениях без разметки (только его я прочту вслух), "
             "дальше — короткие подзаголовки (## …), главное **жирным**, перечисления — списком (- … или 1. …). Без таблиц "
             "и без эмодзи.")
READ_VOICE = 450         # «для чтения» — вслух только начало (суть), дальше — «на экране»


def read_mode(text, typed):
    """Ответ «для чтения»: набран текстом и просят разбор/анализ/план — или к вопросу большой текст/вложение."""
    if not typed:
        return False
    body = (text or "").split("\n\nВложения:")[0]
    return bool(READ_ASK_RX.search(ask_core(text))) or len(body) > LONG_ASK or "\n\nВложения:" in (text or "")


LONG_ASK = 1500          # длиннее — в вопросе вставлен текст: о чём просят, ищем в начале и в конце (ask_core)


# отказ действия программой (не сбой) — по началу результата (так же REFUSE_RX в 12-tools.js)
REFUSE_RX = re.compile(r"^(?:Записывать не нужно|Не записано|Не запущено|Не поставлено|Не отправлено|Снимок не сделан|Ошибка: не записано)(?![^.\n]*повторно)")


def ask_core(text):
    """Сама просьба человека без вставленного текста (владелец 20.11: вставил спецификацию на 21 000 знаков и «проанализируй»
    — по словам из текста подобрался навык «утренняя сводка» и новости: «Доброе утро, Миша…»). Вложения отрезаем; длинный
    текст — первый абзац (до 300 знаков) и последние абзацы (до 600): просьбу пишут до или после вставки. По этому
    подбираются навыки, плагины и группы действий; сам вопрос модели — целиком."""
    t = (text or "").split("\n\nВложения:")[0].strip()
    if len(t) <= LONG_ASK:
        return t
    paras = [p.strip() for p in re.split(r"\n\s*\n", t) if p.strip()]
    head = paras[0] if len(paras) > 1 and len(paras[0]) <= 300 else ""
    tail = [paras[-1][-600:]] if paras else []
    if len(paras) > 2 and len(tail[0]) < 60 and len(paras[-2]) <= 300:
        tail.insert(0, paras[-2])                 # «…\n\nЧто скажешь?» — просьба в двух последних абзацах
    return "\n\n".join(([head] if head else []) + tail)


class Turn:
    """Один ход разговора (вопрос → ответ): номер, флаг отмены, сказанные фразы и полный текст ответа."""
    def __init__(self, n):
        self.n = n
        self.t0 = time.monotonic()  # когда начался: спрятали ли виджет в этом ходе (engine_answer: без «Ваша очередь»)
        self.cancel = threading.Event()
        self.spoken = []
        self.full = ""
        self.via = None          # откуда вопрос не голосом (Telegram): {"done": f(text), "confirm": f(q), "speak": bool}
        self.via_job = False     # дело по расписанию (via["job"]): ответ не показываем сразу — решает _run_job
        self.report = None       # f(ok, text) после хода: ok — True/False, None — ход перебили (дела по расписанию)
        self.error = ""


# продолжение разговора без имени — не дольше и не длиннее этого: дальше это разговор людей рядом, не со мной
# длинная фраза без имени после ответа — разговор людей рядом. №514 (04.11): «не успеваешь сказать больше трёх
# предложений» — 9,8 с и 22 слова отбрасывались; порог 12 с / 32 слова, а обращение ко мне (addressed) — моё при любой длине
FOLLOW_MAX_S, FOLLOW_MAX_WORDS = 12.0, 32
LONG_SPEECH = ((10.0, 0.6), (4.0, 0.35))   # №514: говорят долго — между предложениями пауза длиннее: (сколько говорят, с; +пауза, с)
PAUSE_EXTRA_MAX = 600       # подстройка паузы конца фразы — не больше +600 мс (№226: при +900 ассистент «всё медленнее»)
SLEEP_STRONG = {"стоп", "stop", "хватит", "замолчи", "замолкни", "стой", "тихо", "тишина", "пауза", "достаточно", "помолчи",
                "прекрати", "прекращай", "остановись", "останови", "перестань", "отмена", "отмени", "отбой", "всё", "все",
                "спасибо", "спасиб", "благодарю", "пока", "стопэ", "стоб"}
SLEEP_SOFT = {"пожалуйста", "уже", "ну", "а", "давай", "же", "так", "на", "этом", "сейчас", "ладно", "хорошо", "окей", "ок",
              "ok", "okay", "it", "please", "молодец", "понял", "поняла", "спать", "пора", "говорить", "болтать"}


def low_priority():
    """Понижает приоритет текущего потока для тяжёлой фоновой работы (загрузка моделей): звук, слух и нажатия
    в виджете не должны ждать, пока грузится GigaAM на слабом компьютере. Linux/macOS — nice 10 для потока."""
    if os.name == "nt":                  # Windows: фоновый режим потока — ниже и процессор, и диск, и память
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentThread.restype = ctypes.c_void_p
            if not k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()), 0x00010000):      # THREAD_MODE_BACKGROUND_BEGIN
                k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()), -2)                 # THREAD_PRIORITY_LOWEST
        except Exception:  # noqa: BLE001
            pass
        return
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
    except (AttributeError, OSError):
        pass


THANKS = {"спасибо", "спасиб", "благодарю", "благодарствую", "спс", "сенкс", "thanks", "thank"}
THANKS_FILL = {"большое", "огромное", "тебе", "вам", "тебя", "за", "все", "всё", "помощь", "очень", "ну", "ладно", "хорошо",
               "окей", "ок", "понял", "поняла", "отлично", "супер", "you", "much", "так", "уже", "понятно", "ясно"}
THANKS_REPLIES = ("Пожалуйста!", "Обращайтесь!", "Пожалуйста, обращайтесь!", "Всегда пожалуйста!")


def thanks_phrase(text):
    """«Спасибо», «спасибо большое», «благодарю тебя», «ладно, спасибо» — только благодарность (без «стоп», «хватит»).
    Отвечаем коротко («Пожалуйста!») и засыпаем до имени: молчаливое засыпание на «спасибо» выглядело так, будто
    помощница не услышала (отчёт 11.10)."""
    t = re.sub(r"[^\w\s]", " ", (text or "").lower().replace("ё", "е"))
    words = t.split()
    if not words or len(words) > 6:
        return False
    return any(w in THANKS for w in words) and all(w in THANKS or w in THANKS_FILL for w in words)


ACK_ONLY = {"хорошо", "ладно", "понятно", "ясно", "ок", "окей", "угу", "ага", "понял", "поняла", "отлично", "супер", "договорились",
            "принято", "класс", "круто", "ясненько", "okay", "ok"}
ACK_FILL = {"ну", "а", "все", "всё", "так", "тогда", "вот", "уже", "понял", "поняла"}


def ack_phrase(text):
    """«Хорошо», «понятно», «ну ладно», «ок, понял» — человек просто отозвался на ответ («Базовый разговор» 03.12: у колонки
    на это тишина, а модель отвечала «Рада помочь! Если что — я рядом»). Только когда Лира сама не спрашивала (ack_closes)."""
    t = re.sub(r"[^\w\s]", " ", (text or "").lower().replace("ё", "е"))
    words = t.split()
    return 0 < len(words) <= 4 and any(w in ACK_ONLY for w in words) and all(w in ACK_ONLY or w in ACK_FILL for w in words)


# №1480 (14.12): «у меня на сегодня и на завтра пять задач» → Лира отвечает → человек 25 с диктует задачи без имени — и всё
# пропало: «длинная фраза без имени — разговор рядом». Длинный ответ ждут, когда Лира спросила (в последних фразах ответа
# есть «?», «перечислите», «диктуйте», «расскажите», «какие…») или когда человек сам объявил список («пять задач», «запиши»,
# «сейчас перечислю», «диктую») — тогда это продолжение со мной, какой бы длинной ни была фраза
_ASKS = re.compile(r"\?|перечисл|продиктуй|диктуйте|расскаж|назов|какие\b|что именно|слушаю|жду\b|говорите|давайте запишем|"
                   r"скажите,? (?:что|какие|когда)", re.I)
_ANNOUNCES = re.compile(r"(?<![а-яё])(?:\d+|два|две|три|четыре|пять|шесть|семь|восемь|девять|десять|несколько)\s+"
                        r"(?:задач|дел|пункт|вещ|заметк|напоминани|покуп)|запиши|записывай|сейчас (?:скажу|перечислю|продиктую|расскажу)|"
                        r"диктую|слушай внимательно|список", re.I)


# №1474/№1479 (14.12): человек вставил в чат кусок переписки («Копировать … 21:08 Лира Хорошо, беру это на себя: каждый день в
# 9:00 — «Собирай сводку…» … Где результат?») — быстрый путь «дело по расписанию» завёл ещё одно дело из текста самой Лиры.
# Вставленная переписка и повтор моих же слов — не команда: такой текст — модели (она видит разговор и ответит «где результат»)
_UI_WORDS = re.compile(r"(?<![а-яё])(?:копировать|прослушать|рентген|изменить|скопировать)(?![а-яё])", re.I)
_SPEAKER = re.compile(r"(?<![\d:])\d{1,2}:\d{2}\s+(?:лира|патрик|ева|лера|джарвис|вы|я)(?![а-яё])", re.I)


def _flat(t):
    return re.sub(r"[^\w]+", " ", str(t or "").lower().replace("ё", "е")).strip()


def pasted_input(text, history):
    """Вставлен кусок переписки (кнопки «Копировать», «Прослушать», «21:08 Лира») или мои же слова из недавних ответов
    (≥ 50 знаков подряд) -> True: быстрые пути без модели пропускаем (№1474)."""
    t = str(text or "")
    if len(t) < 40:
        return False
    if len(_UI_WORDS.findall(t)) >= 2 or _SPEAKER.search(t):
        return True
    ft = _flat(t)
    if len(ft) < 50:
        return False
    mine = [_flat(m.get("content")) for m in (history or [])[-12:] if m.get("role") == "assistant"]
    mine = [m for m in mine if len(m) >= 50]
    return any(ft[i:i + 50] in m for i in range(0, len(ft) - 49, 25) for m in mine)


def awaits_long(history):
    """Ждём длинный ответ: Лира спросила или попросила перечислить, или человек сам объявил список (№1480)."""
    msgs = [m for m in (history or []) if m.get("role") in ("user", "assistant")][-2:]
    last_a = next((str(m.get("content") or "") for m in reversed(msgs) if m.get("role") == "assistant"), "")
    last_u = next((str(m.get("content") or "") for m in reversed(msgs) if m.get("role") == "user"), "")
    tail = " ".join(re.split(r"(?<=[.!?…])\s+", last_a.strip())[-3:])[-400:]
    return bool(_ASKS.search(tail)) or bool(_ANNOUNCES.search(last_u[-300:]))


def ack_closes(history):
    """Последний ответ Лиры — не вопрос: «хорошо» в ответ закрывает разговор. Спросила («Включить джаз?») — «хорошо» = «да»."""
    last = next((m.get("content") for m in reversed(history or []) if m.get("role") == "assistant"), None)
    return bool(last) and not str(last).rstrip(" .!…»\"'").endswith("?")


# Распознаватель иногда пишет «стоп» латиницей или с ошибкой («Ctop.», «Сстоп», «Стоб», «Паузу», отзыв 11.10) — и тогда
# помощница не замолкала, а отвечала «Хорошо, я слушаю». Слово приводим к нашему: латинские буквы — двумя способами
# (похожие по виду: C→С, p→р; по звуку: p→п, u→у), затем близость к главным стоп-словам (не меньше 0,8 по правкам).
# Тот же разбор — на телефоне (stopWord в app.js).
_LOOK = str.maketrans("aceopxyktmhb", "асеорхуктмнв")
_PHON = str.maketrans("abcdefghiklmnoprstuvyz", "абсдефгхиклмнопрстувыз")
STOP_CORE = ("стоп", "пауза", "хватит", "замолчи", "помолчи", "прекрати", "остановись")


def _similar(a, b):
    """Похожесть слов по числу правок (Левенштейн): 1 — одинаковые. Так же считает телефон."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return 1 - prev[-1] / max(len(a), len(b), 1)


def stop_word(w):
    """Слово → стоп-слово из SLEEP_STRONG («Ctop» → «стоп», «паузу» → «пауза», «сстоп» → «стоп») или None."""
    w = (w or "").lower().replace("ё", "е")
    if w in SLEEP_STRONG:
        return w
    cands = [w]
    if re.search(r"[a-z]", w):
        cands += [w.translate(_LOOK), w.translate(_PHON)]
    for c in cands:
        if c in SLEEP_STRONG and c not in {"все", "всё", "пока", "спасибо", "спасиб", "благодарю"}:
            return c
    for c in cands:
        if len(c) >= 4 and not re.search(r"[a-z]", c):
            best = max(STOP_CORE, key=lambda s: _similar(c, s))
            if _similar(c, best) >= 0.8:
                return best
    return None


def is_sleep_phrase(text):
    """«Стоп», «Stop.», «хватит, спасибо», «всё, отбой», «ладно, помолчи» — фраза целиком про «замолчи».
    Такие фразы не идут в модель: ассистент засыпает до следующего имени (как «Алиса, хватит»).
    Ослышки «стопа» («Ctop.», «Сстоп», «Паузу») — тоже (stop_word)."""
    t = re.sub(r"[^\w\s]", " ", (text or "").lower().replace("ё", "е"))
    words = [w if w in SLEEP_SOFT else (stop_word(w) or w) for w in t.split()]
    if not words or len(words) > 5:
        return False
    if " ".join(words) in {"не надо", "не нужно", "ничего", "забудь", "никак", "ничего не надо", "уже не надо", "не надо уже"}:
        return True
    strong = [w for w in words if w in SLEEP_STRONG or w.replace("е", "ё") in SLEEP_STRONG]
    if not strong or not all(w in SLEEP_STRONG or w in SLEEP_SOFT or w.replace("е", "ё") in SLEEP_STRONG for w in words):
        return False
    if set(strong) <= {"все", "всё", "спасибо", "спасиб", "пока"} and len(words) > 2:
        return False                                  # «спасибо, а что ещё…» — не прощание
    return True


# Окно ассистента голосом — фраза целиком (вежливые слова не мешают): «спрячься» — виджет в трей, ассистент слушает;
# «покажись» — вернуть виджет; «отключись» — выйти из Dewiar совсем (ядро тоже: голосом обратно уже не включить).
# Только целиком: «спрячь файл в папку» или «выключи компьютер» — не сюда (компьютер — pc.py).
# в начале может стоять имя («Лира, спрячься» — STT отдаёт его вместе с командой): одно слово, кроме «не»
_WIN_FILL = r"(?:(?!не\s)[a-zа-я]{2,15}\s+(?=(?:ну|а|давай|теперь|пока|уже|пожалуйста|можешь|ка|спря[чк]|скрой|исчезни|сверни|уйди|иди|уходи|убери|покаж|появись|вернись|выйди|верни|отключ|выключ|заверш|закр|хочу|открой|запусти|включи|поиграем|сыграем|поиграть|во)))?" \
            r"(?:(?:ну|а|давай|теперь|пока|уже|пожалуйста|можешь|ка|совсем|полностью|насовсем)\s+)*"
_WIN_TRAY = r"(?:трей|трэй|tray|трея)"
# игры «Досуга» (ui/assets/arcade): «в змейку», «в гонки»… и названием — «змейку», «змейка»
GAME_NAMES = {"snake": r"змейк\w*|змею", "racer": r"гонк\w*", "bricks": r"кирпичик\w*|арканоид\w*",
              "plane": r"пилот\w*|самол[её]т\w*|самолётик\w*|самолетик\w*|небесн\w+\s+пилот\w*", "bip": r"бип\w*|бегалк\w*",
              "blocks": r"блоки|тетрис\w*", "candy": r"конфетк\w*|три\s+в\s+ряд", "merge": r"слияни\w*|2048",
              "sudoku": r"судоку", "fifteen": r"пятнашк\w*", "reversi": r"реверси|отелло", "sea": r"морск\w+\s+бо\w*|кораблик\w*",
              "tictac": r"крестик\w*(?:[\s-]+нолик\w*)?|нолик\w*", "crossword": r"кроссворд\w*", "words": r"пять\s+букв|вордл\w*|wordle",
              "glow": r"ог[оа]н[её]к\w*|огоньк\w*|сказк\w*",
              "five": r"пять\s+в\s+(?:ряд|линию)|гомоку", "pairs": r"найди\s+пару|пар[ыу]|мемори",
              # 24.10: пять новых — без «почты» и «фонарика»: «открой почту», «включи фонарик» — не игры
              "farm": r"хутор\w*|ферм\w*", "dark": r"кто\s+боится\s+темноты|темнот\w*", "post": r"колюч\w+\s+почт\w*|почтальон\w*|[её]жик\w*",
              "doodle": r"каляк\w*", "pinball": r"(?:звёздн\w+\s+|звездн\w+\s+)?пинбол\w*|флиппер\w*", "hop": r"выше\s+облаков|прыгалк\w*|попрыгунчик\w*|тимош\w*",
              "basket": r"лукошк\w*|яйц\w*|ловить\s+яйц\w*|ну,?\s+погоди"}
_GAMES_NOM = "(?:" + "|".join(GAME_NAMES.values()) + ")"
_GAMES = r"в\s+" + _GAMES_NOM


def play_game(text):
    """«Поиграем в змейку» -> "snake"; без названия игры -> ""."""
    t = (text or "").lower().replace("ё", "е")
    return next((k for k, rx in GAME_NAMES.items() if re.search(r"(?<![а-я])(?:" + rx.replace("ё", "е").replace("[её]", "е") + r")", t)), "")
WINDOW_RX = {
    "tray": re.compile(rf"^{_WIN_FILL}(?:(?:спрячься|спрячся|спрякся|спрячтесь|скройся|исчезни|свернись|уйди)(?:\s+в\s+{_WIN_TRAY})?|"
                       rf"(?:спрячь|убери|сверни|скрой)\s+(?:виджет|окно|окошко|себя)(?:\s+в\s+{_WIN_TRAY})?|"
                       rf"(?:иди|уходи)\s+в\s+{_WIN_TRAY})(?:\s+пожалуйста)?$"),
    "show": re.compile(rf"^{_WIN_FILL}(?:покажись|появись|вернись\s+на\s+экран|выйди\s+из\s+{_WIN_TRAY}|"
                       r"(?:покажи|верни)\s+(?:виджет|окно|окошко|себя))(?:\s+пожалуйста)?$"),
    # «Досуг» (24.10): «Лира, давай поиграем», «хочу поиграть», «открой игры», «поиграем в змейку» — полка игр у виджета.
    # Только целиком и только свои игры: «давай сыграем в города» — это разговорная игра, её ведёт модель.
    "play": re.compile(rf"^{_WIN_FILL}(?:(?:поиграем|сыграем|поиграть|поиграй\s+со\s+мной|сыграй\s+со\s+мной)(?:\s+(?:во\s+что\s*-?\s*нибудь|"
                       rf"в\s+игр[уы]|немного|чуть\s*-?\s*чуть|{_GAMES}))*|хочу\s+(?:поиграть|играть|в\s+игр[уы])(?:\s+{_GAMES})?|"
                       rf"(?:открой|запусти|включи|покажи)\s+(?:игры|игру|досуг|аркаду|{_GAMES_NOM})(?:\s+{_GAMES_NOM})?|"
                       r"во\s+что\s+(?:бы\s+)?(?:поиграть|поиграем|сыграть))(?:\s+пожалуйста)?$"),
    # «Вырезать кусок экрана» (идея №83, 03.11): «вырежи кусок экрана», «скопируй текст с экрана», «распознай текст на
    # экране» — окно выделения поверх экрана (ui/snip.html), вырезанное — в блокнот, текст — в буфер обмена.
    "snip": re.compile(r"^(?:[a-zа-я]{2,15}\s+)?(?:(?:ну|а|давай|пожалуйста|можешь)\s+)*"
                       r"(?:(?:вырежи|вырезать|выреж|отрежи|выдели)\s+(?:(?:мне\s+)?(?:кусок|кусочек|часть|область|фрагмент|текст)\s+)?(?:с\s+|со\s+|из\s+)?экран[ае]?|"
                       r"(?:скопируй|скопировать|сними|возьми|распознай|распознать|прочитай|прочитать|вытащи)\s+(?:мне\s+)?текст\s+(?:с|со|на|из)\s+"
                       r"(?:(?:части|куска|области)\s+)?экран[ае]?|(?:кусок|часть|область)\s+экрана\s+в\s+(?:текст|блокнот))"
                       r"(?:\s+пожалуйста)?$"),
    "quit": re.compile(rf"^{_WIN_FILL}(?:отключись|выключись|завершись|закройся|выйди\s+из\s+(?:программы|приложения)|"
                       r"(?:закрой|выключи|отключи)\s+(?:программу|приложение|ассистента|себя|dewiar|девиар|дьюар))"
                       r"(?:\s+(?:совсем|полностью|насовсем))?(?:\s+пожалуйста)?$"),
}


def window_phrase(text):
    """«Спрячься», «уйди в трей» -> "tray"; «покажись» -> "show"; «отключись», «закрой программу» -> "quit"; иначе None."""
    t = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (text or "").lower().replace("ё", "е"))).strip()
    return next((k for k, rx in WINDOW_RX.items() if rx.match(t)), None)


MEDIA_STOP = {"пауза", "стоп", "стой", "хватит", "тихо", "тишина", "замолчи"}   # одно слово при музыке — пауза
# «позови Лиру», «дай слово Эве, пусть расскажет…» — передать разговор другому персонажу: группа 1 — имя, 2 — остаток фразы
# «Обновись», «проверь обновления», «есть новая версия?» — сразу, без модели (22.10, владелец: написал «Обновись» — Лира
# ответила «сейчас посмотрю, как обновляется Dewiar» и ничего не сделала).
UPDATE_RX = re.compile(r"^\s*(?:[а-яё]+,\s*)?(?:пожалуйста,?\s*)?(?:обновись|обновляйся|"
                       r"обнови(?:сь)?\s+(?:себя|программу|приложение|dewiar|девиар)|"
                       r"(?:проверь|посмотри|глянь)\s+(?:есть\s+ли\s+)?(?:свои\s+)?обновлени[яе]\w*|"
                       r"есть\s+(?:ли\s+)?(?:обновлени[ея]|нов(?:ая|ые)\s+верси[яи])|"
                       r"обнови(?:сь)?\s+до\s+(?:последней|новой|свежей)\s+версии)"
                       r"(?:\s*,?\s*пожалуйста)?\s*[.!?]*\s*$", re.I)
CALL_RX = re.compile(r"^\s*(?:а\s+|ну\s+|слушай,?\s+)?(?:позови(?:те)?|зови|пригласи|дай(?:те)?\s+слово|передай\s+слово|"
                     r"переключи(?:сь)?\s+на|хочу\s+(?:поговорить|говорить)\s+с|пусть\s+(?:ответит|скажет|расскажет))"
                     r"\s+([\wё-]+)[\s,.!?:;—-]*(.*)$", re.I | re.S)


def strip_text(msgs, piece):
    """Сообщения без куска текста (справки из папок, №1262): в строках и в частях {"type": "text"}."""
    def cut(t):
        return t.replace(piece, "").replace("\n\n\n\n", "\n\n") if isinstance(t, str) else t
    out = []
    for m in msgs:
        c = m.get("content")
        if isinstance(c, list):
            c = [dict(x, text=cut(x.get("text"))) if isinstance(x, dict) and x.get("type") == "text" else x for x in c]
        else:
            c = cut(c)
        out.append(dict(m, content=c))
    return out


def last_ask(msgs):
    """№1266 (02.12): фильтр тем поставщика срабатывал и на прошлую переписку («чей Крым», ядерные удары — в той же
    беседе), а не только на отрывки папок. Для повтора — только последняя просьба (и то, что после неё: действия и их
    итоги); служебные system — на месте."""
    i = max((k for k, m in enumerate(msgs) if m.get("role") == "user"), default=0)
    return [m for m in msgs[:i] if m.get("role") == "system"] + list(msgs[i:])


def _first_then_stream(gen):
    """Дождаться первого события потока (ошибка сервера всплывёт здесь, до первого слова), дальше — потоком."""
    import itertools
    try:
        first = next(gen)
    except StopIteration:
        return iter(())
    return itertools.chain([first], gen)


def _has_images(x):
    if isinstance(x, dict):
        return x.get("type") in ("image", "image_url") or any(_has_images(v) for v in x.values())
    if isinstance(x, list):
        return any(_has_images(v) for v in x)
    return False


def _drop_images(x):
    """Сообщения без картинок: вместо них — пометка, что модель их не видит."""
    if isinstance(x, list):
        out = []
        for v in x:
            if isinstance(v, dict) and v.get("type") in ("image", "image_url"):
                out.append({"type": "text", "text": "(картинка есть, но эта модель не умеет смотреть картинки — "
                                                    "скажи об этом пользователю честно, не выдумывай, что на ней)"})
            else:
                out.append(_drop_images(v))
        return out
    if isinstance(x, dict):
        d = {k: _drop_images(v) for k, v in x.items()}
        c = d.get("content")
        if d.get("role") in ("user", "assistant") and isinstance(c, list) and c and \
                all(isinstance(v, dict) and v.get("type") == "text" for v in c):
            d["content"] = "\n".join(v.get("text", "") for v in c)      # остался только текст — обычной строкой
        return d
    return x


# всё, что ниже, видят части движка (engine_*.py): from engine_base import *
def disk_full(e):
    """Ошибка — от заполненного диска: «No space left on device» (ENOSPC) или «No usable temporary directory» (Python не
    смог создать временный файл ни в одной папке — так бывает, когда места нет совсем; отчёт №395)."""
    t = str(e)
    return (getattr(e, "errno", None) == 28 or getattr(e, "winerror", None) == 112 or "No space left" in t
            or "No usable temporary directory" in t or "[Errno 28]" in t or "os error 112" in t)   # 112 — Windows: диск полон (№844)


def disk_free_mb(path=None):
    import shutil as _sh
    try:
        return _sh.disk_usage(str(path or STATE_DIR)).free / 2 ** 20
    except OSError:
        return None


def disk_full_note():
    free = disk_free_mb()
    left = f" (свободно {free:.0f} МБ)" if free is not None else ""
    return (f"Диск заполнен{left} — без места не работают микрофон, голос и настройки. Освободите хотя бы 1 ГБ "
            "(корзина, загрузки, кэш) — Dewiar продолжит сам.")


def folder_blocked(e):
    """№1321 (05.12, Windows): «[WinError 2] Не удается найти указанный файл: '…\\Documents\\Dewiar\\Входящие'» и «[Errno 9]
    Bad file descriptor» на Напоминания.md — сама папка на месте, а создать в ней папку или записать файл Windows не даёт
    («Контролируемый доступ к папкам» Защитника, OneDrive с «Документами»). -> путь, куда не дали писать, или "" (обычная
    ошибка). «Нет файла» — только когда папка над ним есть: просто опечатку в пути за запрет не принимаем."""
    if os.name != "nt" and not os.environ.get("DEWIAR_FAKE_WIN_BLOCK"):
        return ""
    f = getattr(e, "filename", None)
    if not f:
        return ""
    no = getattr(e, "errno", None)
    pf = Path(str(f))
    if no in (13, 1, 9) or getattr(e, "winerror", None) in (5, 1314):
        return str(pf)
    if no == 2 and pf.parent.is_dir() and not pf.exists():
        return str(pf)
    return ""


def folder_blocked_note(path):
    where = Path(str(path)).parent
    return (f"Windows не даёт Dewiar записывать в папку «{where}» — так делает «Контролируемый доступ к папкам» Защитника "
            "(или OneDrive, если «Документы» в нём). Что сделать: Безопасность Windows → «Защита от вирусов и угроз» → "
            "«Защита от программ-шантажистов» → «Разрешить работу приложения через контролируемый доступ» → добавьте Dewiar; "
            "или выберите для файлов Dewiar другую папку: студия → «Мои файлы».")


__all__ = [n for n in dict(globals()) if not n.startswith("__")]
