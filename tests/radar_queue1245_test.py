"""№1245 (01.12, «Радар»): «в очереди висит уже несколько часов под сотню материалов, наблюдается на трёх компьютерах».
Мозг (GigaChat) на разбор по теме человека отвечал пустотой — «сервер вернул ответ без текста (модель …)»; в тексте ошибки
есть слово «модель», и разбор останавливался на ПЕРВОМ материале, не отметив его: следующий заход — снова он. Теперь:
пустой ответ — материал отмечен («модель промолчала»), очередь идёт дальше; три пустых подряд — заход закончен; облако
Dewiar подключено вторым мозгом — разбирает оно; «нет модели» — остановка, как раньше."""
import json, os, sys, tempfile, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ["DEWIAR_STATE_DIR"] = str(tmp / "st"); os.environ["DEWIAR_CONFIG_DIR"] = str(tmp / "cfg")
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import engine_insight as EI  # noqa: E402
import llm  # noqa: E402


class S:
    def __init__(self, profs):
        self.d = {"insight": {"daily_max": 100}, "ui": {"lang": "ru"}, "llm": {"profiles": profs}}

    def get(self, sec, key=None):
        v = self.d.get(sec)
        return v if key is None else (v or {}).get(key)

    def update(self, patch):
        for k, v in patch.items():
            self.d.setdefault(k, {}).update(v)

    def active_llm(self):
        return {"kind": "openai", "base_url": "https://giga", "name": "GigaChat"}


def radar(profs):
    radar.n = getattr(radar, "n", 0) + 1
    eng = types.SimpleNamespace(s=S(profs), emit=lambda *a, **k: None, push=lambda *a, **k: None)
    r = EI.Radar(eng, tmp / f"radar{radar.n}")
    r.night = lambda: False
    r.st.add_items({"id": "s", "name": "s"}, [{"title": f"Материал {i}", "url": f"https://x/{i}", "text": "текст", "ts": 1796000000 + i} for i in range(8)])
    return r


EMPTY = llm.LLMError("сервер вернул ответ без текста (модель «GigaChat-3.5-Omni»). Отчёт для разработчика: …")
calls = []


def fake_stream(prof, system, msgs):
    calls.append(prof.get("base_url"))
    if prof.get("base_url") == "https://giga":
        raise globals()["EMPTY"]
    yield json.dumps({"summary": "Суть", "why": "Важно", "type": "news", "tags": ["т"], "entities": [], "signal": 5})


llm.stream_chat = fake_stream
r = radar({})
n = r.analyze(10, paced=False)
q = r.st.queue(20)
fl = [x for x in r.st.items() if x.get("fail")]
ok(n == 3 and len(fl) == 3 and all(x["fail"] == "модель промолчала" for x in fl), f"пустые ответы — материалы отмечены, три подряд — заход закончен: {n}, {[x.get('fail') for x in fl]}")
r.analyze(10, paced=False)
ok(len(r.st.queue(20)) == 2, f"следующий заход — следующие материалы, а не те же: в очереди {len(r.st.queue(20))}")

# фильтр тем поставщика (GigaChat: finish_reason=content_filter) — так же, с понятной причиной
EMPTY = llm.LLMError("модель «GigaChat» отказалась отвечать — сработал фильтр тем её поставщика (content_filter); …")
r4 = radar({})
r4.analyze(10, paced=False)
ok([x.get("fail") for x in r4.st.items() if x.get("fail")] == ["фильтр тем поставщика модели"] * 3, "фильтр поставщика — материал отмечен с понятной причиной")
src = (ROOT / "core/llm.py").read_text(encoding="utf-8")
ok('col.finish == "content_filter"' in src, "llm: отказ фильтра — сразу, без трёх бесполезных повторов")
calls.clear()
r2 = radar({"dw": {"cloud": True, "api_key": "k", "base_url": "https://dewiar.pro/dwrapp/cloud.php?p=", "model": "chat"}})
n2 = r2.analyze(10, paced=False)
ok(n2 == 8 and not r2.st.queue(20) and all(x.get("a") for x in r2.st.items()), f"облако Dewiar подключено — разбирает оно: {n2}")
ok(calls.count("https://giga") == 8 and calls.count("https://dewiar.pro/dwrapp/cloud.php?p=") == 8, "сначала свой мозг, промолчал — облако")

r3 = radar({})
r3._ask = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("нет модели — подключите «Мозг»"))
ok(r3.analyze(10, paced=False) == 0 and len(r3.st.queue(20)) == 8, "нет модели — остановка, материалы ждут")

if fails:
    print(f"\n❌ провалов: {len(fails)}")
    sys.exit(1)
print("\n✅ «Радар»: пустой ответ модели не стопорит очередь")
