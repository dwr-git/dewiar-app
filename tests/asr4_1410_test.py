"""1.4.1: GigaAM v4 в программе. Слышим той моделью, что есть и работает; v4 качается в фоне со своего сайта и включается при следующем
запуске; не загрузилась или вдвое медленнее — остаёмся на v3; выбранная человеком модель не меняется сама; диск за собой убираем."""
import io, os, sys, tempfile, time, types, zipfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
B = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_CONFIG_DIR=str(B / "cfg"), DEWIAR_STATE_DIR=str(B / "st"), HOME=str(B))
sys.path.insert(0, str(ROOT / "core"))
import asr_choice as A  # noqa: E402
import pydeps  # noqa: E402
import stt as S  # noqa: E402
from ears_models import ModelsMixin  # noqa: E402
fails, V3, V4 = [], S.ASR_V3, S.ASR_V4


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


def put(name, files):
    d = S.MODELS_DIR / name; d.mkdir(parents=True, exist_ok=True)
    for f in files:
        (d / f).write_bytes(b"x" * 2000)


ver = [(0, 13, 0)]
pydeps.version = lambda m="onnx_asr": ver[0]
G4 = ["config.json", "v4_rnnt_e2e_vocab.txt", "v4_rnnt_e2e_decoder.int8.onnx", "v4_rnnt_e2e_joint.int8.onnx", "v4_rnnt_encoder.int8.onnx"]
put(V3, ["v3_e2e_rnnt_encoder.int8.onnx", "v3_e2e_rnnt_vocab.txt"])
ok(A.name(V3) == V3 == A.name("") and A.name("v3") == V3 and A.name("gigaam-v3-e2e-ctc") == "gigaam-v3-e2e-ctc", "новой нет — слушаем прежней; выбранная человеком — как выбрал")

# --- фоновая загрузка
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as zz:
    for f in G4:
        zz.writestr(f, b"y" * 2000)
import updater  # noqa: E402
got = []
updater.download = lambda url, dst, sha, prog=None: (got.append(url), Path(dst).write_bytes(z.getvalue()))
offer = {"url": "http://site/models/x.zip", "sha256": "0" * 64, "name": V4}
ok(A.upgrade(V3, None) == "no" and A.upgrade("v3", offer) == "no" and not got, "сайт ещё не раздаёт v4 или человек закрепил v3 — ничего не качаем")
now = time.time()
ok("сама" in A.about(V3, offer, V3) and A.about(V3, None, V3) == "" and "перезапустите" in A.about(V4, offer, V3), "№1644: «сама выберет», а слушаем v3 — видно, что будет с v4 и как включить сейчас")
A.save(bad=A.VERSION); ok("не подошла" in A.about(V4, offer, V3) and "не подошла" in A.about(V3, offer, V3), "№1644: не загрузилась здесь — не просим перезапускать по кругу"); A.save(bad=None)
import egress as E_; was_ = E_.local_only; E_.local_only = lambda: True; ok(A.about(V3, offer, V3) == "", "стоп-кран — не обещаем, что скачается сама"); E_.local_only = was_
r = A.upgrade(V3, offer, now=now); at = A.load()["at"]
ok(r == "wait" and now <= at <= now + A.SPREAD_S and not got, "качаем не сразу, а в случайное время в течение трёх суток — сайт не забиваем")
ok(A.upgrade(V3, offer, now=at + 1) == "ready" and got == [offer["url"]] and S.GigaAMSTT(V4).cached(), "время пришло — скачана со своего сайта")
ok(A.name(V3) == V4 and A.name("v3") == V3, "со следующего запуска слышим новой")
ok("перезапуска" in A.about(V3, offer, V3) and A.about("v3", offer, V3) == "" and A.about(V3, offer, V4) == "", "№1644: скачана, но ждёт перезапуска — так и сказано")
ver[0] = (0, 12, 0)
ok(A.name(V3) == V3, "библиотека старая (новую не поставили) — прежняя, без сбоя")
runs, BAD = [], [0]
def pip(cmd, **k):
    runs.append(cmd)
    if "-c" in cmd:
        return types.SimpleNamespace(returncode=BAD[0], stdout="", stderr="SyntaxError: broken")
    d = Path(cmd[cmd.index("--target") + 1]); (d / "onnx_asr").mkdir(parents=True); return types.SimpleNamespace(returncode=0, stdout="", stderr="")
good, _ = pydeps.get_new(run=pip)
ok(good and "onnx-asr>=0.13,<0.14" in runs[0] and "--no-deps" in runs[0], "новую библиотеку ставим сами, рядом, без остальных")
ok(pydeps.get_new(run=lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="no match"))[0] is False and not (pydeps._new_dir() / "onnx_asr").exists(), "не вышло — папка чистая")
BAD[0] = 1; good, why = pydeps.get_new(run=pip)
ok(not good and "SyntaxError" in why and not pydeps._new_dir().exists(), "новая библиотека не загружается — к людям не попадает, папка убрана")
BAD[0] = 0
import egress  # noqa: E402
import shutil  # noqa: E402
v4dir = S.MODELS_DIR / V4; keep = S.MODELS_DIR / "keep"; v4dir.rename(keep); A.save(at=1)
egress.set_local_only(True); n = len(runs)
ok(A.upgrade(V3, offer, run=pip) == "wait" and len(runs) == n and not A.load().get("bad"), "стоп-кран — ни библиотеки, ни модели не качаем")
egress.set_local_only(False)
net = lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="error: Could not connect to pypi.org")   # noqa: E731
now = time.time(); A.upgrade(V3, offer, now=now, run=net); d1 = A.load()
ok(not d1.get("bad") and 0.9 < (d1["at"] - now) / 86400 < 1.1, "нет связи — отложили на день, а не запретили")
pipnet = lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="WARNING: Retrying after connection broken by NewConnectionError\nERROR: No matching distribution found for onnx-asr")   # noqa: E731
ok(pydeps.NET_RX.search(pydeps.get_new(run=pipnet)[1]), "pip пишет о связи не последней строкой — всё равно «нет связи»")
ok(not pydeps.NET_RX.search(pydeps.get_new(run=lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="ERROR: Requires-Python >=3.11\nERROR: No matching distribution found for onnx-asr"))[1]), "старый Python — это не связь: запрет верен")
A.upgrade(V3, offer, now=d1["at"] + 1, run=net); ok(2.9 < (A.load()["at"] - d1["at"]) / 86400 < 3.1, "…потом на три")
ver[0] = (0, 13, 0); real_du = shutil.disk_usage; shutil.disk_usage = lambda p: types.SimpleNamespace(free=100 * 1024 * 1024); n = len(got); A.save(at=1)
A.upgrade(V3, offer); ok(len(got) == n and not A.load().get("bad"), "мало места — не качаем"); shutil.disk_usage = real_du
updater.download = lambda url, dst, sha, prog=None: Path(dst).write_bytes(b"PK broken"); A.save(at=1); A.upgrade(V3, offer)
ok(not (S.MODELS_DIR / f"{V4}.zip").exists() and not (S.MODELS_DIR / f"{V4}.tmp").exists(), "архив оборван — мусора на диске не остаётся")
keep.rename(v4dir)
(S.MODELS_DIR / "asr.json").write_text('{"ok": "x", "v3_ms": "a", "at": "z"}'); ok(A.name(V3) == V4 and A.num(A.load(), "ok") == 0, "asr.json с мусором — не мешает")
(S.MODELS_DIR / "asr.json").unlink()


# --- загрузка и возврат на прежнюю
class Eng(ModelsMixin):
    def __init__(self, want=V3, offer4=None):
        self.w, self.o4, self.status = want, offer4, {}
        self.s = types.SimpleNamespace(get=lambda *k: {("stt", "gigaam_model"): self.w, ("ui", "lang"): "ru"}.get(k))
        self.gigaam = self.stt = S.GigaAMSTT(self._asr_name())

    def _ui_en(self):
        return False

    def _mirror(self, k):
        return self.o4 if k == "gigaam4" else {"url": "http://site/v3.zip", "name": V3}


FAIL, MS = set(), {V3: 300, V4: 320}
def load(self, on_status=None, on_progress=None):
    if self.model_name in FAIL:
        self.error = "bad opset"; return False
    if not self.cached():
        put(self.model_name, G4 if self.model_name == V4 else ["v3_e2e_rnnt_encoder.int8.onnx", "v3_e2e_rnnt_vocab.txt"])
    self.model, self.warm_ms = object(), MS[self.model_name]; return True
S.GigaAMSTT.load = load
e = Eng("v3"); e._asr_load()
ok(e.stt.model_name == V3 and A.load().get("v3_ms") == 300, "замер прежней запомнен")
e = Eng(); ok(e._asr_load() and e.stt.model_name == V4 and e.gigaam is e.stt and A.load()["ok"] == 1, "v4 загрузилась — слышим ею")
for _ in range(A.KEEP_V3):
    Eng()._asr_load()
ok(not S.GigaAMSTT(V3).cached() and S.GigaAMSTT(V4).cached(), "пять удачных запусков — прежняя убрана с диска (250 МБ)")
MS[V4] = 900; e = Eng(); e._asr_load(); ok(e.stt.model_name == V4 and not A.load().get("bad"), "v3 уже убрана, а компьютер занят — исправную v4 не отнимаем"); MS[V4] = 320
FAIL.add(V4); lo2 = S.GigaAMSTT.load; S.GigaAMSTT.load = lambda self, **k: False if self.model_name == V3 else lo2(self, **k); e = Eng(); r = e._asr_load(); S.GigaAMSTT.load = lo2
ok(not r and not A.load().get("bad") and A.name(V3) == V4, "v4 работала, v3 убрана, разовый сбой без сети — в следующий раз снова v4, а не Vosk навсегда")
A.save(ok=None); put(V3, ["v3_e2e_rnnt_encoder.int8.onnx", "v3_e2e_rnnt_vocab.txt"]); e = Eng(); r = e._asr_load()
ok(r and e.stt.model_name == V3 and e._asr_name() == V3 and A.load()["bad"] == A.VERSION, "v4 не загрузилась — в этом же запуске слышим прежней (докачали)")
ok(A.name(V3) == V3 and A.upgrade(V3, offer) == "no", "…и до новой версии программы её не пробуем")
FAIL.clear(); A.save(bad=None, ok=None); MS[V4] = 900; e = Eng(); e._asr_load()
ok(e.stt.model_name == V3 and "медленнее" in A.load()["why"], "на слабом компьютере v4 втрое медленнее — остаёмся на v3")
MS[V4] = 320; A.save(bad=None, ok=None)
cloud = types.SimpleNamespace(name="Облако"); e = Eng(); g0 = e.stt; lo = S.GigaAMSTT.load
def swap(self, **k):
    e.stt = cloud; return lo(self, **k)
S.GigaAMSTT.load = swap; r = e._asr_load(); S.GigaAMSTT.load = lo
ok(r and e.stt is cloud and e.gigaam is g0, "пока грузилась, человек выбрал облако — слушает облако, загрузка не падает")
ver[0] = (0, 12, 0); e = Eng(V4); e.note = lambda *a, **k: None; pg = pydeps.get_new; pydeps.get_new = lambda **k: (True, ""); e._asr_load(); pydeps.get_new = pg
ok(e.stt.model_name == V3 and e._asr_name() == V3, "v4 выбрана руками, библиотека прежняя — до перезапуска v3, и смена других настроек её не сбивает"); ver[0] = (0, 13, 0)
shutil.rmtree(S.MODELS_DIR); S.MODELS_DIR.mkdir(parents=True)
e = Eng(offer4=offer); e._asr_load(); ok(e.stt.model_name == V4, "новый компьютер — сразу v4, если сайт её раздаёт")
shutil.rmtree(S.MODELS_DIR); S.MODELS_DIR.mkdir(parents=True)
e = Eng(); e._asr_load(); ok(e.stt.model_name == V3, "…сайт не раздаёт — v3, как раньше")
hub = S.MODELS_DIR / "hf/hub/models--istupakov--gigaam-v4-onnx/snapshots/a"; hub.mkdir(parents=True)
for f in G4[2:]:
    (hub / f).write_bytes(b"x" * 2000)
ok(S.GigaAMSTT(V4)._hub_ok() and not S.GigaAMSTT(V3)._hub_ok(), "кэш Hugging Face v4 узнан и с v3 не путается")
S.GigaAMSTT(V3)._drop_hub(); ok(hub.is_dir(), "чистка кэша v3 не трогает v4")
import re as _re  # noqa: E402
opts = _re.findall(r'<option value="([^"]+)">', (ROOT / "ui/settings.html").read_text(encoding="utf-8").split('data-k="stt.gigaam_model"')[1].split("</select>")[0])
ok(opts[:3] == [V3, V4, "v3"], f"выбор в «Слухе»: {opts}")
# 29.12 (снимок владельца): «GigaAM v3 — 1291 МБ» вместо 250 — ссылка и сам файл в кэше Hugging Face считались дважды, и чужие модели тоже
h = B / "hubsize"; (h / "a/blobs").mkdir(parents=True); (h / "a/snapshots/1").mkdir(parents=True)
(h / "a/blobs/f").write_bytes(b"x" * 3 * 1048576)
try:
    (h / "a/snapshots/1/enc.onnx").symlink_to(h / "a/blobs/f")
except OSError:
    pass
ok(ModelsMixin._dir_mb(h / "a") == 3, f"файл и ссылка на него — один раз: {ModelsMixin._dir_mb(h / 'a')}")
ok(ModelsMixin._dir_mb(h / "a", h / "a", h / "нет", h / "a/blobs/f") == 3, "одна папка дважды и пропавшая — без ошибок")
ok('"hf" / "hub")' in (src := (ROOT / "core/ears_models.py").read_text(encoding="utf-8")) and 'models--*{g.hub_key}*' in src, "размер — только своей модели, не всего кэша")

print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}"); sys.exit(1 if fails else 0)
