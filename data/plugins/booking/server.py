"""Плагин «Запись к мастеру» — MCP-сервер (stdio). Второй набор для бизнеса (владелец 30.11: «подумать, в какие ещё виды
бизнесов мы можем внедрять Лиру уже сегодня»): салоны и барбершопы, маникюр, массаж, репетиторы и тренеры, частные врачи,
автосервисы — везде услуги с ценой и длительностью, мастера, расписание и напоминания.

Запись живёт на сервере dewiar.pro (server/dwrapp/cloud/booking.php): клиент записывается в 23:40, когда компьютер
владельца выключен. Здесь — то, что видит и делает владелец:

  • book_page     — всё для страницы плагина: настройки (черновик — DEWIAR_PLUGIN_DATA/place.json) и расписание с сервера;
  • book_save     — сохранить место, услуги, мастеров и часы и опубликовать — /booking/save;
  • book_services — разобрать прайс из текста или файла (PDF, Word, фото) в услуги с ценой и длительностью;
  • book_visit    — запись: пришёл / не пришёл / подтвердить / отменить;
  • book_block    — закрыть время: выходной мастера, перерыв, запись, принятая по телефону («Анна завтра не работает»);
  • book_tg / book_staff — бот места и мастера в нём;
  • book_day      — для Лиры голосом: «кто сегодня записан?», «что у Анны завтра?».

Вход в облако — DEWIAR_CLOUD_URL и DEWIAR_CLOUD_KEY (core/mcp.py даёт их только встроенным плагинам из CLOUD_PLUGINS)."""

import base64
import datetime as dt
import json
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path

DATA = Path(os.environ.get("DEWIAR_PLUGIN_DATA") or Path.home() / ".dewiar-booking")
DATA.mkdir(parents=True, exist_ok=True)
DRAFT = DATA / "place.json"
LAST = DATA / "day.json"
WEEK = {str(d): (["10:00", "20:00"] if d < 6 else ["10:00", "18:00"] if d == 6 else None) for d in range(1, 8)}
DEF = {"name": "", "about": "", "address": "", "phone": "", "note": "", "currency": "₽", "color": "#7a4a8c", "tz": 180, "week": WEEK,
       "services": [], "masters": [], "step": 30, "lead": 60, "days": 21, "ask": True, "on": True}
STATE = {"new": "ждёт подтверждения", "ok": "подтверждена", "done": "пришёл", "noshow": "не пришёл", "cancel": "отменена"}


class BookError(Exception):
    pass


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(p, data):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def local_tz():
    """Часовой пояс этого компьютера, минуты от UTC — место обычно там же, где владелец."""
    off = dt.datetime.now().astimezone().utcoffset()
    return int(off.total_seconds() // 60) if off is not None else 180


def draft():
    d = {**DEF, "tz": local_tz(), **load(DRAFT, {})}
    return d


# ---------------- облако ----------------

def cloud(path, body=None, timeout=30):
    import httpx
    base, key = os.environ.get("DEWIAR_CLOUD_URL", ""), os.environ.get("DEWIAR_CLOUD_KEY", "")
    if not (base and key):
        raise BookError("нужен вход в облако Dewiar — студия → «Мозг» → «Dewiar Облако» (аккаунт dewiar.pro или ключ). "
                        "Запись живёт на сервере: клиент записывается, даже когда компьютер выключен")
    try:
        h = {"Authorization": "Bearer " + key}
        r = httpx.post(base + path, headers=h, json=body, timeout=timeout) if body is not None else httpx.get(base + path, headers=h, timeout=timeout)
    except httpx.HTTPError as e:
        raise BookError("нет связи с облаком Dewiar — проверьте интернет") from e
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or not isinstance(d, dict):
        msg = ((d.get("error") or {}).get("message") if isinstance(d, dict) and isinstance(d.get("error"), dict) else "") or f"облако ответило ошибкой {r.status_code}"
        raise BookError(msg)
    return d


def ask_model(system, user, max_tokens=5000):
    d = cloud("/chat/completions", {"model": "chat", "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                                    "max_tokens": max_tokens, "temperature": 0.1, "stream": False}, timeout=180)
    txt = str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
    return re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()


def json_of(txt):
    m = re.search(r"```(?:json)?\s*(.+?)```", txt, re.S)
    for cand in ([m.group(1)] if m else []) + [txt, txt[txt.find("{"):txt.rfind("}") + 1] if "{" in txt else ""]:
        try:
            v = json.loads(cand)
            if isinstance(v, (dict, list)):
                return v
        except ValueError:
            continue
    return None


# ---------------- услуги ----------------

def clean_services(lst):
    out = []
    for s in (lst or [])[:120] if isinstance(lst, list) else []:
        if not isinstance(s, dict) or not str(s.get("n") or "").strip():
            continue
        try:
            mins = int(float(str(s.get("min") or 60).replace(",", ".")))
        except ValueError:
            mins = 60
        out.append({"n": str(s["n"]).strip()[:80], "d": str(s.get("d") or "").strip()[:300], "p": str(s.get("p") if s.get("p") is not None else "").strip()[:24],
                    "min": max(10, min(600, mins)), "cat": str(s.get("cat") or "").strip()[:40], **({"est": True} if s.get("est") else {})})
    return out


SVC_SYS = ("Ты разбираешь прайс-лист салона, барбершопа, студии, кабинета или сервиса в JSON для онлайн-записи. Ответь ТОЛЬКО JSON вида "
           '{"services":[{"cat":"Раздел","n":"Услуга","d":"коротко, что входит","p":"цена числом или «от 1500»","min":60,"est":false}]}. '
           "min — длительность в минутах. Если в тексте её нет — поставь обычную для такой услуги (стрижка мужская 45, женская 60, "
           "окрашивание 120–180, маникюр 90, массаж спины 40, урок 60) и est: true — владелец проверит. Остальное не выдумывай: "
           "нет цены или описания — оставь пусто. Сохрани порядок и названия как в прайсе. Мусор (адреса, телефоны, рекламу) пропусти.")


def text_of_file(name, b64):
    raw = base64.b64decode(b64.split(",", 1)[-1])
    if len(raw) > 25 * 1024 * 1024:
        raise BookError("файл больше 25 МБ — пришлите прайс поменьше или текстом")
    ext = (Path(name or "price").suffix or ".txt").lower()
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / ("price" + ext)
        f.write_bytes(raw)
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".heic"):
            try:
                import ocr
                return ocr.ocr_image(raw)
            except Exception as e:  # noqa: BLE001
                raise BookError("с фото текст не прочитался: " + str(e)[:200] + ". Скопируйте прайс текстом или пришлите PDF") from e
        try:
            from knowledge import extract
            t = extract(f) or ""
        except Exception as e:  # noqa: BLE001
            raise BookError("файл не прочитался: " + str(e)[:200]) from e
        if ext == ".pdf" and len(t.strip()) < 40:
            try:
                import ocr
                t = ocr.ocr_pdf(str(f), pages="1-6")
            except Exception as e:  # noqa: BLE001
                raise BookError("это скан PDF, а распознавание текста не вышло: " + str(e)[:160]) from e
        return t


def parse_services(text="", name="", b64=""):
    if b64:
        text = text_of_file(name, b64)
    text = re.sub(r"[ \t]+", " ", str(text or "")).strip()
    if len(text) < 6:
        raise BookError("в прайсе нет текста — вставьте его или пришлите файл")
    out = []
    for i in range(0, min(len(text), 36000), 6000):
        v = json_of(ask_model(SVC_SYS, text[i:i + 6000]))
        out += clean_services((v or {}).get("services") if isinstance(v, dict) else v)
    if not out:
        raise BookError("модель не разобрала прайс — вставьте текст: по услуге в строке, с ценой")
    return {"services": out, "count": len(out), "guessed": sum(1 for s in out if s.get("est"))}


# ---------------- место ----------------

def clean_masters(lst, n_svc):
    out, seen = [], set()
    for m in (lst or [])[:30] if isinstance(lst, list) else []:
        if not isinstance(m, dict) or not str(m.get("n") or "").strip():
            continue
        mid = str(m.get("id") or "")
        if not re.fullmatch(r"[a-z0-9]{2,12}", mid) or mid in seen:
            mid = "m" + secrets.token_hex(4)          # один раз и навсегда: к нему привязан мастер в боте
        seen.add(mid)
        out.append({"id": mid, "n": str(m["n"]).strip()[:40], "role": str(m.get("role") or "").strip()[:60],
                    "svcs": sorted({int(i) for i in (m.get("svcs") or []) if str(i).lstrip("-").isdigit() and 0 <= int(i) < n_svc}),
                    "week": m.get("week") if isinstance(m.get("week"), dict) else None})
    return out


def publish(cfg=None):
    d = draft()
    for k in DEF:
        if cfg and k in cfg:
            d[k] = cfg[k]
    d["services"] = clean_services(d["services"])
    d["masters"] = clean_masters(d["masters"], len(d["services"]))
    save(DRAFT, d)
    if not str(d.get("name") or "").strip():
        return {"draft": d, "published": False, "need": "name"}
    v = cloud("/booking/save", {"cfg": {k: v for k, v in d.items()}})
    save(LAST, v)
    return {"draft": d, "published": True, "place": v}


def page():
    d = draft()
    v, err = None, ""
    try:
        v = cloud("/booking/get", {})
        if v.get("none"):
            v = None
        else:
            save(LAST, v)
    except BookError as e:
        err = str(e)
    return {"draft": d, "place": v, "error": err, "cloud": bool(os.environ.get("DEWIAR_CLOUD_URL") and os.environ.get("DEWIAR_CLOUD_KEY")),
            "qrlib": "qrlib" in QR_CACHE}


QR_CACHE = {}


def qrlib():
    if "qrlib" not in QR_CACHE:
        core = next((Path(p) for p in (os.environ.get("PYTHONPATH") or "").split(os.pathsep) if p and (Path(p) / "engine.py").exists()),
                    Path(__file__).resolve().parents[3] / "core")
        f = core.parent / "ui" / "assets" / "qrcode.js"
        QR_CACHE["qrlib"] = f.read_text(encoding="utf-8") if f.exists() else ""
    return {"js": QR_CACHE["qrlib"]}


# ---------------- голосом ----------------

RU_WD = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]


def when_of(day, tz):
    """«сегодня», «завтра», «послезавтра», «пятница», «5 декабря», «2026-12-05» -> YYYY-MM-DD (по времени места)."""
    now = dt.datetime.now(dt.timezone(dt.timedelta(minutes=tz))).date()
    s = str(day or "").strip().lower()
    if not s or s in ("сегодня", "today"):
        return now.isoformat()
    if s in ("завтра", "tomorrow"):
        return (now + dt.timedelta(days=1)).isoformat()
    if s == "послезавтра":
        return (now + dt.timedelta(days=2)).isoformat()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    for i, w in enumerate(RU_WD):                  # «пятница» — ближайшая пятница (сегодня пятница — сегодня)
        if s.startswith(w[:3]) or s.startswith("в " + w[:3]) or s.startswith("во " + w[:3]):
            return (now + dt.timedelta(days=(i - now.weekday()) % 7)).isoformat()
    m = re.match(r"(\d{1,2})\s*([а-я]+)", s)
    mons = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
    if m:
        mi = next((i for i, x in enumerate(mons) if m.group(2).startswith(x[:3])), None)
        if mi is not None:
            y = now.year + (1 if (mi + 1, int(m.group(1))) < (now.month, now.day) else 0)
            return dt.date(y, mi + 1, int(m.group(1))).isoformat()
    raise BookError(f"не поняла день «{day}» — скажите «сегодня», «завтра», день недели или дату")


def master_id(d, name):
    if not str(name or "").strip():
        return ""
    words = [w[:max(3, len(w) - 2)] for w in re.findall(r"[\wё]+", str(name).lower()) if len(w) > 2]
    for m in d["masters"]:
        if any(w in m["n"].lower() for w in words):
            return m["id"]
    raise BookError(f"мастера «{name}» нет — есть: " + ", ".join(m["n"] for m in d["masters"]) if d["masters"] else "мастера ещё не добавлены")


def day(when="", master=""):
    """Для Лиры голосом: записи на день — время, клиент, услуга, мастер, состояние."""
    d = draft()
    try:
        v = cloud("/booking/get", {})
        save(LAST, v)
        fresh = True
    except BookError as e:
        v, fresh = load(LAST, {}), False
        if not v:
            raise
        v["note"] = f"облако не ответило ({e}) — это данные последней проверки"
    if v.get("none"):
        return {"say": "Запись ещё не настроена — откройте плагин «Запись к мастеру» в студии: там пять шагов."}
    tz = int(v.get("tz") or d["tz"])
    iso = when_of(when, tz)
    d0 = int(dt.datetime.fromisoformat(iso).replace(tzinfo=dt.timezone.utc).timestamp()) - tz * 60
    mid = master_id(d, master)
    svcs, names = d["services"], {m["id"]: m["n"] for m in d["masters"]}
    out = []
    for x in v.get("visits") or []:
        if not (d0 <= x["start"] < d0 + 86400) or x["state"] == "cancel" or (mid and x["master"] != mid):
            continue
        t = dt.datetime.fromtimestamp(x["start"] + tz * 60, dt.timezone.utc).strftime("%H:%M")
        if x["svc"] < 0:
            out.append({"time": t, "closed": x["name"], "min": x["dur"] // 60, **({"master": names[x["master"]]} if x["master"] in names else {})})
            continue
        out.append({"time": t, "client": x["name"], "phone": x["phone"], "service": (svcs[x["svc"]]["n"] if 0 <= x["svc"] < len(svcs) else ""),
                    **({"master": names[x["master"]]} if x["master"] in names else {}), "state": STATE.get(x["state"], x["state"]), **({"note": x["note"]} if x["note"] else {})})
    m = v.get("month") or {}
    return {"day": iso, "fresh": fresh, "visits": out, "count": sum(1 for x in out if "client" in x),
            "month": {"came": m.get("done", 0), "no_show": m.get("noshow", 0), "cancelled": m.get("cancel", 0)}, **({"note": v["note"]} if v.get("note") else {})}


def block(when="", master="", start="", end="", label=""):
    d = draft()
    v = load(LAST, {}) or {}
    iso = when_of(when, int(v.get("tz") or d["tz"]))
    r = cloud("/booking/block", {"date": iso, "master": master_id(d, master), "from": start or "00:00", "to": end or "24:00", "label": label or "Закрыто"})
    save(LAST, r)
    who = next((m["n"] for m in d["masters"] if m["id"] == master_id(d, master)), "") if master else ""
    return {"closed": iso, "from": start or "весь день", "to": end or "", "master": who or "все мастера",
            "say": "клиенты больше не увидят это время; уже записанных не трогаю — их посмотрите в расписании"}


# ---------------- MCP ----------------

def _t(name, desc, props=None, req=None, title="", page=False, ro=True):
    return {"name": name, "description": desc, "annotations": {"readOnlyHint": ro, "title": title or name},
            **({"_meta": {"dewiar/page": True}} if page else {}),
            "inputSchema": {"type": "object", "properties": props or {}, **({"required": req} if req else {})}}


TOOLS = [
    _t("book_day", "Записи клиентов на день: время, имя и телефон клиента, услуга, мастер, подтверждена ли; закрытое время. "
       "when — «сегодня», «завтра», день недели или дата; master — имя мастера (пусто — все). Для «кто сегодня записан», "
       "«что у Анны завтра», «много ли записей на пятницу». Плюс за 30 дней: сколько пришли, не пришли, отменили.",
       {"when": {"type": "string"}, "master": {"type": "string"}}, title="Записи на день"),
    _t("book_block", "Закрыть время для записи: выходной или перерыв мастера, запись, принятая по телефону. when — день; master — "
       "имя (пусто — все мастера); start и end — «14:00», «16:30» (пусто — весь день); label — что это («обед», «выходной»).",
       {"when": {"type": "string"}, "master": {"type": "string"}, "start": {"type": "string"}, "end": {"type": "string"}, "label": {"type": "string"}},
       ["when"], title="Закрыть время", ro=False),
    _t("book_page", "Всё для страницы плагина.", title="Страница", page=True),
    _t("book_qrlib", "Генератор QR для страницы.", title="QR", page=True),
    _t("book_save", "Сохранить и опубликовать (страница плагина).", {"cfg": {"type": "object"}}, title="Опубликовать", page=True, ro=False),
    _t("book_services", "Разобрать прайс из текста или файла (страница плагина).", {"text": {"type": "string"}, "name": {"type": "string"},
       "b64": {"type": "string"}}, title="Разобрать прайс", page=True),
    _t("book_visit", "Запись: state ok (подтвердить), done (пришёл), noshow (не пришёл), cancel (отменить).", {"id": {"type": "integer"},
       "state": {"type": "string"}}, ["id", "state"], title="Запись", page=True, ro=False),
    _t("book_tg", "Подключить бота места токеном из @BotFather или отключить (token: \"\").", {"token": {"type": "string"}}, title="Бот", page=True, ro=False),
    _t("book_staff", "Мастера в боте: убрать (remove: chat) или новый QR (new_code: true).", {"remove": {"type": "string"}, "new_code": {"type": "boolean"}},
       title="Мастера в боте", page=True, ro=False),
]


def call(name, a):
    if name == "book_day":
        return day(a.get("when") or "", a.get("master") or "")
    if name == "book_block":
        return block(a.get("when") or "", a.get("master") or "", a.get("start") or "", a.get("end") or "", a.get("label") or "")
    if name == "book_page":
        return page()
    if name == "book_qrlib":
        return qrlib()
    if name == "book_save":
        return publish(a.get("cfg") or {})
    if name == "book_services":
        return parse_services(str(a.get("text") or ""), str(a.get("name") or ""), str(a.get("b64") or ""))
    if name == "book_visit":
        v = cloud("/booking/visit", {"id": int(a.get("id") or 0), "state": str(a.get("state") or "")})
    elif name == "book_tg":
        v = cloud("/booking/tg", {"token": str(a.get("token") or "").strip()})
    elif name == "book_staff":
        v = cloud("/booking/staff", {k: a[k] for k in ("remove", "new_code") if a.get(k) not in (None, "")})
    else:
        raise ValueError("нет такого действия")
    save(LAST, v)
    return v


def handle(msg):
    m, i = msg.get("method"), msg.get("id")
    if i is None:
        return None
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": (msg.get("params") or {}).get("protocolVersion", "2024-11-05"),
                                                       "capabilities": {"tools": {}}, "serverInfo": {"name": "dewiar-booking", "version": "1.0"}}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": TOOLS}}
    if m == "tools/call":
        p = msg.get("params") or {}
        try:
            res = call(p.get("name"), p.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
        except (BookError, ValueError) as e:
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
