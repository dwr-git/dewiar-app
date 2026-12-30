"""№1325 (05.12, Ubuntu, 1.1.40): «Лира перестала отвечать на вопросы, хотя короткий бип перед ответом есть». В «Слухе»
— адрес https://console.groq.com/ (сайт-кабинет Groq, а не API): на каждую фразу 500, запасной Vosk на тихом микрофоне
давал «—». И подсказка советовала «sudo journalctl -u dewiar-speech» — как будто это свой сервер. Теперь адрес сайта
известного сервиса сам становится адресом его API (в «Слухе», «Голосе» и «Мозге»), а у чужого сервиса подсказка — про
адрес API, без «службы на сервере»."""
import os, sys, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


from llm import api_base, _base, LLMError  # noqa: E402
for u, want in [("https://console.groq.com/", "https://api.groq.com/openai/v1"), ("https://groq.com", "https://api.groq.com/openai/v1"),
                ("https://console.groq.com/keys", "https://api.groq.com/openai/v1"), ("https://api.groq.com/openai/v1", "https://api.groq.com/openai/v1"),
                ("https://openrouter.ai", "https://openrouter.ai/api/v1"), ("https://openrouter.ai/api/v1/", "https://openrouter.ai/api/v1"),
                ("https://platform.openai.com/", "https://api.openai.com/v1"), ("https://platform.deepseek.com", "https://api.deepseek.com/v1"),
                ("http://192.168.1.5:8000/v1", "http://192.168.1.5:8000/v1"), ("https://api.numes.ai/v1", "https://api.numes.ai/v1"),
                ("https://dewiar.pro/dwrapp/v1", "https://dewiar.pro/dwrapp/v1")]:
    ok(api_base(u) == want, f"{u} -> {api_base(u)}")
ok(_base({"base_url": "https://console.groq.com/"}) == "https://api.groq.com/openai/v1", "«Мозг»: адрес сайта Groq -> API")
try:
    _base({"base_url": ""}); ok(False, "пустой адрес — понятная ошибка")
except LLMError as e:
    ok("Адрес сервера" in str(e), "пустой адрес — по-прежнему понятная ошибка")

import stt  # noqa: E402
seen = {}


class R:
    status_code = 200
    def raise_for_status(self): pass
    def json(self): return {"text": "привет"}


httpx = types.ModuleType("httpx"); httpx.post = lambda url, **k: (seen.__setitem__("url", url), R())[1]
httpx.Limits = lambda **k: None; httpx.RemoteProtocolError = httpx.ReadError = httpx.WriteError = OSError
httpx.Client = lambda **k: types.SimpleNamespace(post=httpx.post, close=lambda: None)      # живое соединение (1.4.5)
sys.modules["httpx"] = httpx
r = stt.RemoteSTT({"base_url": "https://console.groq.com/", "api_key": "k", "model": "whisper-large-v3-turbo"})
ok(r.transcribe(b"\0\0" * 1600) == "привет" and seen["url"] == "https://api.groq.com/openai/v1/audio/transcriptions",
   "«Слух»: console.groq.com -> запрос на api.groq.com/openai/v1/audio/transcriptions")


class E(Exception):
    def __init__(self, st): super().__init__("500"); self.response = types.SimpleNamespace(status_code=st)


t = stt.stt_error_text(stt.RemoteSTT({"base_url": "https://console.groq.com/"}), E(500), spare=object())
ok("journalctl" not in t and "install-server" not in t and "адрес API" in t, "чужой сервис ответил 500 — без «службы dewiar-speech», про адрес API: " + t[:110])
t = stt.stt_error_text(stt.RemoteSTT({"base_url": "http://192.168.1.46:9000/v1"}), E(500), spare=object())
ok("journalctl -u dewiar-speech" in t, "свой сервер в домашней сети — совет про службу остаётся")
ok("api_base(c[\"base_url\"])" in (ROOT / "core/tts.py").read_text(encoding="utf-8"), "«Голос» (удалённый) — тоже через api_base")
if fails:
    sys.exit(1)
print("ALL OK")
