"""Выжимка записи (1.1.93, владелец 16.12: «после завершения записи одним нажатием получить транскрибацию + выжимку —
краткую суть, с возможностью добавить в заметки»).

Описание — одно на компьютер и телефон: data/recbrief.json (телефон — android/www-src/app/21-rec.js, тот же разбор).
Короткая расшифровка — одним запросом «final»; длинная (созвон на час, лекция на три) — кусками по chunk_chars: по каждому
куску «part» — пункты с метками времени, потом «final» по пунктам. Ответ модели — JSON {title, summary, points, decisions,
tasks: [{what, who, when}]}; неровный JSON чиним (llm_text.repair_json), не JSON вовсе — суть = текст ответа.

note_md — заметка «Запись: …» в «Заметки/Записи»: суть, главное, договорились, задачи галочками, полный текст (до NOTE_TEXT
знаков, дальше — где лежит целиком). Срок задачи словами («до пятницы») — его разбирает when.py у кнопки «Напомнить»."""
import json
import logging
import re
from pathlib import Path

log = logging.getLogger("dewiar.recbrief")
SPEC_PATH = Path(__file__).resolve().parent.parent / "data" / "recbrief.json"
NOTE_FOLDER = "Записи"
NOTE_TEXT = 60_000                 # полный текст в заметке — до 60 тыс. знаков (заметка синхронизируется целиком)
_spec = None


def spec():
    global _spec
    if _spec is None:
        _spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    return _spec


def chunks(text, size=None):
    """Текст -> куски не длиннее size, по строкам (метка времени не отрывается от своей фразы)."""
    size = int(size or spec()["chunk_chars"])
    out, cur = [], ""
    for line in str(text or "").splitlines():
        while len(line) > size:                      # одна огромная строка (без меток) — режем по пробелу
            cut = line.rfind(" ", 0, size)
            cut = cut if cut > size // 2 else size
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:cut])
            line = line[cut:].lstrip()
        if cur and len(cur) + 1 + len(line) > size:
            out.append(cur)
            cur = ""
        cur = (cur + "\n" + line) if cur else line
    if cur.strip():
        out.append(cur)
    return [c for c in out if c.strip()]


def _clean_list(v, n):
    if isinstance(v, str):
        v = [x for x in re.split(r"\n+|;\s+", v) if x.strip()]
    return [re.sub(r"^\s*[-•*\d.)]+\s*", "", str(x)).strip() for x in (v or []) if str(x).strip()][:n]


def parse(raw):
    """Ответ модели -> {title, summary, points, decisions, tasks}. Не JSON — суть = текст (без ```)."""
    from llm_text import repair_json
    t = str(raw or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    m = re.search(r"\{[\s\S]*\}", t)
    d = None
    src = m.group(0) if m else (t if t.startswith("{") else "")
    if src:
        for cand in (src, re.sub(r",\s*([}\]])", r"\1", src)):    # как есть; без лишних запятых перед } и ]
            try:
                d = json.loads(cand)
                break
            except (ValueError, TypeError):
                continue
        if d is None:
            d = repair_json(re.sub(r",\s*([}\]])", r"\1", src))   # оборван по лимиту — закрыть строку и скобки
    if not isinstance(d, dict):
        return {"title": "", "summary": t[:1500], "points": [], "decisions": [], "tasks": []}
    tasks = []
    for x in d.get("tasks") or []:
        if isinstance(x, str):
            x = {"what": x}
        if isinstance(x, dict) and str(x.get("what") or "").strip():
            tasks.append({"what": str(x.get("what")).strip()[:300], "who": str(x.get("who") or "").strip()[:80],
                          "when": str(x.get("when") or "").strip()[:80]})
    return {"title": str(d.get("title") or "").strip()[:80], "summary": str(d.get("summary") or "").strip()[:1500],
            "points": _clean_list(d.get("points"), 7), "decisions": _clean_list(d.get("decisions"), 5), "tasks": tasks[:12]}


def brief(text, ask, progress=None, cancel=None):
    """text — расшифровка («[мм:сс] фраза» по строкам); ask(system, user, max_tokens) -> str — вызов модели.
    progress(i, n) — какой кусок из скольких. -> parse(...) + {"parts": n}."""
    s = spec()
    parts = chunks(text)
    if not parts:
        return {"title": "", "summary": "В записи не нашлось речи.", "points": [], "decisions": [], "tasks": [], "parts": 0}
    if len(parts) == 1:
        body = parts[0]
    else:
        notes = []
        for i, c in enumerate(parts):
            if cancel is not None and cancel.is_set():
                break
            if progress:
                progress(i, len(parts))
            notes.append(str(ask(s["part"], c, int(s["part_tokens"])) or "").strip())
        body = "\n".join(n for n in notes if n)
    if progress:
        progress(len(parts), len(parts))
    out = parse(ask(s["final"], body, int(s["final_tokens"])))
    out["parts"] = len(parts)
    return out


def note_md(b, audio="", text="", files=()):
    """Заметка с выжимкой: заголовок «Запись: …», разделы по labels, задачи — галочками, полный текст в конце."""
    s, L = spec(), spec()["labels"]
    title = s["note_title"].replace("{title}", b.get("title") or (Path(audio).stem if audio else "запись"))
    out = []
    if b.get("summary"):
        out += [f"## {L['summary']}", "", b["summary"], ""]
    if b.get("points"):
        out += [f"## {L['points']}", ""] + [f"- {x}" for x in b["points"]] + [""]
    if b.get("decisions"):
        out += [f"## {L['decisions']}", ""] + [f"- {x}" for x in b["decisions"]] + [""]
    if b.get("tasks"):
        out += [f"## {L['tasks']}", ""] + [f"- [ ] {task_line(t)}" for t in b["tasks"]] + [""]
    if audio:
        out += [f"{L['audio']}: «{Path(audio).name}» — в «Облаке Лиры»" + (f", текст — «{files[0]}»" if files else "") + ".", ""]
    if text:
        body = str(text)
        more = len(body) > NOTE_TEXT
        out += [f"## {L['text']}", "", body[:NOTE_TEXT] + ("\n\n…дальше — в файле расшифровки целиком." if more else ""), ""]
    return title, "\n".join(out).strip() + "\n"


def task_line(t):
    """{what, who, when} -> «Подготовить смету — Олег, до пятницы»."""
    extra = ", ".join(x for x in (t.get("who"), t.get("when")) if x)
    return t["what"] + (f" — {extra}" if extra else "")


def task_when(t, now=None):
    """Срок задачи словами -> datetime или None (when.parse после правок when_fix: «до пятницы» -> «в пятницу»)."""
    import when as W
    w = str((t or {}).get("when") or "").strip().lower()
    if not w:
        return None
    for pat, rep in spec().get("when_fix") or []:
        w = re.sub(pat, rep.replace("$1", r"\1"), w, flags=re.I).strip()
    r = W.parse(f"напомни {w} {t.get('what') or 'задача'}", now)
    return r["at"] if r and r.get("at") and r.get("kind") == "reminder" and not r.get("repeat") else None
