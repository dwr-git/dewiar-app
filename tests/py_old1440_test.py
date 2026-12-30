"""Рецензия 1.4.4: обратная косая внутри {} f-строки — на Python 3.10 и 3.11 (Ubuntu 22.04, Debian 12) ядро не запустилось бы, а тесты идут на 3.13 и
этого не видят. Пакет обещает python3 >= 3.10: разбираем весь код по старым правилам — здесь же и настоящим 3.10/3.11, если он есть."""
import io, os, shutil, subprocess, sys, tokenize
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
FILES = sorted([*ROOT.glob("core/**/*.py"), *ROOT.glob("plugins/**/*.py"), *ROOT.glob("packaging/**/*.py"), *ROOT.glob("server/**/*.py"), *ROOT.glob("ui/**/*.py"), *ROOT.glob("data/**/*.py"),
                *(p for p in ROOT.glob("packaging/dewiar*") if p.is_file() and b"python" in p.read_bytes()[:60])])
bad = []


def old_rules(src):
    """Нарушения правил f-строк до 3.12: внутри {} — обратная косая, та же кавычка, что снаружи, или комментарий."""
    out, st = [], []
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        n = tokenize.tok_name[t.type]
        if n in ("STRING", "FSTRING_START") and st:
            body = t.string.lstrip("rRbBfFuU")
            quote = body[:3] if body[:3] in ("\'\'\'", '"""') else body[:1]
            if quote == st[-1] or n == "STRING" and "\\" in t.string:
                out.append((t.start[0], t.string[:40]))
        if n == "COMMENT" and st:
            out.append((t.start[0], "комментарий"))
        if n == "FSTRING_START":
            body = t.string.lstrip("rRbBfFuU"); st.append(body[:3] if body[:3] in ("\'\'\'", '"""') else body[:1])
        elif n == "FSTRING_END":
            st.pop()
    return out


if sys.version_info >= (3, 12):
    demo = "a = f\"{re.sub(r'[\\n]', ' ', x)}\""
    if not old_rules(demo) or old_rules("a = f\"{x['k']} {y}\""):
        bad.append("сама проверка не видит нарушения")
    for f in FILES:
        for ln, s in old_rules(f.read_text(encoding="utf-8")):
            bad.append(f"{f.relative_to(ROOT)}:{ln} {s}")
for py in ("python3.10", "python3.11"):
    if shutil.which(py):
        r = subprocess.run([py, "-I", "-c", "import sys\nfor f in sys.argv[1:]:\n    try: compile(open(f, encoding='utf-8').read(), f, 'exec')\n    except SyntaxError as e: print(f, e)", *map(str, FILES)],
                           capture_output=True, text=True)
        bad += [f"{py}: {x}" for x in r.stdout.splitlines()]
for x in bad:
    print("❌", x)
print("✅" if not bad else "❌", f"Python 3.10+: {len(FILES)} файлов")
print("ИТОГ:", "всё прошло" if not bad else f"{len(bad)} ошибок")
sys.exit(1 if bad else 0)
