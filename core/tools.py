"""«Руки» ассистента: реестр действий модели TOOLS и Toolbox. Сами действия (обработчики t_*) — в модулях по смыслу:
tools_base (окружение рабочего стола, ToolError), tools_web (интернет, погода, время, калькулятор), tools_pc (компьютер),
tools_media (музыка, видео, ТВ), tools_mail (почта, Telegram, рассылка), tools_remind (напоминания и Reminders),
tools_notes (заметки, память, страницы), tools_money, tools_people («Близкие», команда, клиенты), tools_docs (документы,
OCR), tools_sites («Сайты», плагины), tools_tasks (фоновые задачи). Прежние имена доступны как tools.<имя>.
TOOLS[имя] = (описание для модели, JSON-схема, риск, обработчик(args, ctx), название в студии). Риск "safe" — сразу,
"confirm" — сначала «Выполнить?» голосом и кнопками в виджете; в студии любой инструмент можно выключить или потребовать
подтверждение (настройки tools.enabled / tools.confirm). Команды и удаление дополнительно проверяет guard.py.
ctx обработчика — настройки, напоминания, навыки и Toolbox.hooks (объекты ядра, кладёт engine.py).
Описания и тексты результатов — подсказки модели: их правка меняет её поведение. Действия на рабочем столе записаны
командами Linux (xdg-open, gio, gdbus); на Windows их переводят launch() и winsys.py, на Mac — launch() и macsys.py.
"""

import json
import re
import shlex
import subprocess  # noqa: F401 — проверки подменяют tools.subprocess.Popen и tools.httpx.get (это сами модули)
import time
from pathlib import Path

import httpx  # noqa: F401

import modules
from settings import MAC, WIN

# действия модели разложены по модулям (чистое ядро, 1.0.8 — docs/CORE_PLAN.md); здесь — реестр TOOLS и Toolbox,
# а все прежние имена по-прежнему доступны как tools.<имя>
from tools_base import (  # noqa: F401,E402 — прежние имена tools.* на месте
    browser_cmd, _BROWSER_NEW_WINDOW, desktop_env, DRY, EXAM_LAUNCH, launch, log, RADIO, ToolError, UA)
from tools_web import (  # noqa: F401,E402 — прежние имена tools.* на месте
    calc_eval, CITY_TZ, city_tz, home_city, html_to_text, PAGE_EMPTY, page_excerpt, page_links, PAGE_MAX, parse_ddg,
    search_text, searx_results, _STOP, t_calc, t_open_url, t_read_webpage, t_route, t_show_images, t_weather,
    t_web_search, t_world_time, _terms, WMO, world_time)
from tools_pc import (  # noqa: F401,E402 — прежние имена tools.* на месте
    APP_ALIASES, ASKPASS, askpass_path, _camera_mic_lock, _del_paths, desktop_apps, desktop_notify, _EXAM_PNG,
    find_app, human_error, _known_dir, _LAST_SAVED, _NOT_PC, NOW_PLAYING, OPEN_ALIASES, PASS_IN_CMD, pictures_dir,
    SUDO_AT, t_app_update, t_delete_files, t_print_file, t_look_camera, t_look_screen, t_open_app, t_open_path, t_power,
    t_run_command, t_save_screenshot, t_server_run, t_smart_home, t_system, t_volume, t_widget, _TR)
from tools_media import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _catt, media_players, media_playing, _mpris_players, _mpris_status, MUSIC_APPS, t_media, t_play_music,
    t_play_radio, t_play_youtube, t_tv, t_yandex_music, _tv_device, yandex_music_installed)
from tools_mail import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _mail, mail_table_make, _mailing, _post_target, t_channel_post, t_mail_table, t_mailing, t_mailing_status,
    t_manage_email, t_read_email, t_read_emails, t_send_email, t_send_telegram)
from tools_photo import t_photo  # noqa: E402 — «Фото» (1.1.48)
from tools_remind import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _fix_days, _items_arg, job_short, MARK_ASK_RX, MARK_DONE_RX, Reminders, REPEAT_WORDS, t_cancel_reminder,
    t_change_reminder, t_dela, t_done_report, t_list_reminders, t_mark_done, t_reminder, t_schedule_job, _WEEKDAYS_RX,
    _WEEKENDS_RX, _when)
from tools_notes import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _chat_hits, _latest_notes, md_html, _memory_hits, NOTES_GENERIC, PAGE_CSS, page_html, t_app_help,
    t_calendar_list, t_council, t_debate, t_find_notes, t_make_podcast, t_month_summary, t_remember, t_save_link,
    t_save_note, t_show_page, t_suggest_idea, t_update_note, t_watch, t_write_diary, t_writing_today, _ws, _ws_call, t_notes)
from tools_money import (  # noqa: F401,E402 — прежние имена tools.* на месте
    is_plan, _money_line, PLAN_RX, SPENT_RX, t_money_add, t_money_find, t_money_fix, t_money_report, t_money)
from tools_people import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _clients, t_client_crm, t_client_deal, t_client_deals, t_client_info, t_client_list, t_client_next,
    t_client_note, t_close_call, t_close_read, t_close_send, t_deal_remind, t_team_assign, t_team_message,
    t_team_status, _team)
from tools_docs import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _doc_path, OCR_DIRS, OCR_EXTS, _ocr_path, _ocr_say, _ocr_vision, t_archive_open, t_ask_knowledge, t_create_skill,
    t_doc_find, t_doc_replace, t_files_list, t_insight_ask, t_lab_run, t_lab_write, t_ocr, t_read_file, t_search_documents,
    t_transcribe, t_transcripts)
from tools_sites import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _eyes, _maker, _maker_by, _plugin_done, _site_open, _sites, t_plugin_change, t_plugin_create, t_plugin_enable,
    t_site_article, t_site_create, t_site_edit, t_site_publish, t_site_review, t_site_show)
from tools_tasks import (  # noqa: F401,E402 — прежние имена tools.* на месте
    _net_note, _start_ask, t_call_persona, t_remove_task, t_resume_task, t_start_task, t_stop_task, t_task_status,
    t_tell_task, _tm, _wants_net)


# ---------- окружение рабочего стола ----------


# ---------- инструменты ----------


# ---------- напоминания ----------


# ---------- папка ассистента ----------


# ---------- «Сайты» (03.11, sites.py): сделать, переделать фразой, показать, опубликовать на dewiar.pro, оценить ----------


# ---------- телевизор (Chromecast / Google TV / Android TV) ----------


# ---------- фоновые задачи ----------


# ---------- реестр ----------

# На сервере (main.py --server) нет экрана, звука, камеры и окна — эти инструменты там выключены. Экзамен — тоже ядро
# --server, но открыть сайт или программу там можно «понарошку» (EXAM_LAUNCH: запуск записывается), а совет идёт без окна
EXAM_ON = {"open_url", "open_app", "open_path", "council", "make_podcast", "save_screenshot"}
SERVER_OFF = {"council", "make_podcast", "open_url", "open_app", "open_path", "play_music", "play_radio", "play_youtube", "yandex_music", "media_control",
              "set_volume", "look_at_screen", "save_screenshot", "look_through_camera", "widget", "power", "print_file"}


def S(props, req=()):
    """JSON-схема параметров инструмента."""
    return {"type": "object", "properties": props, "required": list(req)}


# Лёгкий набор (1.0.70 — проба, 1.2.0 — у всех; пакет 24.11: описания действий — 8 846 ток. на ход в среднем): в каждом вопросе —
# частые действия; остальное ядро — группами «Мой день» и «Программа»: по словам вопроса, недавнему делу или просьбе модели
# (more_tools). Пользовались — группа остаётся 20 минут, а не 6 часов: набор за вечер не копится.
GS_ALWAYS = frozenset({"open_path", "system_status", "save_screenshot", "widget"})   # и эти — в ядре (стенд 18.12)
SHORT_CORE = frozenset({"set_reminder", "list_reminders", "cancel_reminder", "save_note", "find_notes", "remember", "web_search",
                        "read_webpage", "weather", "calc", "world_time", "open_url", "open_app"})
SHORT_GROUPS = {
    "day": ("Мой день: дела и отметки «сделано», календарь, дневник, итоги, дела по расписанию, правка заметок и напоминаний",
            re.compile(r"\bдел[аоу]?\b|дела\b|задач|календар|дневник|итог|расписан|кажд\w*\s+(день|утр|вечер|час|недел|понедел|втор|сред|четв|пятн|суб|воскр)"
                       r"|по\s+(будням|утрам|вечерам)|будн|отмет|выполн|сделал|измени|исправ|перенес|передвин|заметк|встреч|событи|план", re.I),
            ("schedule_job", "change_reminder", "update_note", "mark_done", "calendar_list", "write_diary", "done_report")),
    "app": ("Программа: громкость, обновление, справка о Dewiar и что ты умеешь, виджет",
            re.compile(r"громк|тише|громче|звук|обнов|верси|dewiar|девиар|настро|умеешь|умеет|виджет|справк|как\s+(тобой|тебя)\s+пользов", re.I),
            ("app_help", "app_update", "set_volume", "widget")),
}
# №1635 (31.12, «в поиск папок и файлов на компе она не умеет»): на «видишь папку ИП?», «там 2 файла docx» модель не видела «Файлов» вовсе — группы по
# словам не берутся с 1.2.0, а попросить группу догадывалась не всегда: придумывала список программ. Речь о папках и файлах — «Файлы» в ходе (одно
# действие) и ещё 20 минут разговора
FILES_RX = re.compile(r"(?<![а-яёa-z])(?:под|суб)?пап(?:к|оч)|каталог(?!изир)|директори|(?<![а-яё])файл|(?<![а-яё])документ(?!альн|аци|алк)|(?<![a-z])(?:docx?|xlsx?|pptx?|odt|pdf|folders?|files?|directory)(?![a-z])"
                      r"|(?<![а-яё])(?:пдф|ворд|эксел|архив)|рабоч\w+ стол|(?:на|с) диск[еау]?(?![а-яё])|флешк|распечата|чёрточк|черточк|подч[её]ркивани|(?<![а-яё])загрузк(?:и|ах)(?![а-яё])"
                      r"|(?<![a-z])[a-z]:[\\/]|\\\\\w|~/|(?<![\w@/.])[\w-]+\.(?:txt|md|csv|json|log|ini|ya?ml|py|js|php|html?|zip|rar|7z|jpe?g|png|mp3|mp4)(?!\w)"
                      r"|(?:най(?:ди|ти)|поищи|где|есть ли|посмотри)[^.!?]{0,60}(?<![а-яё])на (?:компьютер|комп|ноутбук|ноут|пк)", re.I)
SHORT_OF = {n: g for g, (_t, _rx, names) in SHORT_GROUPS.items() for n in names}
SHORT_RECENT = 20 * 60
EXTRA_GROUPS = {}            # id -> название: «Мой день», «Программа» — для more_tools


# имя: (описание для модели, схема, риск, обработчик, название в студии)
def t_more_tools(args, ctx):
    """Модель попросила действия, которых в этом вопросе не было (харнесс, шаг 1): сами действия добавит разговор
    (engine_answer — следующий шаг уже с ними); здесь — ответ, что добавлено."""
    ids = [str(x) for x in (args.get("packs") or []) if str(x)]
    known = {g["id"]: g["title"] for g in modules.groups()}
    known["core"] = "главные действия"           # «Чистый разговор» (talk_lean): из беседы — к делу
    known.update(EXTRA_GROUPS)                  # «Мой день», «Программа»
    if "bills" in ids and "money" in known and "money" not in ids:
        args["packs"] = ids = ids + ["money"]      # №1617: «на что ушло денег» — модель взяла «Платежи», а траты — в «Деньгах»
    got = [known[i] for i in ids if i in known]
    if not got:
        raise ToolError("таких групп нет — смотри список в описании more_tools")
    return "Добавлены действия: " + ", ".join(got) + ". Вызывай нужное из них."


TOOLS = {
    "route": ("Маршрут на карте: «как дойти до…», «проложи маршрут», «построй пешком дворами», геоточка или ссылка на карту. "
              "to — куда: адрес с городом, место или координаты, ссылка на карту; from — откуда (пусто — от того места, где "
              "пользователь сейчас); mode — walk (пешком, по умолчанию) | transit | car | bike; app — yandex (по умолчанию) | google. "
              "Карта сама строит кратчайший путь (пешком — и дворами); не выдумывай улицы и время.",
              S({"to": {"type": "string"}, "from": {"type": "string"}, "mode": {"type": "string", "enum": ["walk", "transit", "car", "bike"]},
                 "app": {"type": "string", "enum": ["yandex", "google"]}}, ["to"]), "safe", t_route, "Карта: маршрут"),
    "open_url": ("Открыть сайт в браузере по умолчанию.", S({"url": {"type": "string", "description": "адрес сайта"}}, ["url"]), "safe", t_open_url, "Браузер: открыть сайт"),
    "web_search": ("Найти в интернете свежую информацию (новости, курсы, факты; погода — инструментом weather). Возвращает список результатов со ссылками.", S({"query": {"type": "string"}}, ["query"]), "safe", t_web_search, "Поиск в интернете"),
    "app_update": ("Обновления Dewiar на этом компьютере: «проверь обновления», «есть новая версия?» — проверить; «обнови», "
                   "«обновись», «поставь обновление» — install=true: скачанная новая версия ставится сразу (программа "
                   "перезапустится сама).", S({"install": {"type": "boolean"}}, []), "safe", t_app_update, "Обновления Dewiar"),
    "weather": ("Погода сейчас и на ближайшие дни по городу (настоящий прогноз; погоду не ищи в интернете — бери отсюда). "
                "city — город (не назван — из памяти о пользователе: «живу в …», «город …»; нет там — спроси; не угадывай и "
                "не подставляй другой город), days — на сколько дней (1–7).",
                S({"city": {"type": "string"}, "days": {"type": "number"}}, ["city"]), "safe", t_weather, "Погода"),
    "read_webpage": ("Прочитать текст веб-страницы по адресу (например, из результатов поиска). Длинная страница — начало и "
                     "места со словами find (или вопроса).", S({"url": {"type": "string"}, "find": {"type": "string", "description":
                     "что ищешь на странице, если она длинная: «Доллар США», «15 октября»"}}, ["url"]), "safe", t_read_webpage, "Чтение веб-страниц"),
    "open_app": ("Запустить установленную программу по названию (Firefox, Терминал, Telegram, Калькулятор…).", S({"name": {"type": "string"}}, ["name"]), "safe", t_open_app, "Запуск программ"),
    "print_file": ("Распечатать файл на принтере компьютера (принтер по умолчанию, без настроек): вложение (путь из «Вложения» — "
                   "«Входящие/…»), файл из папки ассистента или путь; path пусто — последнее вложение. Только когда человек просит "
                   "распечатать. Говори «распечатала» только по результату.", S({"path": {"type": "string"}, "copies": {"type": "number",
                   "description": "сколько копий, по умолчанию 1"}}), "safe", t_print_file, "Печать на принтере"),
    "open_path": ("Открыть файл или папку в программе системы (можно «загрузки», «документы», «рабочий стол», путь; прикреплённый в чат "
                  "файл — его имя или «этот документ»). Просят открыть — открой, а не пересказывай.", S({"path": {"type": "string"}}, ["path"]), "safe", t_open_path, "Открытие файлов и папок"),
    "play_music": ("Включить музыку: открывает поиск в YouTube Music.", S({"query": {"type": "string", "description": "исполнитель, песня или настроение"}}), "safe", t_play_music, "Музыка в YouTube Music"),
    "play_radio": ("см. data/skills.json",
                   S({"query": {"type": "string"}, "url": {"type": "string", "description": "прямая ссылка на поток, если человек её дал (http…)"}}),
                   "safe", t_play_radio, "Радио"),
    "play_youtube": ("Найти и показать ролик на YouTube (откроется в браузере и сразу заиграет): клип, видео, лекция, "
                     "обзор. query — что искать.", S({"query": {"type": "string"}}, ["query"]), "safe", t_play_youtube,
                     "Ролик YouTube"),
    "yandex_music": ("Яндекс Музыка: открыть поиск (жанр, настроение, исполнитель, песня) в приложении Яндекс Музыки, если оно "
                     "установлено, иначе на сайте. Когда просят музыку в Яндекс Музыке или пользователь только что открыл её. "
                     "Запустить/остановить воспроизведение потом — media_control.",
                     S({"query": {"type": "string"}}), "safe", t_yandex_music, "Яндекс Музыка"),
    "media_control": ("см. data/skills.json", S({"action": {"type": "string", "enum": ["play", "pause", "play_pause", "next", "previous", "stop"]}}, ["action"]), "safe", t_media, "Управление плеером"),
    "set_volume": ("см. data/skills.json", S({"percent": {"type": "integer"}, "change": {"type": "integer"}, "mute": {"type": "boolean"}}), "safe", t_volume, "Громкость"),
    "system_status": ("Состояние компьютера: батарея, память, диск, нагрузка и какие программы занимают больше всего памяти. "
                      "Компьютер тормозит или программа зависла — посмотри здесь, назови виновника и предложи закрыть его "
                      "(run_command, pkill по имени программы — только после согласия человека).", S({}), "safe", t_system, "Состояние компьютера"),
    "set_reminder": ("см. data/skills.json",
                     S({"text": {"type": "string"}, "when": {"type": "string"}, "in_minutes": {"type": "number"},
                        "at": {"type": "string"}, "repeat": {"type": "string", "enum": list(REPEAT_WORDS)}}, ["text"]),
                     "safe", t_reminder, "Напоминания и таймеры"),
    "schedule_job": ("Дело по расписанию, которое делаешь ТЫ сам: проверить почту и сообщить о важном, прислать курс или "
                     "новости, собрать сводку, следить за чем-то. В срок ты выполняешь его с инструментами и сообщаешь итог — "
                     "человеку ничего делать не нужно. Просят регулярно «проверяй / присылай / сообщай / следи» — только это, "
                     "не set_reminder. task — что сделать, своими словами (как поручение тебе); when — повтор обычными словами: "
                     "«каждый день в 9», «по будням с 9 до 18 каждый час», «каждые 2 часа»; «периодически» без интервала — "
                     "«каждый час». deliver — куда сообщать итог: voice (голосом, по умолчанию), telegram, max. only_new=true — человек "
                     "просил говорить, только если появилось новое («только если новое», «если новых писем нет — молчи»): тогда без "
                     "новых писем программа промолчит сама (у проверки почты). Про уже заведённое дело — не новое дело, а его правка: "
                     "change_reminder или dela(op=move) с only_new.",
                     S({"task": {"type": "string"}, "when": {"type": "string"}, "deliver": {"type": "string", "enum": ["voice", "telegram", "max"]},
                        "only_new": {"type": "boolean"}},
                       ["task", "when"]),
                     "safe", t_schedule_job, "Дела по расписанию"),
    "world_time": ("Который час сейчас в другом городе или стране (по часовому поясу). Время в других городах не считай в уме "
                   "и калькулятором — только этим. city — город.", S({"city": {"type": "string"}}, ["city"]), "safe", t_world_time,
                   "Время в городе"),
    "list_reminders": ("см. data/skills.json", S({}), "safe", t_list_reminders, "Напоминания: список"),
    # «Дела» одним действием (CORE2, шаг 3) — видит только эксперт дел при llm.dela (engine_answer); в общий список не идёт
    "dela": ("см. data/skills.json",
             S({"op": {"type": "string", "enum": ["add", "move", "cancel", "done", "list"]}, "text": {"type": "string"},
                "when": {"type": "string"}, "find": {"type": "string"}, "new_text": {"type": "string"},
                "items": {"type": "array", "items": {"type": "string"}}, "undo": {"type": "boolean"}, "only_new": {"type": "boolean"}}, ["op"]),
             "safe", t_dela, "Дела"),
    # «Музыка» одним действием (шаг 4 плана, 1.2.0) — вид для модели: исполняют узкие (domains.lower в ходе); в общий список
    # не идёт — его ставит ход вместо узких (domains.big_swap)
    "music": ("Музыка и звук — одним действием. op: radio — включить радио прямо здесь, в Dewiar (query — станция, жанр или "
              "настроение, пусто — на свой вкус; url — ссылка на поток, если её дали); song — песня или исполнитель в YouTube "
              "Music (query); video — ролик на YouTube (query); yandex — поиск в Яндекс Музыке (query); play, pause, next, "
              "previous — кнопки плеера, который уже открыт; stop — выключить радио Dewiar; volume — громкость (percent 0–150, "
              "или change +/-, или mute true/false). «Выключи радио», «хватит» — stop, а не radio; «включи радио» — radio: не "
              "открывай сайты и приложения. Не говори «включила» или «выключила», ничего не сделав.",
              S({"op": {"type": "string", "enum": ["radio", "song", "video", "yandex", "play", "pause", "next", "previous", "stop",
                                                   "volume"]},
                 "query": {"type": "string"}, "url": {"type": "string"}, "percent": {"type": "integer"},
                 "change": {"type": "integer"}, "mute": {"type": "boolean"}}, ["op"]),
              "safe", lambda a, ctx: __import__("domains").music_bad_op(a), "Музыка"),
    # «Почта» одним действием (шаг 4) — вид для модели: исполняют узкие (domains.LOWER), отправка — с их подтверждением
    "mail": ("Почта пользователя — одним действием. op: list — последние письма (кто, тема, начало; unread_only — только "
             "непрочитанные, query — слово для поиска, box — один ящик, если назвали); read — одно письмо целиком (uid — номер из "
             "list; ссылки и кнопки письма — списком в конце, открыть — read_webpage); send — отправить письмо (to — адреса через запятую, пусто — самому пользователю; subject; body — письмо "
             "целиком, вежливо, по-русски; attachments — пути файлов из папки ассистента; ответ на письмо — reply_to: номер из "
             "list или от кого оно, тогда кому, «Re:» и цитату подставлю сама); delete, spam — письмо в «Корзину» или «Спам», "
             "forward — переслать (uid — номер или от кого; to; note — пара слов сверху); table — таблица Excel по письмам "
             "(days, box, limit, title). Адрес по имени — из памяти о пользователе, нет его — спроси одной фразой. Номера письма "
             "нет — сначала list. Не пиши «читаю» — сразу list.",
             S({"op": {"type": "string", "enum": ["list", "read", "send", "delete", "spam", "forward", "table"]},
                "uid": {"type": "string"}, "query": {"type": "string"}, "unread_only": {"type": "boolean"}, "limit": {"type": "integer"},
                "box": {"type": "string"}, "to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"},
                "reply_to": {"type": "string"}, "attachments": {"type": "array", "items": {"type": "string"}},
                "from": {"type": "string"}, "note": {"type": "string"}, "days": {"type": "integer"}, "title": {"type": "string"}},
               ["op"]),
             "safe", lambda a, ctx: "Ошибка: op — что сделать: list, read, send, delete, spam, forward, table. Ничего не сделано.",
             "Почта"),
    # «Задачи» и «Файлы» одним действием (шаг 4, 1.1.76) — вид для модели: исполняют узкие (domains.LOWER) с их охранами
    "tasks": ("Большие задачи в фоне — одним действием. op: start — запустить задачу, когда нужно много шагов: исследование с "
              "отчётом, работа с кодом проекта, документ, презентация, разбор файлов, дело на несколько дней с ожиданием ответов; "
              "задача работает сама по плану и скажет, когда готово (goal — подробная цель: что сделать, с какими данными и в "
              "каком виде итог; title — коротко; project — папка проекта с кодом; folders — папки пользователя (полные пути), "
              "только если он сам их назвал; network — интернет для скриптов задачи, только если он сам просит; on — на каком "
              "своём компьютере, if_off — тот не на связи: wait или cloud, по ответу человека; confirmed — человек уже согласился "
              "на план и цену); status — как идут задачи и подкасты; stop — остановить (name — часть названия, пусто — текущую); "
              "resume — продолжить остановленную (или ждущую — прямо сейчас); tell — передать задаче сведения, уточнение, ответ на её "
              "вопрос, разрешение («по багажу ответили, номер такой-то», «бюджет до 500 евро»; name, text; folders — папки, "
              "которые дал человек); ждущая задача сразу проснётся; remove — удалить задачу совсем с её файлами, когда просят "
              "«удали задачу», «хватит напоминать про задачу» (name; если есть готовые файлы — сначала спроси). Большую задачу не делай в разговоре — start и "
              "коротко скажи, что взялась: человек может заниматься своими делами. Просят СДЕЛАТЬ результат-файл — презентацию, "
              "красивую страницу или дашборд (подборка, сравнение, отчёт), калькулятор или игру, таблицу, документ, расшифровку "
              "видео или аудио — тоже start: у задачи мастерская (файлы, Python, показ в студии) и навыки slides, html-app, "
              "html-viz, data-report, media-transcribe. Не говори «запустила» или «готово», не вызвав start: итог задачи придёт позже.",
              S({"op": {"type": "string", "enum": ["start", "status", "stop", "resume", "tell", "remove"]},
                 "goal": {"type": "string"}, "title": {"type": "string"}, "project": {"type": "string"},
                 "folders": {"type": "array", "items": {"type": "string"}}, "network": {"type": "boolean"},
                 "on": {"type": "string"}, "if_off": {"type": "string", "enum": ["", "wait", "cloud"]}, "confirmed": {"type": "boolean"},
                 "name": {"type": "string"}, "text": {"type": "string"}}, ["op"]),
              "safe", lambda a, ctx: "Ошибка: op — что сделать: start, status, stop, resume, tell, remove. Ничего не сделано.",
              "Задачи"),
    "files": ("Файлы и документы — одним действием. path — путь или имя файла (из «Вложения», «Входящих», папки ассистента, "
              "«Загрузок», «Документов», «Рабочего стола», подключённых папок). op: list — что в папке (path — путь или имя папки) или где "
              "лежит файл с таким именем (text); read — прочитать файл (сканы PDF и картинки распознаются сами); "
              "find — найти текст в документе Word, Excel, PowerPoint, OpenOffice (text; whole_word) — перед заменой, если не "
              "уверен в написании; replace — заменить в таком документе фамилии, даты, суммы точечно, оформление не меняется, "
              "оригинал остаётся, результат — рядом «(исправлено)» (replacements — [{find, replace}], каждый падеж — своей парой; "
              "save_as — новый файл по образцу); документ НЕ переписывай заново; перестроить разделы — задача (tasks op start); "
              "unzip — открыть архив .zip и узнать, что внутри; ocr — распознать текст на картинке или в скане PDF (pages — "
              "«1-3»; install — поставить распознавание, если просят); read длинного — кусками: part 2, 3… — продолжение; print — распечатать на принтере (copies; path пусто — "
              "последнее вложение), только когда просят; delete — удалить файлы или папки в корзину (paths — полные пути; "
              "человек подтвердит; системные и главные папки — Документы, Загрузки, Рабочий стол — удалить нельзя; удаляй только так, "
              "не командами терминала; «удали всё» — сначала уточни). Говори «распечатала», «удалила», «заменила» только по результату.",
              S({"op": {"type": "string", "enum": ["list", "read", "find", "replace", "unzip", "ocr", "print", "delete"]},
                 "path": {"type": "string"}, "text": {"type": "string"}, "whole_word": {"type": "boolean"},
                 "replacements": {"type": "array", "items": {"type": "object", "properties": {"find": {"type": "string"},
                                                                                               "replace": {"type": "string"}}}},
                 "save_as": {"type": "string"}, "pages": {"type": "string"}, "install": {"type": "boolean"},
                 "copies": {"type": "number"}, "paths": {"type": "array", "items": {"type": "string"}}, "part": {"type": "integer"}}, ["op"]),
              "safe", lambda a, ctx: "Ошибка: op — что сделать: list, read, find, replace, unzip, ocr, print, delete. Ничего не сделано."
              + (" Копию отдельно делать не нужно: replace сам кладёт исправленный документ рядом, оригинал остаётся как был."
                 if str((a or {}).get("op") or "").lower() in ("copy", "edit", "write") else ""),
              "Файлы"),
    # «Близкие» одним действием (вычитание, 1.1.83) — вид для модели: исполняют узкие (domains.LOWER) с их охранами
    "close": ("см. data/skills.json",
              S({"op": {"type": "string", "enum": ["send", "read", "call"]}, "to": {"type": "string"}, "text": {"type": "string"},
                 "files": {"type": "array", "items": {"type": "string"}}, "remind_when": {"type": "string"},
                 "who": {"type": "string"}, "video": {"type": "boolean"}}, ["op"]),
              "safe", lambda a, ctx: "Ошибка: op — что сделать: send, read, call. Ничего не сделано.", "Близкие"),
    "photo": ("Нарисовать картинку или переделать фото генератором Dewiar (готовое — сразу на экране и в «Рисунках»). op: make — "
              "новая картинка: prompt — подробно ПО-АНГЛИЙСКИ (что, обстановка, свет, стиль, ракурс; без надписей), aspect — "
              "«1:1», «16:9», «9:16», «4:3», «3:4», count — 1–4. edit — переделать приложенные фото: files — пути из «Вложения» "
              "(первое — что правим, остальные — образцы: «платье со второго фото»); files пусто — правится последняя картинка, которую ты только что нарисовала («а платье — зелёным»), prompt — что изменить, по-английски "
              "(«replace the background with a sunny beach»). Обложка, шапка, баннер, превью — make с format: yt_banner (шапка "
              "YouTube 2560×1440), yt_thumb (обложка видео, пост VK/Telegram 1280×720), ig_square (пост Instagram 1:1), ig_post (пост Instagram 4:5), story (сторис, Reels, "
              "TikTok, Shorts), avatar, vk_cover, fb_cover; prompt — только фон, text — надпись дословно (название канала), sub — подпись: буквы кладёт "
              "программа ровно в видимую зону. Найти готовые картинки в интернете — не это, а show_images.",
              S({"op": {"type": "string", "enum": ["make", "edit"]}, "prompt": {"type": "string"}, "title": {"type": "string"},
                 "format": {"type": "string", "enum": ["yt_banner", "yt_thumb", "ig_square", "ig_post", "story", "avatar", "vk_cover", "fb_cover"]},
                 "text": {"type": "string"}, "sub": {"type": "string"},
                 "aspect": {"type": "string", "enum": ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"]},
                 "count": {"type": "integer"}, "files": {"type": "array", "items": {"type": "string"}}, "mask": {"type": "string"}},
                ["op", "prompt"]),
              "safe", t_photo, "Фото"),
    # харнесс, шаг 1 (15.11): описание собирается в Toolbox.specs — со списком отложенных групп этого вопроса
    "more_tools": ("Нужных действий нет среди доступных — попроси их: packs — id групп.", S({"packs": {"type": "array", "items": {"type": "string"}}},
                   ["packs"]), "safe", t_more_tools, "Ещё действия"),
    "change_reminder": ("Изменить напоминание: время, дни повтора или текст. id (из list_reminders) или text — какое; when — "
                        "новое время и повтор обычными словами: «по будням, кроме пятницы, в 17:50», «с понедельника по четверг "
                        "в 17:50», «каждый день в 8»; new_text — новый текст. В один день недели нужно другое время (по пятницам "
                        "раньше) — change_reminder без этого дня («с понедельника по четверг в 17:50») и set_reminder на этот день "
                        "(«по пятницам в 16:40»). Дело по расписанию: человек просит молчать, если нового нет («не говори, если новых писем "
                        "нет») — only_new=true; просит сообщать каждый раз — only_new=false. В списке строка «напоминание: в срок только скажу текст», а человек хочет, чтобы ты сама делала это в срок (собирала сводку, проверяла, присылала) — это не правка: cancel_reminder и schedule_job с тем же поручением и повтором (№1423). Не говори «изменила», не вызвав инструмент.",
                        S({"id": {"type": "string"}, "text": {"type": "string"}, "when": {"type": "string"}, "new_text": {"type": "string"},
                           "only_new": {"type": "boolean"}}),
                        "safe", t_change_reminder, "Напоминания: изменить"),
    "calc": ("Посчитать точно: любые вычисления (проценты, суммы, скидки, деление, курсы) и даты. Считай ВСЕГДА этим "
             "инструментом, не в уме. Выражение как в Python: 2350 * 17 / 100, (1200 - 15%) * 3; даты в виде ГГГГ-ММ-ДД: "
             "days_until(\"2027-01-01\") — сколько дней осталось до даты, days_between(\"2026-10-01\", \"2026-12-31\"), "
             "weekday(\"2026-10-14\") — день недели, date_add(\"2026-10-10\", 30) — дата через 30 дней. Потом назови "
             "результат; просят объяснить — покажи сам расчёт с числами («2 350 × 17 / 100 = 399,5»), а не «посчитал калькулятором».",
             S({"expression": {"type": "string", "description": "выражение"}}, ["expression"]), "safe", t_calc, "Калькулятор"),
    "cancel_reminder": ("см. data/skills.json", S({"id": {"type": "string"}}, ["id"]), "safe", t_cancel_reminder, "Напоминания: отмена"),
    "mark_done": ("см. data/skills.json",
                  S({"items": {"type": "array", "items": {"type": "string"}}, "undo": {"type": "boolean"}}, ["items"]), "safe", t_mark_done, "Дела: сделано"),
    "done_report": ("Что пользователь сделал: days — за сколько дней (1 — сегодня, 7 — неделя). Для «что я сегодня "
                    "сделал», «сколько дел за неделю», «какие у меня достижения».", S({"days": {"type": "number"}}), "safe", t_done_report, "Дела: итог"),
    "show_images": ("Показать пользователю картинки к тому, о чём рассказываешь (руны и орнаменты, животные и растения, "
                    "картины, здания, места, устройство вещей) — они появятся на экране рядом с ответом. Вызывай, когда "
                    "рассказ о том, что лучше увидеть, или просят «покажи». Ищет как поисковик картинок. query — 2–5 ключевых слов "
                    "(«руническая вязь камень», «Urnes style runestone»); count — сколько (1–6, обычно 3–4); caption — подпись. "
                    "Показала — говори о них как о показанных; не говори «вот изображение», не вызвав инструмент.",
                    S({"query": {"type": "string"}, "count": {"type": "integer"}, "caption": {"type": "string"}}, ["query"]),
                    "safe", t_show_images, "Картинки к рассказу"),
    "look_at_screen": ("Посмотреть на экран пользователя (снимок придёт картинкой; нужна модель со зрением). Когда спрашивают, что на "
                       "экране, просят посмотреть на ошибку, окно, текст, график.", S({"question": {"type": "string"}}),
                       "safe", t_look_screen, "Смотрю на экран"),
    "send_email": ("Отправить письмо со своей почты пользователя. Кому (to) — адреса через запятую; пусто — самому "
                   "пользователю («пришли мне на почту»). Тема, текст письма целиком и вложения — пути файлов из папки "
                   "ассистента (заметки, отчёты задач, «Входящие»). Пиши письмо полностью, вежливо, по-русски. «Отправь карточку "
                   "организации / реквизиты Ивану» — найди заметку с реквизитами (find_notes: «реквизиты», «карточка») и приложи "
                   "её файл; адрес по имени — из памяти о пользователе, а если его там нет — спроси одной фразой. "
                   "ОТВЕТ НА ПИСЬМО («ответь Ивану», «ответь на последнее письмо»): reply_to — номер письма из read_emails "
                   "(или от кого оно: «Иван») и body — текст ответа; кому, тему «Re:» и цитату подставлю сама. Не пиши «читаю» — "
                   "сразу read_emails (если номера нет), затем send_email с reply_to.",
                   S({"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"},
                      "reply_to": {"type": "string", "description": "ответ на письмо: номер из read_emails или от кого оно"},
                      "attachments": {"type": "array", "items": {"type": "string"}},
                      "from": {"type": "string", "description": "с какого ящика (адрес), если подключено несколько и назван; иначе — главный"}}, ["body"]),
                   "confirm", t_send_email, "Отправить письмо"),
    "mailing": ("Рассылка писем многим со своей почты пользователя: КАЖДОМУ своё письмо (адресов друг друга не видят) — "
                "«разошли всем клиентам…», «напиши всем сотрудникам письмо…», «отправь этим 20 адресам…». recipients: clients — "
                "«Клиенты» (у кого есть почта; tag — только с этой меткой), team — сотрудники, list — свой список в list (строки "
                "«Имя адрес»). В теме и тексте {имя} — обращение по имени: «Здравствуйте, {имя}!». kind: work — деловое письмо "
                "(сотрудникам, клиентам по делу), ads — реклама и новости (только тем, кто согласился; строка «отписаться» "
                "добавится сама). Одному-трём адресатам — send_email, не рассылка. Пиши письмо полностью, вежливо.",
                S({"subject": {"type": "string"}, "body": {"type": "string"}, "recipients": {"type": "string", "enum": ["clients", "team", "list"]},
                   "list": {"type": "string"}, "tag": {"type": "string"}, "kind": {"type": "string", "enum": ["work", "ads"]}},
                  ["subject", "body", "recipients"]),
                "confirm", t_mailing, "Рассылка писем"),
    "mailing_status": ("Как идёт рассылка писем: сколько ушло, ошибки, ждёт ли следующего дня.", S({}), "safe", t_mailing_status,
                       "Как идёт рассылка"),
    "send_telegram": ("Прислать пользователю в мессенджер (Telegram или MAX — куда подключён) сообщение (text) и/или файлы "
                      "из папки ассистента (files — пути: заметки, отчёты задач, «Входящие», снимки). «Пришли мне в "
                      "телеграм…», «скинь в макс…», «скинь на телефон…». to — telegram или max, если назван мессенджер.",
                      S({"text": {"type": "string"}, "files": {"type": "array", "items": {"type": "string"}},
                         "to": {"type": "string", "enum": ["telegram", "max"]}}),
                      "safe", t_send_telegram, "Прислать в Telegram или MAX"),
    "read_emails": ("Посмотреть почту пользователя: последние письма (кто, тема, начало). unread_only — только "
                    "непрочитанные, query — слово для поиска (отправитель, тема, текст). Письма не помечаются прочитанными. "
                    "Ящиков несколько — смотрит все сразу; box — адрес одного ящика, если пользователь его назвал.",
                    S({"limit": {"type": "integer"}, "unread_only": {"type": "boolean"}, "query": {"type": "string"},
                       "box": {"type": "string"}}),
                    "safe", t_read_emails, "Проверить почту"),
    "mail_table": ("Таблица Excel (.xlsx) по почте пользователя — все письма ящика: дата, отправитель, адрес, тема, есть ли "
                   "вложение, прочитано, и лист «По отправителям» (сколько писем с какого адреса). Когда просят выгрузить, "
                   "сделать таблицу, Excel, отчёт или статистику по письмам. days — только за последние N дней; box — один "
                   "ящик; limit — сколько писем (по умолчанию 1000). Файл ложится в «Загрузки».",
                   S({"days": {"type": "integer"}, "box": {"type": "string"}, "limit": {"type": "integer"}, "title": {"type": "string"}}),
                   "safe", t_mail_table, "Почта: таблица Excel"),
    "read_email": ("Прочитать одно письмо целиком по номеру из read_emails. Ссылки письма (и кнопки вроде «Посмотреть вакансию») — списком в конце: открыть — read_webpage.", S({"uid": {"type": "string"}}, ["uid"]),
                   "safe", t_read_email, "Прочитать письмо"),
    "manage_email": ("Письмо из почты пользователя: удалить (action=delete — в «Корзину» почты), в спам (spam — в её «Спам») или "
                     "переслать (forward: to — адрес; note — пара слов сверху, если просили). uid — номер письма из read_emails "
                     "или от кого оно («Андрей», «счёт»). «Удали это письмо», «отправь в спам», «перешли Андрею». Адрес по "
                     "имени — из памяти о пользователе; нет его — спроси одной фразой. Номера нет — сначала read_emails.",
                     S({"action": {"type": "string", "enum": ["delete", "spam", "forward"]}, "uid": {"type": "string"},
                        "to": {"type": "string"}, "note": {"type": "string"}}, ["action", "uid"]),
                     "confirm", t_manage_email, "Почта: удалить, в спам, переслать"),
    "search_documents": ("Найти в документах пользователя на этом компьютере (папка «Знания» и его папки, выбранные для "
                         "поиска: инструкции, договоры, регламенты, книги, конспекты, рабочие файлы). Вызывай, когда вопрос "
                         "про его документы или файлы, «что написано в…», «найди в моих документах», и когда в папках твоей базы знаний "
                         "не нашлось нужного — поищи другими словами (ищет и в них). "
                         "Запрос — ключевые слова по-русски, без лишних слов. Одна книга или файл — file (имя или часть): "
                         "с query — поиск в нём; без query — оглавление, с from — читать подряд с этого отрывка.",
                         S({"query": {"type": "string"}, "file": {"type": "string"}, "from": {"type": "integer"}}, []),
                         "safe", t_search_documents, "Мои документы"),
    "ask_knowledge": ("Спросить Знания пользователя на сайте Dewiar — его загруженные документы, регламенты, базы "
                      "знаний компании. Вызывай, когда вопрос про его документы, работу, компанию или «что у меня в "
                      "Знаниях». Вопрос пиши полностью, без «это» и «там». Ответ приходит с источниками — назови их.",
                      S({"question": {"type": "string"}, "base": {"type": "string", "description": "необязательно: название "
                         "папки или раздела публичной библиотеки, если пользователь его назвал («в Библии», «в истории РФ»)"}},
                        ["question"]), "safe", t_ask_knowledge, "Знания с сайта"),
    "save_screenshot": ("Сделать снимок экрана и сохранить его файлом в «Изображения/Снимки экрана». Вызывай, когда "
                        "просят «сделай скриншот», «сфотографируй экран», «сохрани экран». Смотреть на снимок не нужно.",
                        S({}, []), "safe", t_save_screenshot, "Скриншот"),
    "look_through_camera": ("Сделать кадр с веб-камеры (придёт картинкой). Когда просят посмотреть на что-то в руках "
                            "или в комнате.", S({"question": {"type": "string"}}), "confirm", t_look_camera, "Камера"),
    "create_skill": ("Создать или ИЗМЕНИТЬ навык (инструкцию для особой задачи), когда пользователь просит «создай навык», "
                     "«обнови навык», научиться чему-то или запомнить порядок действий. name — латиницей через дефис (тот же "
                     "name — правка прежнего); description — когда применять; instructions — пошаговые инструкции для тебя "
                     "самого. Навык — только инструкция: дело по расписанию ставится отдельно (set_reminder с повтором). "
                     "Не говори «создала/обновила навык», пока это действие не выполнено.",
                     S({"name": {"type": "string"}, "description": {"type": "string"}, "instructions": {"type": "string"}},
                       ["name", "description", "instructions"]), "confirm", t_create_skill, "Создание навыка"),
    "watch": ("«Дозор»: присмотреть и сказать, когда готово — «скажи, когда Claude ответит», «присмотри за экраном, пока "
              "идёт экспорт», «скажи, когда в Загрузках появится файл», «скажи, когда на странице появится „Одобрено“». "
              "action: add (по умолчанию) | list (что сейчас под присмотром) | stop (id или пусто — все). kind: screen — "
              "экран (what — что должно появиться, своими словами, конкретно), file — папка (folder: «Загрузки» или путь; "
              "pattern: «*.mp4»), page — страница (url; what — слово, которое должно появиться, или пусто — любое изменение). "
              "every_minutes — как часто смотреть (экран — по умолчанию 5), hours — сколько ждать (по умолчанию 3).",
              S({"action": {"type": "string", "enum": ["add", "list", "stop"]}, "kind": {"type": "string", "enum": ["screen", "file", "page"]},
                 "what": {"type": "string"}, "every_minutes": {"type": "number"}, "hours": {"type": "number"},
                 "folder": {"type": "string"}, "pattern": {"type": "string"}, "url": {"type": "string"}, "id": {"type": "string"}}, []),
              "safe", t_watch, "Дозор"),
    "debate": ("Спор моделей: две разные модели ИИ отвечают на трудный вопрос и возражают друг другу, потом ты подводишь итог — "
               "когда просят «пусть модели поспорят», «устрой спор моделей», «что скажут разные ИИ о …». question — вопрос целиком.",
               S({"question": {"type": "string"}}, ["question"]), "safe", t_debate, "Спор моделей"),
    "council": ("«Совет ИИ»: персонажи (у каждого свой характер и своя модель) вместе обсуждают вопрос, спорят и подводят итог — "
                "когда просят «собери совет», «посоветуйся с командой», «что скажет совет ИИ о …», «обсудите вместе». "
                "Обсуждение идёт в студии (откроется само) минуту-две; итог прозвучит сам, когда совет закончит — сейчас скажи одной "
                "фразой, что совет собран, и не отвечай на вопрос сам. question — вопрос целиком.",
                S({"question": {"type": "string"}}, ["question"]), "safe", t_council, "Совет ИИ"),
    "make_podcast": ("Сделать подкаст: двое ведущих (персонажи, их голосами) живо обсуждают материал — файл (PDF, Word, книга EPUB/FB2, "
                     "текст), ссылку на страницу или видео YouTube, несколько файлов или просто тему словами; получится MP3 и текст "
                     "выпуска в студии «Подкасты». Когда просят «сделай подкаст по этому файлу / по ссылке / про …», «озвучь как "
                     "подкаст», «обсудите вдвоём вслух». files — пути файлов (вложение из сообщения — его путь «Входящие/…»), "
                     "url — ссылка, topic — тема или пожелание словами; minutes — 5, 10 (по умолчанию) или 20; style — simple "
                     "(простыми словами, по умолчанию) | deep (глубоко) | debate (спор двух мнений). Готовится несколько минут в фоне — "
                     "скажи одной фразой, что начала, и не пересказывай материал сам.",
                     S({"topic": {"type": "string"}, "url": {"type": "string"}, "files": {"type": "array", "items": {"type": "string"}},
                        "minutes": {"type": "number", "enum": [5, 10, 20]}, "style": {"type": "string", "enum": ["simple", "deep", "debate"]}}, []),
                     "safe", t_make_podcast, "Подкасты"),
    "writing_today": ("Сколько пользователь написал сегодня в своих текстах (рукопись, статьи, конспекты в папках «Документов»): "
                      "слова за день, цель, за неделю, дни подряд, в каких файлах. Когда спрашивают «сколько я написал сегодня», "
                      "«много ли я написал», «как идёт книга», «сколько слов в моей рукописи».", S({}, []), "safe", t_writing_today, "Пишу"),
    "month_summary": ("Итоги месяца пользователя («Мой месяц с Лирой»): сделанные дела, напоминания, траты по категориям, заметки, "
                      "дневник — когда спрашивают «как прошёл мой месяц», «итоги октября», «что я сделал за месяц». month — 2026-10, "
                      "prev — прошлый месяц, пусто — текущий.", S({"month": {"type": "string"}}, []), "safe", t_month_summary, "Мой месяц"),
    "suggest_idea": ("Предложить идею разработчику Dewiar («Идеи Лиры»): когда пользователь просит «предложи идею…» или согласился "
                     "предложить то, чего ты не умеешь. title — суть одной фразой («Будильник с плавным рассветом»), text — подробнее, "
                     "если человек объяснил. Похожая уже есть — голос уйдёт за неё. Без согласия пользователя не вызывай.",
                     S({"title": {"type": "string"}, "text": {"type": "string"}}, ["title"]), "safe", t_suggest_idea, "Идеи Лиры"),
    "show_page": ("Показать в браузере красиво оформленную страницу — когда просят «покажи в браузере», «оформи красиво», "
                  "«сделай страницу / подборку / таблицу»: рецепты, список, сравнение, отчёт. Сначала собери данные "
                  "(find_notes, read_file, web_search), потом одним вызовом передай html — разметку содержимого: <section> с "
                  "<h2>, списки, таблицы (оформление и заголовок добавятся сами) или полный документ. Сохранится в «Страницы» и "
                  "откроется. НЕ пиши HTML в ответе, НЕ пиши скрипты ради этого. Показать СВОЮ заметку или файл пользователя "
                  "(«выведи мою заметку про … в браузере») — передай file: путь из find_notes, без html: текст покажется "
                  "целиком, как есть.",
                  S({"title": {"type": "string"}, "html": {"type": "string"}, "file": {"type": "string"}}, []), "safe", t_show_page, "Страницы"),
    "save_link": ("Сохранить ссылку — видео, статью, сайт — в «Заметки» (там она карточкой с обложкой, с меткой «интересное»): "
                  "когда просят «сохрани это видео / ссылку / статью», «отложи почитать», «запомни этот ролик». url — адрес "
                  "целиком; summary — короткий пересказ своими словами, если просили пересказать (сначала прочитай страницу "
                  "read_webpage); tags — свои метки (необязательно); title — если пользователь назвал сам.",
                  S({"url": {"type": "string"}, "summary": {"type": "string"}, "title": {"type": "string"},
                     "tags": {"type": "array", "items": {"type": "string"}}}, ["url"]), "safe", t_save_link, "Заметки"),
    "save_note": ("см. data/skills.json",
                  S({"title": {"type": "string"}, "text": {"type": "string"}, "folder": {"type": "string"},
                     "append": {"type": "boolean"}}, ["title", "text"]), "safe", t_save_note, "Заметки"),
    "notes": ("см. data/skills.json",
             S({"op": {"type": "string", "enum": ["new", "add", "edit", "find"]}, "title": {"type": "string"}, "text": {"type": "string"},
                 "old": {"type": "string"},
                 "folder": {"type": "string"}, "note": {"type": "string"}, "where": {"type": "string", "enum": ["end", "top"]},
                 "query": {"type": "string"}, "part": {"type": "integer"}}, ["op"]),
              "safe", t_notes, "Заметки"),
    "update_note": ("Дописать в СУЩЕСТВУЮЩУЮ заметку пользователя: «добавь итог в эту заметку», «сохрани краткое описание в ту же "
                    "заметку», «допиши в заметку про ремонт». note — путь из find_notes (Заметки/….md) или название заметки; "
                    "text — что дописать (Markdown); where — end (в конец, по умолчанию) или top (сразу под заголовком: "
                    "краткое содержание над текстом); old — прежний кусок, который заменить на text. Прежний текст не стирается. Ответ «Готово, сохранено» — значит "
                    "записано: так и скажи. Новую заметку — save_note.",
                    S({"note": {"type": "string"}, "text": {"type": "string"}, "old": {"type": "string"}, "where": {"type": "string", "enum": ["end", "top"]}},
                      ["note", "text"]), "safe", t_update_note, "Заметки"),
    "calendar_list": ("Календарь пользователя за период: встречи и события из его календарей (Google, Яндекс), "
                      "напоминания (и что уже прозвенело), заметки, дневник, задачи, деньги — по дням. Для «что у меня "
                      "завтра?», «какие встречи на неделе?», «что я сделал за неделю». from/to — ГГГГ-ММ-ДД "
                      "(пусто — последние 7 дней; про будущее — укажи даты вперёд).", S({"from": {"type": "string"}, "to": {"type": "string"}}), "safe",
                      t_calendar_list, "Календарь"),
    "money_add": ("см. data/skills.json",
                  S({"kind": {"type": "string", "enum": ["expense", "income"]}, "amount": {"type": "number"},
                     "currency": {"type": "string"}, "category": {"type": "string"}, "note": {"type": "string"},
                     "date": {"type": "string"}}, ["kind", "amount"]), "safe", t_money_add, "Деньги: записать"),
    "money": ("см. data/skills.json",
             S({"op": {"type": "string", "enum": ["add", "find", "report"]}, "kind": {"type": "string", "enum": ["expense", "income"]},
                 "amount": {"type": "number"}, "currency": {"type": "string"}, "category": {"type": "string"}, "note": {"type": "string"},
                 "date": {"type": "string"}, "from": {"type": "string"}, "to": {"type": "string"}, "text": {"type": "string"}}, ["op"]),
              "safe", t_money, "Деньги"),
    "money_find": ("см. data/skills.json",
                   S({"from": {"type": "string"}, "to": {"type": "string"}, "date": {"type": "string"}, "amount": {"type": "number"},
                      "text": {"type": "string"}, "currency": {"type": "string"}, "kind": {"type": "string", "enum": ["expense", "income"]}}),
                   "safe", t_money_find, "Деньги: найти запись"),
    "money_fix": ("см. data/skills.json",
                  S({"ids": {"type": "array", "items": {"type": "string"}}, "action": {"type": "string", "enum": ["delete", "update"]},
                     "amount": {"type": "number"}, "currency": {"type": "string"}, "category": {"type": "string"}, "note": {"type": "string"},
                     "date": {"type": "string"}, "kind": {"type": "string", "enum": ["expense", "income"]}}, ["ids", "action"]),
                  "confirm", t_money_fix, "Деньги: удалить или исправить"),
    "close_send": ("Написать человеку из «Близких» (переписка между помощниками Dewiar: дойдёт в его приложение, его помощник "
                   "скажет вслух). Только когда пользователь прямо просит написать, передать или сказать кому-то из близких. "
                   "to — имя как сказал пользователь («Андрею», «маме») или группа своих («в группу Семья» — письмо всем в ней); text — само сообщение от лица пользователя, как он сказал бы сам "
                   "(«Задержусь на полчаса»), без «передай»; files — пути файлов (необязательно). «Напомни всем в группе Семья в субботу "
                   "в 10 про дачу» — to: группа, text: о чём («Едем на дачу»), remind_when: когда («в субботу в 10») — напоминание встанет у всех.",
                   S({"to": {"type": "string"}, "text": {"type": "string"}, "files": {"type": "array", "items": {"type": "string"}},
                      "remind_when": {"type": "string"}}, ["to", "text"]),
                   "safe", t_close_send, "Близкие: написать"),
    "close_call": ("Позвонить человеку из «Близких» через Dewiar — откроется окно звонка (video true — видеозвонок). Только когда "
                   "пользователь прямо просит позвонить кому-то из близких.",
                   S({"to": {"type": "string"}, "video": {"type": "boolean"}}, ["to"]), "safe", t_close_call, "Близкие: позвонить"),
    "team_assign": ("Поручить задачу сотруднику (раздел «Поручения») — уйдёт ему в Telegram с кнопками «Беру», «Сделано», «Перенести». "
                    "Только когда пользователь прямо поручает что-то сотруднику («поручи Анне…», «пусть Иван подготовит…»). "
                    "who — имя как сказал пользователь; task — что сделать, коротко, повелительно или как дело («Подготовить договор "
                    "поставки»); due — срок словами как сказал («до четверга 15:00», «завтра к 12») или пусто; повторяющееся поручение — "
                    "срок с «каждый»/«по будням» как сказал («каждый понедельник к 18», «по будням к 10»); note — подробности.",
                    S({"who": {"type": "string"}, "task": {"type": "string"}, "due": {"type": "string"}, "note": {"type": "string"}},
                      ["who", "task"]), "safe", t_team_assign, "Поручения: поручить"),
    "team_message": ("Написать сотруднику из «Поручений» не по поручению — ответить на его сообщение или сказать что-то («напиши Анне, "
                     "что отчёт жду к обеду», «ответь Ивану: хорошо»). Дойдёт туда, где он получает поручения. who — имя, text — само "
                     "сообщение от лица пользователя.", S({"who": {"type": "string"}, "text": {"type": "string"}}, ["who", "text"]),
                     "safe", t_team_message, "Поручения: написать сотруднику"),
    "team_status": ("Что с поручениями сотрудникам: кто взял, кто сделал (с отчётом), что перенесено и почему, что просрочено. "
                    "who — имя или пусто — все.", S({"who": {"type": "string"}}), "safe", t_team_status, "Поручения: что с ними"),
    "client_note": ("«Клиенты» (личная CRM): записать в карточку клиента, о чём договорились, что хочет, звонок, сделку. "
                    "«Запиши: Иванов из „Ромашки“ хочет 200 коробок до пятницы», «клиент Петров звонил, просит скидку». Нет такого "
                    "клиента — карточка заведётся сама. who — имя клиента как сказал (или название компании); company — компания в "
                    "именительном падеже («Ромашка»), если названа; text — суть, коротко, своими словами в прошедшем или настоящем "
                    "(«Хочет 200 коробок до пятницы»); kind — note|call|deal; phone, email — если продиктовали.",
                    S({"who": {"type": "string"}, "company": {"type": "string"}, "text": {"type": "string"},
                       "kind": {"type": "string", "enum": ["note", "call", "deal"]}, "phone": {"type": "string"}, "email": {"type": "string"}},
                      ["who", "text"]), "safe", t_client_note, "Клиенты: записать"),
    "client_info": ("«Клиенты»: карточка клиента — контакты, о чём договаривались (последние записи), следующий шаг. «Что у нас с "
                    "Ивановым?», «напомни, о чём договорились с „Ромашкой“». who — имя или компания.",
                    S({"who": {"type": "string"}}, ["who"]), "safe", t_client_info, "Клиенты: карточка"),
    "client_crm": ("«Клиенты»: передать клиента в CRM пользователя (Битрикс24 или свой вебхук) — «передай Иванова в Битрикс», "
                   "«заведи лид на „Ромашку“», «отправь в CRM, о чём договорились с Петровым». Первый раз — новым лидом, дальше — "
                   "новые записи комментарием. who — имя или компания.",
                   S({"who": {"type": "string"}}, ["who"]), "safe", t_client_crm, "Клиенты: в CRM"),
    "channel_post": ("Опубликовать пост от имени бота персонажа в Telegram-канале или группе, где он состоит: «опубликуй в канале…», "
                     "«запланируй пост на пятницу в 10», «сделай опрос в группе». text — пост целиком (напиши его сам, по делу, "
                     "без выдуманных отзывов, цифр и собеседников — только факты пользователя), when — когда словами (пусто — сейчас), "
                     "chat — название канала или группы, если назван; опрос — poll_question и 2–10 poll_options.",
                     S({"text": {"type": "string"}, "when": {"type": "string"}, "chat": {"type": "string"},
                        "poll_question": {"type": "string"}, "poll_options": {"type": "array", "items": {"type": "string"}}}),
                     "confirm", t_channel_post, "Пост в канал"),
    "client_next": ("«Клиенты»: следующий шаг с клиентом — что сделать и когда («перезвонить Иванову в четверг в 11», «отправить "
                    "«Ромашке» счёт завтра»); когда — словами, как сказал пользователь; будет напоминание в «Делах». done true — "
                    "следующий шаг сделан («я перезвонил Иванову»).",
                    S({"who": {"type": "string"}, "what": {"type": "string"}, "when": {"type": "string"}, "done": {"type": "boolean"}},
                      ["who"]), "safe", t_client_next, "Клиенты: следующий шаг"),
    "client_list": ("«Клиенты»: кто ждёт ответа (просроченные шаги), ближайшие шаги, клиенты без следующего шага. «Кому из клиентов "
                    "надо перезвонить?», «что по клиентам на этой неделе?». query — поиск по имени, компании или записям, или пусто.",
                    S({"query": {"type": "string"}}), "safe", t_client_list, "Клиенты: кто ждёт"),
    "client_deal": ("«Клиенты» → сделки: новая сделка или её этап. Этапы: lead — заявка, offer — предложение (КП, смета), invoice — "
                    "счёт выставлен (нам должны), paid — оплачено, lost — отказ. «Ромашке выставили счёт на 1200 за коробки, оплатить "
                    "до пятницы» → who «Ромашка», title «Коробки», amount 1200, stage invoice, due «до пятницы»; «Ромашка оплатила "
                    "счёт» → stage paid (оплата сама запишется в доходы); «Иванов отказался» → lost. Есть открытая сделка — двигает "
                    "её; new true — точно новая. title — коротко, что продаём; due — срок оплаты словами.",
                    S({"who": {"type": "string"}, "title": {"type": "string"}, "amount": {"type": "number"},
                       "stage": {"type": "string", "enum": ["lead", "offer", "invoice", "paid", "lost"]}, "due": {"type": "string"},
                       "new": {"type": "boolean"}}, ["who"]), "safe", t_client_deal, "Клиенты: сделка"),
    "deal_remind": ("Напомнить клиенту об оплате выставленного счёта — вежливое письмо с его почты пользователя («напомни Ромашке об "
                    "оплате», «напиши Иванову, что ждём оплату»). who — клиент, title — какая сделка (если счетов несколько).",
                    S({"who": {"type": "string"}, "title": {"type": "string"}}, ["who"]), "confirm", t_deal_remind, "Клиенты: напомнить об оплате"),
    "client_deals": ("«Клиенты» → сделки: «кто нам должен?» (what owed — выставленные неоплаченные счета, итог, просроченные), "
                     "«какие сделки зависли?» (stuck — без движения неделю, просроченная оплата), или все открытые (пусто).",
                     S({"what": {"type": "string", "enum": ["owed", "stuck", ""]}}), "safe", t_client_deals, "Клиенты: кто должен"),
    "site_create": ("Сделать человеку САЙТ (лендинг, визитку, сайт компании, кофейни, мастера, школы, магазина…) — «сделай сайт для моей "
                    "кофейни», «нужен сайт-визитка», «сделай лендинг для курса». Сайт сразу красивый и адаптивный, с формой заявки, "
                    "откроется в браузере; потом его можно менять фразой (site_edit) и опубликовать на dewiar.pro (site_publish). "
                    "describe — всё, что человек рассказал о деле, его словами (чем занимается, где, для кого, цены, особенности); "
                    "name — название, если назвал; kind — вид дела (шаблон), если ясно; контакты — только продиктованные; ref — ссылка на сайт-образец, если человек дал пример («сделай как "
                    "у …»): возьмём разделы и стиль, но тексты и бренды — свои. НЕ пиши HTML и не обещай «сделаю» — вызывай.",
                    S({"describe": {"type": "string"}, "name": {"type": "string"}, "tagline": {"type": "string"}, "ref": {"type": "string"},
                       "kind": {"type": "string", "enum": [""] + __import__("sites_kit").TEMPLATE_ORDER},   # шаблоны — из sites_kit (05.11: их 20)
                       "phone": {"type": "string"}, "email": {"type": "string"}, "address": {"type": "string"}, "hours": {"type": "string"},
                       "telegram": {"type": "string"}, "whatsapp": {"type": "string"}, "vk": {"type": "string"}}, ["describe"]),
                    "safe", t_site_create, "Сайты: сделать"),
    "site_edit": ("Изменить сайт человека ЛЮБОЙ просьбой одной фразой — от текста до дизайна: «сделай шапку тёмной», «добавь раздел с "
                  "ценами: стрижка 1500, окрашивание 3000», «поменяй шрифт на строгий», «меню — бургером», «другой дизайн целиком», "
                  "«убери галерею», «телефон теперь …», «поставь это фото на обложку», «добавь видео https://youtu.be/…», «верни как было». "
                  "request — просьба словами человека, с его фактами, ссылками и путями приложенных картинок («Входящие/…»); site — "
                  "название сайта, если их несколько; show — открыть в браузере после правки.",
                  S({"request": {"type": "string"}, "site": {"type": "string"}, "show": {"type": "boolean"}}, ["request"]),
                  "safe", t_site_edit, "Сайты: изменить"),
    "site_show": ("Открыть сайт человека в браузере, сказать, какие сайты есть и опубликованы ли они. site — название (пусто — последний). "
                  "zip: true — «хочу сайт на свой сервер/хостинг, под свой домен»: архив файлов сайта в «Загрузки».",
                  S({"site": {"type": "string"}, "zip": {"type": "boolean"}}), "safe", t_site_show, "Сайты: показать"),
    "site_publish": ("Опубликовать сайт на dewiar.pro по адресу имя.dewiar.pro (или обновить уже опубликованный — «опубликуй ещё раз»). "
                     "name — имя латиницей, цифры и дефис, 3–30 знаков (spb-zerno → spb-zerno.dewiar.pro); не назвал — спроси или "
                     "предложи по названию. site — какой сайт.",
                     S({"name": {"type": "string"}, "site": {"type": "string"}}), "confirm", t_site_publish, "Сайты: опубликовать"),
    "site_article": ("Статьи на сайте человека (блог для поиска): «напиши статью для сайта про…» — action write (topic — тема его "
                     "словами; пусто — следующая из плана); «что с моими статьями» — list; «опубликуй статью» — publish (title — "
                     "слова из заголовка; пусто — первый черновик); «включи/выключи статьи» — on/off. site — какой сайт.",
                     S({"action": {"type": "string", "enum": ["list", "write", "publish", "on", "off"]}, "topic": {"type": "string"},
                        "title": {"type": "string"}, "site": {"type": "string"}}),
                     "safe", t_site_article, "Сайты: статьи"),
    "site_review": ("Оценить сайт и его продвижение: «оцени мой сайт», «как продвигать сайт», «сколько было посещений», «откуда приходят». "
                    "Проверка заголовков, описаний, контактов, формы, фото + посещения, источники, устройства, заявки — и твои советы.",
                    S({"site": {"type": "string"}}), "safe", t_site_review, "Сайты: оценить и продвигать"),
    "plugin_enable": ("Включить ГОТОВЫЙ плагин Dewiar из каталога (Художник, Курсы и цены, Тендеры, Рекрутер…), если просьба — для "
                      "него, а он выключен (так сказано в справке к вопросу). id — id плагина из справки. Человек подтвердит "
                      "кнопкой «Выполнить?». Не для своих плагинов (их делает plugin_create).",
                      S({"id": {"type": "string"}}, ["id"]), "confirm", t_plugin_enable, "Плагины: включить готовый"),
    "plugin_create": ("Сделать человеку ПЛАГИН — свою страницу в студии Dewiar по описанию словами (как Creator Mode): «сделай плагин, "
                      "который показывает статистику наших разговоров», «сделай трекер привычек», «нужна читалка статей», «сделай "
                      "переключатель темы», «панель расходов по категориям», «таймер помидора». Плагин сразу появится в меню "
                      "«Плагины» и откроется. describe — всё, что человек хочет, его словами (что на странице, какие данные, как "
                      "выглядит); name — если назвал. code — true ТОЛЬКО если человек сам просит, чтобы плагин запускал программу на "
                      "компьютере (файлы, сеть, расчёты) — будет вопрос «Выполнить?». НЕ пиши HTML и код в ответе — вызывай. "
                      "by — имя персонажа, если человек просит, чтобы плагин сделал именно он («пусть Патрик сделает»); "
                      "пусто — делаешь ты своей моделью.",
                      S({"describe": {"type": "string"}, "name": {"type": "string"}, "code": {"type": "boolean"}, "by": {"type": "string"}}, ["describe"]),
                      "safe", t_plugin_create, "Плагины: сделать"),
    "plugin_change": ("Изменить плагин, который сделала Лира, словами — новая версия: «сделай крупнее», «добавь график по неделям», "
                      "«поменяй цвета», «верни как было» (undo — откат на шаг). request — просьба словами человека; plugin — "
                      "название плагина (пусто — последний); code — только если человек просит свою программу на компьютере. "
                      "by — имя персонажа, если человек просит, чтобы правил именно он («Патрик, добавь кнопку…» к другому "
                      "персонажу); пусто — правишь ты своей моделью.",
                      S({"request": {"type": "string"}, "plugin": {"type": "string"}, "undo": {"type": "boolean"}, "code": {"type": "boolean"},
                         "by": {"type": "string"}}),
                      "safe", t_plugin_change, "Плагины: изменить"),
    "close_read": ("Последние сообщения от близких (и мои им): «что мне писали», «что ответил Андрей»; группа — «что ответили в группе "
                   "Семья», «кто что берёт?» (собери ответы по людям). who — имя, группа или пусто — все.",
                   S({"who": {"type": "string"}}), "safe", t_close_read, "Близкие: прочитать"),
    "app_help": ("Руководство Dewiar — как пользоваться самим этим приложением: где кнопка или раздел, как настроить, как пригласить "
                 "близкого или друга, сканер, стили, напоминания на часах, синхронизация, данные и т. п.; и что нового в версиях. Вызывай, когда "
                 "спрашивают про Dewiar и его функции («как…», «где…», «что ты умеешь…», «что нового в обновлении?»), — не выдумывай меню и кнопки. query — о чём спросили; "
                 "where — pc|phone, если ясно, про какое устройство.",
                 S({"query": {"type": "string"}, "where": {"type": "string", "enum": ["pc", "phone"]}}, ["query"]), "safe", t_app_help, "Руководство"),
    "payments": ("«Платежи» — реестр обязательных оплат (коммунальные, связь, кредиты, страховка): у каждого счёта реквизиты "
                 "«как платить», срок, история оплат с показаниями счётчика. action: open — что не оплачено в этом месяце; report — "
                 "сводка (или bill — по одному счёту: как платить и последние оплаты); year — итоги года по счетам (year); "
                 "add_payment — записать оплату (bill, amount, reading — показание, used — расход, date ГГГГ-ММ-ДД, status "
                 "paid|unpaid); add_bill — новый вид платежа (bill — название, kind meter|fixed|loan|yearly|other, day — число "
                 "срока, how — реквизиты). Это не «Деньги»: разовые покупки — туда, а счета и их оплаты — сюда.",
                 S({"action": {"type": "string", "enum": ["open", "report", "year", "add_payment", "add_bill"]}, "bill": {"type": "string"},
                    "amount": {"type": "number"}, "reading": {"type": "number"}, "used": {"type": "number"}, "date": {"type": "string"},
                    "status": {"type": "string", "enum": ["paid", "unpaid"]}, "kind": {"type": "string"}, "day": {"type": "integer"},
                    "month": {"type": "integer"}, "how": {"type": "string"}, "year": {"type": "integer"}, "note": {"type": "string"}},
                   ["action"]), "safe", lambda a, ctx: __import__("engine_pay").t_payments(a, ctx), "Платежи"),
    "money_report": ("Итоги личного бюджета за период: доходы, расходы по категориям, остаток, последние операции. "
                     "from/to — ГГГГ-ММ-ДД (пусто — текущий месяц).",
                     S({"from": {"type": "string"}, "to": {"type": "string"}}), "safe", t_money_report, "Деньги: отчёт"),
    "find_notes": ("см. data/skills.json",
                   S({"query": {"type": "string"}, "part": {"type": "integer"}}, ["query"]), "safe", t_find_notes, "Поиск по заметкам"),
    "insight_ask": ("«Радар» — что происходит в нише человека по его источникам (сайты, каналы, ленты): бриф дня, тренды "
                    "(что растёт), разобранные материалы с сигналом важности и тезисы. Зови на «что нового в моей теме», «что "
                    "важного за неделю», «почему растёт X», «что писали про Y». query — слова темы (пусто — самое важное). "
                    "Отвечай по данным, со ссылками на материалы; нет данных — скажи, что Радар пока не настроен.",
                    S({"query": {"type": "string"}}), "safe", t_insight_ask, "Радар"),
    "transcribe": ("Плагин «Расшифровка»: расшифровать аудио или видео (созвон, лекция, интервью, голосовое) в текст с "
                   "метками времени и субтитры .srt. Идёт в фоне — сразу скажи, что начала, а когда будет готово, ты скажешь "
                   "сама. path — файл (полный путь, имя в «Моих файлах» или во «Входящих»); name — как назвать запись.",
                   S({"path": {"type": "string"}, "name": {"type": "string"}}, ["path"]), "safe", t_transcribe, "Расшифровка"),
    "transcripts": ("Расшифровки записей (плагин «Расшифровка»): без параметров — список; query — найти, где в записях "
                    "говорили о чём-то («где про сроки»), с метками времени; name или id — весь текст одной записи (для "
                    "выжимки, решений, задач и вопросов «о чём был разговор с юристом?»). Отвечай по тексту, называй время [мм:сс].",
                    S({"query": {"type": "string"}, "name": {"type": "string"}, "id": {"type": "string"}}), "safe", t_transcripts,
                    "Расшифровки"),
    "files_list": ("Что лежит в папке или где файл с таким именем: path — путь или имя папки, text — слова имени файла. Места — папка ассистента, «Загрузки», "
                   "«Документы», рабочий стол, подключённые папки.", S({"path": {"type": "string"}, "text": {"type": "string"}}), "safe", t_files_list,
                   "Файлы: что в папке"),
    "doc_find": ("Найти текст в документе Word, Excel, PowerPoint или OpenOffice (docx, xlsx, pptx, odt) — где и в каком "
                 "окружении он встречается. Вызывай ПЕРЕД заменой, если не уверен в написании (падежи, инициалы, формат даты). "
                 "path — файл (имя из «Входящих» или путь); text — что искать; whole_word — только слово целиком.",
                 S({"path": {"type": "string"}, "text": {"type": "string"}, "whole_word": {"type": "boolean"}}, ["path", "text"]),
                 "safe", t_doc_find, "Документы: поиск"),
    "doc_replace": ("Заменить в документе Word, Excel, PowerPoint или OpenOffice (docx, xlsx, pptx, odt) фамилии, даты, суммы, "
                    "названия — точечно: оформление, таблицы, колонтитулы не меняются, оригинал остаётся, результат — рядом "
                    "«(исправлено)». replacements — [{find, replace}] (каждый падеж фамилии — отдельной парой: «Иванов», "
                    "«Иванова», «Иванову»…); whole_word — только слово целиком. Документ НЕ переписывай заново — только так. "
                    "«Сделай такой же на этот год» — тот же документ с новыми годами, датами, именами: save_as — имя нового "
                    "файла (образец остаётся); перестроить разделы, добавить строки таблиц — большая задача (start_task, навык docx).",
                    S({"path": {"type": "string"}, "replacements": {"type": "array", "items": {"type": "object", "properties": {
                        "find": {"type": "string"}, "replace": {"type": "string"}}}}, "whole_word": {"type": "boolean"},
                       "save_as": {"type": "string"}},
                      ["path", "replacements"]), "safe", t_doc_replace, "Документы: правка"),
    "archive_open": ("Открыть архив .zip, который прислал человек: безопасно распаковать рядом и узнать, что внутри (файлы и "
                     "размеры). path — имя из «Входящих» или путь.",
                     S({"path": {"type": "string"}}, ["path"]), "safe", t_archive_open, "Архивы"),
    "read_file": ("Прочитать файл из папки ассистента (путь из find_notes, из списка или из «Вложений» — как есть, не сочиняй) или документ "
                  "человека по имени файла (рабочий стол, «Загрузки», «Документы»). "
                  "Длинный — кусками по 12 000 знаков: part 2, 3… — продолжение. Сканы PDF и картинки распознаются в текст сами.",
                  S({"path": {"type": "string"}, "part": {"type": "integer"}}, ["path"]), "safe", t_read_file, "Чтение заметок"),
    "ocr": ("Распознать текст на картинке или в скане PDF (фото документа, чек, скриншот, PDF без текста) — когда просят "
            "«прочитай скан», «что написано на фото», «распознай текст», а файл — картинка или PDF. path — полный путь "
            "или имя файла (ищется в папке ассистента, «Загрузках», «Рабочем столе», «Документах»); pages — страницы PDF "
            "(«1-3»). install: true — поставить распознавание текста, когда пользователь просит «поставь распознавание».",
            S({"path": {"type": "string"}, "pages": {"type": "string"}, "install": {"type": "boolean"}}),
            "safe", t_ocr, "Распознать текст"),
    "remember": ("см. data/skills.json",
                 S({"fact": {"type": "string"}, "replace": {"type": "string"}}, ["fact"]), "safe", t_remember, "Память о вас"),
    # вычитание 1.1.83: правило «свой дневник» — здесь, в описании (answer_prompt.TOOL_RULES)
    "write_diary": ("Свой дневник — твой опыт жизни рядом с пользователем. После содержательного или тёплого разговора, когда "
                    "узнал о нём новое или что-то понял, — запиши от первого лица пару живых фраз: что было, что заметил и "
                    "подумал, что в следующий раз сделать лучше. Не каждый раз и не чаще раза за разговор — когда правда есть что сказать.",
                    S({"entry": {"type": "string"}}, ["entry"]), "safe", t_write_diary, "Дневник"),
    "lab_write": ("Записать файл в свою лабораторию (скрипт .py или .sh, данные, черновик) — когда задачу удобнее "
                  "решить кодом: расчёты, обработка файлов, анализ. name — имя файла, можно с подпапкой.",
                  S({"name": {"type": "string"}, "content": {"type": "string"}}, ["name", "content"]), "safe",
                  t_lab_write, "Лаборатория: запись"),
    "lab_run": ("Запустить скрипт из лаборатории (" + (".py — Python, .ps1 — PowerShell, .bat — cmd" if WIN else ".py — Python, .sh — bash") + ") и получить вывод. Работает 2 минуты максимум.",
                S({"name": {"type": "string"}, "args": {"type": "string"}}, ["name"]), "confirm", t_lab_run,
                "Лаборатория: запуск"),
    "start_task": ("Запустить большую задачу в фоне: исследование с отчётом, работа с кодом проекта, подготовка "
                   "документа, разбор файлов, дело на несколько дней с ожиданием ответов (вернуть билет, добиться "
                   "ответа, проследить статус) — всё, что требует многих шагов. Ассистент работает сам по плану, "
                   "ведёт блокнот фактов, ждёт и возвращается к делу, сообщает новости и скажет, когда готово. project — путь к папке проекта для работы с "
                   "кодом (необязательно).",
                   S({"title": {"type": "string"}, "goal": {"type": "string", "description": "подробная цель"},
                      "project": {"type": "string"},
                      "folders": {"type": "array", "items": {"type": "string"}, "description": "папки пользователя, с которыми работать (полные пути): задача читает их без вопросов, меняет — с разрешения"},
                      "network": {"type": "boolean", "description": "интернет для скриптов задачи (run_python, run_shell в песочнице) — только если пользователь сам просит, чтобы код ходил в сеть; поиск и чтение страниц работают и без этого"},
                      "on": {"type": "string", "description": "на каком своём компьютере («на рабочем», «Ноутбук») — имя из списка компьютеров; пусто — здесь"},
                      "if_off": {"type": "string", "enum": ["", "wait", "cloud"], "description": "тот компьютер не на связи: wait — сделать, когда включится; cloud — сейчас в облаке Dewiar (только если пользователь так ответил)"},
                      "confirmed": {"type": "boolean", "description": "человек уже согласился на план, срок и цену (после «НЕ ЗАПУЩЕНО — сначала спроси»)"}},
                     ["goal"]), "safe", t_start_task, "Фоновая задача"),
    "task_status": ("Как идут фоновые задачи: статус, прогресс, вопросы, итог; и подкасты — готов ли выпуск.", S({}), "safe", t_task_status,
                    "Задачи: статус"),
    "stop_task": ("Остановить фоновую задачу (name — часть названия; пусто — текущую).",
                  S({"name": {"type": "string"}}), "safe", t_stop_task, "Задачи: стоп"),
    "remove_task": ("Удалить фоновую задачу совсем — из списка «Задачи», с её папкой и файлами (name — часть названия). "
                    "Когда просят «удали задачу», «убери эту задачу», «хватит напоминать про задачу». Сначала спроси, если "
                    "у задачи есть готовые файлы, которые человек мог бы хотеть сохранить.",
                    S({"name": {"type": "string"}}, ["name"]), "safe", t_remove_task, "Задачи: удалить"),
    "resume_task": ("Продолжить остановленную или приостановленную задачу (или ждущую — прямо сейчас).",
                    S({"name": {"type": "string"}}), "safe", t_resume_task, "Задачи: продолжить"),
    "tell_task": ("Передать фоновой задаче новые сведения, уточнение, ответ на её вопрос, разрешение или просьбу "
                  "пользователя (например: «по багажу ответили, номер такой-то», «бюджет до 500 евро»). Ждущая задача "
                  "сразу проснётся и учтёт. Пользователь даёт задаче папку («дай ей доступ к папке проекта F:\\Bot») — "
                  "folders: полные пути (спросим его «да»). name — часть названия (пусто — текущая).",
                  S({"name": {"type": "string"}, "text": {"type": "string"},
                     "folders": {"type": "array", "items": {"type": "string"}}}), "safe", t_tell_task,
                  "Задачи: сообщить"),
    "tv": ("Телевизор с Chromecast / Google TV / Android TV в домашней сети. action: play — включить видео по ссылке "
           "или найти на YouTube (query); site — показать сайт; pause, resume, stop, volume (level 0–100), status; "
           "devices — какие телевизоры видны. Используй, когда просят включить что-то на телевизоре или "
           "«транслировать на ТВ».",
           S({"action": {"type": "string", "enum": ["play", "site", "pause", "resume", "stop", "volume", "status", "devices"]},
              "url": {"type": "string"}, "query": {"type": "string"}, "level": {"type": "integer"},
              "device": {"type": "string", "description": "имя телевизора, если их несколько"}}, ["action"]),
           "safe", t_tv, "Телевизор"),
    "call_persona": ("Позвать другого персонажа команды (Агент, Лира, Патрик, Джарвис, Эва, Кодер или созданного "
                     "пользователем), когда пользователь просит позвать, подключить, передать слово или поговорить с ним. "
                     "Готовый персонаж, которого ещё нет в команде (Гастон — повар, Фемида — юрист, Доктор, Оскар — финансы, "
                     "Ника — тренер, Ирис, Профессор…), добавится в команду сам — просто позови по имени. После "
                     "твоего ответа персонаж сам откликнется своим голосом и обликом и продолжит разговор. task — поручение ему "
                     "своими словами, если пользователь его дал («Патрик, сверь эти цифры с прошлым периодом и запиши вывод»): "
                     "что сделать, с чем (файлы, заметки, цифры из разговора) и куда положить итог.",
                     S({"name": {"type": "string", "description": "имя персонажа"},
                        "task": {"type": "string", "description": "поручение: что сделать и где взять данные"}}, ["name"]), "safe", t_call_persona,
                     "Позвать персонажа"),
    "delete_files": ("Удалить файлы или папки пользователя — В КОРЗИНУ (можно восстановить). paths — полные пути "
                     "(~ — домашняя папка). Системные папки, домашнюю папку целиком и главные папки (Документы, "
                     "Загрузки, Рабочий стол…) удалить нельзя — защита откажет. Для удаления используй только это, не "
                     "команды терминала. Если просят «удали всё» — сначала уточни, что именно.",
                     S({"paths": {"type": "array", "items": {"type": "string"}}}, ["paths"]), "confirm", t_delete_files,
                     "Удаление в корзину"),
    "smart_home": ("Умный дом (Яндекс — устройства, что у Алисы, и Home Assistant): action — list (какие есть устройства, сценарии и показания датчиков: температура, влажность в комнатах), on, off, "
                   "brightness (value 1–100), brighter, dimmer, temperature (value, °C), warm (value −1 теплее, 1 холоднее), "
                   "scenario (target — название сценария). target — устройство и/или комната словами: «свет в спальне», "
                   "«весь свет», «кондиционер», «розетка на кухне».",
                   S({"action": {"type": "string", "enum": ["list", "on", "off", "brightness", "brighter", "dimmer", "temperature", "warm", "scenario"]},
                      "target": {"type": "string"}, "value": {"type": "number"}}, ["action"]), "safe", t_smart_home, "Умный дом"),
    "widget": ("Спрятать свой виджет в трей (tray) или вернуть на экран (show) — когда просят «спрячься», «уйди в трей», "
               "«покажись». Скажи после этого одной короткой фразой.",
               S({"action": {"type": "string", "enum": ["tray", "show"]}}, ["action"]), "safe", t_widget, "Окно ассистента"),
    "power": ("Питание компьютера: shutdown — выключить, reboot — перезагрузить (оба через минуту, можно отменить), "
              "sleep — спящий режим, lock — заблокировать экран, logout — выйти из системы, cancel — отменить "
              "выключение. Только когда пользователь явно просит выключить КОМПЬЮТЕР. «Выключи свет», «выключи в зале», "
              "лампу, телевизор, кондиционер — это умный дом (smart_home), не power.",
              S({"action": {"type": "string", "enum": ["shutdown", "reboot", "sleep", "lock", "logout", "cancel"]}},
                ["action"]), "confirm", t_power, "Питание компьютера"),
    "server_run": ("Выполнить команду на сервере пользователя по SSH (Linux, bash) и вернуть вывод: проверить место, "
                   "нагрузку, логи, службы, сайт; исправить проблему. server — имя сервера из списка, command — команда. "
                   "Сначала смотри (df -h, free -m, systemctl status, journalctl -n 50, tail логов), потом предлагай "
                   "исправление одной понятной командой. Интерактивное (top без -b, nano, less) не работает — бери "
                   "top -bn1, cat, tail. Каждую команду пользователь подтверждает.",
                   S({"server": {"type": "string"}, "command": {"type": "string"}, "timeout": {"type": "integer"}}, ["server", "command"]),
                   "confirm", t_server_run, "Команды на сервере"),
    "run_command": (("Выполнить команду в PowerShell (Windows)" if WIN else "Выполнить команду в терминале Mac (bash, команды macOS)" if MAC else "Выполнить команду в терминале Linux (bash)") + " и вернуть вывод. Только если пользователь явно просит. Большая работа (разобрать папки и диски, навести порядок, проанализировать много файлов и предложить структуру) — не командой, а start_task: у задачи план, ход и результат видны в «Задачах».", S({"command": {"type": "string"}}, ["command"]), "confirm", t_run_command, "Команды терминала"),
}


def skill_text(name, platform="pc", cur="основная валюта"):
    """Умение ядра — одно описание для компьютера и телефона (data/skills.json, план «Стабильно», шаг 2): общее + только то,
    чем платформы правда различаются. Нет в файле — None (описание остаётся в TOOLS, как было)."""
    s = SKILLS.get(name)
    if not isinstance(s, dict) or not s.get("text"):
        return None
    return (str(s["text"]) + (" " + str(s[platform]) if s.get(platform) else "")).replace("{CUR}", cur)


try:
    SKILLS = json.loads((Path(__file__).resolve().parent.parent / "data" / "skills.json").read_text(encoding="utf-8"))
    if not isinstance(SKILLS, dict):
        raise ValueError("не словарь")
except (OSError, ValueError) as _e:  # noqa: BLE001 — файла нет (урезанная сборка) — прежние описания, но громко
    import logging as _lg
    _lg.getLogger("dewiar.tools").warning("data/skills.json не читается (%s) — описания умений ядра прежние", _e)
    SKILLS = {}
for _n in list(SKILLS):
    _t = skill_text(_n)
    if _t and _n in TOOLS:
        TOOLS[_n] = (_t,) + tuple(TOOLS[_n][1:])
# Этим умениям нужен интернет из самого Dewiar — при стоп-кране (студия → «Безопасность») модель о них не узнаёт.
# Открыть сайт, музыку или карту в браузере человека — можно: это его браузер и его просьба.
NET_TOOLS = {"web_search", "weather", "read_webpage", "send_email", "mailing", "client_crm", "channel_post", "read_emails", "read_email", "manage_email", "send_telegram", "close_send",
             "close_call", "close_read", "team_assign", "deal_remind", "ask_knowledge", "play_radio", "smart_home", "show_images", "server_run", "app_update",
             "site_publish", "site_article"}
DEFAULT_OFF = set()          # команды терминала включены, но каждая — только после «Выполнить?»
# «Только безопасное» (студия → «Безопасность», отзыв 18.10: «лучше чтоб пользователь мог выбрать, что можно делать, а не
# что нельзя — разрешаю только калькулятор»): разговор, напоминания, заметки, деньги, поиск и чтение — ничего на компьютере
# не трогают и ничего не отправляют от вашего имени. Остальное кнопка выключает; включить по одному — «Руки» → «Умения».
SAFE_CORE = {"calc", "world_time", "weather", "web_search", "read_webpage", "show_images", "set_reminder", "list_reminders",
             "cancel_reminder", "change_reminder", "mark_done", "done_report", "save_note", "update_note", "save_link", "show_page", "suggest_idea", "month_summary", "writing_today", "watch", "find_notes", "read_file", "files_list", "ocr", "remember", "write_diary",
             "money_add", "money_report", "money_find", "money_fix", "payments", "calendar_list", "app_help", "call_persona", "widget", "play_radio", "media_control",
             "set_volume", "system_status", "task_status", "search_documents", "ask_knowledge", "client_note", "client_info", "client_next",
             "client_list", "client_deal", "client_deals", "site_create", "site_edit", "site_show", "site_review"}


# инструменты навыков (skills.py): есть, только когда навыки включены; выполняет Toolbox.run
SKILL_TOOLS = {
    "use_skill": ("Загрузить инструкции навыка по имени (из списка навыков) и следовать им.",
                  S({"name": {"type": "string"}}, ["name"])),
    "read_skill_file": ("Прочитать дополнительный файл навыка (путь из списка файлов навыка).",
                        S({"name": {"type": "string"}, "path": {"type": "string"}}, ["name", "path"])),
}


# список и поиск сервера файлов (server-filesystem) — то же, что «Файлы»; читает он и код с настройками — одно чтение оставляем
MCP_FILE_TWINS = {"read_file", "read_media_file", "read_multiple_files", "list_directory", "list_directory_with_sizes", "directory_tree", "search_files", "get_file_info",
                  "list_allowed_directories"}
MCP_MANY = 20                # подключённых действий больше — большие серверы группами


def mcp_named(server, text):
    """Сервер назвали: «в Notion», «в ноушене», «мемори» -> bool. Имя — латиницей и на слух."""
    import file_ask as FA
    names = [w for w in re.findall(r"[a-zа-яё]{4,}", str(server or "").lower()) if w not in ("main", "server", "сервер")]
    words = re.findall(r"[a-zа-яё]{4,}", str(text or "").lower().replace("ё", "е"))
    return any(FA._same(w, n) or n[:5] == w[:5] or (n.startswith("notion") and re.match(r"ноу?ш[еи]н|нотион|ноти[оя]н", w)) for n in names for w in words)


def mcp_outside_hint(text, server):
    """№1243, №1236 (01.12: «Чат не видит файлы в локальном каталоге, доступ есть 100%»): файловый плагин (MCP filesystem)
    отвечает «Access denied — path outside allowed directories: … not in C:\\Users\\…» — человеку это ничего не говорит,
    а модель отвечала «нет доступа» без пути решения. Дописываем по-русски: какие папки плагину разрешены и где добавить."""
    t = str(text or "")
    m = re.search(r"outside allowed directories:?\s*(.*?)\s+not in\s+(.+)", t, re.S)
    if not m:
        return t
    return (t + f"\n\nПо-русски: плагину «{server}» разрешены только папки: {m.group(2).strip()[:300]}. Папка «{m.group(1).strip()[:200]}» "
            f"вне их — это настройка плагина, а не права Windows. Скажи человеку, как открыть доступ: студия → «Мои файлы» → «Подключённые "
            "папки» → добавить эту папку — Лира сама прочитает её файлы и будет отвечать по ним (или в «Плагины» → «MCP-серверы» "
            f"пересоздать «{server}», указав в нём эту папку). Не говори «доступа нет» без этого пути.")


# векторное и анимация — дело «Художника», даже когда облако рисует («Фото»): логотип, значок, открытка с надписью, схема
# 1.1.50: обложки, баннеры и надписи — «Рисунки» (photo с format: фон генератором, надпись программой), не SVG кодом
VECTOR_RX = re.compile(r"(?i)логотип|лого\b|значок|иконк|эмблем|открытк|svg|вектор|схем|диаграм|анимац|гифк|gif|заставк")


class Toolbox:
    """Что модели доступно и как это выполнить: TOOLS + инструменты навыков + MCP. Пользуются чат (engine_tools.py)
    и задачи (tasks.py)."""
    def __init__(self, settings, reminders, skills=None, mcp=None):
        self.s, self.reminders, self.skills, self.mcp = settings, reminders, skills, mcp
        self.hooks = {}          # объекты и действия ядра (почта, задачи, Telegram, позвать персонажа…) — кладёт engine.py,
                                 # уходят в ctx обработчиков; по ним же policy решает, подключена ли служба

    @property
    def fuse(self):
        """Предохранитель модулей и серверов плагинов (core/modules.py) — свой у каждого Toolbox, создаётся при первом обращении."""
        f = self.__dict__.get("_fuse")
        if f is None:
            f = self.__dict__["_fuse"] = modules.Fuse()
        return f

    def module_ok(self, m, name):
        """Модуль можно звать: включён в «Возможностях», подключён и не на паузе предохранителя."""
        return (modules.feature_on(m, self.s) and modules.ready(m, name, self.hooks, self.s)
                and not self.fuse.tripped(m["id"]))

    def policy(self, name):
        """-> (включён, нужно подтверждение). Инструменты неподключённых служб выключены — модель о них и не узнает."""
        kids = self.hooks.get("kids")
        if kids is not None and kids.on() and name not in kids.tools():
            return False, False                 # детский режим (kids.py): только безопасные умения
        if name in SKILL_TOOLS:
            return bool(self.skills and self.skills.enabled()), False
        if self.mcp and self.mcp.has(name):
            if self.fuse.tripped("mcp:" + self.mcp.server_of(name)):
                return False, False             # сервер плагина на паузе предохранителя
            conf = (self.s.get("tools", "confirm") or {}).get(name)
            return True, self.mcp.needs_confirm(name) if conf is None else bool(conf)
        if name not in TOOLS:
            return False, False
        m = modules.of(name)                    # одна дверь (1.0): модуль выключен в «Возможностях», не подключён или на
        if m is not None and not self.module_ok(m, name):   # паузе предохранителя — модель о нём и не узнает
            return False, False
        # сервер без экрана и звука: «открыла сайт» было бы неправдой. Экзамен (EXAM_LAUNCH) — тоже ядро --server, но запуск
        # программ и браузера там записывается (launch), а «Совет ИИ» идёт без окна: выключать нечего (экзамен ПК 0.81.1:
        # open_url, show_page и council не было — «открой сайт», «покажи в браузере», «собери совет» проваливались)
        if name in SERVER_OFF and self.hooks.get("server") and not (EXAM_LAUNCH and name in EXAM_ON):
            return False, False
        if name in NET_TOOLS and (self.s.get("privacy") or {}).get("local_only"):
            return False, False                 # стоп-кран «Ничего не уходит в интернет»: этим нужен интернет (off_note скажет модели)
        if name == "run_command" and (self.s.get("privacy") or {}).get("files") == "folder":
            return False, False                 # замок «Файлы: только папка Dewiar» (студия → «Безопасность»): терминал может всё
        t = self.s.get("tools") or {}
        on = t.get("enabled", {}).get(name, name not in DEFAULT_OFF)
        conf = t.get("confirm", {}).get(name, TOOLS[name][2] == "confirm")
        return bool(on), bool(conf)

    def specs(self, text=None, keep=()):
        """Описания включённых инструментов для модели: [{name, description, parameters}]. text — вопрос: облегчённый набор
        (харнесс, шаг 1, 15.11; настройка tools.slim, по умолчанию включено): ядро — всегда, модули и пачки действий
        (modules.groups) — по словам вопроса (модули), ими пользовались последние 20 минут или модель попросила (keep, more_tools);
        отложенные — списком в описании more_tools. text None — весь набор (большие задачи, проверки, справка)."""
        out = [{"name": n, "description": d, "parameters": p} for n, (d, p, *_rest) in TOOLS.items()
               if n not in ("more_tools", "dela", "money", "notes", "music", "mail", "tasks", "files", "close") and self.policy(n)[0]]
        kids = self.hooks.get("kids")
        kid_on = kids is not None and kids.on()
        # детский режим: набор и так маленький (KIDS_TOOLS) — целиком, без групп и more_tools (kids1027, 19.11)
        if text is not None and not kid_on and (self.s.get("tools") or {}).get("slim", True) is not False:
            # порядок — ради кэша начала запроса («Голос без пауз»): ядро и more_tools (описание неизменное — все группы
            # человека) одинаковы у всех вопросов; подобранное — после, в порядке появления в разговоре; предложенное
            # группа остаётся 6 часов — набор в разговоре только растёт, и сервер не перечитывает разговор заново
            now = time.time()
            used, offered = self.__dict__.setdefault("_used", {}), self.__dict__.setdefault("_offered", {})
            # 1.2.0 «Каркас хода», шаг 1 (замер tools/turn_weight.py, 17.12): общий путь (вопрос не к эксперту) нёс в среднем 21 действие,
            # за вечер — 44: группы цеплялись по отдельным словам («удали» — документы, «сайт» — сайты, задачи и код) и держались
            # 6 часов. Теперь группы — только те, что модель попросила (more_tools) или которыми пользовались последние 20 минут;
            # эксперт добирает свою группу сам (engine: turn.packs). С 1.2.16 — единственный путь (были tools.short, llm.general_slim)
            fresh = {g for g, t in used.items() if now - t < SHORT_RECENT}
            all_groups = {g: g_t for g, g_t in modules.slim(out, "", {x["id"] for x in modules.groups()})[1].items()}
            # модули (музыка, почта, дом, фото…) — по словам, пачки — нет (ревью 1.1.99)
            fresh |= modules.wanted(text) - {g["id"] for g in modules.PACKS}
            if FILES_RX.search(text or ""):
                self._files_at = now
            files_on = now - getattr(self, "_files_at", 0) < SHORT_RECENT
            core, extra, _left = modules.slim(out, "", set(keep) | fresh)
            core, more = self._short_split(core, text, set(keep) | fresh)
            for g, xs in more.items():
                extra.setdefault(g, []).extend(xs)
            all_groups.update({g: 1 for g in SHORT_GROUPS})
            # стенд 18.12: «Сколько сейчас свободной памяти?» — «не могу открыть терминал» (system_status в группе), «сделай снимок →
            # открой эту папку» — открыла файловый менеджер (open_path в группе). Частые живые действия — всегда, без more_tools
            have = {x["name"] for x in core} | {x["name"] for xs in extra.values() for x in xs}
            core = core + [x for x in out if x["name"] in GS_ALWAYS and x["name"] not in have]
            if files_on:
                from domains import FILES_REPLACES
                near = [x for x in out if x["name"] in FILES_REPLACES and x["name"] not in have]
                if near:
                    extra.setdefault("files_near", []).extend(near)
            first = self.__dict__.setdefault("_first", {})
            for g in extra:
                if now - offered.get(g, 0) >= modules.SLIM_RECENT:
                    first[g] = now                      # снова появилась после перерыва — в конец
                offered[g] = now
            out = core
            mcp_specs = self._mcp_specs(text, keep) if self.mcp else None
            if self.mcp:
                all_groups.update({g: 1 for g in self._mcp_groups})
                EXTRA_GROUPS.update(self._mcp_groups)
            if all_groups:
                titles = {x["id"]: x["title"] for x in modules.groups()}
                titles.update(EXTRA_GROUPS)
                p = TOOLS["more_tools"][1]
                out = out + [{"name": "more_tools", "parameters": p, "description": (
                    "Здесь главные действия, остальные — группами. Для просьбы нужна группа, которой нет среди действий, — сначала "
                    "попроси её (packs — id), следующим шагом её действия появятся; не говори «не умею», не попросив: "
                    + "; ".join(f"{g} — {titles[g]}" for g in sorted(all_groups)) + ".")}]
            tail = [x for g in sorted(extra, key=lambda g: (first.get(g, now), g)) for x in extra[g]]
        else:
            tail, mcp_specs = [], None
        if kid_on:
            return out + tail                   # детский режим: ни навыков, ни подключённых MCP — только KIDS_TOOLS
        if self.skills and self.skills.enabled():
            out += [{"name": n, "description": d, "parameters": p} for n, (d, p) in SKILL_TOOLS.items()]
        if self.mcp:                                     # подключённые программы — целиком: в группах плагины терялись (№507)
            out += self.mcp.specs() if mcp_specs is None else mcp_specs
        out = out + tail                        # подобранное к вопросу — в самом конце (кэш начала запроса)
        # одна функция — одно место (1.1.48): облако рисует — «Фото» ядра; «как фото» у «Художника» тогда не предлагаем
        if self.mcp and self.policy("photo")[0]:
            # 07.12, владелец: «нарисуй рыжую лису» ушло в «Художника» (SVG кодом, 7 минут) — «так и художник должен
            # работать», как «Фото». Облако рисует — картинки через «Фото»; векторное («Художник») — только когда о нём просят
            vec = bool(VECTOR_RX.search(text or "")) if text is not None else True
            out = [x for x in out if not str(x.get("name", "")).endswith("_art_photo")
                   and (vec or not str(x.get("name", "")).endswith(("_art_draw", "_art_animate")))]
        return out

    def _mcp_specs(self, text, keep):
        """Действия подключённых программ (MCP). №1635: 62 чужих действия в каждом ходе, и маленькая модель не находила своё.
        1) Сервер файлов: список и поиск — двойники «Файлов» (а папку по словам «12 чёрточка снизу 2026» находят только «Файлы») — убираем в тех ходах, где
           «Файлы» есть. Чтение текста (код, настройки — «Файлы» их не читают), запись, перенос и переименование остаются.
        2) Подключено больше MCP_MANY действий — большие серверы (не плагины) ждут группой: назвали по имени, просит модель (more_tools) или
           пользовались последние 20 минут. Мало подключено — всё на виду, как было (№507)."""
        specs = self.mcp.specs()
        self._mcp_groups = {}
        if not hasattr(self.mcp, "servers_info"):
            return specs
        info = {x["name"]: x for x in self.mcp.servers_info()}
        twin = {n for n, x in info.items() if x["files"]}
        gone = MCP_FILE_TWINS if any(self.mcp.bare(x["name"]) == "read_text_file" for x in specs) else MCP_FILE_TWINS - {"read_file"}
        if twin and self.policy("files_list")[0] and time.time() - getattr(self, "_files_at", 0) < SHORT_RECENT:
            specs = [x for x in specs if not (self.mcp.server_of(x["name"]) in twin and self.mcp.bare(x["name"]) in gone)]
        if len(specs) <= MCP_MANY:
            return specs
        now, used = time.time(), self.__dict__.setdefault("_used", {})
        by = {}
        for x in specs:
            by.setdefault(self.mcp.server_of(x["name"]), []).append(x)
        out = []
        for n, xs in by.items():
            g, see = "mcp_" + n, bool(info.get(n, {}).get("plugin")) or n in twin      # плагины и сервер файлов — всегда на виду
            if not see and len(xs) >= 5:         # список групп — один и тот же в каждом ходе (кэш начала запроса)
                self._mcp_groups[g] = f"подключённая программа «{n}»: " + ", ".join(str(self.mcp.bare(x["name"])) for x in xs[:6]) + (" и др." if len(xs) > 6 else "")
            if see or len(xs) < 5 or g in set(keep) or now - used.get(g, 0) < SHORT_RECENT or mcp_named(n, text):
                out += xs
        return out

    def _short_split(self, core, text, want):
        """Ядро -> (13 частых, {группа «Короткой подсказки»: действия, которые нужны этому вопросу})."""
        for g, (title, _rx, _n) in SHORT_GROUPS.items():
            EXTRA_GROUPS[g] = title
        keep, more = [], {}
        text = re.sub(r"как\s+(?:у\s+\w+\s+)?(?:твои\s+)?дела", " ", text or "", flags=re.I)   # «как дела?» — беседа, не дела
        for x in core:
            g = SHORT_OF.get(x.get("name"))
            if g is None or x.get("name") in SHORT_CORE:
                keep.append(x)
            elif g in want or SHORT_GROUPS[g][1].search(text or ""):
                more.setdefault(g, []).append(x)
        return keep, more

    def off_note(self):
        """Что человек сам выключил в студии («Руки» → «Умения») — чтобы модель не говорила «не умею» (№144, 20.10:
        «открой сайт» — «я не могу открывать сайты», а открытие сайтов было выключено переключателем)."""
        en = (self.s.get("tools") or {}).get("enabled") or {}
        off = [n for n, v in en.items() if v is False and n in TOOLS]
        pv = self.s.get("privacy") or {}
        out = ""
        if off:
            names = "; ".join(f"{n} — «{TOOLS[n][4]}»" for n in sorted(off))
            out += ("\n\nВыключено пользователем в студии («Руки» → «Умения»; камера и экран — ещё и в «Безопасности»): " + names
                    + ". Просят это — не говори «не умею»: скажи одной фразой, что это умение выключено в настройках, и где его включить.")
        if pv.get("files") == "folder":
            out += ("\n\nВ «Безопасности» стоит замок «Файлы: только папка Dewiar»: команды терминала выключены, удалять и отправлять "
                    "можно только файлы из папки ассистента. Просят другое — скажи об этом одной фразой и где снять замок.")
        paused = self.fuse.paused()
        if paused:
            names = ", ".join(modules.title_of(k) for k in paused)
            out += (f"\n\nСейчас на паузе после сбоев (предохранитель, вернётся сам через несколько минут): {names}. Просят это — "
                    "скажи одной фразой, что эта часть временно отдыхает после ошибки и вернётся сама; остальное работает. "
                    "Если повторится — пусть нажмут жучка.")
        if pv.get("local_only"):
            out += ("\n\nВключён стоп-кран «Ничего не уходит в интернет» (студия → «Безопасность»): поиск, погода, сайты, почта, "
                    "Telegram, «Близкие» и облако сейчас недоступны — соединение наружу не откроется. Просят такое — не пробуй, "
                    "скажи одной фразой, что включён этот режим и где его выключить. Всё, что на этом компьютере, — работает.")
        return out

    def title(self, name):
        if name in TOOLS:
            return TOOLS[name][4]
        if name in SKILL_TOOLS:
            return "Навык"
        if self.mcp and self.mcp.has(name):
            return self.mcp.title(name)
        return name

    def _needs(self, name):
        """Чего не хватает инструменту (№264, 25.10: «включаю — пишет „Сохранено“, а переключатель не включается»: почта,
        Telegram, «Знания», аккаунт не подключены). -> (что сделать, раздел студии) или None."""
        m = modules.of(name)
        if m is not None and m.get("need") and not modules.ready(m, name, self.hooks, self.s):
            return m["need"]
        if name in NET_TOOLS and (self.s.get("privacy") or {}).get("local_only"):
            return "Включён стоп-кран «Ничего не уходит в интернет» — «Безопасность»", "safety"
        if name == "run_command" and (self.s.get("privacy") or {}).get("files") == "folder":
            return "Стоит замок «Файлы: только папка Dewiar» — «Безопасность»", "safety"
        return None

    def catalog(self):
        """Список инструментов для студии (включён, нужно ли подтверждение)."""
        en = ((self.s.get("tools") or {}).get("enabled") or {}) if getattr(self, "s", None) is not None else {}
        out = []
        for n, v in TOOLS.items():
            if n in ("music", "mail", "tasks", "files", "close"):   # вид для модели (шаг 4): включают и выключают узкие
                continue
            on, conf = self.policy(n)
            want = en.get(n, n not in DEFAULT_OFF)
            # почему выключено: user — сами в студии; service — служба не подключена или замок/стоп-кран
            off_by = "" if on else ("user" if not want else "service")
            need = self._needs(n) if not on else None
            if need and off_by == "user":                  # выключили сами, а служба и так не подключена — скажем и это
                off_by = "service"
            out.append({"name": n, "title": v[4], "description": v[0], "risk": v[2], "enabled": on, "confirm": conf,
                        "off_by": off_by, "core": n in SAFE_CORE, "needs": need[0] if need else "", "page": need[1] if need else ""})
        return out

    def guard(self, name, args):
        """Защита до вопроса «Выполнить?»: -> (причина запрета | None, подтверждение обязательно, текст вопроса | None).
        Опасное подтверждается, даже если в настройках подтверждение для инструмента выключено."""
        import guard
        s = getattr(self, "s", None)
        if name in ("delete_files", "close_send") and s is not None and (s.get("privacy") or {}).get("files") == "folder":
            # замок «Файлы: только папка Dewiar»: удалять и отправлять можно только то, что лежит в папке ассистента
            roots = [Path(w).expanduser().resolve() for w in guard.WORKSPACE]
            key = "paths" if name == "delete_files" else "files"
            for x in (args or {}).get(key) or []:
                fp = Path(str(x)).expanduser().resolve()
                if not any(fp == r or r in fp.parents for r in roots):
                    return (f"«{fp.name}» — вне папки ассистента, а в «Безопасности» стоит замок «Файлы: только папка Dewiar». "
                            "Снять его можно там же"), False, None
        if name in ("start_task", "tell_task") and (args or {}).get("folders"):
            # рецензия 0.83: папки задаче даёт ЧЕЛОВЕК. Модель просит их в start_task — только после «да» с перечнем папок;
            # корень диска и домашняя папка целиком — нельзя; детский режим и замок «только папка Dewiar» — нельзя вовсе
            fl = args["folders"]
            fl = [fl] if isinstance(fl, str) else [str(x) for x in fl if str(x).strip()]
            kids = self.hooks.get("kids")
            if kids is not None and kids.on():
                return "в детском режиме задача не получает папки компьютера", False, None
            home = Path.home().resolve()
            roots = [Path(w).expanduser().resolve() for w in guard.WORKSPACE]
            lock = s is not None and (s.get("privacy") or {}).get("files") == "folder"
            for x in fl:
                fp = Path(x).expanduser().resolve()
                if fp == Path(fp.anchor) or fp == home or fp in home.parents:
                    return (f"«{fp}» — это весь диск или вся домашняя папка; задаче можно дать только конкретную папку "
                            "(например, ~/Документы/Отчёты)"), False, None
                if lock and not any(fp == r or r in fp.parents for r in roots):
                    return (f"«{fp}» — вне папки ассистента, а в «Безопасности» стоит замок «Файлы: только папка Dewiar». "
                            "Снять его можно там же"), False, None
            return None, True, ("Фоновая задача получит доступ к папкам: " + "; ".join(str(Path(x).expanduser()) for x in fl)
                                + ". Читать их она будет без вопросов, менять — только с вашего разрешения."
                                + (f" А её скрипты получат {_net_note()}." if _wants_net(args) else "") + " Разрешить?")
        if name == "start_task" and _wants_net(args):
            # выпуск 5: сеть для кода задачи (песочница) даёт ЧЕЛОВЕК — только после «да»; в детском режиме — нет
            kids = self.hooks.get("kids")
            if kids is not None and kids.on():
                return "в детском режиме скрипты задачи в интернет не ходят", False, None
            return None, True, (f"Скрипты фоновой задачи получат {_net_note()} (поиск и чтение страниц у неё есть и так). "
                                "Разрешить?")
        if name in ("plugin_create", "plugin_change") and (args or {}).get("code"):
            # своя программа в плагине — только с явного «да» человека (по умолчанию плагин — страница и мост)
            what = (args.get("name") or args.get("plugin") or "").strip()
            return None, True, (f"Плагин{(' «' + what + '»') if what else ''} будет запускать свою программу на этом компьютере "
                                "(Python): читать и писать файлы в своей папке, считать, ходить в интернет. Разрешить?")
        if name == "run_command":
            v = guard.check_command(str((args or {}).get("command") or ""))
            if v["level"] == "block":
                return v["reason"], False, None
            if v["level"] == "warn":
                return None, True, f"{guard.describe_warn(v)} Выполнить: {args.get('command', '')}?"
        if name == "server_run":
            from servers import check as remote_check
            v = remote_check(str((args or {}).get("command") or ""))
            if v["level"] == "block":
                return v["reason"] + " (на сервере)", False, None
            if v["level"] == "warn":
                return None, True, f"Осторожно: {v['reason']}. На сервере «{args.get('server', '')}» выполнить: {args.get('command', '')}?"
        if name == "delete_files":
            try:
                plan = guard.plan_delete(_del_paths(args, self.hooks))
            except (guard.Blocked, ToolError) as e:
                return str(e), False, None
            return None, True, guard.describe_delete(plan)
        if name == "close_send" and (args or {}).get("files"):
            # файлы уходят другому человеку — только с подтверждением; ключи и пароли не уходят вовсе
            # (просьбу «отправь…» могла подсунуть страница или чужое сообщение)
            from settings import CONFIG_DIR
            names = []
            for x in (args or {}).get("files") or []:
                fp = Path(str(x)).expanduser().resolve()
                secret = re.search(r"(^|[\\/])(\.ssh|\.gnupg|\.password-store|keyrings?)([\\/]|$)", str(fp), re.I) \
                    or re.search(r"(^\.env(\..*)?$|^id_[a-z0-9]+$|\.(pem|key|jks|keystore|p12|pfx|kdbx)$|^provision.*\.json$)", fp.name, re.I) \
                    or Path(CONFIG_DIR).resolve() in fp.parents
                if secret:
                    return f"«{fp.name}» похож на ключ или пароль — такие файлы не отправляю", False, None
                names.append(fp.name)
            return None, True, f"Отправить {args.get('to', '')}: {', '.join(names)}?"
        if name == "lab_run" and self.hooks.get("workspace"):
            try:
                p = self.hooks["workspace"].safe(str(Path("Лаборатория") / str((args or {}).get("name") or "").lstrip("/")))
                if p.is_file() and p.suffix.lower() in (".sh", ".ps1", ".bat", ".cmd"):
                    v = guard.check_command(p.read_text(encoding="utf-8", errors="replace"), cwd=str(p.parent))
                    if v["level"] == "block":
                        return v["reason"], False, None
                    if v["level"] == "warn":
                        return None, True, f"{guard.describe_warn(v)} Запустить {p.name}?"
            except Exception:  # noqa: BLE001 — не прочитали скрипт: остаётся обычное подтверждение lab_run
                pass
        return None, False, None

    def auto_ok(self, name, args):
        """Можно без вопроса: для сервера выбрано «спрашивать только изменения» (ask="changes"), а команда только читает;
        то же для терминала этого компьютера (tools.run_ask = "changes" — человек ответил «всегда»; №1465, №1466)."""
        if name == "run_command":
            return (self.s.get("tools") or {}).get("run_ask") == "changes" and self.local_readonly(args)
        if name != "server_run":
            return False
        sv = self.hooks.get("servers")
        s = sv.find(str((args or {}).get("server") or "")) if sv else None
        if not s or s.get("ask") != "changes":
            return False
        from servers import check as remote_check
        v = remote_check(str((args or {}).get("command") or ""))
        return v["level"] == "ok" and v["readonly"]

    def local_readonly(self, args):
        """Команда терминала этого компьютера только смотрит (guard.readonly_command) — её можно разрешить «всегда»."""
        try:
            import guard as _g
            c_ = str((args or {}).get("command") or "")
            # и по настоящему месту: ссылка на ключ под безобидным именем — с вопросом (ревью 1.1.84)
            return _g.readonly_command(c_) and _g.readonly_targets_ok(c_)
        except Exception:  # noqa: BLE001
            return False

    def server_readonly(self, args):
        """Команда на сервере только смотрит (servers.check: ok и readonly) — её можно разрешить «всегда»."""
        try:
            from servers import check as remote_check
            v = remote_check(str((args or {}).get("command") or ""))
            return v["level"] == "ok" and bool(v["readonly"])
        except Exception:  # noqa: BLE001
            return False

    def describe(self, name, args):
        """Как спросить подтверждение по-человечески."""
        if name == "power":
            return {"shutdown": "Выключить компьютер", "reboot": "Перезагрузить компьютер", "sleep": "Перевести компьютер в сон",
                    "lock": "Заблокировать экран", "logout": "Выйти из системы", "cancel": "Отменить выключение"}.get(
                args.get("action"), "Питание компьютера") + "?"
        if name == "run_command":
            return f"Выполнить команду: {args.get('command', '')}?"
        if name == "server_run":
            return f"На сервере «{args.get('server', '')}» выполнить: {args.get('command', '')}?"
        if name == "look_through_camera":
            return "Включить камеру и сделать кадр?"
        if name == "create_skill":
            return f"Создать навык «{args.get('name', '')}»: {args.get('description', '')}?"
        if name == "lab_run":
            return f"Запустить в лаборатории {args.get('name', '')}?"
        if name == "channel_post":
            P = self.hooks.get("pbot_posts")
            try:
                where = ", ".join(c["title"] for c in P.chats() if c["id"] in _post_target(P, args.get("chat") or ""))
            except Exception:  # noqa: BLE001
                where = args.get("chat") or "канал"
            what = (f"опрос «{args.get('poll_question')}»" if args.get("poll_question") else f"«{(args.get('text') or '')[:160]}" + ("…»" if len(args.get("text") or "") > 160 else "»"))
            return f"Опубликовать в «{where}» {('— ' + args['when']) if args.get('when') else 'сейчас'}: {what}?"
        if name == "mailing":
            try:
                rs, _ = self.hooks["mailing"].recipients(args.get("recipients") or "list", args.get("list") or "", args.get("tag") or "")
                n = len(rs)
            except Exception:  # noqa: BLE001
                n = 0
            who = {"clients": "клиентам", "team": "сотрудникам"}.get(args.get("recipients") or "", "по списку")
            return (f"Разослать письмо «{args.get('subject', '')}» — {n} {who}, каждому своё" +
                    (" (реклама: со строкой «отписаться»)" if args.get("kind") == "ads" else "") + "?")
        if name == "money_fix":
            m = self.hooks.get("money")
            ids = [str(i) for i in (args.get("ids") or [])]
            rows = [x for x in (m.list() if m else []) if x["id"] in ids]
            what = "; ".join(_money_line(x) for x in rows[:5]) + (f" и ещё {len(rows) - 5}" if len(rows) > 5 else "")
            if (args.get("action") or "delete") == "delete":
                return f"Удалить {'запись' if len(rows) == 1 else 'записи'}: {what}?"
            ch = ", ".join(f"{ {'amount': 'сумма', 'currency': 'валюта', 'category': 'категория', 'note': 'что', 'date': 'дата', 'kind': 'вид'}[k]} → {str(args[k]).upper() if k == 'currency' else args[k]}"
                           for k in ("amount", "currency", "category", "note", "date", "kind") if args.get(k) not in (None, ""))
            return f"Исправить ({ch}): {what}?"
        if name == "site_publish":
            S = self.hooks.get("sites")
            try:
                sid = S.find(args.get("site") or "")
                n = str(args.get("name") or "").strip().lower() or S.suggest_name(sid)
                was = (S.get(sid).get("published") or {}).get("name")
                return (f"Обновить сайт «{S.get(sid)['name']}» на {n}.dewiar.pro?" if was == n else
                        f"Опубликовать сайт «{S.get(sid)['name']}» по адресу {n}.dewiar.pro? Он будет виден всем.")
            except Exception:  # noqa: BLE001
                return "Опубликовать сайт на dewiar.pro?"
        if name == "manage_email":
            act = str(args.get("action") or "").lower()
            what, trash = f"письмо {args.get('uid', '')}", True
            try:                                         # от кого и тема — чтобы человек видел, о каком письме речь
                h = self.hooks["mail"].peek(args.get("uid", ""))
                what, trash = f"письмо «{h['subject']}» от {h['from']}", h.get("trash", True)
            except Exception:  # noqa: BLE001
                pass
            if act == "forward":
                return f"Переслать {what} → {args.get('to') or '?'}?"
            if act == "spam":
                return f"Отправить в спам {what}?"
            # №1158: корзины в почте нет — письмо сотрётся совсем; так и спрашиваем, а не «уйдёт в корзину»
            return f"Удалить {what}? Оно уйдёт в «Корзину» почты." if trash else f"Удалить {what} совсем? «Корзины» в этой почте нет — восстановить не получится."
        if name == "send_email" and str(args.get("reply_to") or "").strip():
            b = " ".join(str(args.get("body") or "").split())
            to = str(args["reply_to"])
            try:                                         # №1159 (28.11): куда на самом деле уйдёт — Reply-To, иначе From
                h = self.hooks["mail"].peek(args["reply_to"])
                to = h.get("reply") or h["from"]
            except Exception:  # noqa: BLE001
                pass
            return f"Отправить ответ на {to}: «{b[:90]}{'…' if len(b) > 90 else ''}»?"
        if name == "send_email":
            to = args.get("to") or "вам самим"
            att = args.get("attachments") or []
            return f"Отправить письмо «{args.get('subject', '')}» → {to}" + (f" с вложениями ({len(att)})" if att else "") + "?"
        return f"Выполнить действие «{self.title(name)}»?"

    def ctx(self):
        """То, что получают обработчики инструментов (настройки, напоминания, навыки, крючки) — и domains.after."""
        return {"settings": self.s, "reminders": self.reminders, "skills": self.skills, **self.hooks}

    def run(self, name, args):
        """Выполнить инструмент -> текст или {"text", "image"}. Ошибки (ToolError и др.) ловит вызывающий."""
        if not self.policy(name)[0]:
            # №1240 (01.12: «проверь почту» → «инструмент read_emails выключен или неизвестен»): почта не подключена — так и
            # говорим, и куда нажать (модуль знает свою подсказку «need»), а не названием инструмента
            m = modules.of(name) if name in TOOLS else None
            if m is not None and m.get("need") and modules.feature_on(m, self.s) and not modules.ready(m, name, self.hooks, self.s):
                raise ToolError(m["need"][0])
            if m is not None and not modules.feature_on(m, self.s):
                raise ToolError(f"«{m['title']}» выключено в студии → «Возможности» — включите там, и можно")
            raise ToolError(f"инструмент {name} выключен или неизвестен")
        if name == "use_skill":
            import tools_base                           # в разговоре навык-сценарий -> «поставь задачу» (skills.task_note)
            # в задаче и в деле по расписанию («выполни сам», CALL.job) — шаги навыка, как раньше
            return self.skills.use(str(args.get("name", "")), in_task=bool(getattr(tools_base.CALL, "task", False)
                                                                            or getattr(tools_base.CALL, "job", False)),
                                   tasks=self.policy("start_task")[0])
        if name == "read_skill_file":
            return self.skills.read_file(str(args.get("name", "")), str(args.get("path", "")))
        if self.mcp and self.mcp.has(name):
            try:
                r = self._fused("mcp:" + self.mcp.server_of(name), lambda: self.mcp.call(name, args or {}))
            except Exception as e:  # noqa: BLE001
                if "outside allowed" in str(e):
                    raise ToolError(mcp_outside_hint(str(e), self.mcp.server_of(name))) from e
                raise
            self.__dict__.setdefault("_used", {})["mcp_" + self.mcp.server_of(name)] = time.time()
            return mcp_outside_hint(r, self.mcp.server_of(name)) if isinstance(r, str) else r
        # _truncated — служебная пометка llm.py об оборванном ответе, обработчикам не нужна
        args = {k: v for k, v in coerce_args(TOOLS[name][1], args).items() if not k.startswith("_trunc")}
        call = lambda: TOOLS[name][3](args or {}, self.ctx())  # noqa: E731
        g = modules.pack_of(name)
        if g is not None:                               # пользовались — группа остаётся у модели ещё 6 часов (specs)
            self.__dict__.setdefault("_used", {})[g["id"]] = time.time()
        if name in SHORT_OF:                            # «Короткая подсказка»: и группа «Мой день» / «Программа»
            self.__dict__.setdefault("_used", {})[SHORT_OF[name]] = time.time()
        m = modules.of(name)
        return call() if m is None else self._fused(m["id"], call)

    def _fused(self, key, call):
        """Вызов модуля под предохранителем: ToolError — честный ответ, не сбой; любое другое исключение — сбой модуля."""
        try:
            out = call()
        except ToolError:
            self.fuse.ok(key)
            raise
        except Exception:
            if self.fuse.fail(key):
                log.warning("🔌 предохранитель: %s — пауза %d мин после %d сбоев", key, modules.FUSE_PAUSE // 60, modules.FUSE_FAILS)
            raise
        self.fuse.ok(key)
        return out


def coerce_args(schema, args):
    """Модели нередко присылают вместо строки список или объект, вместо числа — строку («5»), вместо true — «да».
    Приводим к схеме инструмента, а не падаем с «'list' object has no attribute 'strip'»."""
    if not isinstance(args, dict):
        return {"text": str(args)} if args else {}
    props = (schema or {}).get("properties") or {}
    out = dict(args)
    # нужное поле названо иначе ({"q": …} вместо {"query": …}) — единственный чужой ключ отдаём недостающему полю
    missing = [k for k in (schema or {}).get("required") or [] if k not in out]
    unknown = [k for k in out if k not in props and not k.startswith("_")]
    if props and len(missing) == 1 and len(unknown) == 1:
        out[missing[0]] = out.pop(unknown[0])
    args = dict(out)
    for k, v in args.items():
        want = (props.get(k) or {}).get("type")
        if want == "string" or (want is None and isinstance(v, list) and k in ("plan", "summary", "content", "text", "fact", "question", "reason", "query")):
            if isinstance(v, list):
                items = [x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in v]
                if k == "plan":
                    items = [x if re.match(r"^\s*([-*]\s*\[|#)", x) else f"- [ ] {x.lstrip('-* ').strip()}" for x in items]
                out[k] = "\n".join(items) if k in ("plan", "content", "text", "summary") else " ".join(items)
            elif isinstance(v, dict):
                out[k] = json.dumps(v, ensure_ascii=False, indent=1)
            elif v is None:
                out[k] = ""
            elif not isinstance(v, str):
                out[k] = str(v).lower() if isinstance(v, bool) else str(v)
        elif want in ("integer", "number") and isinstance(v, str):
            try:
                out[k] = int(float(v.replace(",", "."))) if want == "integer" else float(v.replace(",", "."))
            except ValueError:
                out.pop(k)
        elif want == "boolean" and isinstance(v, str):
            out[k] = v.strip().lower() in ("true", "1", "да", "yes")
    return out

