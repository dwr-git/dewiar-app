"""Голоса Dewiar молчали с 22:46 (06.12, кабинет: «служба ответила 500: CUDA out of memory… GPU 0 — 15,31 МиБ свободно»):
карта общая с векторизацией, реранкером и распознаванием, и когда место кончалось посреди озвучки, служба отвечала 500 на
каждую фразу, пока владелец не перезапустит её. Теперь: не хватило — выгрузить остальные модели голосов, отдать кэш
PyTorch и повторить; второй раз подряд — честная ошибка (не бесконечный круг)."""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(TTS_FAKE="1", TTS_DATA=str(tmp / "data"), TTS_MAX_MODELS="2", TTS_PRELOAD="none", TTS_FAKE_OOM="1")
sys.path.insert(0, str(ROOT / "server/voices"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import app as A  # noqa: E402
spec = {"id": "serena", "kind": "speaker", "speaker": "serena"}
A.ENGINE.get("design")                       # ещё одна модель голосов держит место
parts = list(A.synth_iter("Привет! Как дела?", spec))
ok(parts and A.ENGINE.relieved == 1 and A.STATE.get("oom") == 1, f"не хватило видеопамяти — освободила и озвучила: {A.STATE.get('oom')}")
ok("design" not in A.ENGINE.models, f"лишняя модель выгружена: {sorted(A.ENGINE.models)}")
A.ENGINE.oom = 2
try:
    list(A.synth_iter("Ещё раз.", spec)); bad = ""
except RuntimeError as e:
    bad = str(e)
ok("out of memory" in bad and A.ENGINE.relieved == 2, "не хватило и после — честная ошибка, без бесконечного круга")
A.ENGINE.oom = 0
ok(list(A.synth_iter("Снова работает.", spec)), "место появилось — голос снова звучит, без перезапуска службы")
src = (ROOT / "server/voices/app.py").read_text(encoding="utf-8")
ok("def relieve" in src and "torch.cuda.empty_cache()" in src.split("def relieve")[1][:900], "настоящая служба: выгрузка и кэш PyTorch")
sys.exit(1 if fails else 0)
