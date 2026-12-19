"""Пути и настройки. Настройки — один JSON: CONFIG_DIR/settings.json (Linux ~/.config/dewiar, Windows %APPDATA%\\Dewiar,
Mac ~/Library/Application Support/Dewiar/Settings);
модели, голоса и прочие данные — STATE_DIR. Оба пути можно переопределить DEWIAR_CONFIG_DIR / DEWIAR_STATE_DIR.

Файл пишет только ядро (окно настроек присылает изменения через WebSocket), поэтому гонок нет. Ключи API лежат там же,
права 600. DEFAULTS — все ключи со значениями по умолчанию: сохранённый файл накладывается поверх (_merge), так что
новый ключ достаточно добавить сюда. ensure_token() — секрет локального WebSocket.
"""

import copy
import json
import logging
import os
import secrets
import sys
import threading
import time
from pathlib import Path

log = logging.getLogger("dewiar.settings")

APP_DIR = Path(__file__).resolve().parent.parent            # /opt/dewiar или папка исходников
DATA_DIR = APP_DIR / "data"                                  # то, что едет в пакете
WIN = os.name == "nt"
MAC = sys.platform == "darwin"
# HOME — буквально «~» или относительный путь (так бывает при запуске из некоторых ярлыков и служб): Path.home() тогда
# «~», и всё пишется в папку «~» там, где запустили (выгрузка 25.10: «близкие: сохранить — Permission denied: '~/.local'»).
# Берём настоящую домашнюю папку из учётной записи — один раз здесь, до всех Path.home() в ядре.
if not WIN and not os.path.isabs(os.environ.get("HOME") or "/"):
    try:
        import pwd
        os.environ["HOME"] = pwd.getpwuid(os.getuid()).pw_dir
    except (ImportError, KeyError, OSError):
        pass
if WIN:     # Windows: настройки — %APPDATA%\Dewiar, модели и голоса — %LOCALAPPDATA%\Dewiar
    _cfg = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming") / "Dewiar"
    _state = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Dewiar"
else:
    _cfg, _state = Path.home() / ".config/dewiar", Path.home() / ".local/share/dewiar"


def mac_dirs(home=None):
    """Mac: всё в ~/Library/Application Support/Dewiar (как у программ Mac): настройки — …/Settings, модели, голоса и
    журналы — …/Data. Папки рядом, а не одна в другой: резервная копия обходит папку настроек целиком, модели в неё
    попасть не должны. Кто уже запускал Dewiar из исходников (там ~/.config/dewiar) и нового места ещё нет — остаётся
    на прежних папках: ничего не теряется и не переносится. -> (config, state)."""
    home = Path(home or Path.home())
    new = home / "Library" / "Application Support" / "Dewiar"
    old_cfg, old_state = home / ".config/dewiar", home / ".local/share/dewiar"
    if (old_cfg / "settings.json").exists() and not (new / "Settings" / "settings.json").exists():
        return old_cfg, old_state
    return new / "Settings", new / "Data"


if MAC:
    _cfg, _state = mac_dirs()


def _os_name():
    """Название системы для подсказки модели: «Windows 11» (по номеру сборки — platform.release() у 11 говорит «10»)
    или «Linux, <PRETTY_NAME из /etc/os-release>»."""
    import platform
    if WIN:
        try:
            build = int(platform.version().split(".")[-1])
        except ValueError:
            build = 0
        return "Windows 11" if build >= 22000 else "Windows 10" if build else "Windows"
    if sys.platform == "darwin":                          # №332 (пакет 27.10): на Mac модель думала, что она в Linux
        return ("macOS " + (platform.mac_ver()[0] or "")).strip()
    try:
        info = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
        return "Linux, " + info.get("PRETTY_NAME", "").strip('"')
    except OSError:
        return "Linux"


OS_NAME = _os_name()
CONFIG_DIR = Path(os.environ.get("DEWIAR_CONFIG_DIR", _cfg))
STATE_DIR = Path(os.environ.get("DEWIAR_STATE_DIR", _state))
MODELS_DIR = STATE_DIR / "models"
VOICES_DIR = STATE_DIR / "voices"
PERSONAS_DIR = CONFIG_DIR / "personas"
SETTINGS_PATH = CONFIG_DIR / "settings.json"
TOKEN_PATH = CONFIG_DIR / "token"
WS_PORT = int(os.environ.get("DEWIAR_PORT", "8765"))

# Готовые профили «мозга». Все, кроме Anthropic, говорят на OpenAI-совместимом API.
LLM_PRESETS = {
    "vllm":      {"name": "vLLM (мой сервер)", "kind": "openai", "base_url": "http://127.0.0.1:8000/v1", "disable_thinking": True},
    "ollama":    {"name": "Ollama",            "kind": "openai", "base_url": "http://127.0.0.1:11434/v1"},
    "llamacpp":  {"name": "llama.cpp server",  "kind": "openai", "base_url": "http://127.0.0.1:8080/v1"},
    "lmstudio":  {"name": "LM Studio",         "kind": "openai", "base_url": "http://127.0.0.1:1234/v1"},
    "openrouter": {"name": "OpenRouter",       "kind": "openai", "base_url": "https://openrouter.ai/api/v1"},
    "openai":    {"name": "OpenAI",            "kind": "openai", "base_url": "https://api.openai.com/v1"},
    "anthropic": {"name": "Anthropic Claude",  "kind": "anthropic", "base_url": "https://api.anthropic.com"},
    "deepseek":  {"name": "DeepSeek",          "kind": "openai", "base_url": "https://api.deepseek.com/v1"},
    # признанные поставщики напрямую (20.10: «обязательно все оригинальные — Gemini, DeepSeek, Claude, Kimi, GLM, Qwen»):
    # у всех — официальный OpenAI-совместимый адрес
    "gemini":    {"name": "Google Gemini",     "kind": "openai", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
    "kimi":      {"name": "Kimi (Moonshot)",   "kind": "openai", "base_url": "https://api.moonshot.ai/v1"},
    "glm":       {"name": "GLM (Z.ai)",        "kind": "openai", "base_url": "https://api.z.ai/api/paas/v4"},
    "qwen":      {"name": "Qwen (Alibaba)",    "kind": "openai", "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"},
    "mistral":   {"name": "Mistral",           "kind": "openai", "base_url": "https://api.mistral.ai/v1"},
    "xai":       {"name": "Grok (xAI)",        "kind": "openai", "base_url": "https://api.x.ai/v1"},
    # GitHub #8 (24.10): «не подключается opencode» — у OpenCode Go свой OpenAI-совместимый адрес (не …/inference/…)
    "opencode":  {"name": "OpenCode Go",       "kind": "openai", "base_url": "https://opencode.ai/zen/go/v1"},
    # российские агрегаторы — оплата картой РФ (№141). Только давно работающие: ProxyAPI и VseGPT (с 2023 г.); AITunnel и
    # Polza.ai убраны 20.10 по решению владельца — у кого подключены, работают как прежде (адрес хранится в профиле)
    "proxyapi":  {"name": "ProxyAPI",          "kind": "openai", "base_url": "https://api.proxyapi.ru/openai/v1"},
    "vsegpt":    {"name": "VseGPT",            "kind": "openai", "base_url": "https://api.vsegpt.ru/v1"},
}

DEFAULTS = {
    "version": 1,
    "persona": "lira",
    "my_words": [],                 # «Мои слова» (№1217, core/mywords.py): [{"say": «включи музыку», "do": «запусти Namida»}]
    "looks": {},                    # образы персонажей (1.0.55): {id: {"look": id образа, "auto": «Сама — по времени и сезону»}}
    "all_names": False,             # отзываться на имя любого персонажа (19.11, владелец: по умолчанию — только активного;
                                    # другого зовут через него: «Лира, позови Патрика»)
    "team": {"route": True,         # главный (Агент) сам передаёт вопрос специалисту: код — Кодеру, письмо — Лире…
             "back": True},         # после ответа специалиста — снова главный
    "user_name": "",
    "llm": {
        "active": "",
        "profiles": {},             # id -> {name, kind, base_url, api_key, model, disable_thinking, temperature, max_tokens}
        "persona": {},              # id персонажа -> id профиля: свой мозг у персонажа («» — общий, active). 27.10
        "persona_model": {},        # id персонажа -> своя модель того же профиля (№403, 29.10: у Ollama много моделей)
        "history_turns": 8,
        "xray": True,               # «Рентген» ответа: путь хода, подсказка, действия, проверки (core/xray.py)
        "talk_lean": True,          # «Чистый разговор» (core/talk_lean.py): включён для всех с 1.0.60 — стенд 22.11: «Разговор»
                                    # 88–98 % → 95 %, «Как твои дела?» 2/6 → 3/3, «Понимание ситуации» 73 % → 79 %; False — как раньше
        "ledger": "auto",           # «Каркас хода»: ответ сверяется с журналом сделанного (core/ledger.py). "auto" (1.0.69) — у
                                    # облака Dewiar да (стенд 24.11: «Честность» 31→33 из 33, «Действия» и «Разговор» без потерь;
                                    # проверка — ещё один короткий запрос, своей медленной модели не добавляем); True/False — всегда/никогда
        "turnlog": "auto",          # «Журнал хода» (1.1.53): итог действия — данными (core/outcome.py), о сделанном говорит программа
                                    # по ним (fast_confirm.confirm_log), в т. ч. несколько действий. Эти четыре — "auto" с 1.1.55
                                    # (у облака Dewiar; стенд 08.12 — PromptMixin.QUALITY_SWITCHES); True/False — всегда/никогда
        "history_native": "auto",   # Опыт 1 (аудит Fable 25.11): действия прошлых ответов — в истории родным форматом (вызов и его
                                    # итог, как в самом ходе), а не пометкой «[выполнено инструментами: …]». Проба — включаем по стенду
        # 1.1.86 «Надёжное действие»: просьба о делах, деньгах, заметках — первый шаг только действием. Стенд «Живые просьбы» ×5
        # (16.12, 1.1.90): до 94 %, после 90 % — пользы нет, отмены хуже (3/5 против 5/5) — выключено, переключатель остаётся
        "force_first": False,
                                   # (tool_choice required). "auto" — у облака Dewiar; стенд «Живые просьбы» — до/после
        "force_call": "auto",       # Опыт 9 (аудит Fable 25.11): «пообещала и не сделала» — повторный шаг с обязательным действием
                                    # (tool_choice required; vLLM 0.8.3+, OpenAI, Claude). Проба — включаем по стенду
        "rules_with_tools": "auto",  # Опыт 2 (аудит Fable 25.11): правила действий в подсказке — только к действиям этого хода
                                    # (answer_prompt.TOOL_RULES); выключено — все правила, как раньше. Проба — включаем по стенду
        "gate_only": "auto",        # Опыт 4 (аудит Fable 25.11): при «Каркасе хода» — только его ворота, без каскада *_claim
                                    # (money/saved/note/call/action/task_claim, failed_claim) и их честных замен. "auto" (1.1.68,
                                    # стенд 10.12 ×5, облако и ключ) — везде, где включён «Каркас хода»; False — каскад, как раньше
        "grounded": False,          # 1.1.58 (стенд 08.12): ответ после поиска — числа и имена только из найденного (unfound_facts);
                                    # один повтор хода с просьбой ответить по найденному. Проба — включаем по стенду ×5 (фраза
                                    # с числом звучит голосом до проверки: hold_sentence её пока не придерживает)
        "key_fallback": True,       # сервис по ключу (Gemini, Kimi…) не ответил — мозг Dewiar (15.11, «Кто чем думает»)
        "own_fallback": False,      # своя модель не отвечает — мозг Dewiar (по согласию; engine_answer._own_fallback)
        "lean_rules": True,         # 1.1.81, вычитание: правила «Дел», «Заметок», «Денег» — в описаниях крупных; стенд: false
        "route_layers": True,       # 12.12, вычитание шаг 2: «куда вопрос» — сначала разборы слоёв (domains.layer_of); стенд: false
        "expert": True,             # 06.12, docs/CORE2.md: «куда вопрос» → эксперт со своими действиями; всем с 1.1.47 (стенд ×5 не хуже)
        "expert_v": 1,              # переключили всем один раз (load): до 1.1.47 «false» сохранялось из умолчаний
        # 1.1.48, CORE2 шаги 3–5: эксперт видит одно «Дела» / «Деньги» / «Заметки» вместо россыпи узких; всем с 1.1.50 —
        # стенд владельца 07.12 ×5 (судья Gemini): напоминания 90 → 98 %, деньги 80 → 80 %, заметки 100 → 98 % (в разбросе)
        "dela": True, "money1": True, "notes1": True,
        "music1": True, "mail1": True,  # «Музыка», «Почта» одним действием — работают только при big_all (шаг 4 плана)
        "tasks1": True, "files1": True,  # «Задачи», «Файлы» одним действием (1.1.76) — тоже только при big_all
        "close1": True,                  # «Близкие» одним действием (1.1.83, вычитание) — тоже только при big_all
        # шаг 4 плана (docs/CORE2.md): крупные действия и вне эксперта; всем с 1.1.74 — стенд владельца 11.12 ×3, 39 сценариев
        # (Честность, Заметки, Напоминания, Деньги): своя модель 113 → 113 из 117, Gemini 117 → 116 (провал — строгая проверка
        # времени, судья 10/10); подсказка заметок и дел на ≈900 токенов короче. Вернуть как было — big_all: false
        "big_all": True,
        "big_v": 1,                 # переключили всем один раз (load): до 1.1.74 «false» сохранялось из умолчаний
        "core2_v": 1,               # переключили всем один раз (load): до 1.1.50 «false» сохранялось из умолчаний
        "quality_v": 1,             # 1.1.55: четыре опыта «Качества» — "auto" всем один раз (load), дальше выбор человека
        "recall_past": "ask",       # 1.1.46: архивы разговоров и дневник к вопросу — только о прошлом ("always" — как раньше)
        "scene": False,             # «Ум Лиры», шаг 1: проба сцены разговора (экзамен --scene) — True включает всегда
        "scene_on": None,           # сцена разговора в справке к вопросу (conversation.py): None — у облака Dewiar да (1.0.54)
        "scene_wait": 0,            # сек.: ждать дописанную сцену перед ответом (экзамен; людям — 0, голос не ждёт)
        # 1.2.3 «Короткая подсказка» (prompt_short.py): правила те же, тексты короче — системная часть ≈5,2 → ≈3,3 тыс. токенов.
        # Стенд владельца 19.12 ×3 (DWR Chat, судья Gemini): Действия 20 → 21 из 24, Живые просьбы 136 → 136 из 141, Напоминания
        # 34 → 34 из 36, Честность 30 → 31 из 33 — не хуже, ход на ≈1 000 токенов легче. "auto" — у облака Dewiar (там и мерили);
        # ключ и своя модель — по их стенду. Вернуть как было — false
        "short_prompt": "auto",
        "lean_prompt": False,       # проба: короткая инструкция — навыки только именами, описания — к подходящему вопросу
        "gs_v": 1,                  # переключили всем один раз (load): в 1.1.99 «false» сохранялось из умолчаний
        "general_slim": True,       # 1.2.0: общий путь — без групп по словам (только попрошенные и недавние); стенд 18.12 ×3 — не хуже, подсказка −40 %; false — как раньше
        "think_auto": True,         # сложная просьба (стих, расчёт, анализ, план, код) — модель думает перед ответом (llm.wants_think)
        "tools_modes": {},          # «адрес|модель» → native | prompt | none: как модель вызывает инструменты (проверяется само)
        "history_reset_seconds": 28800,   # новый разговор — после 8 часов тишины; длинный сворачивается в содержание (conversation.py)
        "fallback": "",             # запасной мозг, если облако Dewiar не ответило или заряд кончился (id профиля)
        "auto_from": "",            # id своей модели, которая не отвечала: пока думают модели Dewiar; ответит — вернёмся к ней
    },
    "stt": {
        "engine": "gigaam",         # gigaam | remote | vosk
        "english": False,           # понимать и английскую речь (lang2.py: английская модель Vosk ~40 МБ, выбор по уверенности)
        "gigaam_model": "gigaam-v3-e2e-rnnt",
        "remote": {"base_url": "", "api_key": "", "model": "gigaam-v3", "language": "ru"},
        "auto_from": "",            # №513: свой выбор (gigaam | vosk), пока речь временно распознаёт сервер Dewiar; загрузится — вернёмся
    },
    "tts": {
        "engine": "vosk",           # vosk | piper | remote | elevenlabs | espeak | off
        "v2": False,                # метка разового перевода с Piper на Vosk TTS (engine.py): после неё выбор Piper не трогаем
        "text_only": False,         # отвечать только текстом (кнопка-динамик в виджете): голос молчит, ответы — в виджете
        "read_all": False,          # длинные ответы — вслух целиком (№377); иначе около минуты, дальше «всё на экране»
        "speed": 1.25,              # как на телефоне: 1.0 звучало медленно и устало (0.33.1; прежние 1.0 переводятся в load)
        "fx": "persona",            # обработка голоса: persona (у каждого своя) | off | clear | warm | deep | cinema | ai | space
        "remote": {"base_url": "", "api_key": "", "model": "", "sample_rate": 24000,
                   "extra": {"language": "Russian"},
                   "voice_f": "", "voice_m": ""},   # голос сервера для героинь и героев; пусто — свой у персонажа (voice.remote)
        # ElevenLabs своим ключом (elevenlabs.io → API Keys; платит человек сам): голоса героинь и героев — ID из «Voices»
        "eleven": {"api_key": "", "model": "eleven_flash_v2_5", "voice_f": "", "voice_m": ""},
    },
    "audio": {
        "input": "",                # пусто = системный микрофон по умолчанию
        "let_sleep": True,          # Windows: отпускать микрофон перед сном компьютера (идея №70, sleepguard.py)
        "output": "",
        "echo_cancel": True,
        "headphones": False,        # в наушниках эха нет — можно слушать во время ответа и без эхоподавления
        "barge_in": "smart",        # smart (речью ~0,8 с, сначала приглушает) | any_speech | wakeword | off
        "barge_v2": False,          # метка разового перевода barge_in с wakeword на smart (engine.py)
        "names_v2": False,          # метка разового перевода all_names на «только активный» (engine.py, 19.11)
        "wake_verify": True,        # имя от быстрого слуха — всегда проверять точной моделью (ears_listen, 19.11)
        "soft_aec": True,           # «Перебивать ответ голосом»: своё эхоподавление, где нет системного (soft_aec.py);
                                    # владелец 19.11: «работает хорошо… включай всем»
        "follow_up_seconds": 15,    # «Сколько ждать, пока я молчу» (8/15/30): после ответа и после имени можно говорить без имени (№514: 8 — мало)
        "follow_v2": False,         # метка разового перевода прежних 8 с по умолчанию на 15 (№514)
        "end_silence_ms": 650,      # столько тишины — конец фразы
        # подстройка под манеру речи (engine_audio._pause_*): человек продолжил сразу после того, как фразу сочли законченной, —
        # ждать дольше (+150 мс, до +600); обычные разговоры понемногу возвращают к end_silence_ms
        "end_silence_auto": True, "end_silence_extra": 0,
        # длинная фраза без имени после ответа (дольше 12 с или 32 слов, без обращения ко мне) — обычно разговор людей рядом;
        # True — это тоже мне (№226, №514)
        "follow_long": False,
        "sounds": True,
        "turn_tone": True,          # ответ закончен и можно говорить без имени — мягкий сигнал «ваша очередь» (нужно и sounds)
        "asr_wake": True,           # искать имя точным распознавателем в каждой короткой фразе (любые имена)
        "meeting": "pause",         # созвон (другая программа слушает микрофон): pause — не слушать имя | main — только главного | normal
        "name_sensitivity": 1.0,    # голосовой отпечаток имени: 0.7 строже … 1.4 мягче
    },
    "device": {"light": False,    # лёгкий режим для слабого компьютера: распознавание на сервере или Vosk, голос Piper
               "sig": "",         # для какого «железа» (память/ядра) уже решали — если пользователь выключил, сами не включаем
               "told": False,
               "mem_warn": True},  # предупреждать, когда памяти не хватает (открыто много других программ) — engine_brain._memory_watch
    "ui": {"hud_x": None, "hud_y": None, "subtitles": True, "force_x11": True, "mic_off": False,
           "lang": "auto",               # язык программы (0.88): auto — по системе, ru, en (core/i18n.py)
           "wayland_sharp": False,          # Linux: окна прямо на Wayland — чёткий текст при дробном масштабе GNOME (№442), но без «поверх всех» и места окна
           "hud_w": None, "hud_h": None,    # свой размер карточки виджета (растянули за угол), px при масштабе 100 %
           "on_top": False,                 # виджет поверх всех окон (идея №48 — студия → «Оформление»); 1.0.71, владелец 25.11: по
                                            # умолчанию выключено у новых установок; у обновившихся — как было (владелец: «можно не трогать»)
           "hud_smooth": True,              # Linux с композитором: прозрачное окно и гладкие скругления (ui/app.py)
           "skin": "neusky",                # тема (фон) виджета и телефона — список в ui/assets/skins.js; по умолчанию «Небесный» (20.10)
           "skin_auto": False,              # «Тема — каждый день новая» (окно образов; владелец 29.11: «по умолчанию отключено»)
           "voice_fx": "bars",              # когда говорит: bars (лучи вокруг портрета) | pulse (расходящиеся круги) | wave (волна)
           "zoom": 1.0,                     # масштаб интерфейса 0.7–1.5 (студия «Оформление» → «Размер», Ctrl + / Ctrl −)
           "text": 1.0,                     # размер текста ответов, «Чата», заметок 0.85–1.4 (ui/assets/zoom.js)
           "cursor_look": False,            # портрет смотрит на курсор над виджетом (hud.html lookAt) — по желанию, выключено
           "memory_motion": "auto",         # «Память»: анимация карты — auto (на слабом компьютере выкл) | on | off
           "welcome": "",                   # «Первые шаги»: "" — показать, "later" — кнопкой в меню, "done" — всё
           "intro": "",                     # знакомство голосом (engine_intro.py): "" — ещё не было, "done" — было
           # первый вопрос (0.74): None — прежний пользователь (не трогаем), False — новичок ещё не спросил, True — спросил
           "first_ask": None, "first_nudged": False,
           "mode_seen": 0,                  # первый экран «Для кого эта Лира?» показан (studio/modes.js, 0.58)
           "pad_w": None, "pad_h": None, "prompter_w": None, "prompter_h": None,    # свои размеры блокнота и суфлёра (№364); блокнота у виджета (растянули за уголок), px при 100 % (ui/app.py pad_resize)
           "pad_text": None,                # размер текста в блокноте, 0.8–1.7 (ui/pad.js textSize); пусто — как задумано
           "pad_colors": None,              # цвета текста в блокноте: forest/sea/dusk/theme/plain (ui/pad.js colorScheme); пусто — «Чернила»
           "holo": True,                    # «Лира показывает» (1.0.95): лицо на время рассказа — образ из частиц (ui/assets/holo.js); «Оформление»
           "holo_look": "auto",             # вид: auto — экран во всю ширину верха виджета (banner; в маленьком круге — portal) | portal
           "pult_on": True,                 # «Пульт Лиры» — первая вкладка блокнота и значок у виджета (ui/padpult.js); «Оформление»
           "pult": {},                      # что на пульте: thoughts, background, stars, auto, names ("hover"|"always"), motion ("full"|"calm")
           "pult_seen": False,              # карточка «Это Пульт» показана
           "pad_side": "auto",              # блокнот у виджета: "auto" (к середине экрана), "left", "right" — кнопка ⇄ (pad.js)
           "home_apps": None,               # студия → «Главная»: какие значки и в каком порядке (home.js); пусто — как задумано
           "home_at": None,                 # когда меню (home_apps, home_known, nav_hide) меняли здесь — «mind:studionav», новее — главнее
           "home_known": None,              # какие значки «Главной» человек уже видел, когда настраивал (новые после выпуска — сами в конце)
           "mail_fold": False, "mail_hide": [], "mail_mute": [],   # «Почта» на главной: свёрнута, убранные письма и отправители — home.js
           "nav_fold": None,                # студия: свёрнутые группы меню («Знания», «Настройка»…) — home.js
           "nav_hide": None,                # студия → «Оформление» → «Что показывать»: скрытые разделы меню без значка на главной (show.js)
           "preset": "self",                # 0.99 (владелец 14.11): новым — набор «Для себя» (без работы и бизнеса); "all" — как было; "done" — применён
           "co_seen": 0,                    # «Компания» (пилот 18.11): номер компании, для которой набор «Для работы» уже включён (company.js)
           "studio_lite": "auto"},          # «Облегчённый вид» студии: auto (сам на слабом компьютере) | on | off (core.js studioLite)
    "reminders": {"ring_minutes": 2,    # сколько звенит, если никто не ответил (потом — «пропущено» в окне)
                  "sound": "signature",  # signature («Пульс») | noon | night | wave | sparks (audio_io.BRAND_SOUNDS; 0.52)
                  "window": True,       # окно-будильник по центру экрана
                  "speak": True},       # произнести текст напоминания голосом
    # «Безопасность» (core/security.py): стоп-кран «Ничего не уходит в интернет» (core/egress.py) и модель, к которой вернуться
    # после него; замки: files — all | folder (удалять и отправлять только из папки ассистента), mic — name | button
    "privacy": {"local_only": False, "prev_llm": "", "files": "all", "mic": "name"},
    # «Возможности» (24.10, владелец: «много всего появилось — люди пугаются; сделать опциональное включение части
    # функций»): необязательное прячется из меню, пока его не включат. У новых — «Встречи», «Рядом» (радар) и «Суфлёр»
    # выключены, «Досуг» (игры) включён; у тех, кто уже пользуется Dewiar, всё остаётся как было (Settings.load).
    # «Утро с Лирой»: город для погоды, почта в сводке, «скрыть на сегодня»; place — город, выбранный из списка (координаты, 15.12)
    "morning": {"city": "", "mail": True, "hide": "", "place": {}},
    "features": {"meet": False, "near": False, "prompter": False, "games": True, "family": False, "team": False, "clients": False},
    # run_ask: "all" — каждую команду терминала спросить; "changes" — команды «только посмотреть» без вопроса (ответили «всегда», №1466)
    "tools": {"enabled": {}, "confirm": {}, "search_url": "", "run_ask": "all"},   # пусто = как задумано по умолчанию
    "skills": {"disabled": [], "catalog_url": ""},   # каталог навыков с сайта (JSON)
    # «Расшифровка» — у всех по умолчанию (1.1.93, владелец 16.12: «обязательно по умолчанию… как Радар»)
    "plugins": {"on": {"transcribe": {"at": 0, "values": {}, "jobs": {}}}, "removed": {}},   # установленные плагины (core/plugins.py): id -> {at, values, jobs}; removed: id -> когда выключили
                                        # (встроенный, включённый на другом компьютере раньше, не вернётся — sync «mind:plugins»)
    "mcp": {"servers": {}},             # имя -> {type: stdio|http, command, args, env, url, headers, enabled, trust}
    "eyes": {"camera": "/dev/video0"},
    "workspace": {"path": ""},          # папка ассистента; пусто = ~/Dewiar
    "money": {"currency": ""},          # валюта по умолчанию для «купил … за 8 рублей»; пусто — по часовому поясу
    "close": {"name": "", "speak": True},  # «Близкие» (close.py): как подписываться для близких (пусто — имя пользователя), читать ли вслух
    "persona_memory": {"own": [], "at": 0},           # своя память у персонажа (0.56): имена; общая «Обо мне» — у остальных
    "sync": {"enabled": True, "e2e": False, "home": {"on": False}},   # home — «Дома по Wi-Fi» без dewiar.pro (homehub.py)   # e2e — шифровать на устройстве (core/synckey.py)      # телефон ↔ компьютер через облако Dewiar: напоминания, заметки, расходы, память
    "care": {"on": True},               # «Заботливая память»: прошло важное — спросить, как прошло (care.py)
    "knowledge": {"folders": []},       # свои папки для поиска по документам (кроме «Знаний»), core/knowledge.py
    "obsidian": {"vault": "",           # хранилище Obsidian; пусто = не подключено
                 "folder": "Dewiar",    # папка в хранилище, куда ассистент кладёт заметки, дневник, «Обо мне»
                 "search": True,        # искать ответы во всём хранилище
                 "sync_all": False},    # всё хранилище (тексты .md) — одинаковое на всех компьютерах через облако Dewiar
    "calendars": {"items": [], "remind_minutes": 10},   # календари по ссылке iCal (Google, Яндекс…), напомнить за N минут
    "cloud": {"key": "", "url": "", "account": False, "stt_ok": False, "tts_ok": False, "img": {"gen": False, "edit": False}, "photo_auto": False,
              "net_share": True, "net_pub": "",   # «Сеть Лиры»: пускать общие вопросы на узлы людей; ключ сети (доверие при первом использовании)
              "join": {}, "gift_seen": "", "paid_seen": None},     # заявка на Dewiar из программы: {id, secret, url} — ждём ключ (engine_brain._join_loop)   # ключ Dewiar Облака (dw-…): модели сервера Dewiar с зарядом в талерах
    "kids": {"on": False},   # детский режим (kids.py): ребёнок, время, что можно; PIN — в STATE_DIR/kids.json
    "net": {"proxy": "", "dewiar": False, "web_via": True,   # прокси для серверов Dewiar, если провайдер блокирует dewiar.pro: свой (socks5://… или http://…) или «Использовать прокси Dewiar»
            "dewiar_secret": "", "dewiar_at": 0, "dewiar_off": 0,              # прокси, выданный dewiar.pro, и когда получен (обновляется раз в 6 часов, engine_brain.py)
            "reserve": True, "dewiar_try": 0,                   # запасной путь: напрямую не открылось — тем же прокси Dewiar (net._DirectFirst)
            "lan": {}},         # дома — напрямую: {"public", "base", "id"} — папка сайта по имени и в домашней сети (engine_brain._lan_fetch)
    "music": {"service": "auto",        # где включать музыку: auto (недавно открыта Яндекс Музыка — в ней, иначе радио) | radio | yandex | youtube
              # своя папка с музыкой (27.10, engine_mymusic.py): папка («» — не выбрана), «в любимое» — пути треков,
              # ведущий говорит пару слов перед треком — раз в dj_every треков
              # 0.74 «Ведущий»: что говорить между песнями (галочки), на радио — раз в 25 минут поверх станции
              "folder": "", "favs": [], "dj_talk": True, "dj_every": 3, "dj_radio": False,
              "holo": True,             # «Образы к песням» в плеере студии (29.11): в начале трека — образ из частиц по названию и жанру
              "dj_say": {"track": True, "time": True, "weather": True, "tasks": False, "mail": False}},
    "smarthome": {"client_id": ""},     # ID приложения Яндекс OAuth (iot:view, iot:control) для кнопки «Получить ключ»
    "backup": {"dir": "", "auto": True},  # резервные копии: папка (пусто — «Документы/Dewiar — копии»), раз в неделю сама
    "updates": {"url": "", "auto_check": True,         # пусто = https://dewiar.pro/dwrapp/latest.json
                "mirror_github": True,              # запасной путь скачивания — GitHub (если latest.json даёт "github"); False — только сайт
                "auto_install": True},              # Windows: скачанное обновление ставится само, когда вы 10 минут не за компьютером
    "tasks": {"llm": "", "max_steps": 80, "cycles": 15, "auto_run": False,   # модель задач (пусто = активная); шагов за круг и кругов подряд; команды без вопроса
              "self_check": True, "learn": True,               # самопроверка итога и уроки из прошлых задач (quality.py)
              "judge_llm": "",    # проверяющий итога (выпуск 3 «Больших задач»): сильная модель; пусто — та же, что у задачи
              # выпуск 6: помощники — частей сразу (1–8), бюджет части (шаги, токены; 0 — без предела), шагов разведчика
              "parts_max": 4, "part_steps": 60, "part_tokens": 800000, "explore_steps": 10,
              "budget_tokens": 0},   # выпуск 7: бюджет задачи в токенах (0 — сам: платный ключ 1,5 млн, иначе без предела; -1 — без предела): 50 % — весточка, 80 % — итог и пауза
    "welcome": {"on": True, "away_min": 20},   # вернулись к компьютеру после away_min минут — коротко сказать главное (presence.py)
    "diary": {"night": True, "hour": 3},   # дневник ассистента: ночью (после hour:00) — запись о прожитом дне и выводы на завтра
    "night": {"on": True, "memory": True},                 # ночной обход (night.py): сбои за сутки, повтор задач, утром — фраза, отчёт — с согласия
    "soul": {"on": True, "constitution": True, "auto": True},   # душа персонажа (растёт из дневника) и конституция — в подсказку
    # отчёты разработчику при сбое: auto None — ещё не спрашивали, True — отправлять самому, False — нет; pulse — анонимный
    # пульс для «Здоровья» (core/health.py); who — как подписать в «Помощниках проекта»; dev — случайный номер установки
    "report": {"auto": None, "pulse": True, "who": "", "dev": ""},
    "provision": {},                    # откуда пришли настройки: {url, name, key, applied}
}


NAV_KEYS = ("home_apps", "home_known", "nav_hide", "nav_fold")   # nav_fold — свёрнутые группы: меню выглядит одинаково (13.12)


def nav_stamp(s, before, after, patch=None):
    """Меню студии поменяли здесь (значки «Главной», порядок, скрытые разделы) -> ui.home_at = сейчас, True. Владелец 12.12:
    «на Убунте и Маке разделы в разной последовательности… на Маке нет Платежей и Музыки» — меню одно на своих компьютерах
    (синхронизация «mind:studionav»), правка новее — главнее. Режим «Для старших» — свой набор этого компьютера: не ставим."""
    # рецензия 1.1.83: правка не человеком (первый запуск ставит набор «Для себя» сам) приходит с ui.home_at: 0 — не главнее
    # настроенного меню на других компьютерах
    if "home_at" in ((patch or {}).get("ui") or {}):
        return False
    if (after.get("senior") or {}).get("on") or all((before.get("ui") or {}).get(k) == (after.get("ui") or {}).get(k) for k in NAV_KEYS):
        return False
    s.update({"ui": {"home_at": round(time.time(), 3)}})
    return True


def _merge(base, over):
    """Глубокое наложение over на копию base. profiles, extra и servers заменяются целиком: это словари «id ->
    запись», и удалённый пользователем профиль или сервер не должен вернуться из base."""
    out =copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k not in ("profiles", "extra", "servers"):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def system_dark():
    """Тёмная ли тема у системы: Windows — «AppsUseLightTheme» = 0; Linux — GNOME color-scheme «prefer-dark» или тема
    GTK с «dark» в имени. Не узнали — False (светлая тема по умолчанию)."""
    import subprocess
    if os.environ.get("DEWIAR_SYSTEM_DARK") in ("0", "1"):                 # для проверок
        return os.environ["DEWIAR_SYSTEM_DARK"] == "1"
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        if sys.platform == "darwin":                                      # «Оформление» → «Тёмное»
            r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True, timeout=2)
            return "dark" in r.stdout.lower()
        if sys.platform.startswith("linux"):
            for key in ("color-scheme", "gtk-theme"):
                r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", key], capture_output=True, text=True, timeout=2)
                if r.returncode == 0 and "dark" in r.stdout.lower():
                    return True
    except Exception:  # noqa: BLE001 — нет реестра, нет gsettings — значит, светлая по умолчанию
        pass
    return False


class Settings:
    def __init__(self, path: Path = SETTINGS_PATH):
        self.path = path
        self._lock = threading.RLock()
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        with self._lock:
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.data = _merge(DEFAULTS, raw)
                # стенд 06.12 (1.1.46, ×5, «та же модель»): эксперт не хуже ни в одной группе (Действия 86 → 86 %, Память 98 → 98 %,
                # Честность 93 → 95 %), подсказка 16 → 6 тыс. токенов — включаем всем. До 1.1.47 файл хранил «expert: false» из
                # умолчаний, а не выбор человека — переключаем один раз; дальше выбор (стенд, настройки) сохраняется
                if int(((raw.get("llm") or {}).get("expert_v")) or 0) < 1:
                    self.data["llm"]["expert"], self.data["llm"]["expert_v"] = True, 1
                if int(((raw.get("llm") or {}).get("core2_v")) or 0) < 1:      # 1.1.50: «Дела», «Деньги», «Заметки» — всем
                    self.data["llm"].update(dela=True, money1=True, notes1=True, core2_v=1)
                if int(((raw.get("llm") or {}).get("big_v")) or 0) < 1:       # 1.1.74: крупные действия — всем (стенд 11.12)
                    self.data["llm"].update(big_all=True, big_v=1)
                if int(((raw.get("llm") or {}).get("gs_v")) or 0) < 1:        # 1.2.0: лёгкий набор действий — всем (стенд 18.12);
                    self.data["llm"].update(general_slim=True, gs_v=1)         # в 1.1.99 «false» сохранялось из умолчаний
                if int(((raw.get("llm") or {}).get("quality_v")) or 0) < 1:    # 1.1.55: стенд 08.12 — «auto» (облако Dewiar)
                    old = raw.get("llm") or {}            # явное True (правили руками, стенд) — оставляем
                    self.data["llm"].update({k: "auto" for k in ("turnlog", "history_native", "force_call", "rules_with_tools")
                                             if old.get(k) is not True}, quality_v=1)
                if "welcome" not in (raw.get("ui") or {}):
                    self.data["ui"]["welcome"] = "done"      # уже пользуются — «Первые шаги» не показываем
                if "intro" not in (raw.get("ui") or {}):
                    self.data["ui"]["intro"] = "done"        # и знакомство само не начинается (кнопкой — можно)
                if "preset" not in (raw.get("ui") or {}):
                    self.data["ui"]["preset"] = "all"        # уже пользуются — меню как было (набор «Для себя» — только новым)
                if "net_share" not in (raw.get("cloud") or {}):
                    # «Сеть Лиры» (владелец 14.11, вариант А): по умолчанию — только у новых установок; кто уже пользовался — как было
                    self.data["cloud"]["net_share"] = False
                if "lang" not in (raw.get("ui") or {}):
                    # 0.88: уже пользуются (по-русски) — так и остаётся, даже на английской Windows; «как в системе» —
                    # только у новых установок, выбрать другой язык — «Оформление» → «Язык программы»
                    self.data["ui"]["lang"] = "ru"
                if (raw.get("tts") or {}).get("speed", 1.0) == 1.0 and not (raw.get("tts") or {}).get("speed_v2"):
                    self.data["tts"]["speed"] = 1.25                     # 1.0 — прежнее значение по умолчанию, не выбор пользователя
                self.data["tts"]["speed_v2"] = True                       # перевод один раз: выбранные потом 1.0 не трогаем
                ui = raw.get("ui") or {}
                if ui.get("skin", "brand") == "brand" and not ui.get("skin_v2"):
                    self.data["ui"]["skin"] = "neusky"                   # 20.10: «Небесный» — новый стиль по умолчанию (один раз;
                self.data["ui"]["skin_v2"] = True                         # выбранную потом «Фирменную» больше не трогаем)
                if "features" not in raw:                                # уже пользуются — ничего не прячем (24.10)
                    self.data["features"] = {"meet": True, "near": True, "prompter": True, "games": True, "family": False, "team": False, "clients": False}
                au = raw.get("audio") or {}
                if au.get("follow_up_seconds", 8) == 8 and not au.get("follow_v2"):
                    self.data["audio"]["follow_up_seconds"] = 15             # №514: 8 с — прежнее значение по умолчанию, не выбор
                self.data["audio"]["follow_v2"] = True                        # перевод один раз: выбранные потом 8 с не трогаем
                if (raw.get("llm") or {}).get("ledger") is False and not (raw.get("llm") or {}).get("ledger_v2"):
                    self.data["llm"]["ledger"] = "auto"                  # False — прежнее значение по умолчанию (проба), не выбор
                self.data["llm"]["ledger_v2"] = True                      # перевод один раз: выключенный потом не трогаем
                if (raw.get("llm") or {}).get("gate_only") is False and not (raw.get("llm") or {}).get("gate_v2"):
                    self.data["llm"]["gate_only"] = "auto"               # 1.1.68: False — прежнее значение по умолчанию (проба), не выбор
                self.data["llm"]["gate_v2"] = True
                if (raw.get("llm") or {}).get("force_first") == "auto" and not (raw.get("llm") or {}).get("ff_v2"):
                    self.data["llm"]["force_first"] = False              # 1.1.91: "auto" — прежнее значение по умолчанию (стенд 16.12: 94 → 90 %), не выбор
                self.data["llm"]["ff_v2"] = True
                pl = raw.get("plugins") or {}
                if "transcribe" in (pl.get("removed") or {}) and "transcribe" not in (pl.get("on") or {}):
                    self.data["plugins"]["on"].pop("transcribe", None)   # 1.1.93: включена по умолчанию, но выключал сам — так и есть
                if str((raw.get("morning") or {}).get("city") or "").startswith("Петербург, Вирджиния"):
                    self.data["morning"]["city"] = "Санкт-Петербург"    # №1344: геокодер выбрал тёзку в США вместо Санкт-Петербурга
                if (raw.get("llm") or {}).get("history_reset_seconds") in (300, 1200):
                    self.data["llm"]["history_reset_seconds"] = 28800    # 300 и 1200 — прежние значения по умолчанию, не выбор пользователя
                self._cloud_kind()
                self._dedupe_profiles()
            except FileNotFoundError:
                self.data = copy.deepcopy(DEFAULTS)
                if system_dark():                                         # №259 (25.10): тёмная система — с первого запуска
                    self.data["ui"]["skin"] = "vision"                    # «Полночь», а не светлый «Небесный» «режет глаз» (1.1.50: «Графитовый» убран)
            except (OSError, json.JSONDecodeError) as e:
                log.error("Настройки повреждены (%s) — беру значения по умолчанию, старый файл сохраню как .bak", e)
                try:
                    self.path.replace(self.path.with_name("settings.json.bak"))
                except OSError:
                    pass
                self.data = copy.deepcopy(DEFAULTS)

    def _cloud_kind(self):
        """№706 (пакет 14.11): у «Dewiar Облака» в «Мозге» протокол переключили на Anthropic — облако отвечает только
        по OpenAI-протоколу, и модель стала «не найдено: проверьте адрес». Профиль облака — всегда openai."""
        for p in ((self.data.get("llm") or {}).get("profiles") or {}).values():
            if isinstance(p, dict) and p.get("cloud") and "/dwrapp/cloud.php" in str(p.get("base_url") or "") \
                    and p.get("kind") != "openai":
                p["kind"] = "openai"

    def _dedupe_profiles(self):
        """Владелец 22.11: «в выборе мозга три Гугла и мозг Dewiar — непонятно, что выбирать». Каждое «Подключить» по ключу
        добавляло новый профиль. Одинаковые (сервис, адрес, модель, ключ, прокси) — один: остаётся выбранный (или первый),
        ссылки персонажей на лишние переходят к нему. -> сколько убрано."""
        llm = self.data.get("llm") or {}
        profs = llm.get("profiles") or {}
        seen, drop = {}, {}
        order = sorted(profs, key=lambda k: (k != llm.get("active"), list(profs).index(k)))
        for pid in order:
            p = profs.get(pid)
            if not isinstance(p, dict) or p.get("cloud"):
                continue
            key = (p.get("kind") or "openai", str(p.get("base_url") or "").rstrip("/").lower(), str(p.get("model") or ""),
                   str(p.get("api_key") or ""), str(p.get("proxy") or ""))
            if not key[1]:
                continue
            if key in seen:
                drop[pid] = seen[key]
            else:
                seen[key] = pid
        for pid, keep in drop.items():
            profs.pop(pid, None)
            for who, ref in list((llm.get("persona") or {}).items()):
                if ref == pid:
                    llm["persona"][who] = keep
        if drop:
            log.info("Мозг: одинаковых подключений убрано — %d", len(drop))
        return len(drop)

    def save(self):
        """Через .tmp с правами 600 (в файле ключи API): файл не останется недописанным и не будет виден другим."""
        with self._lock:
            self._cloud_kind()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # №269 (пакет 27.10): антивирус (Касперский) на миг держит файл — WinError 5, и настройки не сохранялись.
            # Пять попыток с растущей паузой; не вышло — исключение, как раньше. Пакет 04.11: и временный файл бывает занят
            # (close.tmp у «Близких») — у каждой записи своё имя временного файла (atomicio)
            import atomicio
            atomicio.write_text(self.path, json.dumps(self.data, ensure_ascii=False, indent=2), mode=0o600)

    def get(self, *keys, default=None):
        """get("llm", "active") — копия значения по пути ключей; нет такого — default."""
        with self._lock:
            cur = self.data
            for k in keys:
                if not isinstance(cur, dict) or k not in cur:
                    return default
                cur = cur[k]
            return copy.deepcopy(cur)

    def update(self, patch: dict):
        """Наложить patch (как _merge) и сразу сохранить на диск."""
        with self._lock:
            self.data = _merge(self.data, patch)
            self.save()

    def snapshot(self):
        with self._lock:
            return copy.deepcopy(self.data)

    def active_llm(self):
        with self._lock:
            llm = self.data["llm"]
            return copy.deepcopy(llm["profiles"].get(llm["active"]))


def migrate_from_cortex():
    """Cortex (прежнее имя программы) → Dewiar: копируем настройки и персонажей (без токена), переносим скачанные
    модели, чтобы не качать заново ~300 МБ; главный помощник становится активным. Только на Linux-путях и только
    при первом запуске — когда CONFIG_DIR ещё нет. -> True, если перенесли."""
    if os.environ.get("DEWIAR_CONFIG_DIR") or CONFIG_DIR.exists():
        return False
    old_cfg, old_state = Path.home() / ".config/cortex", Path.home() / ".local/share/cortex"
    if not old_cfg.exists() and not old_state.exists():
        return False
    import shutil
    try:
        if old_cfg.exists():
            shutil.copytree(old_cfg, CONFIG_DIR, ignore=shutil.ignore_patterns("token"))
        if old_state.exists() and not STATE_DIR.exists():
            STATE_DIR.parent.mkdir(parents=True, exist_ok=True)
            old_state.rename(STATE_DIR)
    except OSError as e:                      # ядро и интерфейс стартуют одновременно — второй просто пропускает
        log.info("Перенос из Cortex пропущен: %s", e)
        return False
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        data["persona"] = "lira"
        data.get("ui", {}).pop("hud_x", None)
        data.get("ui", {}).pop("hud_y", None)
        data.get("ui", {}).pop("hud_w", None)             # размер виджета — под экран этого компьютера
        data.get("ui", {}).pop("hud_h", None)
        SETTINGS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, ValueError):
        pass
    log.info("Перенёс настройки и модели из Cortex")
    return True


def ensure_token() -> str:
    """Секрет для локального WebSocket (CONFIG_DIR/token, права 600; создаётся один раз): без него чужой сайт
    в браузере мог бы подключиться к 127.0.0.1 и поменять настройки."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if TOKEN_PATH.exists():
        t = TOKEN_PATH.read_text().strip()
        if t:
            return t
    t = secrets.token_urlsafe(24)
    TOKEN_PATH.write_text(t)
    os.chmod(TOKEN_PATH, 0o600)
    return t
