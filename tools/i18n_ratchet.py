#!/usr/bin/env python3
"""Храповик языков (0.88): сколько в интерфейсах осталось русского текста МИМО словарей — по каждому файлу. Число может
только уменьшаться: новый текст пишется ключом (t("…") в коде, data-i18n в разметке), старый переводится постепенно.

    python3 tools/i18n_ratchet.py            # таблица: файл — сейчас / предел
    python3 tools/i18n_ratchet.py --update   # опустить пределы до нынешних (после перевода части строк)

Пределы — tests/i18n_baseline.json; проверка — tests/i18n_test.py. Считается: строка в кавычках с кириллицей в .js
(комментарии не в счёт), в .html — текст и title/placeholder/aria-label/alt с кириллицей без data-i18n…, плюс строки
встроенных <script>. Комментарии программистам остаются русскими (владелец 11.11).
С 0.95 не считается и то, что переведено по тексту (data/i18n/text/en.json — ui/assets/i18n.js): строка разметки или
литерал кода, все куски которого (между тегами; ${…} — «{1}») есть в словаре. Что осталось — tools/i18n_texts.py."""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "tests" / "i18n_baseline.json"
CYR = re.compile(r"[А-Яа-яЁё]")
GLOBS = ["ui/*.html", "ui/studio/*.js", "ui/assets/*.js", "android/assets/www/*.js", "android/assets/www/*.html"]
SKIP = {"ui/assets/i18n.data.js", "ui/assets/i18n.tx.js",
        "ui/assets/speechnorm.js", "android/assets/www/exam.js", "ui/assets/tone.js",
        "ui/assets/holo.js", "android/assets/www/moneyparse.js", "android/assets/www/whenparse.js", "android/assets/www/remmove.js", "android/assets/www/care.js", "android/assets/www/noteparse.js", "android/assets/www/leadparse.js", "android/assets/www/routeparse.js", "android/assets/www/peopleparse.js", "android/assets/www/memask.js", "android/assets/www/musicparse.js", "android/assets/www/memdates.js", "android/assets/www/memrules.js", "android/assets/www/actask.js"}   # русская речь и фразы экзамена — не интерфейс; holo.js — слова для подбора образа (1.0.95); moneyparse.js — слова для разбора трат (1.1.53)
REGEX_BEFORE = set("(,=:[!&|?{};+-*%<>~^")
TEXT = ROOT / "data" / "i18n" / "text" / "en.json"
_TX = None


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def tmpl_key(s):
    """`Сохранено ${n} из ${all}` -> «Сохранено {1} из {2}» (подстановки по порядку; скобки внутри ${…} — с учётом
    вложенности)."""
    out, i, k = [], 0, 0
    while i < len(s):
        if s.startswith("${", i):
            d, j = 1, i + 2
            while j < len(s) and d:
                d += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
            k += 1
            out.append("{%d}" % min(k, 9))
            i = j
            continue
        out.append(s[i])
        i += 1
    return "".join(out)


def _exprs(s):
    out, i = [], 0
    while True:
        i = s.find("${", i)
        if i < 0:
            return out
        k = _expr_end(s, i + 2)
        out.append(s[i + 2:k - 1])
        i = k


def pieces(s, js=True):
    """Куски текста строки так, как они окажутся на странице: между тегами, с «{1}» на месте ${…}; HTML-сущности —
    как есть (их немного). Пустые и без кириллицы — не куски."""
    out = []
    if js:
        for expr in _exprs(s):     # строки внутри ${…}: «${n ? "все видны" : "скрыта"}»
            for lit in js_strings(expr):
                out += pieces(lit)
        s = tmpl_key(s.replace("\\n", " ").replace('\\"', '"').replace("\\'", "'"))
    for tag in re.findall(r"<[a-zA-Z][^<>]*>", s):        # подписи в тегах: title, placeholder, aria-label, alt
        for v in re.findall(r'(?:title|placeholder|aria-label|alt)=(?:"([^"]*)"|\'([^\']*)\')', tag):
            v = norm(v[0] or v[1])
            if CYR.search(v) and re.sub(r"\{\d\}", "", v).strip(" .,:;—–-()«»!?…"):
                out.append(v)
    for part in re.split(r"<[^<>]*>", s):
        part = norm(part.replace("&nbsp;", " "))
        if CYR.search(part) and re.sub(r"\{\d\}", "", part).strip(" .,:;—–-()«»!?…"):
            out.append(part)
    return out


def tx():
    global _TX
    if _TX is None:
        try:
            d = json.loads(TEXT.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        _TX = {norm(k) for k, v in d.items() if v}
    return _TX


def covered(s, js=True):
    ps = pieces(s, js)
    return bool(ps) and all(p in tx() for p in ps)


def _str_end(src, i):
    """Конец строки JS, начатой в src[i] (кавычка или `): индекс после закрывающей."""
    q, j, n = src[i], i + 1, len(src)
    while j < n and src[j] != q:
        if src[j] == "\\":
            j += 2
            continue
        if q == "`" and src.startswith("${", j):
            j = _expr_end(src, j + 2)
            continue
        if q != "`" and src[j] == "\n":
            return j
        j += 1
    return j + 1


def _expr_end(src, j):
    """Конец ${…}: индекс после закрывающей скобки (строки внутри — целиком, со своими скобками)."""
    d, n = 1, len(src)
    while j < n:
        ch = src[j]
        if ch in "'\"`":
            j = _str_end(src, j)
            continue
        if ch == "{":
            d += 1
        elif ch == "}":
            d -= 1
            if not d:
                return j + 1
        j += 1
    return n


def js_strings(src):
    """Строковые литералы JS (без комментариев и регулярных выражений) -> список строк. Грубый, но устойчивый разбор."""
    out, i, n, last = [], 0, len(src), ""
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "/" and (last in REGEX_BEFORE or last == ""):
            j, cls = i + 1, False                       # регулярное выражение: пропускаем до закрывающего /
            while j < n and src[j] != "\n":
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "[":
                    cls = True
                elif src[j] == "]":
                    cls = False
                elif src[j] == "/" and not cls:
                    break
                j += 1
            i, last = j + 1, "x"
            continue
        if c in "'\"`":
            j, buf = i + 1, []
            while j < n and src[j] != c:
                if src[j] == "\\":
                    buf.append(src[j:j + 2])
                    j += 2
                    continue
                if c != "`" and src[j] == "\n":
                    break
                if c == "`" and src.startswith("${", j):     # ${…} целиком, со своими строками и `…` внутри (0.95)
                    k = _expr_end(src, j + 2)
                    buf.append(src[j:k])
                    j = k
                    continue
                buf.append(src[j])
                j += 1
            out.append("".join(buf))
            i, last = j + 1, "x"
            continue
        if not c.isspace():
            last = c if c in REGEX_BEFORE else "x"
            if c.isalnum() or c == "_":                   # слово: return/typeof перед / — значит регулярка
                m = re.match(r"[A-Za-z_$][\w$]*", src[i:])
                if m:
                    last = "(" if m.group(0) in ("return", "typeof", "case", "in", "of") else "x"
                    i += len(m.group(0))
                    continue
        i += 1
    return out


class _Html(HTMLParser):
    ATTRS = ("title", "placeholder", "aria-label", "alt")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.count, self.script = [], 0, []
        self._in = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in self.ATTRS:
            if k in a and CYR.search(a[k] or "") and f"data-i18n-{k}" not in a and not covered(a[k], js=False):
                self.count += 1
        if tag in ("script", "style"):
            self._in = tag
        if tag not in ("br", "img", "input", "meta", "link", "hr", "source", "wbr", "area", "base", "col", "embed", "param", "track"):
            self.stack.append("data-i18n" in a)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._in = None
        if self.stack and tag not in ("br", "img", "input", "meta", "link", "hr", "source", "wbr"):
            self.stack.pop()

    def handle_data(self, data):
        if self._in == "script":
            self.script.append(data)
            return
        if self._in == "style":
            return
        if CYR.search(data) and not (self.stack and self.stack[-1]) and not covered(data, js=False):
            self.count += 1


# данные для разбора речи, а не интерфейс (1.0.50): «минуты:1 одной:1 двух:2…», «первого второго третьего…» — строчные
# слова без знаков, пять и больше (или пары «слово:число»); их не переводят, и в словарь им незачем
SKILLS_RX = re.compile(r"^const SKILLS = .*;   // data/skills\.json$", re.M)
DATA_RX = re.compile(r"^(?:[а-яё_]+:\d+\s*){3,}$|^(?:[а-яё]+\s+){4,}[а-яё]+$")


def ui_text(s):
    return bool(CYR.search(s)) and not DATA_RX.match(s.strip())


def count(path):
    src = Path(path).read_text(encoding="utf-8", errors="replace")
    if str(path).endswith(".html"):
        p = _Html()
        p.feed(src)
        return p.count + sum(1 for s in js_strings("\n".join(p.script)) if ui_text(s) and not covered(s))
    src = SKILLS_RX.sub("", src)      # const SKILLS — описания умений для модели (data/skills.json, 1.1.70), не интерфейс
    return sum(1 for s in js_strings(src) if ui_text(s) and not covered(s))


def files():
    out = []
    for g in GLOBS:
        out += [p for p in sorted(ROOT.glob(g)) if p.relative_to(ROOT).as_posix() not in SKIP]
    return out


def current():
    return {p.relative_to(ROOT).as_posix(): count(p) for p in files()}


def main():
    now = current()
    base = json.loads(BASE.read_text(encoding="utf-8")) if BASE.exists() else {}
    if "--update" in sys.argv or not base:
        new = {k: min(v, base.get(k, v)) if base else v for k, v in now.items()}
        BASE.write_text(json.dumps(new, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"пределы записаны: {sum(new.values())} строк в {len(new)} файлах")
        return 0
    bad = 0
    for k, v in sorted(now.items()):
        lim = base.get(k, 0)
        mark = "ПРЕВЫШЕН" if v > lim else ""
        bad += v > lim
        if v or lim:
            print(f"{k}: {v} / {lim} {mark}")
    print(f"всего: {sum(now.values())} (пределы {sum(base.values())})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
