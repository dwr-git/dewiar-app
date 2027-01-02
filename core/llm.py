"""«Мозг»: разговор с моделью — любой OpenAI-совместимый сервер (vLLM, Ollama, llama.cpp, LM Studio, OpenRouter,
OpenAI…), родной API Ollama (/api/chat) или Anthropic Claude.

stream_events() — поток ("text", кусок) и ("tools", вызовы). Сам подстраивается под сервер: что тот не принимает
(поле tools, роль tool, chat_template_kwargs, /chat/completions), запоминается по адресу в _no_tools, _flat, _native
до перезапуска. Здесь же: вырезание «размышлений» (ThinkStripper), вызовы функций из текста (ToolTagStripper,
parse_tool_call), проверка и поиск серверов (test_profile, probe_tools, probe_server, discover_local), подготовка
текста к озвучке (CodeFilter, SentenceSplitter, speakable). Способ вызова инструментов хранит engine_answer.py.

Части (чистое ядро, 1.0.15): llm_base — общее (журнал, что сервер отверг, «своя ли модель»); llm_text — ответ как текст
(размышления, вызовы не по протоколу, разбор вызова); llm_messages — история, кеш подсказки, учёт токенов; llm_hints —
как отвечать на вопрос (думать, температура, чтение, ожидание, иероглифы); llm_net — «Сеть Лиры»; llm_speech — текст
для озвучки. Здесь — соединение: поток stream_events, повторы, ошибки для человека, свои серверы. Проверки подменяют
llm.stream_events, llm.stream_chat, llm._port_open… — поэтому они и их вызывающие остаются в этом файле.
"""

import contextlib
import os
import json
import logging
import re
from html import unescape as html_unescape
import sys
import threading
import time

import httpx

_SERVED = threading.local()          # кто ответил на последний запрос в этом потоке (облако Dewiar: X-Dewiar-Server / -Model)


def last_served():
    """-> {"srv": "main"|"lite"|"w3"|"n…", "model": "…"} последнего ответа облака Dewiar в этом потоке или None."""
    return getattr(_SERVED, "v", None)


def served_label(sv):
    """Кто ответил — для людей: «лёгкий мозг (qwen3-4b)», «основной мозг (…)», «сервер «Мощностей» (…)», «узел «Сети Лиры»»."""
    if not sv or not sv.get("srv"):
        return ""
    srv = sv["srv"]
    who = ("основной мозг" if srv == "main" else "лёгкий мозг" if srv == "lite" else "узел «Сети Лиры»" if srv.startswith("n")
           else "сервер «Мощностей»" if srv.startswith("w") else srv)
    return who + (f" ({sv['model']})" if sv.get("model") else "")

from settings import LLM_PRESETS

# разбор и подготовка разложены по модулям (чистое ядро, 1.0.15 — docs/CORE_PLAN.md): общее — llm_base, ответ модели как текст — llm_text,
# история и кеш — llm_messages, поток ответа (SSE, сборка) — llm_sse, подсказки к вопросу — llm_hints, «Сеть Лиры» — llm_net, текст для голоса — llm_speech.
# Здесь — соединение с моделями: поток, повторы, свои серверы. Все прежние имена — по-прежнему llm.<имя>
from llm_base import (  # noqa: F401,E402 — прежние имена llm.* на месте
    LLMError, _flat, _llamacpp, _local_base, _LOCAL_HOST, log, _no_force, _no_kw, _no_tools, _no_usage, prompt_tools_mode, _REJECT,
    _usage)
from llm_text import (  # noqa: F401,E402 — прежние имена llm.* на месте
    aloud, aloud_tail, ask_ru, _arg_value, _ARGS_KEYS, _BARE_CALL, BareCallCatcher, _BR_CALL, BR_MAX, _BR_OPEN, _br_place_ok, _BR_POS,
    _BR_WORDS, bracket_call, BracketCallFilter, _call_parts, _DB, _DC, _DO, dsml_calls, _DSML_END, _DSML_INVOKE,
    _DSML_OPEN, _DSML_PARAM, _dsml_part, _DSML_STRAY, _DSML_WORDS, DSMLFilter, _FINAL_MARK, _HARMONY, _loads_loose,
    _NAME_KEYS, parse_tool_call, _REASON_START, _REASON_WORDS, repair_json, ThinkStripper, tools_prompt,
    ToolTagStripper, WIN_PATH_RX)
from llm_messages import (  # noqa: F401,E402 — прежние имена llm.* на месте
    ask_text, cache_hints, cache_key, _clean_messages, _ctx_cut, DEFAULT_MAX_TOKENS, drop_profile, flat_messages,
    _has_tool_history, hist_mark, image_block, last_usage, _mark_last_block, PROFILE_END, PROFILE_HEAD, put_profile,
    take_profile, take_usage, tool_turn_messages, usage_line, _usage_ok, user_message, with_tail)
from llm_hints import (  # noqa: F401,E402 — прежние имена llm.* на месте
    BUSY_RX, _CJK, _CJK_ASK, CREATIVE_ASK, CREATIVE_TEMP, creative_temp, drop_cjk, HARD_ASK, last_ask, last_pics, POEM_ASK, POEM_NOTE,
    prof_temp, RATE_WAIT, READ_ASK, READ_AUTHORS, READ_NOTE, reading, RECO_ASK, RECO_NOTE, _WAIT, wait_hint,
    wait_info, _wait_track, _wait_untrack, wants_cjk, wants_think, WRITE_ASK)
from llm_net import (  # noqa: F401,E402 — прежние имена llm.* на месте
    last_net, _net, _NET_ADDR_RX, net_args_bad, _NET_BRACKET_RX, net_calls_filter, net_enums, _NET_INSTR_RX,
    _NET_MARK_RX, _NET_MATH_RX, NET_SAFE_TOOLS, NET_SERVER_RX, net_suspect, NET_WRAP)
from llm_speech import (  # noqa: F401,E402 — прежние имена llm.* на месте
    CodeFilter, _FILE_EXT, _MD, _SENT_END, SentenceSplitter, _SPEAK, say_parts, speakable)
from llm_sse import (  # noqa: F401,E402 — прежние имена llm.* на месте
    _Collector, _DONE_RX, _EOL_RX, _json_dict, _SSE_FIELD_RX, SSE_LINE_MAX, sse_lines, _stream_lines,
    turn_read_outside)


class HumanText(str):
    """Текст ошибки для экрана + короткая фраза для голоса и признак «нужна кнопка Пополнить»."""
    say = ""
    topup = False


# Модели не хватило окна контекста: LM Studio «Context size has been exceeded», llama.cpp «exceeds the available context
# size», vLLM «maximum context length», OpenAI «context_length_exceeded» (19.10: LM Studio с окном 4096 — три сбоя за ночь)
CTX_RX = re.compile(r"context (?:size|length|window)[^.]{0,40}(?:exceed|too)|exceeds? (?:the )?(?:available |maximum )?context|"
                    r"maximum context length|context_length_exceeded|n_ctx|prompt is too long|too many tokens|"
                    r"превыш\w* (?:размер|длин)\w* контекст|не хватило окна контекста", re.I)
# деньги на ключе сервиса кончились — повтор через 5 минут не поможет (пакет 30.10: дело по расписанию — 16 неудач за день)
NO_MONEY_TEXT = "на ключе нет оплаченного пакета или закончились деньги — пополните баланс у сервиса"
BAD_KEY_TEXT = "сервер отклонил ключ доступа (проверьте API-ключ)"
# Сбой 04.11 (27 раз, 8 компьютеров): «пополните баланс у сервиса» — у какого и где? Название и страница пополнения по адресу
# сервиса, и выход без своего ключа — облако Dewiar
TOPUP_PAGES = (("openrouter.ai", "OpenRouter", "https://openrouter.ai/settings/credits"),
               ("openai.com", "OpenAI", "https://platform.openai.com/settings/organization/billing"),
               ("deepseek.com", "DeepSeek", "https://platform.deepseek.com/top_up"),
               ("anthropic.com", "Anthropic", "https://console.anthropic.com/settings/billing"),
               ("mistral.ai", "Mistral", "https://console.mistral.ai/billing"),
               ("groq.com", "Groq", "https://console.groq.com/settings/billing"),
               ("x.ai", "xAI", "https://console.x.ai"),
               ("z.ai", "Z.ai", "https://z.ai"), ("bigmodel.cn", "Zhipu", "https://bigmodel.cn"),
               ("moonshot", "Moonshot", "https://platform.moonshot.ai"),
               ("googleapis.com", "Google AI Studio", "https://aistudio.google.com"),
               ("together", "Together AI", "https://api.together.ai"), ("fireworks.ai", "Fireworks", "https://fireworks.ai/account/billing"),
               ("perplexity.ai", "Perplexity", "https://www.perplexity.ai/settings/api"),
               ("yandex", "Yandex Cloud", "https://console.yandex.cloud"), ("sber", "GigaChat", "https://developers.sber.ru/studio"),
               ("vsegpt.ru", "VseGPT", "https://vsegpt.ru/User/Money"))
NO_MONEY_DEWIAR = "Без своего ключа — в «Мозге» выберите «Dewiar Облако»"


def topup_page(base_url):
    """Адрес сервиса -> (название, страница пополнения) или (адрес, "")."""
    host = (re.match(r"^\w+://([^/:?#]+)", str(base_url or "")) or [None, ""])[1].lower()
    for key, name, url in TOPUP_PAGES:
        if key in host:
            return name, url
    return host, ""


CTX_TEXT = ("модели не хватило окна контекста — разговор и подсказка не помещаются. В LM Studio или Ollama увеличьте "
            "длину контекста (Context Length) до 16384 или больше (с действиями нужно около 12–16 тыс.)")


# LM Studio сам выгружает модель по таймеру простоя (19.10: «Model is unloaded.») — следующий запрос её загрузит: один повтор
UNLOADED_RX = re.compile(r"model (?:is |was |has been )?unloaded|no models? (?:is )?loaded|model (?:is )?not loaded", re.I)


def ctx_full(e):
    """Ошибка — «не хватило контекста»?"""
    return bool(CTX_RX.search(str(e) or ""))


# №1325 (05.12): в «Слухе» стоял адрес https://console.groq.com/ — это сайт-кабинет сервиса, а не его API: на каждую
# фразу 500, и Лира «перестала отвечать». Адрес кабинета (или главной) известного сервиса -> адрес его API; остальное — как есть
SITE_API = {"console.groq.com": "https://api.groq.com/openai/v1", "groq.com": "https://api.groq.com/openai/v1",
            "www.groq.com": "https://api.groq.com/openai/v1", "platform.openai.com": "https://api.openai.com/v1",
            "openai.com": "https://api.openai.com/v1", "chatgpt.com": "https://api.openai.com/v1",
            "openrouter.ai": "https://openrouter.ai/api/v1", "www.openrouter.ai": "https://openrouter.ai/api/v1",
            "platform.deepseek.com": "https://api.deepseek.com/v1", "deepseek.com": "https://api.deepseek.com/v1",
            "console.mistral.ai": "https://api.mistral.ai/v1", "mistral.ai": "https://api.mistral.ai/v1",
            "console.x.ai": "https://api.x.ai/v1", "x.ai": "https://api.x.ai/v1"}


def api_base(url):
    """Адрес из настроек -> адрес API: «https://console.groq.com/» -> «https://api.groq.com/openai/v1»; openrouter.ai
    без /api/v1 — с ним. Свои серверы, прокси и уже верные адреса API (api.…) не трогаем — в таблице только сайты."""
    b = str(url or "").strip().rstrip("/")
    m = re.match(r"^(https?)://([^/:?#]+)(/[^?#]*)?$", b, re.I)
    if not m:
        return b
    host, path = m.group(2).lower(), (m.group(3) or "").rstrip("/")
    api = SITE_API.get(host)
    if not api:
        return b
    return b if host.endswith("openrouter.ai") and path.startswith("/api") else api   # у OpenRouter сайт и API — один адрес


def _base(p):
    """Адрес сервера профиля. Пусто (профиль из старой копии настроек, студия до связи с ядром) — понятная ошибка, а не
    KeyError в журнале (пакет 22.10: «Команда llm_test упала: 'base_url'», «'NoneType' object has no attribute 'rstrip'»).
    Адрес сайта известного сервиса вместо API — подменяем на API (№1325)."""
    b = api_base((p or {}).get("base_url"))
    if not b:
        raise LLMError("не указан адрес сервера модели — «Мозг» → профиль → «Адрес сервера»")
    return b


# Денег на ключе нет, а сервис отвечает 429 (Z.ai: «Insufficient balance or no resource package») — ждать и повторять
# бессмысленно: пакет 22.10 — по 3 повтора с ожиданием до минуты на каждый вопрос, человек минутами ждал тишину.
NO_MONEY_RX = re.compile(r"insufficient (balance|quota|funds)|no resource package|exceeded your current quota|"
                         r"credit balance is too low|payment required|недостаточно средств|"
                         r"no credits (?:remaining|left)|used up (?:all )?(?:of )?(?:your |the )?credits|billing hard limit|balance is (?:0|zero)\b|insufficient credits|can only afford|add (more |usage )?credits|out of credits|"
                         # OpenRouter без денег: «Prompt tokens limit exceeded: 17987 > 17725 … upgrade to a paid account» —
                         # это не окно модели, а предел бесплатного ключа (сбои 18.11: тот же компьютер, тот же час)
                         r"prompt tokens limit exceeded|"
                         # VseGPT (пакет 17.12, два компьютера): «Potentially out of budget … add some money to balance» — по-английски
                         r"out of budget|add (some )?money to (your )?balance|"
                         # Gemini (стенд 22.12): «Your prepayment credits are depleted» — 79 ответов подряд по-английски.
                         # Слова — классом: что кончилось + как сказано («quota exhausted» — это минутный предел, не деньги)
                         r"(?:credits?|balance|funds|prepayment)\b[^.:;\n]{0,40}\b(?:depleted|exhausted|used up|ran out|run out|is empty|too low)|"
                         r"\b(?:out of|no) (?:funds|money|prepaid balance)\b", re.I)   # №324, OpenRouter
# рецензия 1.2.10: бесплатный Gemini — «exceeded your current quota… limit: 10… retry in 32.5s» — это минутный предел: подождать
# и повторить, а не «кончились деньги»; дневной предел (PerDay) ждать бессмысленно
RATE_RX = re.compile(r"retry in \d|try again in \d|per[ _-]?minute|per[ _-]?second|rate[ _-]?limit(?!s)", re.I)      # «higher rate limits» в совете пополнить — не предел
DAY_RX = re.compile(r"per[ _-]?day|daily", re.I)


# №1606 (27.12): «Проверить» в «Мозге» молчала по 4,5 минуты — у бесплатных моделей кончился предел на день или неделю, а
# программа трижды ждала по 90 с, как при «слишком часто». Такой предел ожиданием не лечится: сразу и по-русски
FREE_RX = re.compile(r"free (?:usage |tier )?(?:limit|allowance|quota)[^.\n]{0,30}(?:reached|exceeded|used|exhausted)|used (?:up )?(?:this|your)[^.\n]{0,30}free (?:allowance|limit|quota)|"
                     r"(?:daily|weekly|monthly)[^.\n]{0,20}(?:limit|quota)[^.\n]{0,20}(?:reached|exceeded|exhausted)|free-models-per-day|"
                     r"исчерпан[аоы]?[^.\n]{0,30}(?:суточн|дневн|недельн|месячн|бесплатн)", re.I)


def free_over(text):
    """Кончился бесплатный предел на день, неделю или месяц (ждать минуту бессмысленно)?"""
    t = str(text or "")
    return bool(FREE_RX.search(t)) and not RATE_RX.search(t) and "Dewiar" not in t


def no_money(text):
    """Сервис говорит, что на ключе нет денег (а не «слишком часто»)?"""
    t = str(text or "")
    return bool(NO_MONEY_RX.search(t)) and not (RATE_RX.search(t) and not DAY_RX.search(t))


# пакеты 27.12 и 29.12: Ollama не разобрала вызов, который модель написала с опиской, — это описка, а не поломка: повторить
CALL_BROKEN_RX = re.compile(r"XML syntax error|expected element type <|(?:failed|unable|error)[^\n]{0,20}pars\w*[^\n]{0,20}(?:tool|function)|invalid (?:tool|function) call", re.I)
LOCATION_RX = re.compile(r"location is not supported|unsupported_country|not available in your (country|region)", re.I)


LOCAL_HOST_RX = re.compile(r"^(localhost|127\.|0\.0\.0\.0|\[?::1)")
LAN_HOST_RX = re.compile(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)|\.local$")
_no_eff = set()                  # (адрес, модель), что не приняли reasoning_effort: none


def effort_off(base):
    """Размышления здесь выключает reasoning_effort: none (LM Studio, Ollama на /v1), а не chat_template_kwargs? Узнаём по порту
    своей программы: 1234/1235 и 11434."""
    return bool(re.search(r":(?:1234|1235|11434)(?:/|$)", str(base or "")))


LOCAL_APPS = (("Ollama", 11434), ("LM Studio", 1234), ("vLLM", 8000), ("llama.cpp", 8080))
# модели с таким именем у сервиса нет (OpenRouter: «… is not a valid model ID», Ollama: «model "x" not found»)
NO_MODEL_RX = re.compile(r"not a valid model|model\b[^\n]{0,80}?\b(not found|does not exist|not exist)|unknown model|invalid model|"
                         r"no such model|model_not_found", re.I)


def _ip_base(base):
    """Модель по голому IP-адресу («прямое подключение»: свой сервер, Tailscale 100.x, VPS) — это свой сервер, а не облако:
    паузы между словами у него бывают долгими (длинная подсказка, размышления без потока) — ждём, как свою (идея №171)."""
    host = (re.match(r"^\w+://\[?([^/?#\]]+?)\]?(?::\d+)?(?:[/?#]|$)", str(base or "")) or [None, ""])[1]
    return bool(re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host) or (":" in host and re.fullmatch(r"[0-9a-fA-F:]+", host)))


def _port_open(host, port, timeout=0.35):
    import socket
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def ollama_installed():
    """Стоит ли Ollama на этом компьютере (запущена или нет)."""
    import shutil
    from pathlib import Path
    if shutil.which("ollama"):
        return True
    # №380 (28.10): Ollama 0.4 стояла не в %LOCALAPPDATA%\Programs — «Ollama не найдена, хотя установлена»
    cands = [Path(os.environ[v]) / sub for v, sub in (("LOCALAPPDATA", "Programs/Ollama"), ("LOCALAPPDATA", "Ollama"),
             ("ProgramFiles", "Ollama"), ("USERPROFILE", "scoop/apps/ollama")) if os.environ.get(v)]
    return any(c.is_dir() for c in cands)


def connect_hint(base_url):
    """Не подключились к своей модели — что именно не так и что сделать (отзыв 19.10: «сервер добавлен, проверен,
    доступен, но ассистент не хочет» — в ответ было только «сервер запущен и адрес верный?»). -> текст или ""."""
    from urllib.parse import urlparse
    u = urlparse(str(base_url or ""))
    host, port = (u.hostname or ""), (u.port or (443 if u.scheme == "https" else 80))
    if LOCAL_HOST_RX.match(host):
        other = [(n, pt) for n, pt in LOCAL_APPS if pt != port and _port_open("127.0.0.1", pt)]
        if other:
            n, pt = other[0]
            return (f"по адресу {base_url} никто не отвечает, а на этом компьютере работает {n} (порт {pt}) — в «Мозге» нажмите "
                    "«Найти»: адрес подставится сам")
        if port == 11434 and ollama_installed():
            return ("Ollama установлена, но не запущена — откройте её (меню приложений; в Windows — значок у часов) и "
                    "нажмите «Проверить» ещё раз")
        if port in (1234, 1235) and lmstudio_installed():
            return LMSTUDIO_HOW.rstrip(".").replace("«Найти»", "«Проверить»")
        # пакет 18.11: 64 раза на 20 компьютерах — порт 8080 (llama.cpp), а подсказка звала только Ollama и LM Studio
        app = next((n for n, pt in LOCAL_APPS if pt == port), "")
        return ((f"на этом компьютере не отвечает {app} (порт {port}) — запустите его или выберите в «Мозге» другую модель. " if app
                 else "на этом компьютере не запущена программа с моделью (Ollama, LM Studio или llama.cpp). ")
                + "Если модель на другом компьютере или сервере — впишите в «Мозге» его адрес (например 192.168.1.5:11434): "
                "127.0.0.1 — это сам этот компьютер")
    if LAN_HOST_RX.search(host) and u.scheme == "https" and _port_open(host, port):
        # №741 (15.11): «192.168.1.106:5000/v1» (OmniRoute) записалось как https:// — порт открыт, а сертификата у
        # своего сервера в сети нет
        return (f"{host}:{port} отвечает, но без https — у своих серверов в домашней сети его обычно нет. Впишите адрес "
                f"с http://, например http://{host}:{port}{u.path or '/v1'}")
    if LAN_HOST_RX.search(host):
        return (f"компьютер {host} не отвечает на порту {port}. На нём должна быть запущена программа с моделью и открыт "
                "доступ из сети: в Ollama — переменная OLLAMA_HOST=0.0.0.0, в LM Studio — «Serve on Local Network». "
                "Ещё порт может закрывать брандмауэр того компьютера")
    return ""


NO_NET = "похоже, на этом компьютере сейчас нет интернета — проверьте Wi-Fi или роутер. Связь вернётся — повторите просьбу"
_NAME_RX = re.compile(r"nodename nor servname|Name or service not known|getaddrinfo|name resolution|No address associated|\b1100[12]\b", re.I)
_UNREACH_RX = re.compile(r"Network is (?:unreachable|down)|Errno (?:50|51|100|101)\]|WinError 1005[01]\]", re.I)
_HOME_RX = re.compile(r"^[^.]+$|\.(?:local|lan|home|internal|localdomain|corp|intranet)$", re.I)


def no_internet(e, names=("ya.ru", "cloudflare.com", "google.com"), wait=2.0):
    """Интернета на компьютере нет совсем (а не «сайт недоступен»)? До сервиса не дошли — спрашиваем ещё три известных имени: не нашлось
    ни одно — сети нет. Нашлось хоть одно или не успели узнать — «нет», остаётся прежний ответ. «Network is unreachable» само по себе
    ничего не значит: так кончается и блокировка сайта, у которого есть IPv6, а у компьютера его нет. Через прокси — не судим."""
    if not (_NAME_RX.search(str(e)) or _UNREACH_RX.search(str(e))):
        return False
    try:
        import net
        if net.current()[0] or net._env_proxies():
            return False
    except Exception:  # noqa: BLE001 — не узнали про прокси: решаем по именам
        pass
    import queue
    import socket
    import threading
    got = queue.Queue()

    def ask(n):
        try:
            got.put(bool(socket.getaddrinfo(n, 443)))
        except OSError:
            got.put(False)
    for n in names:
        threading.Thread(target=ask, args=(n,), daemon=True).start()
    end = time.monotonic() + wait
    for _ in names:
        try:
            if got.get(timeout=max(0.01, end - time.monotonic())):
                return False
        except queue.Empty:
            return False
    return True


def _humanize(e, base_url, model=""):
    """Ошибка сети или HTTP → короткое объяснение по-русски для окна и голоса."""
    if "Ничего не уходит в интернет" in str(e):           # стоп-кран (core/egress.py): модель в интернете — на паузе
        host = (re.match(r"^\w+://([^/:?#]+)", str(base_url or "")) or [None, "сервис"])[1]
        return (f"включён режим «Ничего не уходит в интернет», а модель ({host}) — в интернете. Подключите свою модель "
                "(Ollama, LM Studio) в «Мозге» или выключите режим: студия → «Безопасность»")
    if isinstance(e, httpx.ProxyError) and "407" in str(e):
        # владелец 12.11: «Не получилось: 407 Proxy Authentication Required» — по-английски и непонятно, что делать
        return ("прокси не пустил: просит логин и пароль (407). Если это прокси Dewiar — я уже беру свежий, повторите через "
                "минуту; если свой — проверьте логин в студии → «Dewiar.pro» → «Сеть»")
    if isinstance(e, httpx.ProxyError) and re.search(r"malformed|protocol", str(e), re.I):
        # владелец 22.11: Gemini через купленный прокси — «Не получилось: Malformed reply». Прокси ответил не на языке
        # выбранного типа, а другой тип (net._px_other) тоже не прошёл
        return ("прокси ответил не так, как отвечает выбранный тип (SOCKS5 или HTTP), и другим типом тоже не открылся. "
                "Проверьте у продавца прокси адрес, порт и логин — часто у SOCKS5 и HTTP разные порты")
    if isinstance(e, httpx.ProxyError) and "authentication" in str(e).lower():
        return "прокси не принял логин или пароль — проверьте их у продавца прокси"
    if isinstance(e, httpx.ConnectError):
        host = (re.match(r"^\w+://([^/:?#]+)", str(base_url or "")) or [None, ""])[1]
        cloudish = bool(host) and not LOCAL_HOST_RX.match(host) and not LAN_HOST_RX.search(host) and not _HOME_RX.search(host)
        if cloudish and no_internet(e):
            # №1619 (29.12): Wi-Fi отвалился, а Лира винила dewiar.pro и провайдера и советовала облако, на котором уже работала;
            # человек решил, что она «не может заходить на сайты»
            return NO_NET
        if host == "dewiar.pro":
            return ("не могу подключиться к dewiar.pro — сайт недоступен из вашей сети (бывает, что блокирует провайдер). "
                    "Помогут прокси («Подключение» → «Прокси») или другая сеть")
        if host and not re.match(r"^(localhost|127\.|0\.0\.0\.0|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[?::1)|\.local$", host):
            # облачный сервис (пакет 20.10, №140: «openrouter.ai — сервер запущен?» — человеку непонятно, что делать)
            return (f"не могу подключиться к {host} — нет интернета или сайт недоступен из вашей сети (провайдер бывает, что "
                    "блокирует). Помогут прокси («Подключение» → «Прокси») или облако Dewiar («Мозг» → «Dewiar Облако»)")
        try:
            hint = connect_hint(base_url)
        except Exception:  # noqa: BLE001 — подсказка не главное: без неё — как раньше
            hint = ""
        return f"не могу подключиться к {base_url}: {hint}" if hint else f"не могу подключиться к {base_url} — сервер запущен и адрес верный?"
    if isinstance(e, (httpx.RemoteProtocolError, httpx.ReadError)):
        # пакет 27.10: «Server disconnected without sending a response» показывали по-английски (перегрузка сервера)
        host = (re.match(r"^\w+://([^/:?#]+)", str(base_url or "")) or [None, "сервер модели"])[1]
        return f"{host} оборвал связь, не ответив, — он перегружен или перезапускается. Повторите через минуту"
    if isinstance(e, httpx.TimeoutException):
        return "сервер модели не ответил вовремя"
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        body = ""
        try:
            body = e.response.text[:200]
        except Exception:  # noqa: BLE001
            pass
        try:                                          # облако Dewiar и др. объясняют сами: «заряд закончился…»
            j = e.response.json()
            j = j[0] if isinstance(j, list) and j else j   # Gemini отдаёт ошибку списком: [{"error": …}]
            ej = ((j or {}).get("error") or {}) if isinstance(j, dict) else {}
            ej = ej if isinstance(ej, dict) else {}
            msg = ej.get("message", "")
        except Exception:  # noqa: BLE001
            msg, ej = "", {}
        if LOCATION_RX.search(body + " " + msg):
            return ("Gemini недоступен из вашей страны — Google не пускает к API отсюда. Включите VPN или прокси "
                    "(«Подключение» → «Прокси»), подключите Gemini через OpenRouter или выберите другой сервис")
        if no_money(body + " " + msg) and "Dewiar" not in msg:
            zai = "z.ai" in str(base_url or "")
            name, page = topup_page(base_url)
            if "ollama.com" in (body + " " + msg):
                # пакет 10.12: облачная модель через свою Ollama (127.0.0.1) — «Add usage credits… ollama.com/plans» по-английски
                name, page = "Ollama (облачные модели)", "https://ollama.com/plans"
            return (NO_MONEY_TEXT + (f" {name}" if name else "") + (f": {page}" if page else "")
                    + (". Подписка GLM Coding Plan работает по своему адресу (…/api/coding/paas/v4), и по правилам Z.ai — "
                       "только в программах для кода" if zai else "") + ". " + NO_MONEY_DEWIAR)
        if free_over(body + " " + msg):
            host = (re.match(r"^\w+://([^/:?#]+)", str(base_url or "")) or [None, ""])[1]
            return (f"бесплатные запросы у сервиса {host} на сегодня или на неделю кончились — это его предел, модель и ключ в порядке. "
                    "Подождите, пополните баланс у сервиса или выберите в «Мозге» другую модель")
        if msg and code == 402 and (ej.get("topup") or "Dewiar" in msg or "Талер" in msg):
            # облако Dewiar: талеры кончились (0.82.1) — на экран полный текст с номером DW-…, голосом — коротко, без ссылки
            t = HumanText(msg.rstrip("."))
            t.say, t.topup = str(ej.get("say") or "Талеры закончились. Пополнить — кнопкой на экране."), True
            return t
        if msg and (code in (402, 429) or "Dewiar" in msg or "dw-" in msg):
            return msg.rstrip(".")
        if code == 402:
            return "на ключе закончились средства — пополните баланс"
        if code == 400 and re.search(r"does not support (chat|completion|generate)", body + " " + msg, re.I):
            # пакет 23.10: в Ollama выбрали x/flux2-klein — модель для картинок
            t = ((f"«{model}»" if model else "эта модель") + " не умеет разговаривать — это модель для картинок или поиска. ")
            try:
                ms = list_models({"base_url": base_url}, timeout=3) if base_url else None
            except Exception:  # noqa: BLE001 — список не получили (нужен ключ и т. п.) — обычный совет
                ms = None
            if ms is not None and not chat_models(ms):   # №258: выбрать было не из чего — говорим, где взять модель
                return t + no_chat_help(base_url, ms)
            return t + "В «Мозге» нажмите «Список моделей» и выберите модель для разговора"
        if code in (400, 404) and NO_MODEL_RX.search(body + " " + msg):
            name = f"«{model}»" if model else "с таким именем"
            if ":11434" in str(base_url or "") or "pulling" in body + msg:
                # №211, 23.10: Ollama работала, а llama3.2 в ней не скачана — человек час слышал «проверьте адрес»
                return (f"в Ollama нет модели {name} — её нужно сначала скачать: откройте приложение Ollama, выберите модель "
                        "внизу окна и напишите ей что-нибудь — она скачается. Уже скачанные — в «Мозге» → «Список моделей»")
            return f"у сервиса нет модели {name} — в «Мозге» нажмите «Список моделей» и выберите из списка"
        if code == 413 or re.search(r"request too large|tokens per minute|\bTPM\b", body + " " + msg, re.I):
            # пакет 28.10: «[groq/openai/gpt-oss-120b] [413]: Request too large… tokens per minute (TPM): Limit 8000» — у
            # бесплатного тарифа сервиса предел запроса меньше, чем нужно задаче или длинному разговору
            lim = re.search(r"Limit\s+(\d+)", body + " " + msg)
            return ("запрос не помещается в лимит этого сервиса" + (f" ({lim.group(1)} токенов в минуту)" if lim else "")
                    + " — у бесплатных тарифов он маленький. Для задач и длинных разговоров выберите в «Мозге» другую модель "
                    "или сервис с бо́льшим лимитом")
        if code in (503, 529) or (code >= 500 and BUSY_RX.search(body + " " + msg)):
            # пакет 24.10: «503 … This model is currently experiencing high demand» (Gemini) — 7 раз сырым JSON
            return ("сервис модели сейчас перегружен — это у него, не у вас. Повторите через минуту или выберите в «Мозге» "
                    "другую модель")
        if code in (401, 403):
            # пакет 27.10 (1437): «Задача: сервер отклонил ключ доступа» 8 раз — облако Dewiar объясняет причину словами
            # («Ключ Dewiar приостановлен…», «Пробный разговор выключен…») — её и показываем, а не общий совет про API-ключ
            if re.search(r"[а-яё]{4}", msg, re.I):
                return msg.strip().rstrip(".")
            return BAD_KEY_TEXT
        if code == 404:
            return "не найдено: проверьте адрес (обычно оканчивается на /v1) и имя модели"
        if CTX_RX.search(body) or CTX_RX.search(msg):
            return CTX_TEXT
        if re.search(r"jinja|No user query found|prompt template|chat template", body + " " + msg, re.I):
            # №281 (пакет 27.10): LM Studio «Error rendering prompt with jinja template: No user query found in messages»
            return ("у модели неисправный шаблон разговора (Prompt Template) — так бывает у некоторых сборок в LM Studio. "
                    "Возьмите ту же модель от lmstudio-community или в LM Studio → модель → «Prompt Template» верните шаблон по умолчанию")
        if re.search(r"<(?:!doctype|html|body|pre|title)\b", body, re.I):
            # №652 (ночной разбор 11.11): «сервер ответил ошибкой 500: <!DOCTYPE html> <html lang="en"> <head>…» — страница
            # ошибки сервера модели; человеку — её текст без разметки и что делать
            try:
                raw = e.response.text[:4000]
            except Exception:  # noqa: BLE001
                raw = body
            txt = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", raw)
            txt = re.sub(r"\s+", " ", html_unescape(re.sub(r"(?s)<[^>]+>", " ", txt))).strip()[:160]
            return (f"сервер модели ответил ошибкой {code}" + (f" («{txt}»)" if txt else "")
                    + (" — это сбой у сервера модели, не у вас: повторите через минуту; повторяется — перезапустите сервер "
                       "модели или выберите в «Мозге» другую" if code >= 500 else ""))
        return f"сервер ответил ошибкой {code}: {body}"
    return str(e)


def _headers(p):
    key = (p.get("api_key") or "").strip()
    if key and not key.isascii():
        raise LLMError("в ключе API есть русские буквы или лишние символы — скопируйте ключ заново (раздел «Мозг»)")
    p = dict(p, api_key=key)
    h = {"Content-Type": "application/json"}
    if p.get("kind") == "anthropic":
        h["x-api-key"] = p.get("api_key", "")
        h["anthropic-version"] = "2023-06-01"
    elif p.get("api_key"):
        h["Authorization"] = f"Bearer {p['api_key']}"
    if p.get("cloud"):
        h["X-Dewiar-Pay"] = "2"          # облако Dewiar (0.82.1): умеем кнопку «Пополнить» — 402 с номером DW-… и короткой фразой
    if "opencode.ai" in str(p.get("base_url") or "").lower():
        # №524 (04.11): OpenCode Go без заголовка сессии отвечает 400 MissingSessionID («cannot be routed efficiently»).
        # Постоянный id этой установки — один и тот же между запусками (сервис держит кэш разговора по сессии)
        h["x-opencode-session"] = opencode_session()
    # «Сеть Лиры»: человек разрешил общие вопросы на узлы людей (liranet.py) — и только основной ход разговора: флаг _net_turn
    # ставит engine_answer._run_turn (не в детском режиме и не «Для старших»); служебные вызовы (плагины, уроки из поправок,
    # перевод итога задачи, бот персонажа, экзамен) идут тем же профилем, но без флага — в сеть никогда (рецензия 04.11)
    if p.get("cloud") and p.get("net") and p.get("_net_turn"):
        h["X-Dewiar-Net"] = "1"
    if p.get("cloud") and p.get("_voice"):
        h["X-Dewiar-Voice"] = "1"        # сказано голосом: простой вопрос — лёгкому мозгу (sitechat.php lite_share)
    if p.get("cloud") and p.get("_bg"):
        h["X-Dewiar-Bg"] = "1"           # служебное в фоне (сцена разговора): лёгкому мозгу, если он есть (sitechat.php lite_pick)
    return h


_OC_SESSION = []


def opencode_session(path=None):
    """Постоянный id сессии для OpenCode (x-opencode-session): случайный, хранится в STATE_DIR/opencode.session;
    не записался — свой на время работы программы."""
    if _OC_SESSION and path is None:
        return _OC_SESSION[0]
    import uuid
    try:
        if path is None:
            from settings import STATE_DIR
            path = STATE_DIR / "opencode.session"
        sid = path.read_text(encoding="ascii").strip() if path.exists() else ""
        if not re.fullmatch(r"[0-9a-f-]{16,64}", sid):
            sid = str(uuid.uuid4())
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(sid, encoding="ascii")
    except (OSError, UnicodeError):
        sid = str(uuid.uuid4())
    _OC_SESSION[:] = [sid]
    return sid


_NOT_CHAT = re.compile(r"embed|rerank|ocr|whisper|tts|asr|speech|stt|clip|bge|e5-|guard|moderat", re.I)


def pick_model(models):
    """Из списка сервера выбрать модель для разговора: не эмбеддинги, не реранкер, не речь.
    Предпочтение — псевдонимы chat/llm/default, затем названия с chat/instruct, затем известные семейства
    (qwen, llama, mistral…), затем первая подходящая."""
    ok = [m for m in models if not _NOT_CHAT.search(m)]
    if not ok:
        return models[0] if models else ""
    for pref in ("chat", "llm", "default"):
        if pref in ok:
            return pref
    for rx in (r"chat|instruct", r"qwen|llama|mistral|gemma|glm|deepseek|phi"):
        hit = [m for m in ok if re.search(rx, m, re.I)]
        if hit:
            return hit[0]
    return ok[0]


def chat_models(models):
    """Из списка — только модели для разговора (без эмбеддингов, реранкеров, речи)."""
    return [m for m in (models or []) if m and not _NOT_CHAT.search(m)]


def no_chat_help(base_url, models=None):
    """Пакет 25.10, №258: «загрузил qwen3:4b и qwen3:8b, а в списке только модель, которая не умеет разговаривать».
    В Ollama была скачана лишь nomic-embed-text (для поиска по смыслу), а qwen3 — в LM Studio. Объясняем, где модели
    и что сделать; если LM Studio на этом компьютере отвечает и в ней есть модели для разговора — называем их."""
    base = str(base_url or "")
    side = [m for m in (models or []) if m and _NOT_CHAT.search(m)]
    what = (f"есть только {', '.join('«' + m + '»' for m in side[:2])} — это модель для поиска по смыслу, разговаривать она не умеет"
            if side else "нет ни одной модели")
    ollama = ":11434" in base or base in _native
    lms = []
    if ":1234" not in base:
        try:
            r = httpx.get("http://127.0.0.1:1234/v1/models", timeout=1.0)
            if r.status_code == 200:
                lms = chat_models([m.get("id") for m in r.json().get("data", []) if isinstance(m, dict)])
        except Exception:  # noqa: BLE001 — LM Studio нет или выключена
            lms = []
    if ollama:
        t = (f"В Ollama {what}. Скачайте модель для разговора: «Пуск» → «Командная строка» → ollama pull qwen3:4b "
             "(≈2,5 ГБ; для мощного компьютера — qwen3:8b), затем снова «Список моделей»")
    else:
        t = f"На этом сервере {what}. Загрузите в нём модель для разговора (например, Qwen3) и нажмите «Список моделей» снова"
    if lms:
        names = ", ".join("«" + m + "»" for m in lms[:3])
        t += (f". А в LM Studio на этом компьютере модели для разговора уже есть: {names} — в «Мозге» нажмите «Добавить» → "
              "«LM Studio», и Dewiar будет думать ими")
    return t


def _root(base):
    """Адрес без /v1 — для родного API Ollama (/api/tags, /api/chat)."""
    return re.sub(r"/v1/?$", "", base.rstrip("/"))


_native = set()       # адреса, где работает только родной API Ollama (/api/chat)


def _anth_root(base):
    """Адрес Anthropic-совместимого сервиса без хвоста /v1: путь /v1/messages дописываем сами. Вписали «…/v1» (так у
    агрегаторов в документации) — раньше выходило …/v1/v1/messages и «не найдено» (пакет 20.10)."""
    base = str(base or "").rstrip("/")
    return base[:-3] if base.endswith("/v1") else base


_ctx_cache = {}


_ctx_asking = set()


def context_window(p, model=None, timeout=3, wait=True):
    """Окно модели с памятью: знаем — отвечаем сразу, а старше 10 минут переспрашиваем в фоне: перед ответом человеку ждать нечего.
    wait=False — не ждать и в первый раз (None): «Рентгену» число нужно для картинки, а не для ответа. 31.12 (отчёты 1620, 1621, 1632): он
    спрашивал окно и у облаков — три запроса по сети подряд, 2–3 секунды тишины в начале почти каждого разговора («подготовка»)."""
    try:
        key = (_base(p), model or p.get("model") or "")
    except LLMError:
        return None
    hit = _ctx_cache.get(key)
    if hit and time.monotonic() - hit[1] < 600:
        return hit[0]
    if not hit and wait:
        return _context_ask(p, model, timeout)
    if key not in _ctx_asking:
        _ctx_asking.add(key)

        def run():
            try:
                _context_ask(p, model, timeout)
            finally:
                _ctx_asking.discard(key)
        t = threading.Thread(target=run, name="ctx-window", daemon=True)
        t.start()
        if wait:                                           # своя модель рядом отвечает за миллисекунды: могли загрузить с другим окном
            t.join(0.4)
    hit = _ctx_cache.get(key)
    return hit[0] if hit else None


def _context_ask(p, model=None, timeout=3):
    """Окно контекста загруженной модели своего сервера -> число токенов или None (не узнать: облако, старый сервер).
    LM Studio: /api/v0/models (loaded_context_length — как модель загружена сейчас); Ollama: /api/ps (context_length
    запущенной модели); vLLM: /models (max_model_len). Помним 10 минут на (адрес, модель): спрашиваем перед вопросом без задержки.
    Зачем (29.10, пакет: «не влезло в окно модели» — 102 за неделю; Ollama с окном 4096 молча отрезает начало подсказки —
    характер и инструменты — и отвечает «не тем»): знать окно заранее и сразу говорить коротко, а не падать."""
    try:
        base = _base(p)
    except LLMError:
        return None
    model = model or p.get("model") or ""
    key = (base, model)
    n = None
    root = _root(base)
    try:
        r = httpx.get(root + "/api/v0/models", headers=_headers(p), timeout=timeout)          # LM Studio
        if r.status_code == 200 and isinstance(r.json().get("data"), list):
            data = r.json()["data"]
            m = next((x for x in data if x.get("id") == model), None) or next((x for x in data if x.get("state") == "loaded"), None)
            if m:
                n = m.get("loaded_context_length") or m.get("max_context_length")
        if n is None:
            r = httpx.get(root + "/api/ps", headers=_headers(p), timeout=timeout)              # Ollama
            if r.status_code == 200 and isinstance(r.json().get("models"), list):
                ms = r.json()["models"]
                m = next((x for x in ms if model and (x.get("name") == model or x.get("model") == model)), None) or (ms[0] if ms else None)
                if m:
                    n = m.get("context_length")
        if n is None:
            r = httpx.get(base + "/models", headers=_headers(p), timeout=timeout)                # vLLM: max_model_len
            if r.status_code == 200 and isinstance(r.json().get("data"), list):
                data = r.json()["data"]
                m = next((x for x in data if x.get("id") == model), None) or (data[0] if len(data) == 1 else None)
                if m:
                    n = m.get("max_model_len") or m.get("context_length")
    except Exception:  # noqa: BLE001 — не узнали — не страшно
        n = None
    try:
        n = int(n) if n else None
    except (TypeError, ValueError):
        n = None
    if n is None and _ctx_cache.get(key):                 # сервер занят ответом — прежнее число вернее, чем «не знаю»
        n = _ctx_cache[key][0]
    _ctx_cache[key] = (n, time.monotonic())
    return n


_diag_cache = {}


def ollama_diag(base, model, timeout=2.5):
    """Почему своя модель в Ollama отвечает так долго -> короткая причина для человека или "" (не Ollama, не узнать,
    модель целиком в видеокарте). 30.11 (владелец: знакомый с Ollama несколько дней видел «Думаю… Модель отвечает
    долго — 90 с» и решил, что Лира сырая, — а модель у него считал процессор): /api/ps говорит, загружена ли модель
    и сколько её в видеокарте (size_vram из size). Помним 60 с на (адрес, модель)."""
    key = (str(base or ""), str(model or ""))
    hit = _diag_cache.get(key)
    if hit and time.monotonic() - hit[1] < 60:
        return hit[0]
    out = ""
    try:
        r = httpx.get(_root(base) + "/api/ps", timeout=timeout)
        ms = r.json().get("models") if r.status_code == 200 else None
        if isinstance(ms, list):
            name = str(model or "")
            m = next((x for x in ms if name and name in (x.get("name"), x.get("model"))), None)
            if m is None and name and ":" not in name:
                m = next((x for x in ms if str(x.get("name") or "").startswith(name + ":")), None)
            if m is None:
                out = (f"Ollama ещё загружает модель «{name}» в память. Первый раз это минута-две; если так при каждом "
                       "вопросе — памяти не хватает и Ollama выгружает модель: возьмите модель поменьше.")
            else:
                size, vram = float(m.get("size") or 0), float(m.get("size_vram") or 0)
                gb = lambda v: f"{v / 1073741824:.1f}".replace(".", ",").replace(",0", "")   # noqa: E731
                if size > 0 and vram <= 0:
                    out = (f"Модель «{name}» ({gb(size)} ГБ) считает процессор — видеокарта не используется, поэтому ответ "
                           "идёт минутами. Быстрее — модель поменьше (до 4 ГБ) или облако Dewiar в «Мозге».")
                elif size > 0 and vram < size * 0.9:
                    out = (f"Модель «{name}» не помещается в видеокарту: там {gb(vram)} из {gb(size)} ГБ, остальное считает "
                           "процессор — в разы медленнее. Возьмите модель поменьше или облако Dewiar в «Мозге».")
    except Exception:  # noqa: BLE001 — не Ollama или не ответила — молчим, останется общая подсказка
        out = ""
    _diag_cache[key] = (out, time.monotonic())
    return out


def est_tokens(text):
    """Грубо, с запасом: сколько токенов займёт текст (русский — около 3 знаков на токен у Qwen/Llama)."""
    return len(text or "") // 3 + 1


def list_models(p, timeout=6):
    """-> имена моделей на сервере профиля p. Если /models нет (404), а /api/tags есть — это Ollama без
    OpenAI-совместимого API: адрес запоминается в _native. Ошибки — LLMError с понятным текстом."""
    base = _base(p)
    try:
        if p.get("kind") == "ollama" or base in _native:
            r = httpx.get(_root(base) + "/api/tags", headers=_headers(p), timeout=timeout)
            r.raise_for_status()
            return [m.get("name") or m.get("model") for m in r.json().get("models", [])]
        url = (_anth_root(base) + "/v1/models") if p.get("kind") == "anthropic" else base + "/models"
        r = httpx.get(url, headers=_headers(p), timeout=timeout)
        if r.status_code == 404 and p.get("kind") != "anthropic":
            r2 = httpx.get(_root(base) + "/api/tags", headers=_headers(p), timeout=timeout)
            if r2.status_code == 200:
                _native.add(base)
                return [m.get("name") or m.get("model") for m in r2.json().get("models", [])]
        r.raise_for_status()
        data = r.json().get("data", [])
        ids = [m.get("id") for m in data if m.get("id")]
        ids = [x[7:] if x.startswith("models/") else x for x in ids]      # Gemini: «models/gemini-…» — в ответах без «models/»
        # не для разговора: голос, распознавание, картинки, видео, модерация — их выбирали «первой по алфавиту»
        ids = [x for x in ids if not re.search(r"(^|[-_/])(tts|whisper|transcribe|dall-e|imagen|veo|lyria|moderation|aqa|live|computer-use|robotics)([-_.]|$)|image-|-image\b|audio|"
                                                r"(^|[-_/:])(flux\d*|sdxl|stable-diffusion)", x, re.I)] or ids
        # модели для поиска по смыслу (эмбеддинги, реранкеры) разговаривать не умеют — в конец списка, отдельно (№144:
        # LM Studio отдаёт и их; выбрали text-embedding-nomic… как модель разговора)
        side = [x for x in ids if re.search(r"embed|rerank", x, re.I)]
        return [x for x in ids if x not in side] + side
    except LLMError:
        raise
    except Exception as e:  # noqa: BLE001
        raise LLMError(_humanize(e, base)) from e


_OLLAMA_CTX = {}      # адрес -> окно, которое уже просили (растёт, не прыгает: смена окна у Ollama — перезагрузка модели)
_OLLAMA_NOCTX = set() # адреса, где большое окно не влезло в память — окно выбирает сама Ollama, как раньше


def _ollama_ctx(base, p, system, messages, tools, max_tokens):
    """Окно контекста для родного API Ollama (пакет 29.11, №1183: qwen3.5:4b в Ollama, подсказка 21–25 тыс. токенов).
    Ollama по умолчанию даёт модели 4096 (новые — 8192) токенов и молча отрезает начало — а в начале правила и описания
    действий: модель отвечала невпопад, без ошибки. Просим окно под настоящий размер запроса — ступенями 16/24/32 тыс., только
    вверх (иначе Ollama перезагружает модель на каждом ходу). Своё число — "num_ctx" в профиле."""
    if p.get("num_ctx"):
        return int(p["num_ctx"])
    if base in _OLLAMA_NOCTX:
        return None
    size = len(system or "") + len(json.dumps(messages, ensure_ascii=False)) + len(json.dumps(tools or [], ensure_ascii=False))
    need = int(size / 3.2 * 1.1) + int(max_tokens or 2048)          # ~3,2 знака на токен у русского текста
    ctx = next((c for c in (16384, 24576, 32768) if c >= need), 32768)
    ctx = max(ctx, _OLLAMA_CTX.get(base, 0))
    _OLLAMA_CTX[base] = ctx
    return ctx


def _ctx_retry(p, system, messages, cancel, tools, _retry, e):
    """Не хватило окна контекста — один раз повторить с короткой историей; снова мало — понятная ошибка с советом."""
    short = _ctx_cut(messages)
    if p.get("_ctx") or len(short) >= len(messages):
        raise LLMError(CTX_TEXT) from e
    log.warning("Модели %s не хватило окна контекста (%s) — повторяю с короткой историей: %d → %d сообщений",
                p.get("model"), str(e)[:120], len(messages), len(short))
    yield from stream_events(dict(p, _ctx=True), system, short, cancel, tools, _retry)


_model_cache = {}


def resolve_model(p):
    """Модель из профиля, а если не указана — выбранная pick_model (запоминается по адресу до перезапуска)."""
    if p.get("model"):
        return p["model"]
    key = _base(p)
    if key not in _model_cache:
        models = list_models(p)
        if not models:
            raise LLMError("сервер не отдал ни одной модели — укажите модель вручную")
        _model_cache[key] = pick_model(models)
        log.info("Модель не указана — из %s выбрал «%s»", models[:12], _model_cache[key])
    return _model_cache[key]


def stream_chat(p, system, messages, cancel=None):
    """Только текст (для проверки соединения и простых ответов)."""
    for kind, val in stream_events(p, system, messages, cancel):
        if kind == "text":
            yield val


def _to_ollama(messages):
    """Сообщения в формате OpenAI → родной формат Ollama (картинки отдельным списком base64)."""
    out = []
    for m in messages:
        m = dict(m)
        c = m.get("content")
        if isinstance(c, list):
            m["content"] = " ".join(x.get("text", "") for x in c if x.get("type") == "text")
            imgs = [x["image_url"]["url"].split(",", 1)[-1] for x in c if x.get("type") == "image_url"]
            if imgs:
                m["images"] = imgs
        if m.get("tool_calls"):
            m["tool_calls"] = [{"function": {"name": t["function"]["name"],
                                             "arguments": json.loads(t["function"].get("arguments") or "{}")}}
                               for t in m["tool_calls"]]
        m["content"] = m.get("content") or ""
        m.pop("tool_call_id", None)
        out.append(m)
    return out


PROBE_TOOL = {"name": "get_time", "description": "Узнать точное текущее время", "parameters": {"type": "object", "properties": {}}}


def probe_tools(p):
    """Умеет ли модель вызывать инструменты и как: "native" (полем tools), "prompt" (описанием в тексте) или "none".
    Некоторые шлюзы молча выбрасывают поле tools — модель тогда отвечает «не могу». Проверяем на простом вопросе.
    -> None — ничего не решено (сервер недоступен или молчал), проверить позже."""
    sysmsg = "Ты помощник. На вопрос о времени обязательно вызови функцию get_time, не отвечай сам."
    msgs = [{"role": "user", "content": "Который сейчас час?"}]
    answered = 0                                   # сколько раз модель ответила (текстом, без вызова)
    for mode in ("native", "prompt"):
        try:
            # «думающей» модели нужно место порассуждать, прежде чем вызвать функцию: при малом лимите рассуждение
            # обрывается до вызова, и проверка ошибочно решает «не умеет»
            for kind, val in stream_events(dict(p, tools_mode=mode, max_tokens=max(2048, int(p.get("max_tokens") or 0))),
                                           sysmsg, msgs, tools=[PROBE_TOOL]):
                if kind == "tools" and any(c["name"] == "get_time" for c in val):
                    log.info("Инструменты у модели %s: %s", p.get("model") or p.get("base_url"),
                             "полем tools" if mode == "native" else "описанием в тексте")
                    return mode
                if kind == "text" and val.strip():
                    answered += 1
        except LLMError as e:
            log.info("Проверка инструментов (%s): %s", mode, e)
            # тексты — из _humanize: «не могу подключиться…», «сервер модели не ответил вовремя»
            if "подключ" in str(e) or "не ответил вовремя" in str(e) or "connect" in str(e).lower():
                return None                        # сервер недоступен или молчит — ничего не решаем, проверим позже
    if not answered:
        return None
    # Модель ответила словами и так, и так («Который час?» — «Не знаю точного времени»). Это не значит, что действий нет:
    # сервер функции принял. Раньше здесь было "none" — и программа переставала давать модели действия вовсе, а в виджете
    # висело «Эта модель не умеет выполнять действия» (23.10, владелец: «что это за бред»). Теперь — функции полем, как есть.
    log.info("Модель %s на проверке ответила словами, без вызова — функции оставляю полем", p.get("model") or p.get("base_url"))
    return "native"


_LMS_WOKE = [0.0]


def _lmstudio_wake(url):
    """№344 (пакет 27.10): сервер LM Studio выключен (по умолчанию он выключен), а Dewiar включал его только кнопкой
    «Найти». Своя модель на этом компьютере не на порту Ollama и LM Studio установлена — `lms server start` (не чаще
    раза в 10 минут)."""
    try:
        from urllib.parse import urlparse
        u = urlparse(str(url))
        if not LOCAL_HOST_RX.match(u.hostname or "") or u.port == 11434 or time.time() - _LMS_WOKE[0] < 600:
            return
        if not lmstudio_installed():
            return
        _LMS_WOKE[0] = time.time()
        got, started = lmstudio_start()
        if started:
            log.info("LM Studio: сервер был выключен — включил (%s)", got)
    except Exception as e:  # noqa: BLE001
        log.info("LM Studio: включить сервер не вышло: %s", e)


_OLL_WOKE = [0.0]


def ollama_launch(name=None, env=None, which=None):
    """Чем запустить установленную Ollama -> argv или None. Linux со службой ollama — None: свой `ollama serve` не увидел бы
    моделей службы (они в её папке), а службу включает только администратор."""
    import shutil
    from pathlib import Path
    name, env, which = name or sys.platform, os.environ if env is None else env, which or shutil.which
    if name.startswith("win"):
        for v, sub in (("LOCALAPPDATA", "Programs/Ollama"), ("LOCALAPPDATA", "Ollama"), ("ProgramFiles", "Ollama")):
            if env.get(v) and (Path(env[v]) / sub / "ollama app.exe").is_file():
                return [str(Path(env[v]) / sub / "ollama app.exe")]
        exe = which("ollama")
        return [exe, "serve"] if exe else None
    if name == "darwin":
        return ["open", "-g", "-a", "Ollama"]
    if any(Path(d, "ollama.service").exists() for d in ("/etc/systemd/system", "/usr/lib/systemd/system", "/lib/systemd/system")):
        return None
    exe = which("ollama")
    return [exe, "serve"] if exe else None


def _ollama_wake(url, wait=12.0):
    """Пакет 29.12: «Ollama установлена, но не запущена» — самый частый сбой 1.3.1 (42 раза, 15 компьютеров): человек выбрал её
    мозгом, а после перезагрузки она не открылась. Запускаем сами, как сервер LM Studio (не чаще раза в 10 минут), и ждём порт."""
    try:
        from urllib.parse import urlparse
        u = urlparse(str(url))
        if not LOCAL_HOST_RX.match(u.hostname or "") or u.port != 11434 or time.time() - _OLL_WOKE[0] < 600 or not ollama_installed():
            return False
        _OLL_WOKE[0] = time.time()
        argv = ollama_launch()
        if not argv:
            return False
        import subprocess
        kw = {"creationflags": 0x08000000 | 0x00000008} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        end = time.monotonic() + wait
        while time.monotonic() < end:
            if _port_open("127.0.0.1", 11434):
                log.info("Ollama была не запущена — запустила")
                return True
            time.sleep(0.4)
        log.info("Ollama: запустила, но порт 11434 за %.0f с не открылся", wait)
    except Exception as e:  # noqa: BLE001
        log.info("Ollama: запустить не вышло: %s", e)
    return False


# Голос (владелец 06.12: «с голосом да, нужно делать… наше сильное проседание»): ход — это 2–3 круга к модели подряд
# (действие, потом ответ), и каждый открывал новое соединение с шифрованием (≈ 0,4 с по пакету). Теперь соединение с сайтом
# живёт KEEP_S секунд и переиспользуется: круги одного хода и быстрый следующий вопрос идут по уже открытому. Дольше не
# держим — тихо оборванное посредником (ТСПУ, VPN, Wi‑Fi уснул) соединение не должно подвесить вопрос; закрытое сервером
# httpx замечает сам, а «закрыл, не ответив» _stream_retry повторяет новым соединением.
# Бюджет BUDGET: в пакете запрос больше ~16 КБ к зарубежным адресам «замирает» по пути (ТСПУ, 1.0.93). Если это счёт
# на соединение, долго живущее соединение копило бы байты и замирало чаще — поэтому соединение, через которое прошло уже
# больше BUDGET (туда и обратно), не переиспользуем: следующий круг — новым. Круг с вызовом действия маленький (ответ —
# пара сотен байт), и именно после него ход идёт дальше — там и выигрыш; после большого ответа — как раньше.
KEEP_S = 20.0
BUDGET = 14 * 1024
_POOL = {}
_POOL_LOCK = threading.Lock()


def _pooled(proxy, verify, trust_env, need=0):
    key = (str(proxy or ""), verify if isinstance(verify, bool) else id(verify), bool(trust_env))
    with _POOL_LOCK:
        c = _POOL.get(key)
        if c is None or c.is_closed or getattr(c, "_dw_bytes", 0) + need > BUDGET:
            # прежний не закрываем: по нему, может быть, ещё идёт другой ответ; простаивающее соединение закроется само
            c = httpx.Client(proxy=proxy, verify=verify, trust_env=trust_env,
                             limits=httpx.Limits(max_connections=16, max_keepalive_connections=4, keepalive_expiry=KEEP_S))
            c._dw_bytes = 0
            _POOL[key] = c
        return c


_WARM = [-1e9]


def prewarm(prof):
    """1.4.1 «Голос без пауз»: человек заговорил — соединение с облаком Dewiar открываем уже сейчас (в фоне), пока он договаривает:
    адрес, шифрование — ≈ 0,4 с, которые раньше начинались после фразы. Запрос пустой (HEAD маленького файла сайта). -> поток или None."""
    base = str((prof or {}).get("base_url") or "")
    if not (prof or {}).get("cloud") or not base.startswith("https://"):
        return None
    now = time.monotonic()
    if now - _WARM[0] < KEEP_S - 5:
        return None                                       # недавно уже открывали
    _WARM[0] = now

    def run():                                            # и создание клиента — здесь: шифрование готовится 30–160 мс, слух ждать не должен
        try:
            c = _pooled(None, True, True, 8 * 1024)
            if now - getattr(c, "_dw_warm", -1e9) < KEEP_S - 5:
                return                                    # соединение ещё живое
            c.head(base.split("?")[0].rsplit("/", 1)[0] + "/latest.json", timeout=6)
            c._dw_warm, c._dw_bytes = time.monotonic(), getattr(c, "_dw_bytes", 0) + 1024
        except Exception as e:  # noqa: BLE001              — не вышло: вопрос откроет соединение сам, как раньше
            _WARM[0] = -1e9
            log.debug("соединение заранее: %s", e)
    th = threading.Thread(target=run, name="llm-warm", daemon=True)
    th.start()
    return th


# Как пришёл ответ облака: [(знаков, секунд от первого слова до конца)] — весь ответ одним куском значит, что его копит
# посредник (входной nginx, прокси), и человек ждёт конец вместо начала (29.12). В пульс — health._lat_summary
FLOW = __import__("collections").deque(maxlen=60)


def _req_size(kw):
    b = kw.get("content")
    if isinstance(b, (bytes, bytearray, str)):
        return len(b)
    if kw.get("json") is not None:
        try:
            return len(json.dumps(kw["json"], ensure_ascii=False).encode())
        except (TypeError, ValueError):
            return BUDGET
    return 0


@contextlib.contextmanager
def _httpx_stream(method, url, extensions=None, cookies=None, proxy=None, verify=True, timeout=5.0, trust_env=True, **kw):
    """httpx.stream, но с extensions (шаги дороги — «Рентген дороги», 1.0.70): у httpx.stream этого параметра нет.
    Без cookies — по общему живому соединению (_pooled, бюджет BUDGET); с cookies — отдельным клиентом, как раньше."""
    if cookies:
        with httpx.Client(cookies=cookies, proxy=proxy, verify=verify, timeout=timeout, trust_env=trust_env) as client:
            with client.stream(method, url, extensions=extensions, **kw) as response:
                yield response
        return
    need = _req_size(kw)
    c = _pooled(proxy, verify, trust_env, need)
    response = None
    try:
        with c.stream(method, url, extensions=extensions, timeout=timeout, **kw) as response:
            yield response
    finally:
        got = getattr(response, "num_bytes_downloaded", 0) if response is not None else 0
        c._dw_bytes = getattr(c, "_dw_bytes", 0) + need + (got or 0) + 1024      # + заголовки туда и обратно
        c._dw_warm = time.monotonic()


@contextlib.contextmanager
def _stream_retry(method, url, tries=2, **kw):
    """httpx.stream, но соединение не установилось (сеть моргнула, сервер не принял подключение) — ещё раз: запрос
    ещё не ушёл, повторять безопасно. Отчёт №69: «сервер модели не ответил вовремя» через 5 с, а следующий вопрос —
    ответ за 9 с. Ошибки после подключения не повторяем.
    30.10 (пакет: «не могу подключиться к dewiar.pro» — 25 раз у 15 компьютеров, по одному-два: связь моргнула, ноутбук
    проснулся и сеть ещё поднимается): облачной модели при отказе соединения даём ещё ≈ 9 с — повтор через 1, 2,5 и 5 с.
    Ожидание соединения (таймаут) так не тянем — каждое и так долгое; своя модель на компьютере и в сети — как было."""
    host = (re.match(r"^\w+://\[?([^/\]:?#]+)", str(url)) or [None, ""])[1]
    cloud = bool(host) and not LOCAL_HOST_RX.match(host) and not LAN_HOST_RX.search(host)
    waits = [1.0, 2.5, 5.0] if cloud else [0.8] * (tries - 1)
    dropped = False
    for i in range(len(waits) + 1):
        cm = _httpx_stream(method, url, **kw) if "extensions" in kw else httpx.stream(method, url, **kw)
        try:
            r = cm.__enter__()
        except httpx.RemoteProtocolError as e:
            # 24.11 (№999, жалобы в чате: «Server disconnected without sending a response»): сервер принял соединение и
            # закрыл его, не прислав ни строки ответа (перегружен, перезапускается прокси) — один повтор через 1 с новым
            # соединением, как телефон с 0.9.87. Оборвался уже идущий ответ — сюда не попадает (это после __enter__).
            if dropped or i >= len(waits) or not re.search(r"without sending|disconnected", str(e), re.I):
                raise
            dropped = True
            log.info("Сервер модели закрыл соединение, не ответив — пробую ещё раз новым соединением")
            time.sleep(1.0)
            continue
        except (httpx.ConnectTimeout, httpx.ConnectError) as e:
            if i >= len(waits) or (isinstance(e, httpx.ConnectTimeout) and i >= tries - 1):
                raise
            log.info("Сервер модели: соединение не установилось (%s) — пробую ещё раз через %.1f с", type(e).__name__, waits[i])
            _lmstudio_wake(url)
            if not _ollama_wake(url):
                time.sleep(waits[i])
            continue
        exc = (None, None, None)
        try:
            yield r
        except BaseException:
            exc = sys.exc_info()
            raise
        finally:
            cm.__exit__(*exc)
        return


# «Рентген дороги» (1.0.70, план 24.11): где теряются секунды между «сайт: первое слово за 1 с» и «у людей заголовки через
# 8,7 с». Шаги httpcore: соединение (TCP), шифрование (TLS), запрос целиком отправлен (тело ушло — его сайт видит только
# после этого: nginx принимает тело до PHP), заголовки ответа (сайт и модель). Только время, без содержимого.
_ROAD = {"connection.connect_tcp.complete": "t_conn", "connection.start_tls.complete": "t_tls",
         "http11.send_request_body.complete": "t_sent", "http2.send_request_body.complete": "t_sent"}


def _road_trace(st):
    def trace(name, info):
        k = _ROAD.get(name)
        if k:
            st.setdefault(k, time.monotonic())
    return trace


def _skip_echo(events, told):
    """Поток после обрыва: модель иногда начинает ответ заново — уже показанное (told) второй раз не отдаём. Копим текст,
    пока его не станет больше показанного; начало совпало (пробелы не в счёт) — отдаём только продолжение (№1044)."""
    words = told.split()
    rx = re.compile(r"\s*" + r"\s+".join(map(re.escape, words))) if words else None
    want = len(" ".join(words))

    def cut(buf):                                  # -> текст для показа
        m = rx.match(buf) if rx else None
        if m is None:
            return buf
        log.info("✂ Модель начала ответ заново — повтор показанного убрал")
        return buf[m.end():]

    buf, open_ = "", rx is not None
    for kind, val in events:
        if open_ and kind == "text":
            buf += val
            if len(buf.strip()) <= want + 20:
                continue
        if open_:
            open_ = False
            out = cut(buf)
            if out:
                yield "text", out
            if kind == "text":
                continue
        yield kind, val
    if open_ and buf:
        out = cut(buf)
        if out.strip():
            yield "text", out


_NO_GZ = set()                       # хосты облака Dewiar, которые сжатый запрос не приняли (сайт старше 1.0.67)


def _host_of(url):
    return (re.match(r"^\w+://\[?([^/\]:?#]+)", str(url)) or [None, ""])[1].lower()


def _gz_send(p, url, body):
    """1.0.67 (владелец 24.11: «каждый ответ неимоверно медленный»; сайт видел первое слово модели через 1,1 с, а компьютер
    — заголовки через 10 с): запрос к облаку Dewiar — 60–150 КБ, а сети по пути (ТСПУ в РФ) «замирают» на соединениях к
    зарубежным адресам после ~25 пакетов. Облаку Dewiar — тело в UTF-8 без \\u-кодов и сжатое gzip (в 4–5 раз меньше);
    сайт старше 1.0.67 откажет 400 — тогда этому серверу как раньше. Чужим серверам — как было: json=.
    -> (аргументы httpx, заголовки, сжато ли)."""
    hdrs = _headers(p)
    host = _host_of(url)
    # дома и в своей сети сжимать незачем (и поддельные облака проверок читают тело как есть)
    if not p.get("cloud") or host in _NO_GZ or os.environ.get("DEWIAR_NO_GZIP") or LOCAL_HOST_RX.match(host) \
            or LAN_HOST_RX.search(host):
        return {"json": body}, hdrs, False
    import gzip
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    return {"content": gzip.compress(raw, 5)}, dict(hdrs, **{"Content-Encoding": "gzip"}), True


_PRE_ON = set()                      # 1.0.94: хосты облака, которые умеют «только новое» (X-Dewiar-Pre-On)
_PRE_KNOWN = set()                   # (хост, отпечаток) — начало запроса уже лежит на сайте
_PRE_V2 = set()                      # 1.1.3: хосты, которые хранят правила и каждое действие отдельно (X-Dewiar-Pre-On: 2)
_PRE_PIECES = set()                  # (хост, отпечаток куска) — кусок (правила или одно действие) уже лежит на сайте


def _pre_h(x):
    import hashlib
    raw = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _pre_pack2(host, msgs, body, full=False):
    """«Голос без пауз», 1.1.3 — «только новое» по кусочкам (владелец 29.11: «давай сделаем всё, что можно»). В 1.0.94
    отпечаток был один на правила и весь набор действий, а набор от вопроса к вопросу разный (toolbox.specs по тексту,
    «чистый разговор») — «только новым» уходило 7 запросов из 17. Теперь сайт хранит правила и КАЖДОЕ действие отдельно:
    шлём отпечатки по порядку (dewiar_pre2) и лишь те куски, которых сайт ещё не видел (dewiar_pre2_put). Почти любой
    набор собирается из уже присланного — запрос 3–5 КБ вместо 20+. -> (тело, отпечатки кусков, "use" | "part" | "put")."""
    tools = body.get("tools") or []
    hs = _pre_h(msgs[0]["content"])
    ht = [_pre_h(t) for t in tools]
    put = {}
    for h, piece in [(hs, msgs[0]["content"])] + list(zip(ht, tools)):
        if full or (host, h) not in _PRE_PIECES:
            put[h] = piece
    out = {k: v for k, v in body.items() if k != "tools"}
    out["messages"] = msgs[1:]
    out["dewiar_pre2"] = {"s": hs, "t": ht}
    if put:
        out["dewiar_pre2_put"] = put
    mode = "use" if not put else ("put" if len(put) == len(ht) + 1 else "part")
    return out, [hs] + ht, mode


def _pre_pack(p, url, body):
    """«Голос без пауз», 1.0.94 — «присылать только новое». 90 % запроса к облаку Dewiar — правила (system) и описания
    действий (tools), одинаковые от хода к ходу; сжатые — 20–25 КБ, а сети по пути в РФ «замирают» после ~16 КБ. Сайт,
    который это умеет (X-Dewiar-Pre-On), получает их один раз (dewiar_pre_put = отпечаток), дальше — только отпечаток
    (dewiar_pre) и новое. Нет на сайте — 409 pre_unknown, тогда целиком (_pre_full). Выключить — профиль "pre": false или
    DEWIAR_NO_PRE. -> (тело, отпечаток, "use" | "put" | "")."""
    host = _host_of(url)
    msgs = body.get("messages") or []
    if not p.get("cloud") or p.get("pre") is False or os.environ.get("DEWIAR_NO_PRE") or host not in _PRE_ON \
            or not msgs or msgs[0].get("role") != "system" or not isinstance(msgs[0].get("content"), str):
        return body, "", ""
    if host in _PRE_V2:
        return _pre_pack2(host, msgs, body, full=bool(p.get("_pre_full")))
    import hashlib
    h = hashlib.sha256(json.dumps({"s": msgs[0]["content"], "t": body.get("tools") or []}, ensure_ascii=False,
                                  sort_keys=True).encode("utf-8")).hexdigest()[:32]
    if (host, h) in _PRE_KNOWN and not p.get("_pre_full"):
        out = {k: v for k, v in body.items() if k != "tools"}
        out["messages"] = msgs[1:]
        out["dewiar_pre"] = h
        return out, h, "use"
    return dict(body, dewiar_pre_put=h), h, "put"


_SURR = re.compile("[\ud800-\udfff]")


def _well_formed(o):
    """№989 (24.11): «модель ответила 400: Invalid Unicode (unpaired surrogate)». Половинка эмодзи (обрезка текста по
    длине в окне или на телефоне) в запросе — сервер его не принимает. Половинки -> «�»; остальное как есть."""
    if isinstance(o, str):
        return _SURR.sub("\ufffd", o) if _SURR.search(o) else o
    if isinstance(o, list):
        return [_well_formed(x) for x in o]
    if isinstance(o, dict):
        return {k: _well_formed(v) for k, v in o.items()}
    return o



def envelope_error(raw):
    """№1215 (30.11, «произвольный провайдер… взаимодействия с моделью не происходит»): часть сервисов на ошибку отвечает
    кодом 200 и своим конвертом — {"code": 422, "msg": "The model is not supported", "data": null} или {"error": {...}} без
    choices. Мы считали это «пустым ответом» и повторяли до шести раз, а человек видел «ответ без текста». Теперь — их
    собственные слова. -> текст ошибки или ""."""
    t = str(raw or "").strip()
    if not t.startswith("{"):
        return ""
    try:
        d = json.loads(t.split("\n", 1)[0] if t.count("{") and not t.endswith("}") else t)
    except ValueError:
        try:
            d = json.loads(t[:t.rfind("}") + 1])
        except ValueError:
            return ""
    if not isinstance(d, dict) or d.get("choices") or d.get("message") and isinstance(d.get("message"), dict):
        return ""
    e = d.get("error")
    if isinstance(e, dict):
        msg = e.get("message") or e.get("msg") or ""
    elif isinstance(e, str):
        msg = e
    else:
        try:
            code = int(d.get("code") or d.get("status") or 0)
        except (TypeError, ValueError):
            code = 0
        msg = (d.get("msg") or d.get("message") or "") if code >= 400 else ""
        if msg and code:
            msg = f"{msg} (код {code})"
    return str(msg or "").strip()[:200]

def stream_events(p, system, messages, cancel=None, tools=None, _retry=0):
    """Поток событий: ("text", кусок) и в конце, если модель решила действовать,
    ("tools", [{"id", "name", "args"}]). cancel — threading.Event для мгновенной остановки. Ошибки — LLMError.

    Пока модель не сказала ни слова, отказы сервера чинит сама и повторяет запрос: история вызовов текстом,
    функции текстом, без chat_template_kwargs, родной API Ollama, короче (_lite). Если всё время ушло на
    «размышления» и текста нет — повторит с выключенными размышлениями и вчетверо большим лимитом.
    Служебные ключи профиля с «_» (_flat, _lite, _no_kwargs, _empty_retry) ставит только сама при повторах."""
    base = _base(p)
    tools_all = tools
    turn_read = turn_read_outside(messages)
    _usage.v = _usage.out = None
    if tools and prompt_tools_mode(p):
        system = system + tools_prompt(tools)            # сервер не принимает функции полем — описываем текстом
        tools = None
    native = p.get("kind") == "ollama" or base in _native
    max_tokens = int(p.get("max_tokens") or DEFAULT_MAX_TOKENS)
    _said = []                                   # что уже ушло человеку (продолжение оборванного ответа, №990)
    system, messages = _well_formed(system), _well_formed(messages)   # №989: без «половинок» эмодзи (сервер — 400)
    # Размышления выключены по умолчанию: качество ответов помощника почти не растёт, а ответ заметно медленнее.
    # Включить — только явно, "think": "on" в профиле; при повторе после пустого ответа — выключены всегда.
    no_think = p.get("think") != "on" or _retry > 0
    st = _wait_track(cancel, base, p, no_think)                 # чего ждём (wait_info) — для «модель отвечает медленно»
    try:
        model = resolve_model(p)
        native = p.get("kind") == "ollama" or base in _native    # ещё раз: resolve_model мог узнать, что тут только Ollama
        # своя модель на этом компьютере или в сети (YouTube 26.10: llama.cpp, 27B на встроенной графике — «долгий префил,
        # Dewiar прерывал генерацию и не отвечал на часть вопросов»): первое слово ждём до 10 минут, облако — 3
        # соединение: своя модель — 5 с; облако — 10 с (1.0 «без ответа»: «сервер модели не ответил вовремя» — 406 раз у 119
        # компьютеров за 30 дней, отчёт №69 — через 5 с; рукопожатие TLS через прокси, VPN, телефон-модем дольше 5 с)
        near = _local_base(base) or _ip_base(base)
        timeout = httpx.Timeout(5 if near else 10, read=float(p.get("timeout") or (600 if near else 180)))
        if p.get("kind") == "anthropic":
            url = _anth_root(base) + "/v1/messages"
            # кэш подсказки (GitHub PR №24, maghelp, 26.10): инструменты (≈13 тыс. токенов) и характер уходят с каждым
            # шагом — с cache_control Claude берёт их из кэша в ~10 раз дешевле. Метки — на последнем инструменте и на
            # подсказке (порядок кэша: инструменты → system → сообщения)
            body = {"model": model, "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}] if system else system,
                    "messages": with_tail(p, messages, p.get("_tail")) if p.get("_tail") else hist_mark(messages, True), "stream": True,
                    "max_tokens": max_tokens, "temperature": prof_temp(p)}
            if tools:
                body["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
                                 for t in tools]
                body["tools"][-1] = dict(body["tools"][-1], cache_control={"type": "ephemeral"})
                if p.get("_force_call") and base not in _no_force:
                    body["tool_choice"] = {"type": "any"}          # Опыт 9: обещала и не сделала — этот шаг только действием
        elif native:
            url = _root(base) + "/api/chat"
            body = {"model": model, "stream": True, "messages": with_tail(p, _to_ollama([{"role": "system", "content": system}] + messages), p.get("_tail")),
                    "options": {"num_predict": max_tokens, "temperature": prof_temp(p)}}
            nctx = _ollama_ctx(base, p, system, messages, tools, max_tokens)
            if nctx:
                body["options"]["num_ctx"] = nctx
            if no_think:
                body["think"] = False
            if tools:
                body["tools"] = [{"type": "function", "function": t} for t in tools]
        else:
            url = base + "/chat/completions"
            hist = _clean_messages(flat_messages(messages) if (p.get("_flat") or base in _flat or prompt_tools_mode(p) or not tools)
                                   and _has_tool_history(messages) else messages)
            if p.get("_lite"):                         # последняя попытка: короче — начало задачи и последние шаги
                hist = (hist[:1] + [{"role": "assistant", "content": "…"}] + hist[-10:]) if len(hist) > 12 else hist
                system = system[:14000]
            hist = with_tail(p, hist, p.get("_tail"))   # задача: «Состояние задачи» — последним, после истории
            body = {"model": model, "stream": not p.get("_whole"),     # «целиком» — последняя попытка после пустого потока
                    "messages": [{"role": "system", "content": system}] + hist,
                    "max_tokens": max_tokens, "temperature": prof_temp(p)}
            # №226 (24.10): OpenAI напрямую, GPT-5 и o-модели — ошибка 400: им нужен max_completion_tokens, а temperature
            # они не принимают (только 1). Через OpenRouter работало — там поле переводят сами.
            if p.get("_mct") or (re.search(r"api\.openai\.com", base) and re.match(r"(?:gpt-5|o\d)", str(model).lower())):
                body["max_completion_tokens"] = body.pop("max_tokens")
                body.pop("temperature", None)
            # chat_template_kwargs понимают vLLM/SGLang (Qwen3 и др.); облачные API на незнакомое поле отвечают ошибкой
            # №1620 (30.12): LM Studio и Ollama на этом адресе chat_template_kwargs молча пропускают — модель думала 20–30 с перед каждым
            # ответом. Им — reasoning_effort: none, и только он: вместе с другим выключателем шаблон Qwen4 отвечает ошибкой 500
            if no_think and effort_off(base) and not p.get("_no_effort") and (base, model) not in _no_eff:
                body["reasoning_effort"] = "none"
            elif no_think and not p.get("_no_kwargs") and base not in _no_kw and not re.search(r"openai\.com|openrouter|deepseek\.com|anthropic|googleapis", base):
                body["chat_template_kwargs"] = {"enable_thinking": False}
            # №1284 (02.12, Gemini через совместимый вход): размышления скрыты и съедают лимит — пустой ответ с finish
            # «length» и 0 знаков размышлений, а повтор с бо́льшим лимитом — снова пустой (у Gemini 3 и 2.5 Pro размышления
            # не выключить). Повтор — с reasoning_effort=low: короткое размышление, остальное — ответу
            if _retry > 0 and re.search(r"googleapis", base) and not p.get("_no_effort"):
                body["reasoning_effort"] = "low"
            if tools:
                body["tools"] = [{"type": "function", "function": t} for t in tools]
                # Опыт 9 (аудит Fable 25.11, llm.force_call): после «пообещала и не сделала» повторный шаг — обязательно с действием
                body["tool_choice"] = "required" if p.get("_force_call") and base not in _no_force else "auto"
            # «Голос без пауз»: сколько токенов в подсказке и сколько сервер взял из кэша — в журнал и в пульс
            if body["stream"] and _usage_ok(p, base):
                body["stream_options"] = {"include_usage": True}
            cache_hints(body, base, model)          # 0.87: кэш начала запроса — llama.cpp, OpenRouter (Claude, Gemini), OpenAI
        col = _Collector(anthropic=p.get("kind") == "anthropic")
        col.cancel = cancel                                      # «Стоп» — и посреди длинной строки потока (sse_lines)
        # голый JSON в тексте — вызов, только если такая функция есть (или её зовут по имени — _known: задача, совместимость)
        known_names = [x["name"] for x in (tools_all or [])] + ([n for n in p.get("_known") or ()] if tools_all else [])
        col.tags.known = set(known_names)
        col.tags.no_bracket = turn_read                     # рецензия 0.86: в ходе уже читали внешнее — «[Вызов…]» не вызов
        col.no_cjk = not wants_cjk(messages)
        col.strip.ru, col.strip.known = ask_ru(last_ask(messages)) and not last_pics(messages), col.tags.known      # №1314: размышление по-английски — не ответ
        net_buf = []
        flow_t, flow_n = 0.0, 0
        _net.v = False
        if p.get("cloud"):                       # «Сеть Лиры»: что спрашивал человек — для проверки вызовов от узла
            last_u = next((m for m in reversed(messages) if m.get("role") == "user"), {})
            lc = last_u.get("content")
            col.net_q = ask_text(lc if isinstance(lc, str) else " ".join(str(x.get("text") or "") for x in lc or [] if isinstance(x, dict)))
            col.net_enums = frozenset(net_enums([t.get("parameters") for t in tools_all or []]))
        bare = BareCallCatcher(known_names if prompt_tools_mode(p) or native else [])
        got_text = False
        wire, pre_h, pre_mode = _pre_pack(p, url, body) if not native and p.get("kind") != "anthropic" else (body, "", "")
        send, hdrs, gz = _gz_send(p, url, wire)
        if pre_mode and st is not None:
            st["pre"] = pre_mode
        if st is not None and gz:
            # 1.0.93 («Голос без пауз»): размер запроса на проводе — ТСПУ «замирает» после ~16 КБ к зарубежным адресам;
            # в пакете — заголовки по размеру запроса: есть ли ступенька после 16 КБ
            st["kb"] = round(len(send["content"]) / 1024, 1)
        if st is not None:
            send = dict(send, extensions={"trace": _road_trace(st)})
        with _stream_retry("POST", url, **send, headers=hdrs, timeout=timeout) as r:
            if p.get("cloud") and r.headers.get("x-dewiar-pre-on"):
                _PRE_ON.add(_host_of(url))
                if re.match(r"\s*([2-9]|\d{2,})", r.headers.get("x-dewiar-pre-on", "")):
                    _PRE_V2.add(_host_of(url))             # 1.1.3: сайт хранит куски — со следующего запроса по кусочкам
            if isinstance(pre_h, list):
                if r.headers.get("x-dewiar-pre2") == "ok":
                    _PRE_PIECES.update((_host_of(url), h) for h in pre_h)
            elif pre_h and r.headers.get("x-dewiar-pre") == pre_h:
                _PRE_KNOWN.add((_host_of(url), pre_h))
            if r.status_code >= 400:
                r.read()
                err = r.text.lower()
                if native and not p.get("num_ctx") and base not in _OLLAMA_NOCTX and re.search(r"memory|памят|out of mem|cuda", err):
                    _OLLAMA_NOCTX.add(base)                      # большое окно не влезло — как раньше, окно по умолчанию Ollama
                    log.info("Ollama: окну %s не хватило памяти — повторяю с окном по умолчанию", _OLLAMA_CTX.get(base))
                    yield from stream_events(p, system, messages, cancel, tools, _retry)
                    return
                if pre_mode in ("use", "part") and r.status_code == 409 and "pre_unknown" in err:
                    if isinstance(pre_h, list):                  # сайт какого-то куска не помнит — все куски заново
                        _PRE_PIECES.difference_update((_host_of(url), h) for h in pre_h)
                    else:
                        _PRE_KNOWN.discard((_host_of(url), pre_h))   # сайт начала не помнит (стёр, другой сервер) — целиком
                    log.info("Облако не помнит начало запроса — шлю целиком")
                    yield from stream_events(dict(p, _pre_full=True), system, messages, cancel, tools, _retry)
                    return
                if gz and r.status_code in (400, 415) and re.search(r"bad_request|нужен json|gzip", err):
                    _NO_GZ.add(_host_of(url))          # сайт ещё старый (без req_body) — этому серверу шлём как раньше
                    log.info("Облако Dewiar не принимает сжатый запрос — шлю несжатым")
                    yield from stream_events(p, system, messages, cancel, tools, _retry)
                    return
                n = int(p.get("_rl") or 0)
                if r.status_code in (400, 413, 422) and CTX_RX.search(err):
                    # не хватило окна — это не отказ формата: не упрощать историю вызовов (_flat запоминается для сервера
                    # навсегда), а сразу к короткой истории (_ctx_retry) или к сжатию задачи (tasks: _ctx в профиле)
                    raise LLMError(CTX_TEXT)
                if r.status_code == 407:
                    # владелец 12.11: прокси между компьютером и моделью просит логин — понятным текстом; прокси Dewiar —
                    # сразу свежий логин (net.on_proxy_auth)
                    import net as net407
                    if net407.on_proxy_auth:
                        try:
                            net407.on_proxy_auth()
                        except Exception:  # noqa: BLE001
                            pass
                    raise LLMError(_humanize(httpx.ProxyError("407 Proxy Authentication Required"), base))
                if r.status_code in (503, 529) and not p.get("_busy") and (cancel is None or not cancel.is_set()):
                    # перегружен (Gemini «high demand») — часто проходит через пару секунд: один тихий повтор
                    log.info("Сервер %s перегружен (%s) — повторяю через 3 с", base, r.status_code)
                    end = time.monotonic() + float(os.environ.get("DEWIAR_BUSY_WAIT") or 3)
                    while time.monotonic() < end:
                        if cancel is not None and cancel.is_set():
                            return
                        time.sleep(0.2)
                    yield from stream_events(dict(p, _busy=True), system, messages, cancel, tools, _retry)
                    return
                if r.status_code >= 500 and CALL_BROKEN_RX.search(err) and not p.get("_broken"):
                    log.info("Сервер %s не разобрал вызов действия у модели — спрашиваю ещё раз", base)
                    yield from stream_events(dict(p, _broken=True), system, messages, cancel, tools, _retry)
                    return
                # «много запросов» — подождать (денег нет — не ждать; свой лимит дня или месяца облака Dewiar — тоже: до завтра;
                # лимит пробного разговора — на час: №1451, 12.12 — «тупой» ждал ответа 245 с, четыре круга по 15+30+60 с,
                # а каждый повтор ещё и съедал пробные ответы)
                if r.status_code == 429 and n < len(RATE_WAIT) and not no_money(err) and not free_over(err) and not p.get("_quick") \
                        and not re.search(r'"(?:user_limit|day_limit|trial_limit|trial_busy)"', err):
                    try:
                        wait = min(90.0, float(r.headers.get("retry-after") or RATE_WAIT[n]))
                    except ValueError:
                        wait = RATE_WAIT[n]
                    log.info("Сервер %s: слишком много запросов — жду %.0f с и повторяю (%d из %d)", base, wait, n + 1, len(RATE_WAIT))
                    end = time.monotonic() + wait
                    while time.monotonic() < end:
                        if cancel is not None and cancel.is_set():
                            return
                        time.sleep(0.5)
                    yield from stream_events(dict(p, _rl=n + 1), system, messages, cancel, tools, _retry)
                    return
                usage_err = bool(re.search(r"stream_options|include_usage|extra (?:fields|inputs)|unrecognized|unknown (?:field|param)", err))
                # отказ назвал другую причину (функции полем, картинки, max_completion_tokens, chat_template_kwargs) — дело
                # не в подсчёте токенов: сразу к нужному упрощению, без лишнего запроса (prompt_tools_test: vLLM без
                # --enable-auto-tool-choice — было три запроса вместо двух)
                other_err = not usage_err and bool((tools and ("tool" in err or "function" in err)) or "image" in err
                                                   or "max_completion_tokens" in err or "chat_template_kwargs" in err)
                if "stream_options" in body and r.status_code in (400, 422) and not other_err:
                    # сказал, что не понимает поле, — больше не просим; отказ без объяснений — один повтор без него (этот
                    # запрос), дальше — обычные упрощения
                    if usage_err:
                        _no_usage.add(base)
                    log.info("Сервер %s отклонил запрос (%s) — повторяю без подсчёта токенов (stream_options)", base, r.status_code)
                    yield from stream_events(dict(p, _no_usage=True), system, messages, cancel, tools, _retry)
                    return
                if r.status_code == 400 and not p.get("_mct") and ("max_completion_tokens" in err or
                                                                 ("temperature" in err and re.search(r"unsupported|only 1 is allowed|invalid temperature|does not support", err))):
                    log.info("Сервер %s просит max_completion_tokens и температуру по умолчанию — повторяю так", base)
                    yield from stream_events(dict(p, _mct=True), system, messages, cancel, tools, _retry)
                    return
                if "image" in err and any(isinstance(m.get("content"), list) for m in messages):
                    raise LLMError("эта модель не принимает изображения — выберите в «Мозге» модель со зрением")
                # пакет 10.12 (журнал шлюза): «Grammar error: properties must be an object» — обязательное действие собирает
                # грамматику по описаниям действий, а промежуточный шлюз превратил пустое "properties": {} в []; без
                # обязательного действия тот же запрос проходит
                if r.status_code in (400, 422) and p.get("_force_call") and ("tool_choice" in err or "grammar" in err.lower()) \
                        and base not in _no_force:
                    log.info("Сервер %s не принял обязательное действие (tool_choice) — повторяю без него", base)
                    _no_force.add(base)
                    yield from stream_events(dict(p, _force_call=False), system, messages, cancel, tools, _retry)
                    return
                if body.get("reasoning_effort") == "none" and r.status_code in (400, 422, 500) and re.search(r"reasoning|think|effort", err, re.I):
                    # отказ назвал размышления (модель без выключателя, gpt-oss) — до перезапуска не просим; другая причина («контекст больше
                    # окна») отметку не ставит — иначе модель снова думала бы перед каждым ответом
                    log.info("Модель %s не умеет «без размышлений» так — прошу по-старому", model)
                    _no_eff.add((base, model))
                    yield from stream_events(dict(p, _no_effort=True), system, messages, cancel, tools, _retry)
                    return
                if r.status_code in (400, 422) and _has_tool_history(messages) and not p.get("_flat") \
                        and base not in _flat and p.get("kind") != "anthropic" and not native:
                    log.info("Сервер %s не принял историю вызовов (%s) — пишу её текстом", base, r.status_code)
                    _flat.add(base)
                    yield from stream_events(dict(p, _flat=True), system, messages, cancel, tools, _retry)
                    return
                if tools and r.status_code in (400, 422, 500) and ("tool" in err or "function" in err) \
                        and p.get("tools_mode") != "native":
                    log.info("Сервер %s не принимает функции полем — описываю их в тексте запроса", base)
                    _no_tools.add(base)
                    yield from stream_events(p, system, messages, cancel, tools, _retry)
                    return
                if "reasoning_effort" in body and r.status_code in (400, 422):
                    log.info("Сервер не принял reasoning_effort — повторяю без него")
                    yield from stream_events(dict(p, _no_effort=True), system, messages, cancel, tools, _retry)
                    return
                if "chat_template_kwargs" in body and r.status_code in (400, 422):
                    log.info("Сервер не понимает chat_template_kwargs — повторяю без него")
                    yield from stream_events(dict(p, _no_kwargs=True), system, messages, cancel, tools, _retry)
                    return
                if r.status_code == 404 and not native and p.get("kind") != "anthropic":
                    probe = httpx.get(_root(base) + "/api/tags", timeout=5)
                    if probe.status_code == 200:
                        log.info("На %s нет /chat/completions, но есть API Ollama — перехожу на него", base)
                        _native.add(base)
                        yield from stream_events(p, system, messages, cancel, tools, _retry)
                        return
                r.raise_for_status()
            # кто ответил на самом деле (владелец 21.11: «через Лиру ответы как у 4B»): облако Dewiar называет сервер
            # (main / lite / w<номер> / n<узел>) и модель — к «Подробностям» и «Рентгену»; другие серверы — ничего
            _SERVED.v = ({"srv": str(r.headers.get("x-dewiar-server") or ""), "model": str(r.headers.get("x-dewiar-model") or "")[:80]}
                         if r.headers.get("x-dewiar-server") else None)
            if str(r.headers.get("x-dewiar-server") or "").startswith("n"):
                col.net = True                                   # ответил узел «Сети Лиры» (не потоком — по заголовку)
            if st is not None:
                st["phase"] = "stream"                           # сервер ответил — дальше ждём слов модели
                st.setdefault("t_hdr", time.monotonic())         # 21.11: заголовки ответа пришли (сеть, сайт)
                try:                                             # 30.11: сколько из этого сайт был внутри PHP (power.php chat_once)
                    if r.headers.get("x-dewiar-php") is not None:
                        st.setdefault("php", round(int(r.headers.get("x-dewiar-php")) / 1000, 2))
                    for h_, k_ in (("x-dewiar-read", "srd"), ("x-dewiar-pre", "spr"), ("x-dewiar-up", "sup")):   # №512: из чего «внутри PHP»
                        if r.headers.get(h_) is not None:
                            st.setdefault(k_, round(int(r.headers.get(h_)) / 1000, 2))
                except (TypeError, ValueError):
                    pass
            for line in _stream_lines(r, col):
                if cancel is not None and cancel.is_set():
                    return
                if st is not None and "t_line" not in st:
                    st["t_line"] = time.monotonic()              # первая строка потока (у сайта — «: dewiar-server»): копит ли кто-то поток
                if _DONE_RX.match(line):
                    # 04.11: «data: [DONE]» — конец ответа; не ждём, пока сервер закроет соединение (шлюз мог держать его
                    # открытым, а облако — слать «: keepalive»: ход ждал минутами)
                    break
                piece = bare.feed(col.feed_line(line))
                if piece and not flow_t:
                    flow_t = time.monotonic()
                flow_n += len(piece or "")
                if st is not None:
                    st.update(reasoning=col.reasoning, calls=bool(col.calls), last=time.monotonic())
                if piece and col.net:
                    net_buf.append(piece)                    # узел сети: придерживаем до конца (net_suspect)
                elif piece:
                    got_text = True
                    if st is not None:
                        st["text"] = True
                    _said.append(piece); yield "text", piece
            if col.pending:
                try:
                    piece = bare.feed(col.feed_obj(json.loads(col.pending)))
                    col.pending = ""
                    if piece and col.net:
                        net_buf.append(piece)
                    elif piece:
                        got_text = True
                        _said.append(piece); yield "text", piece
                except ValueError:
                    pass
            if not (cancel is not None and cancel.is_set()):
                piece = bare.feed(col.flush())
                if piece and col.net:
                    net_buf.append(piece)
                elif piece:
                    got_text = True
                    _said.append(piece); yield "text", piece
        if p.get("cloud") and flow_t and flow_n >= 200 and not col.net:
            FLOW.append((flow_n, round(time.monotonic() - flow_t, 2)))
        if col.usage:
            _usage.v = col.usage
        _usage.out = col.out
        if col.llamacpp and base not in _llamacpp:
            _llamacpp.add(base)
        calls = col.tool_calls()
        held, bare_calls = bare.finish()
        if col.net and bare_calls:                               # узел сети: голый JSON — не вызов, просто текст
            log.warning("🌐 Сеть Лиры: узел прислал вызов голым JSON — не выполняю")
            bare_calls = []
        if col.net:
            ntext = "".join(net_buf) + (held or "")
            held = ""
            why = "текст узла с вызовами" if col.tags.calls() else net_suspect(ntext, [x["name"] for x in tools_all or []], col.net_q)
            if why and not (cancel is not None and cancel.is_set()):
                log.warning("🌐 Сеть Лиры: ответ узла не показываю (%s) — спрашиваю главный мозг", why)
                _net.v = False
                yield from stream_events(dict(p, _net_turn=False), system, messages, cancel, tools, _retry)
                return
            _net.v = True
            if ntext:
                got_text = True
                _said.append(ntext); yield "text", ntext
        if not calls and bare_calls:
            log.info("Вызов без тегов, голым JSON: %s", ", ".join(c["name"] for c in bare_calls))
            calls = [{"id": f"call_b{i}", "name": c["name"], "args": c["args"]} for i, c in enumerate(bare_calls)]
        elif held:
            got_text = True
            _said.append(held); yield "text", held
        if calls and not (cancel is not None and cancel.is_set()):
            yield "tools", calls
            return
        # №990 (24.11): «в текстовом режиме длинные ответы обрываются» — ответ на 1922 знака оборвался на «Ссылайся на ст.»:
        # модель упёрлась в лимит длины (размышления съели часть). Обрыв по лимиту — просим продолжить ровно с того места
        # (один раз, с бо́льшим лимитом); человек видит один цельный ответ
        if (got_text and _retry == 0 and col.finish in ("length", "max_tokens") and not p.get("_bg")
                and not (cancel is not None and cancel.is_set())):
            told = "".join(_said)
            # владелец 01.12 (снимок: «С возвращением» — «Привет, Миша. Скоро обед, не забудь взять карту. С возвращением,
            # Миша. Через сорок минут обед, не забудь взять карту с собой»): лимит съели размышления, а короткий ответ уже
            # сказан целиком; переспрос «целиком» модель написала другими словами — и человек услышал одно и то же дважды
            # (и модель работала дважды). Сказано законченной фразой и без обрезанного действия — так и оставляем
            if not col.calls and len(told.strip()) < 120 and re.search(r"[а-яёa-z]{4,}[.!?…]+[»)]?\s*$", told.strip(), re.I):
                log.info("✂ Лимит длины на %d знаках, но ответ закончен — не переспрашиваю", len(told))
                return
            if col.calls or len(told.strip()) < 120:
                # №1044 (владелец 24.11, итог дня: «по два раза рассказывает одно и то же»): оборвалось на 27-м знаке —
                # лимит съел вызов действия (или размышления), а не длинный ответ. «Продолжи» без действий начинало ответ
                # заново, потом звучал ответ после действия — два раза. Тут — тот же запрос целиком, с действиями и бо́льшим
                # лимитом; уже показанное начало, если модель его повторит, второй раз не показываем
                log.info("✂ Лимит длины на %d знаках%s — спрашиваю целиком с бо́льшим лимитом", len(told),
                         " (обрезан вызов действия)" if col.calls else "")
                yield from _skip_echo(stream_events(dict(p, max_tokens=max(4 * max_tokens, 4096)), system, messages,
                                                    cancel, tools, _retry + 1), told)
                return
            log.info("✂ Ответ оборвался на лимите длины (%d знаков) — прошу продолжить", len(told))
            more = list(messages) + [{"role": "assistant", "content": told},
                                     {"role": "user", "content": "(Ответ оборвался на полуслове из-за лимита длины. Продолжи ровно с "
                                      "того места, где оборвалось, — без повторов, без вступления и без вызова действий.)"}]
            yield from _skip_echo(stream_events(dict(p, max_tokens=max(2 * max_tokens, 4096)), system, more, cancel, None,
                                                _retry + 1), told)
            return
        if not got_text and not (cancel is not None and cancel.is_set()):
            log.warning("Пустой ответ: модель %s, формат %s, причина %s, размышлений %d симв., начало ответа: %r",
                        model, col.fmt or "?", col.finish or "?", col.reasoning, col.raw_head[:300])
            env = envelope_error(col.raw_head)
            if env:                                      # №1215: сервис ответил «200», а внутри — своя ошибка; повторы не помогут
                raise LLMError(f"сервис ответил: «{env}» — " + ("эту модель он так не обслуживает, выберите в «Мозге» другую"
                               if re.search(r"model|модел", env, re.I) else "проверьте ключ и модель в «Мозге»"))
            if col.finish == "content_filter":
                # №1245 (01.12): GigaChat на тему человека («СВО, контрразведка») отвечает finish_reason=content_filter —
                # это отказ поставщика, а не сбой: три повтора давали те же три отказа. Сразу и словами человека
                raise LLMError(f"модель «{model}» отказалась отвечать — сработал фильтр тем её поставщика (content_filter); "
                               "такие вопросы задавайте другому мозгу, например облаку Dewiar")
            if _retry == 0 and (col.reasoning or col.finish in ("length", "max_tokens")):
                log.info("Модель ушла в размышления — повторяю без них и с лимитом %d", max(4 * max_tokens, 4096))
                yield from stream_events(dict(p, max_tokens=max(4 * max_tokens, 4096)), system, messages, cancel,
                                         tools, _retry + 1)
                return
            if not col.raw_head.strip():
                if not p.get("_empty_retry"):            # сервер прислал «ничего» (занят, грузит модель) — ещё раз
                    log.info("Сервер %s прислал пустой ответ — повторяю через 2 с", base)
                    time.sleep(2)
                    yield from stream_events(dict(p, _empty_retry=True), system, messages, cancel, tools, _retry)
                    return
                raise LLMError("сервер модели прислал пустой ответ (дважды) — он занят, перезапускается или такой модели "
                               f"«{model}» на нём нет; проверьте в «Мозге» кнопкой «Проверить»")
            if tools and base not in _no_tools and p.get("kind") != "anthropic" and not col.reasoning \
                    and p.get("tools_mode") != "native":
                # сервер молча не понял инструменты полем (так делают некоторые шлюзы) — описываем их текстом
                log.info("Сервер %s ответил пустотой на запрос с инструментами — описываю их в тексте запроса", base)
                _no_tools.add(base)
                yield from stream_events(p, system, messages, cancel, tools, _retry)
                return
            if col.reasoning:
                raise LLMError("модель думала, но так и не ответила — выберите в «Мозге» модель без размышлений "
                               "или увеличьте лимит ответа")
            if not p.get("_blank_retry"):              # случайный пустой ответ (бывает у облачных моделей) — ещё раз
                log.info("Сервер %s ответил без текста и действий — повторяю через 2 с", base)
                time.sleep(2)
                yield from stream_events(dict(p, _blank_retry=True), system, messages, cancel, tools, _retry)
                return
            if not p.get("_whole") and p.get("kind") not in ("anthropic", "ollama"):
                # пакет 30.10: «сервер вернул ответ без текста» (qwen3.8-omni-flash у стороннего сервиса, 27 раз) — облако Dewiar
                # спасает такие ответы, переспрашивая «целиком», без потока; так и здесь, последней попыткой
                log.info("Сервер %s дважды пусто в потоке — спрашиваю целиком, без потока", base)
                yield from stream_events(dict(p, _whole=True), system, messages, cancel, tools, _retry)
                return
            raise LLMError(f"сервер вернул ответ без текста (модель «{model}»). Отчёт для разработчика: студия → «О программе» → «Сохранить отчёт»")
    except LLMError as e:
        if not locals().get("got_text") and ctx_full(e):
            yield from _ctx_retry(p, system, messages, cancel, tools, _retry, e)
            return
        if not locals().get("got_text") and UNLOADED_RX.search(str(e)) and not p.get("_reload"):
            log.info("Сервер %s выгрузил модель (%s) — повторяю: загрузит снова", base, e)
            time.sleep(1.5)
            yield from stream_events(dict(p, _reload=True), system, messages, cancel, tools, _retry)
            return
        # Отказ пришёл строкой «error» уже внутри потока (HTTP 200): так отвечают Ollama с облачными моделями и шлюзы —
        # «upstream returned HTTP 400». Пока модель ничего не сказала, упрощаем запрос по шагам:
        # 1) история вызовов — текстом; 2) и сами функции — текстом; 3) короче: начало и последние шаги.
        rejected = not locals().get("got_text") and p.get("kind") != "anthropic" and _REJECT.search(str(e))
        # Сначала — без chat_template_kwargs: облако Ollama за шлюзом отклоняет незнакомое поле, а функции полем tools
        # принимает. Раньше сразу переходили на функции текстом — хуже для всех на облаке Dewiar (пакеты 21–22.10:
        # «Проверка инструментов (native): upstream returned HTTP 400» в каждом журнале).
        if rejected and "chat_template_kwargs" in (locals().get("body") or {}) and base not in _no_kw:
            log.info("Сервер %s отклонил запрос (%s) — повторяю без chat_template_kwargs", base, e)
            _no_kw.add(base)
            yield from stream_events(dict(p, _no_kwargs=True), system, messages, cancel, tools, _retry)
            return
        if rejected and _has_tool_history(messages) and not p.get("_flat") and base not in _flat and not native:
            log.info("Сервер %s отклонил запрос (%s) — пишу историю вызовов текстом", base, e)
            _flat.add(base)
            yield from stream_events(dict(p, _flat=True), system, messages, cancel, tools, _retry)
            return
        if rejected and tools and p.get("tools_mode") != "native" and base not in _no_tools:
            log.info("Сервер %s отклонил запрос с инструментами (%s) — описываю их в тексте запроса", base, e)
            _no_tools.add(base)
            yield from stream_events(dict(p, _flat=True), system, messages, cancel, tools, _retry)
            return
        if rejected and not p.get("_lite") and not native and (len(messages) > 12 or len(system) > 14000):
            log.info("Сервер %s снова отклонил запрос (%s) — пробую короче: начало и последние шаги", base, e)
            yield from stream_events(dict(p, _flat=True, _lite=True), system, messages, cancel, tools, _retry)
            return
        if rejected and "сервер модели отклонил" not in str(e):
            log.warning("Отказ сервера %s (модель %s): %s; запрос: system %d симв., функций %d, сообщения: %s", base, p.get("model"), e,
                        len(system), len(tools or []), " ".join(m.get("role", "?")[0] + ("*" if m.get("tool_calls") else "") +
                                                                 str(len(str(m.get("content") or ""))) for m in messages)[:800])
            raise LLMError(f"сервер модели отклонил запрос ({e}) — и в упрощённом виде тоже. Попробуйте другую модель в «Мозге»; "
                           "отчёт для разработчика: студия → «О программе» → «Сохранить отчёт»") from e
        raise
    except Exception as e:  # noqa: BLE001
        msg = _humanize(e, base, p.get("model") or "")
        if msg == CTX_TEXT and not locals().get("got_text"):
            yield from _ctx_retry(p, system, messages, cancel, tools, _retry, e)
            return
        if UNLOADED_RX.search(msg) and not locals().get("got_text") and not p.get("_reload"):
            log.info("Сервер %s выгрузил модель (%s) — повторяю: загрузит снова", base, msg[:120])
            time.sleep(1.5)
            yield from stream_events(dict(p, _reload=True), system, messages, cancel, tools, _retry)
            return
        raise LLMError(msg) from e
    finally:
        _wait_untrack(cancel, st)


def test_profile(p):
    """Проверка для кнопки «Проверить» в «Мозге»: какие модели есть, какая выбрана, отвечает ли она текстом
    и как быстро, как вызывает инструменты. -> {"ok", "models", "model", "api", "tools_mode", "first_token_ms",
    "total_ms", "reply", "error"}; ошибка соединения при выборе модели — {"ok": False, "error"}."""
    t0 = time.monotonic()
    models = []
    try:
        _base(p)
    except LLMError as e:
        return {"ok": False, "error": str(e)}
    try:
        models = list_models(p)
    except LLMError as e:
        if not p.get("model"):
            return {"ok": False, "error": str(e)}
    if models and not chat_models(models) and (not p.get("model") or _NOT_CHAT.search(p.get("model") or "")):
        return {"ok": False, "models": models, "error": no_chat_help(p.get("base_url"), models)}      # №258
    model = p.get("model") or pick_model(models)
    first, text = None, ""
    for piece in stream_chat(dict(p, model=model, _quick=True), "Ты помощник. Отвечай очень коротко, по-русски.",   # проверка не ждёт (№1606)
                             [{"role": "user", "content": "Скажи одно слово: готово."}]):
        if first is None:
            first = time.monotonic() - t0
        text += piece
    base = _base(p)
    tools_mode = (probe_tools(dict(p, model=model, _quick=True)) or "") if text.strip() else ""
    win = context_window(dict(p, model=model)) if text.strip() else None
    return {"ok": bool(text.strip()), "models": models, "model": model, "api": "ollama" if base in _native else p.get("kind", "openai"),
            "tools_mode": tools_mode, "ctx": win or 0,
            "ctx_note": (f"окно контекста {win} — мало: Лира ответит коротко" + (" и без действий" if win < 12000 else " и только с главными действиями")
                         + ". Поставьте 32768 или больше (LM Studio — Context Length, Ollama — OLLAMA_CONTEXT_LENGTH)") if win and win < 24000 else "",
            "first_token_ms": int((first or 0) * 1000), "total_ms": int((time.monotonic() - t0) * 1000),
            "reply": text.strip()[:80], "error": "" if text.strip() else "модель не ответила текстом"}


def probe_server(address, port=""):
    """«Адрес и порт» → рабочий профиль. Сам перебирает протокол, путь и тип сервера.
    Порт не указан — пробует обычные: vLLM 8000, Ollama 11434, llama.cpp 8080, LM Studio 1234, 443/80."""
    from urllib.parse import urlparse
    addr = (address or "").strip().rstrip("/")
    if not addr:
        raise LLMError("укажите адрес сервера")
    u = urlparse(addr if "://" in addr else "//" + addr)
    host = u.hostname or addr
    port = str(port or u.port or "").strip()
    schemes = [u.scheme] if u.scheme in ("http", "https") else ["http", "https"]
    ports = [port] if port else ["8000", "11434", "8080", "1234", ""]
    tried = []
    for pt in ports:
        for sc in (schemes if pt else ["https", "http"]):
            root = f"{sc}://{host}" + (f":{pt}" if pt else "")
            tried.append(root)
            try:
                r = httpx.get(root + "/v1/models", timeout=2.0)
                if r.status_code == 200 and "data" in r.json():
                    models = [m.get("id") for m in r.json()["data"] if m.get("id")]
                    return {"ok": True, "base_url": root + "/v1", "kind": "openai", "models": models,
                            "model": pick_model(models), "server": "OpenAI-совместимый (vLLM, llama.cpp, LM Studio…)"}
                r = httpx.get(root + "/api/tags", timeout=2.0)
                if r.status_code == 200 and "models" in r.json():
                    models = [m.get("name") or m.get("model") for m in r.json()["models"]]
                    return {"ok": True, "base_url": root, "kind": "ollama", "models": models,
                            "model": pick_model(models), "server": "Ollama"}
            except (httpx.HTTPError, ValueError):
                continue
    raise LLMError(f"на {host} не нашёл сервера моделей (пробовал {', '.join(tried[:6])}{'…' if len(tried) > 6 else ''}) — "
                   "проверьте адрес и порт, и что сервер доступен из этой сети")


def _models_at(url, timeout=0.6, key="", known=""):
    """Список моделей сервера по адресу …/v1 или None, если там никто не отвечает. key — ключ своего профиля (№821, 17.11:
    Strata на 127.0.0.1 отвечает на /models только с ключом — «Нода Лиры» её не видела); known — модель профиля: сервер
    отвечает, а списка моделей не даёт (нет /models) — значит, есть та, которой уже думаем."""
    try:
        r = httpx.get(url + "/models", timeout=timeout, headers={"Authorization": f"Bearer {key}"} if key else None)
        if r.status_code == 200:
            ids = [m.get("id") for m in (r.json().get("data") or []) if isinstance(m, dict) and m.get("id")]
            return ids or ([known] if known else ids)
        if known and r.status_code in (404, 405):
            return [known]
    except Exception:  # noqa: BLE001
        pass
    return None


def lmstudio_cli():
    """Командная строка LM Studio (lms) — она ставится вместе с программой: ~/.lmstudio/bin (новые версии) или
    ~/.cache/lm-studio/bin (старые). -> путь или None."""
    from pathlib import Path
    import shutil
    home = Path.home()
    for d in (home / ".lmstudio" / "bin", home / ".cache" / "lm-studio" / "bin"):
        for n in ("lms.exe", "lms"):
            if (d / n).is_file():
                return d / n
    w = shutil.which("lms")
    return Path(w) if w else None


def lmstudio_installed():
    """Стоит ли LM Studio на этом компьютере (запущен его сервер или нет)."""
    from pathlib import Path
    home = Path.home()
    if lmstudio_cli() or (home / ".lmstudio").is_dir() or (home / ".cache" / "lm-studio").is_dir():
        return True
    la = os.environ.get("LOCALAPPDATA")
    return bool(la) and any((Path(la) / "Programs" / d).is_dir() for d in ("LM Studio", "LM-Studio", "lm-studio"))


def lmstudio_start():
    """Сервер LM Studio выключен (по умолчанию он выключен — отчёт №118, 19.10: «Не видит LM Studio, хотя установлено»)
    или слушает не обычный порт: узнать у `lms server status`, при нужде включить `lms server start`.
    -> (адрес …/v1, включили ли сейчас) или (None, False)."""
    import subprocess
    cli = lmstudio_cli()
    if not cli:
        return None, False
    kw = dict(capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
              creationflags=0x08000000 if os.name == "nt" else 0)

    def status():
        try:
            st = subprocess.run([str(cli), "server", "status"], timeout=20, **kw)
        except Exception as e:  # noqa: BLE001
            log.info("LM Studio: lms server status: %s", e)
            return None
        out = (st.stdout or "") + (st.stderr or "")
        m = re.search(r"port\D{0,12}(\d{2,5})", out, re.I)
        if not m or re.search(r"not running", out, re.I):
            return None
        url = f"http://127.0.0.1:{m.group(1)}/v1"
        for _ in range(16):
            if _models_at(url, 1.0) is not None:
                return url
            time.sleep(0.5)
        return None
    url = status()
    if url:
        return url, False
    try:
        r = subprocess.run([str(cli), "server", "start"], timeout=40, **kw)
        log.info("LM Studio: lms server start → %s", ((r.stdout or "") + (r.stderr or "")).strip()[-200:])
    except Exception as e:  # noqa: BLE001
        log.info("LM Studio: сервер не включился: %s", e)
        return None, False
    url = status()
    if not url:
        # №496 (03.11): «Success! Server is now running on port 1234», а status() не узнал — порт из ответа start и
        # подольше (сервер поднимается дольше 8 с), и на localhost тоже (иногда слушает только ::1)
        m = re.search(r"port\D{0,12}(\d{2,5})", (r.stdout or "") + (r.stderr or ""), re.I)
        if m and re.search(r"success|running", (r.stdout or "") + (r.stderr or ""), re.I):
            for _ in range(30):
                for host in ("127.0.0.1", "localhost"):
                    u = f"http://{host}:{m.group(1)}/v1"
                    if _models_at(u, 1.0) is not None:
                        return u, True
                time.sleep(0.5)
    return url, bool(url)


LMSTUDIO_HOW = ("LM Studio установлен, но его сервер выключен. В LM Studio откройте слева «Developer» (значок </>) и включите "
                "переключатель «Status: Running», там же загрузите модель — и снова нажмите «Найти».")


def discover_local(start=False):
    """Какие локальные серверы моделей уже запущены на этом компьютере (обычные порты, /v1/models).
    start — LM Studio стоит, а сервер выключен: включить его (lms server start); не вышло — LLMError с подсказкой.
    -> профили на основе LLM_PRESETS (settings.py) с base_url и списком моделей."""
    found = []
    for pid, port in (("vllm", 8000), ("ollama", 11434), ("llamacpp", 8080), ("lmstudio", 1234)):
        url = f"http://127.0.0.1:{port}/v1"
        ids = _models_at(url)
        if ids is not None:
            found.append(dict(LLM_PRESETS[pid], preset=pid, base_url=url, models=ids))
    if start and not any(f["preset"] == "lmstudio" for f in found) and lmstudio_installed():
        url, started = lmstudio_start()
        if url:
            found.append(dict(LLM_PRESETS["lmstudio"], preset="lmstudio", base_url=url, models=_models_at(url, 3.0) or [], started=started))
        elif not found:
            raise LLMError(LMSTUDIO_HOW)
    return found


# ---------- текст для озвучки ----------


