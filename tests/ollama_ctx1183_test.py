"""Пакет 29.11 (№1183 и «частые сбои»): своя модель в Ollama, подсказка 21–25 тыс. токенов, а Ollama по умолчанию даёт окно
4096 (новые — 8192) и молча отрезает начало — правила и описания действий: ответы невпопад без всякой ошибки. Теперь родной
API Ollama получает num_ctx под настоящий размер запроса: ступени 16/24/32 тыс., только вверх (смена окна у Ollama —
перезагрузка модели); своё число — "num_ctx" в профиле."""
import json, os, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import llm  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    c or fails.append(m)


sent = []


class R:
    status_code, headers = 200, {}

    def read(self):
        return b""

    def iter_lines(self):
        yield json.dumps({"message": {"content": "Привет"}, "done": True})

    def iter_bytes(self):
        yield (json.dumps({"message": {"content": "Привет"}, "done": True}) + "\n").encode()


class CM:
    def __init__(self, kw):
        sent.append(kw)

    def __enter__(self):
        return R()

    def __exit__(self, *a):
        return False


llm.httpx.stream = lambda m, u, **kw: CM(kw)
prof = {"kind": "ollama", "base_url": "http://127.0.0.1:11434/v1", "model": "qwen3.5:4b"}
big = "Правила разговора и действий. " * 2500           # ~75 тыс. знаков ≈ 23 тыс. токенов
tools = [{"name": f"t{i}", "description": "описание " * 40, "parameters": {"type": "object", "properties": {}}} for i in range(30)]
list(llm.stream_events(prof, big, [{"role": "user", "content": "Как дела?"}], tools=tools))
body = sent[-1].get("json") or json.loads(sent[-1].get("content") or "{}")
ok(body.get("options", {}).get("num_ctx") in (24576, 32768), f"большая подсказка — окно под неё: {body.get('options')}")
list(llm.stream_events(prof, "Коротко.", [{"role": "user", "content": "Привет"}]))
body2 = sent[-1].get("json") or json.loads(sent[-1].get("content") or "{}")
ok(body2["options"]["num_ctx"] == body["options"]["num_ctx"], "окно не уменьшается (Ollama не перезагружает модель на каждом ходу)")
list(llm.stream_events(dict(prof, base_url="http://10.0.0.5:11434/v1", num_ctx=8192), "Коротко.", [{"role": "user", "content": "x"}]))
body3 = sent[-1].get("json") or json.loads(sent[-1].get("content") or "{}")
ok(body3["options"]["num_ctx"] == 8192, "своё число в профиле — главнее")
src = (ROOT / "core/llm.py").read_text(encoding="utf-8")
ok("_OLLAMA_NOCTX.add(base)" in src and 're.search(r"memory|памят|out of mem|cuda", err)' in src, "не хватило памяти на большое окно — повтор с окном по умолчанию")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
