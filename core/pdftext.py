"""Текст PDF — в отдельном процессе с пределами (четвёртая рецензия выпуска 5, 05.11).

PDF-бомба: 500 страниц ссылаются на один сжатый поток (200 КБ на диске → десятки мегабайт операторов текста на
каждую страницу) — pypdf в процессе ядра съедал память и минуты. Теперь pypdf работает в дочернем Python:
адресное пространство — не больше MEM (RLIMIT_AS; на Windows — Job Object с тем же пределом), время — не больше
timeout, текст — не больше cap знаков всего. Не уложился — PdfTextError («слишком тяжёлый»), ядро живо.

Пути модулей родителя передаются ребёнку (python -I -S: ни переменных окружения, ни site, ни текущей папки), так
что pypdf находится там же, где у самой программы. Пользуются: knowledge.extract, ocr.pdf_texts, quality.file_text,
quality.count_of."""
import json
import logging
import os
import subprocess
import sys
import time

log = logging.getLogger("dewiar.pdftext")
WIN = os.name == "nt"
MEM = 1 << 30                       # адресное пространство разбора — не больше 1 ГБ
TIMEOUT = 25                        # секунд на один PDF
CAP = 32 << 20                      # знаков текста всего (как knowledge.TEXT_MAX)


class PdfTextError(RuntimeError):
    pass


CHILD = r'''
import sys, json
# 15.11, №724 (Windows, 0.99: снова «PDF не прочитался (UnicodeEncodeError: 'charmap' …)»): ответ уже шёл байтами (№692),
# но pypdf печатает предупреждения о шрифтах («\uf0b7»…) в stderr — а у него на Windows тоже cp1252, и предупреждение
# роняло весь разбор. Обе трубы — в UTF-8 с заменой непечатного
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (int(sys.argv[5]), int(sys.argv[5])))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
except Exception:
    pass
sys.path[:0] = json.loads(sys.stdin.readline())
path, limit, cap, mode = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
try:
    from pypdf import PdfReader
except ImportError:
    sys.stdout.write(json.dumps({"error": "nopypdf"})); sys.exit(0)
import time as _t
_end = float((sys.argv[6:] or [1e12])[0])     # 22.12 (№1532): большой документ — прочитанное до срока, а не «текста нет»
r = PdfReader(path)
if mode == "count":
    sys.stdout.write(json.dumps({"count": len(r.pages)})); sys.exit(0)
out, total, late = [], 0, 0
for pg in r.pages[:limit]:
    try:
        t = pg.extract_text() or ""
    except Exception:
        t = ""
    t = t[:max(0, cap - total)]
    out.append(t)
    total += len(t)
    if total >= cap:
        break
    if _t.time() > _end:
        late = len(r.pages)
        break
# 13.11, жалоба №692 (Windows: «PDF не прочитался (UnicodeEncodeError: 'charmap' …)» — у трубы кодировка cp1252, а в
# тексте «×», «¢», значки шрифтов): байтами в UTF-8, мимо кодировки консоли
sys.stdout.buffer.write(json.dumps({"pages": out, "late": late if late > len(out) else 0}, ensure_ascii=False).encode("utf-8", "replace"))
'''


def _run(path, mode, limit=500, cap=CAP, timeout=None, mem=None, partial=False):
    timeout, mem, job = timeout or TIMEOUT, mem or MEM, None
    try:
        p = subprocess.Popen([sys.executable, "-I", "-S", "-c", CHILD, str(path), str(int(limit)), str(int(cap)), mode, str(int(mem)), str(time.time() + timeout * 0.85 if partial else 1e12)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=0x08000000 if WIN else 0)
    except OSError as e:
        raise PdfTextError(f"PDF не прочитать: {e}") from e
    if WIN:                                            # Windows: тот же предел памяти — Job Object (как у песочницы задач)
        try:
            import sandbox as S
            job = S._win_job(mem)
            if job:
                S._win_assign(job, p)
        except Exception as e:  # noqa: BLE001
            log.debug("Job Object для PDF: %s", e)
    try:
        out, err = p.communicate(json.dumps([x for x in sys.path if x]).encode() + b"\n", timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise PdfTextError(f"PDF слишком тяжёлый — не разобрался за {timeout} с") from None
    finally:
        if job:
            try:
                import sandbox as S
                S._win_close(job, kill=True)
            except Exception:  # noqa: BLE001
                pass
    try:
        d = json.loads(out.decode("utf-8", "replace") or "{}")
    except ValueError:
        d = {}
    if d.get("error") == "nopypdf":
        raise PdfTextError("для PDF нужна библиотека pypdf")
    if p.returncode or not d:
        tail = err.decode("utf-8", "replace").strip().splitlines()[-1:] if err else []
        why = "не хватило памяти" if (tail and "MemoryError" in tail[0]) or p.returncode in (-9, 137) else (tail[0][:160] if tail else f"код {p.returncode}")
        raise PdfTextError(f"PDF не прочитался ({why})")
    return d


def pages(path, limit=500, cap=CAP, timeout=None, partial=False):
    """Текст PDF постранично: [текст страницы, …] — не больше limit страниц и cap знаков всего.
    partial — не успели целиком: отдать прочитанное с честной пометкой (вложение в чат). Остальным (указатель «Моих файлов»,
    распознавание, проверки) неполный текст не отдаём: он осел бы в указателе как полный (ревью 1.2.9)."""
    d = _run(path, "text", limit, cap, timeout, partial=partial)
    got = [str(x) for x in d.get("pages") or []]
    if d.get("late") and any(x.strip() for x in got):       # большой документ: что успели — отдаём и честно говорим сколько
        got[-1] += f"\n(прочитаны первые {len(got)} страниц из {d['late']} — документ большой)"
        log.info("PDF: за отведённое время — %d страниц из %d", len(got), d["late"])
    elif d.get("late"):
        raise PdfTextError("PDF слишком тяжёлый — за отведённое время текст не нашёлся")
    return got


def count(path, timeout=None):
    """Сколько страниц в PDF -> число."""
    return int(_run(path, "count", timeout=timeout).get("count") or 0)
