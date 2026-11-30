"""Плагин «Кафе и ресторан» — MCP-сервер (stdio). Первый набор для бизнеса (владелец 30.11: «алгоритм для ресторана и
нужные QR-коды и всё необходимое — в плагине»; «по максимуму — лучше потом что-то скрыть»).

Заведение живёт на сервере dewiar.pro (server/dwrapp/cloud/venue.php): компьютер владельца может быть выключен, а гость
за столом — нет. Здесь — то, что видит и делает владелец:

  • cafe_page   — всё для страницы плагина: настройки заведения (черновик здесь же, в DEWIAR_PLUGIN_DATA/venue.json) и
                  «Сегодня» с сервера (вызовы по столам, время ответа, заказы, оценки, официанты, подписчики бота);
  • cafe_save   — сохранить заведение и опубликовать (меню, столы, кнопки гостя, Wi-Fi…) — /venue/save;
  • cafe_menu   — разобрать меню из текста или файла (PDF, Word, фото — текст из файла достаёт ядро Dewiar: knowledge,
                  ocr) моделью облака Dewiar в разделы, блюда, цены, граммовку, метки; владелец правит и сохраняет;
  • cafe_translate — английское меню (те же блюда и номера) для гостей-иностранцев;
  • cafe_tg / cafe_staff / cafe_news — бот заведения, официанты, новость подписчикам;
  • cafe_today  — для Лиры голосом: «как дела в кафе?» — вызовы, заказы, оценки, кто ждёт;
  • cafe_stop   — стоп-лист голосом: «Лира, борщ закончился» / «борщ снова есть».

Вход в облако — DEWIAR_CLOUD_URL и DEWIAR_CLOUD_KEY (core/mcp.py даёт их только встроенным плагинам из CLOUD_PLUGINS)."""

import base64
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

DATA = Path(os.environ.get("DEWIAR_PLUGIN_DATA") or Path.home() / ".dewiar-cafe")
DATA.mkdir(parents=True, exist_ok=True)
DRAFT = DATA / "venue.json"            # заведение, как его видит владелец (и до публикации)
LAST = DATA / "today.json"             # последний ответ сервера — Лире голосом, если облако не ответило
TAGS = ("hit", "new", "veg", "vegan", "spicy", "gf", "kids", "lent")
TAG_WORDS = {"хит": "hit", "новинка": "new", "вегетарианск": "veg", "без мяса": "veg", "веган": "vegan", "остр": "spicy",
             "без глютена": "gf", "детск": "kids", "постн": "lent"}
DEF = {"name": "", "about": "", "hours": "", "address": "", "phone": "", "wifi": "", "wifi_pass": "", "note": "", "currency": "₽",
       "color": "#2f6b5a", "tables": 10, "menu": [], "menu_en": [], "name_en": "", "about_en": "", "waiter": True, "bill": True,
       "order": True, "ask": True, "rate": True, "stay": True, "on": True}


class CafeError(Exception):
    pass


# ---------------- хранение ----------------

def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(p, data):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def draft():
    return {**DEF, **load(DRAFT, {})}


# ---------------- облако ----------------

def cloud(path, body=None, timeout=30):
    """Запрос к облаку Dewiar от имени владельца -> dict; ошибка облака — CafeError словами."""
    import httpx
    base, key = os.environ.get("DEWIAR_CLOUD_URL", ""), os.environ.get("DEWIAR_CLOUD_KEY", "")
    if not (base and key):
        raise CafeError("нужен вход в облако Dewiar — студия → «Мозг» → «Dewiar Облако» (аккаунт dewiar.pro или ключ). "
                        "Заведение живёт на сервере: гость сканирует QR, даже когда компьютер выключен")
    try:
        h = {"Authorization": "Bearer " + key}
        r = httpx.post(base + path, headers=h, json=body, timeout=timeout) if body is not None else httpx.get(base + path, headers=h, timeout=timeout)
    except httpx.HTTPError as e:
        raise CafeError("нет связи с облаком Dewiar — проверьте интернет") from e
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or not isinstance(d, dict):
        msg = ((d.get("error") or {}).get("message") if isinstance(d, dict) and isinstance(d.get("error"), dict) else "") or f"облако ответило ошибкой {r.status_code}"
        raise CafeError(msg)
    return d


def ask_model(system, user, max_tokens=6000):
    d = cloud("/chat/completions", {"model": "chat", "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                                    "max_tokens": max_tokens, "temperature": 0.1, "stream": False}, timeout=180)
    txt = str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
    return re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()


def json_of(txt):
    """JSON из ответа модели: целиком, из ```json … ``` или от первой { до последней }."""
    m = re.search(r"```(?:json)?\s*(.+?)```", txt, re.S)
    for cand in ([m.group(1)] if m else []) + [txt, txt[txt.find("{"):txt.rfind("}") + 1] if "{" in txt else ""]:
        try:
            v = json.loads(cand)
            if isinstance(v, (dict, list)):
                return v
        except ValueError:
            continue
    return None


# ---------------- меню ----------------

def clean_menu(m):
    """Меню в виде сервера: [{n, items: [{n, d, p, w, a, t, off}]}] — лишнее отбрасываем, метки — только известные."""
    out = []
    for s in (m or [])[:40] if isinstance(m, list) else []:
        if not isinstance(s, dict):
            continue
        items = []
        for it in (s.get("items") or [])[:200]:
            if not isinstance(it, dict) or not str(it.get("n") or "").strip():
                continue
            tags = []
            for t in it.get("t") or []:
                t = str(t).strip().lower()
                t = t if t in TAGS else next((v for k, v in TAG_WORDS.items() if k in t), "")
                if t and t not in tags:
                    tags.append(t)
            p = str(it.get("p") if it.get("p") is not None else "").strip()
            items.append({"n": str(it["n"]).strip()[:90], "d": str(it.get("d") or "").strip()[:300], "p": p[:24],
                          "w": str(it.get("w") or "").strip()[:24], "a": str(it.get("a") or "").strip()[:160], "t": tags, "off": bool(it.get("off"))})
        if items:
            out.append({"n": str(s.get("n") or "Меню").strip()[:60], "items": items})
    return out


MENU_SYS = ("Ты разбираешь меню кафе или ресторана в JSON. Ответь ТОЛЬКО JSON вида "
            '{"sections":[{"n":"Раздел","items":[{"n":"Блюдо","d":"описание или состав","p":"цена числом","w":"выход: 250 г / 300 мл",'
            '"a":"аллергены, если указаны","t":["метки"]}]}]}. '
            "Метки — только из списка: hit (хит, рекомендуем, шеф советует), new (новинка), veg (вегетарианское, без мяса), "
            "vegan (веганское), spicy (острое, перец, чили), gf (без глютена), kids (детское), lent (постное). "
            "Ничего не выдумывай: нет цены, описания или выхода в тексте — оставь пусто. Цена — только число, без валюты. "
            "Сохрани порядок разделов и блюд, названия — как в меню. Мусор (адреса, телефоны, рекламу) пропусти.")


def text_of_file(name, b64):
    """Текст меню из файла: PDF и Word — knowledge.extract (скан PDF и фото — распознавание текста ядра)."""
    raw = base64.b64decode(b64.split(",", 1)[-1])
    if len(raw) > 25 * 1024 * 1024:
        raise CafeError("файл больше 25 МБ — пришлите меню поменьше или текстом")
    ext = (Path(name or "menu").suffix or ".txt").lower()
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / ("menu" + ext)
        f.write_bytes(raw)
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".heic"):
            try:
                import ocr
                return ocr.ocr_image(raw)
            except Exception as e:  # noqa: BLE001
                raise CafeError("с фото текст не прочитался: " + str(e)[:200] + ". Скопируйте меню текстом или пришлите PDF") from e
        try:
            from knowledge import extract
            t = extract(f) or ""
        except Exception as e:  # noqa: BLE001
            raise CafeError("файл не прочитался: " + str(e)[:200]) from e
        if ext == ".pdf" and len(t.strip()) < 40:
            try:
                import ocr
                t = ocr.ocr_pdf(str(f), pages="1-6")
            except Exception as e:  # noqa: BLE001
                raise CafeError("это скан PDF, а распознавание текста не вышло: " + str(e)[:160]) from e
        return t


def parse_menu(text="", name="", b64=""):
    """Текст или файл -> меню разделами. Длинное меню — кусками по ~6000 знаков (разделы с тем же именем склеиваются)."""
    if b64:
        text = text_of_file(name, b64)
    text = re.sub(r"[ \t]+", " ", str(text or "")).strip()
    if len(text) < 10:
        raise CafeError("в меню нет текста — вставьте его или пришлите файл")
    parts, cur = [], ""
    for para in re.split(r"\n\s*\n|\n(?=[A-ZА-ЯЁ][^\n]{0,40}\n)", text):
        if len(cur) + len(para) > 6000 and cur:
            parts.append(cur)
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        parts.append(cur)
    menu = []
    for chunk in parts[:12]:
        v = json_of(ask_model(MENU_SYS, chunk))
        secs = clean_menu((v or {}).get("sections") if isinstance(v, dict) else v)
        for s in secs:
            same = next((x for x in menu if x["n"].lower() == s["n"].lower()), None)
            if same:
                same["items"] += s["items"]
            else:
                menu.append(s)
    if not menu:
        raise CafeError("модель не разобрала меню — попробуйте вставить текст, по блюду в строке с ценой")
    return {"menu": menu, "dishes": sum(len(s["items"]) for s in menu), "sections": len(menu)}


TR_SYS = ("Translate this restaurant menu JSON from Russian into natural English for foreign guests. Keep EXACTLY the same "
          "structure, order and number of sections and items; translate only the values of n (names), d (descriptions), "
          "w (portion: «250 г» -> «250 g», «300 мл» -> «300 ml») and a (allergens). Dish names: translate the meaning, keep "
          "well-known names (Borscht, Pelmeni, Syrniki, Carbonara). Answer ONLY JSON: {\"sections\": [...]}.")


def translate(menu=None):
    d = draft()
    menu = clean_menu(menu) if menu else d["menu"]
    if not menu:
        raise CafeError("сначала меню — потом перевод")
    out = []
    for s in menu:                                 # по разделу за раз: структура не теряется даже у большого меню
        slim = {"sections": [{"n": s["n"], "items": [{"n": i["n"], "d": i["d"], "w": i["w"], "a": i["a"]} for i in s["items"]]}]}
        v = json_of(ask_model(TR_SYS, json.dumps(slim, ensure_ascii=False), max_tokens=5000)) or {}
        es = ((v.get("sections") if isinstance(v, dict) else v) or [{}])[0]
        items = es.get("items") if isinstance(es, dict) else None
        if not isinstance(items, list) or len(items) != len(s["items"]):
            raise CafeError(f"перевод раздела «{s['n']}» сбился — попробуйте ещё раз")
        out.append({"n": str(es.get("n") or s["n"])[:60], "items": [{**i, "n": str(e.get("n") or i["n"])[:90], "d": str(e.get("d") or "")[:300],
                                                                     "w": str(e.get("w") or i["w"])[:24], "a": str(e.get("a") or "")[:160]}
                                                                    for i, e in zip(s["items"], items)]})
    name_en = d.get("name_en") or ""
    if d.get("about") and not d.get("about_en"):
        v = json_of(ask_model('Translate into natural English. Answer ONLY JSON {"name": "...", "about": "..."}; keep the venue name '
                              "as a proper name (transliterate if it has no meaning).", json.dumps({"name": d["name"], "about": d["about"]}, ensure_ascii=False), 800)) or {}
        name_en, d["about_en"] = str(v.get("name") or name_en)[:60], str(v.get("about") or "")[:800]
    d.update(menu=menu, menu_en=out, name_en=name_en)
    save(DRAFT, d)
    return {"menu_en": out, "name_en": name_en, "about_en": d.get("about_en", "")}


# ---------------- заведение ----------------

def publish(cfg=None):
    d = draft()
    if cfg:
        for k in DEF:
            if k in cfg:
                d[k] = clean_menu(cfg[k]) if k in ("menu", "menu_en") else cfg[k]
    if d["menu_en"] and (len(d["menu_en"]) != len(d["menu"]) or any(len(a["items"]) != len(b["items"]) for a, b in zip(d["menu"], d["menu_en"]))):
        d["menu_en"] = []                           # меню поменяли — старый перевод больше не совпадает блюдо в блюдо
    save(DRAFT, d)
    if not str(d.get("name") or "").strip():
        return {"draft": d, "published": False, "need": "name"}
    v = cloud("/venue/save", {"cfg": d})
    save(LAST, v)
    return {"draft": d, "published": True, "venue": v}


def page():
    d = draft()
    v, err = None, ""
    try:
        v = cloud("/venue/get", {})
        if v.get("none"):
            v = None
        else:
            save(LAST, v)
    except CafeError as e:
        err = str(e)
    has_cloud = bool(os.environ.get("DEWIAR_CLOUD_URL") and os.environ.get("DEWIAR_CLOUD_KEY"))
    steps = {"name": bool(d["name"]), "menu": bool(d["menu"]), "tables": bool(v), "staff": bool(v and v.get("staff")),
             "stay": bool(v and v.get("bot"))}
    return {"draft": d, "venue": v, "error": err, "cloud": has_cloud, "steps": steps, "qrlib": "qrlib" in QR_CACHE}


QR_CACHE = {}


def qrlib():
    """Генератор QR из самой программы (ui/assets/qrcode.js) — страница плагина без сети рисует QR сама."""
    if "qrlib" not in QR_CACHE:
        core = next((Path(p) for p in (os.environ.get("PYTHONPATH") or "").split(os.pathsep) if p and (Path(p) / "engine.py").exists()),
                    Path(__file__).resolve().parents[3] / "core")
        f = core.parent / "ui" / "assets" / "qrcode.js"
        QR_CACHE["qrlib"] = f.read_text(encoding="utf-8") if f.exists() else ""
    return {"js": QR_CACHE["qrlib"]}


def today():
    """Для Лиры голосом — коротко и по делу."""
    try:
        v = cloud("/venue/get", {})
        save(LAST, v)
        fresh = True
    except CafeError as e:
        v, fresh = load(LAST, {}), False
        if not v:
            raise
        v["note"] = f"облако не ответило ({e}) — это данные последней проверки"
    if v.get("none"):
        return {"say": "Заведение ещё не настроено — откройте плагин «Кафе и ресторан» в студии: там четыре шага."}
    t = v.get("today") or {}
    wait = [c for c in v.get("calls") or [] if not c.get("took") and time.time() - c.get("ts", 0) < 900]
    low = [n for n in v.get("notes") or [] if 0 < n.get("stars", 0) <= 3 and n.get("ts", 0) > time.time() - 86400]
    return {"fresh": fresh, "calls": t.get("calls", 0), "orders": t.get("orders", 0), "orders_sum": t.get("sum", 0),
            "waiting_now": [{"table": c["t"], "what": c["kind"], "min": round((time.time() - c["ts"]) / 60)} for c in wait],
            "answer_avg_sec": t.get("resp_avg"), "busiest_tables": (t.get("by_table") or [])[:3], "lira_answers": t.get("asks", 0),
            "rating_30d": v.get("rating"), "ratings": v.get("ratings", 0), "low_today": [{"table": n["t"], "stars": n["stars"], "text": n["text"]} for n in low],
            "staff": [s["name"] for s in v.get("staff") or []], "bot": v.get("bot") or "", "guests_in_bot": v.get("guests", 0), **({"note": v["note"]} if v.get("note") else {})}


def stop(item, on=False):
    """Стоп-лист голосом: найти блюдо по словам и отметить «сегодня нет» (on=False) или снова есть (on=True)."""
    d = draft()
    if not d["menu"]:
        raise CafeError("меню ещё нет — добавьте его в плагине «Кафе и ресторан»")
    words = [w for w in re.findall(r"[\wё]+", str(item or "").lower()) if len(w) > 2]
    if not words:
        raise CafeError("какое блюдо?")
    stem = lambda w: w[:max(3, len(w) - 2)]  # noqa: E731
    best, score = None, 0
    for s in d["menu"]:
        for it in s["items"]:
            name = it["n"].lower()
            sc = sum(1 for w in words if stem(w) in name)
            if sc > score:
                best, score = it, sc
    if not best:
        raise CafeError(f"в меню нет «{item}»")
    best["off"] = not bool(on)
    r = publish({"menu": d["menu"]})
    return {"dish": best["n"], "now": "сегодня нет — гости видят «Сегодня нет», Лира его не советует" if best["off"] else "снова в меню",
            "published": r.get("published")}


# ---------------- MCP ----------------

def _t(name, desc, props=None, req=None, title="", page=False, ro=True):
    return {"name": name, "description": desc, "annotations": {"readOnlyHint": ro, "title": title or name},
            **({"_meta": {"dewiar/page": True}} if page else {}),
            "inputSchema": {"type": "object", "properties": props or {}, **({"required": req} if req else {})}}


TOOLS = [
    _t("cafe_today", "Как дела в заведении сегодня: сколько раз звали официанта и просили счёт, заказы и сумма, кто ждёт прямо "
       "сейчас (стол и сколько минут), среднее время ответа официантов, самые занятые столы, оценки гостей (средняя за 30 дней и "
       "плохие за сутки с текстом), сколько ответила Лира гостям. Для вопросов «как дела в кафе», «кто ждёт», «какие отзывы».",
       title="Как дела в заведении"),
    _t("cafe_stop", "Стоп-лист: блюдо закончилось (on=false) или снова есть (on=true). item — название словами («борщ», «стейк "
       "из лосося»). Гости сразу видят «Сегодня нет», Лира у стола его не советует.",
       {"item": {"type": "string"}, "on": {"type": "boolean"}}, ["item"], title="Стоп-лист", ro=False),
    _t("cafe_page", "Всё для страницы плагина.", title="Страница", page=True),
    _t("cafe_qrlib", "Генератор QR для страницы.", title="QR", page=True),
    _t("cafe_save", "Сохранить и опубликовать заведение (страница плагина).", {"cfg": {"type": "object"}}, title="Опубликовать", page=True, ro=False),
    _t("cafe_menu", "Разобрать меню из текста или файла (страница плагина).", {"text": {"type": "string"}, "name": {"type": "string"},
       "b64": {"type": "string"}}, title="Разобрать меню", page=True),
    _t("cafe_translate", "Английское меню для гостей (страница плагина).", {"menu": {"type": "array"}}, title="Перевести", page=True),
    _t("cafe_tg", "Подключить бота заведения токеном из @BotFather или отключить (token: \"\").", {"token": {"type": "string"}},
       title="Бот заведения", page=True, ro=False),
    _t("cafe_staff", "Официанты: убрать (remove: chat) или новый QR для персонала (new_code: true).", {"remove": {"type": "string"},
       "new_code": {"type": "boolean"}}, title="Официанты", page=True, ro=False),
    _t("cafe_news", "Новость подписчикам бота (test: true — сначала себе и официантам).", {"text": {"type": "string"}, "test": {"type": "boolean"}},
       ["text"], title="Новость гостям", page=True, ro=False),
]


def call(name, a):
    if name == "cafe_today":
        return today()
    if name == "cafe_stop":
        return stop(a.get("item"), bool(a.get("on")))
    if name == "cafe_page":
        return page()
    if name == "cafe_qrlib":
        return qrlib()
    if name == "cafe_save":
        return publish(a.get("cfg") or {})
    if name == "cafe_menu":
        return parse_menu(str(a.get("text") or ""), str(a.get("name") or ""), str(a.get("b64") or ""))
    if name == "cafe_translate":
        return translate(a.get("menu"))
    if name == "cafe_tg":
        v = cloud("/venue/tg", {"token": str(a.get("token") or "").strip()})
        save(LAST, v)
        return v
    if name == "cafe_staff":
        body = {k: a[k] for k in ("remove", "new_code") if a.get(k) not in (None, "")}
        v = cloud("/venue/staff", body)
        save(LAST, v)
        return v
    if name == "cafe_news":
        return cloud("/venue/news", {"text": str(a.get("text") or ""), "test": bool(a.get("test"))}, timeout=60)
    raise ValueError("нет такого действия")


def handle(msg):
    m, i = msg.get("method"), msg.get("id")
    if i is None:
        return None
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": (msg.get("params") or {}).get("protocolVersion", "2024-11-05"),
                                                       "capabilities": {"tools": {}}, "serverInfo": {"name": "dewiar-cafe", "version": "1.0"}}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": TOOLS}}
    if m == "tools/call":
        p = msg.get("params") or {}
        try:
            res = call(p.get("name"), p.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
        except (CafeError, ValueError) as e:
            return {"jsonrpc": "2.0", "id": i, "result": {"isError": True, "content": [{"type": "text", "text": f"Ошибка: {e}"}]}}
        except Exception as e:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": i, "result": {"isError": True, "content": [{"type": "text", "text": f"Ошибка: {str(e)[:300]}"}]}}
    if m == "ping":
        return {"jsonrpc": "2.0", "id": i, "result": {}}
    return {"jsonrpc": "2.0", "id": i, "error": {"code": -32601, "message": "нет такого метода"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            r = handle(json.loads(line))
        except ValueError:
            continue
        if r is not None:
            sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
