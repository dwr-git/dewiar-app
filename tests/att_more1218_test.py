"""1.2.1 «Файлы как у человека», №1520 (18.12, Роман, MAX): прислал два документа, Лира прочитала начало, на «дочитывай всё»
модель сочинила путь `C:\\Users\\…\\HomeChats\\…`, ушла в плагин файлов с другим каталогом и ничего не дочитала. Слой: что
из присланного не прочитано, помнит программа; «дочитай» — следующий кусок кладёт в вопрос сама (core/att_more.py);
read_file — кусками (part); сочинённый путь — ошибка с настоящими путями присланного. Классы просьб: «дочитай», «дочитывай
всё», «читай дальше», «прочитай целиком», «что дальше в файле», «продолжай» (только если файл прислан недавно)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
tmp = Path(tempfile.mkdtemp())
os.environ.update(DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_CONFIG_DIR=str(tmp / "cfg"), DEWIAR_WORKSPACE=str(tmp / "ws"))
sys.path.insert(0, str(ROOT / "core"))
import att_more as A  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


doc1 = "\n".join(f"Обращение {i}: житель просит починить горку у ДК «Салют», ответ — сделаем к зиме." for i in range(600))
doc2 = "КАЧЕСТВО ВОДЫ\n" + "\n".join(f"Вопрос {i}: вода мутная, ответ управления — промывка сетей." for i in range(400))
st = {}
A.record(st, "Входящие/ЭФИР дополнение.docx", "ЭФИР дополнение.docx", doc1, 12000)
A.record(st, "Входящие/ЭФИР общий.docx", "ЭФИР общий.docx", doc2, 12000)
for ask in ("дочитывай всё", "Дочитай", "читай дальше", "прочитай целиком", "а что дальше в файле?", "Лира, прочитай до конца",
            "продолжай", "остальное тоже прочитай", "дальше", "а дальше?", "прочитай, что я прислал", "прочти вторую половину"):
    ok(A.wants_more(ask), f"«{ask}» — просьба дочитать")
for ask in ("Привет, как дела?", "Изучи оба файла и сделай отчёт по решённым обращениям за год, с таблицей, по районам и срокам"
            " исполнения, отдельно — что не решено", "включи музыку", "Напомни мне завтра дочитать книгу",
            "Напиши текст поздравления полностью", "Покажи весь текст песни", "переведи документ полностью", "Полностью согласна с тобой",
            "Включи остальные песни", "Продолжи историю про дракона", "давай до конца недели"):
    ok(not A.wants_more(ask), f"«{ask[:40]}» — не о дочитывании")
c = A.next_ctx(st, "дочитывай всё")
ok("Программа дочитала присланное сама" in c and "Продолжение файла «ЭФИР дополнение.docx»" in c and "знаки 12001–" in c,
   f"«дочитывай всё» — продолжение первого файла с места остановки: {c[:150]!r}")
c2 = A.next_ctx(st, "дочитывай всё")
ok(c2 == c and st["Входящие/ЭФИР дополнение.docx"]["pos"] == 12000, "ответа не было (оборвали, модель упала) — тот же кусок ещё раз, не следующий")
A.commit(st)
p1 = st["Входящие/ЭФИР дополнение.docx"]["pos"]
ok(p1 > 12000 and "дальше ещё" in c, f"ответ дан — позиция сдвинулась ({p1}), сказано, сколько ещё")
n = 0
while A.next_ctx(st, "дальше читай") and n < 20:
    A.commit(st)
    n += 1
ok(all(v["pos"] == len(v["text"]) for v in st.values()), f"по «дальше» — до конца обоих файлов ({n} кусков)")
ok("уже прочитаны целиком" in A.next_ctx(st, "дочитай"), "всё прочитано — так и сказано модели, путь искать не нужно")
st2 = {}
A.record(st2, "Входящие/a.docx", "a.docx", doc1, 2000)
st2["Входящие/a.docx"]["t"] = time.time() - 3600
ok(A.next_ctx(st2, "продолжай") == "" and A.next_ctx(st2, "дочитай файл"), "«продолжай» через час — не про файл; «дочитай файл» — про него")
ok(A.paths_hint(st) .startswith("Входящие/"), "подсказка путей — из присланного")

# read_file кусками и ошибка с настоящими путями
from settings import Settings  # noqa: E402
from workspace import Workspace  # noqa: E402
import tools_docs as TD  # noqa: E402
from tools import ToolError  # noqa: E402
ws = Workspace(Settings(tmp / "s.json"))
(ws.ensure() / "Входящие").mkdir(exist_ok=True)
(ws.root / "Входящие" / "длинный.txt").write_text(doc1, encoding="utf-8")


class Eng:
    _att_read = st


ctx = {"workspace": ws, "engine": Eng()}
r1 = TD.t_read_file({"path": "Входящие/длинный.txt"}, ctx)
r2 = TD.t_read_file({"path": "Входящие/длинный.txt", "part": 2}, ctx)
ok(r1.startswith("Обращение 0") and "part 2" in r1, "read_file: первый кусок и как читать дальше")
ok(r2 and r2 != r1 and r2[:20] == doc1[12000:12020] and ("part 3" in r2 or "конец файла" in r2), "read_file part 2 — следующий кусок, а не тот же")
import re as _re  # noqa: E402
chunks, k = [], 1
while k < 30:
    r_ = TD.t_read_file({"path": "Входящие/длинный.txt", "part": k}, ctx)
    if "это уже конец файла" in r_:
        break
    chunks.append(_re.sub(r"\n…?\(кусок \d+[^)]*\)$", "", r_))
    k += 1
ok("".join(chunks) == doc1, f"ревью 1.2.1: русский текст кусками — без дыр и повторов, склеивается в файл целиком ({len(chunks)} кусков)")
ok("конец файла" in TD.t_read_file({"path": "Входящие/длинный.txt", "part": 99}, ctx), "part за концом — «это уже конец файла»")
try:
    TD.t_read_file({"path": "C:\\Users\\Михаил\\Documents\\Dewiar\\Assistant\\HomeChats\\12-18.12.2026.txt"}, ctx)
    msg = ""
except ToolError as e:
    msg = str(e)
ok("Путь не угадывай" in msg and "Входящие/ЭФИР" in msg, f"сочинённый путь — ошибка с настоящими путями присланного: {msg[:160]!r}")

src = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("att_more.next_ctx(" in src and '| {"docs"}' in src, "ход: продолжение — в вопрос модели; файл прислан недавно — чтение файлов под рукой")
ok("att_more.record(" in (ROOT / "core/answer_direct.py").read_text(encoding="utf-8"), "вложения: что не дочитано — запоминается")
ok('and not getattr(turn, "lean", False)' in src and "self.toolbox.policy(n_)[0]" in src and "att_more.commit(" in src,
   "ревью 1.2.1: «Чистый разговор» без проверок действий; проверки — только по доступному здесь; позиции — после ответа")
# 23.12: проверка фразы перед озвучкой шла по всему присланному файлу — длинный файл слабый компьютер читал минуту
import quality_answer as QA  # noqa: E402
import tools as TT  # noqa: E402
big = "Посмотри вложение и коротко скажи, что в нём.\n\nВложения:\n" + "\n".join(f"Обращение {i}: житель просит починить горку, ответ — сделаем к зиме." for i in range(1500))
t0 = time.process_time()
for i in range(20):
    QA.hold_sentence("Посмотри вложение и коротко скажи, что в нём.", big, f"Обращение {i}: житель просит починить горку.", [], set(TT.TOOLS), big, "", "")
ok(time.process_time() - t0 < 4, f"фраза ответа о длинном файле проверяется быстро: {(time.process_time() - t0) / 20:.2f} с на фразу")
# живое ядро с моделью-заглушкой: прислал длинный файл → «дочитывай всё» → продолжение в вопросе модели, и действия файлов есть
import asyncio, base64, json, socket, subprocess  # noqa: E401,E402
import websockets  # noqa: E402


def free():
    s_ = socket.socket(); s_.bind(("127.0.0.1", 0)); p_ = s_.getsockname()[1]; s_.close(); return p_


LLM, PORT, LOG = free(), free(), tmp / "full.jsonl"
mock = subprocess.Popen([sys.executable, str(ROOT / "tests/mock_llm.py"), str(LLM)], env=dict(os.environ, MOCK_LOG_FULL=str(LOG)))
cfg = tmp / "cfg2"; cfg.mkdir()
(cfg / "settings.json").write_text(json.dumps({"persona": "lira", "audio": {"sounds": False}, "ui": {"news_seen": "99.0.0", "welcome": "done"},
    "stt": {"engine": "vosk"}, "tts": {"engine": "off"}, "updates": {"auto_check": False},
    "llm": {"active": "m", "profiles": {"m": {"name": "Мок", "kind": "openai", "base_url": f"http://127.0.0.1:{LLM}/v1", "model": "mock"}}}}))
env = dict(os.environ, DEWIAR_CONFIG_DIR=str(cfg), DEWIAR_STATE_DIR=str(tmp / "st2"), DEWIAR_PORT=str(PORT), DEWIAR_ASSUME_AEC="1",
           DEWIAR_WORKSPACE=str(tmp / "ws2"), DEWIAR_WORKSPACE_DIR=str(tmp / "ws2"), DEWIAR_UPDATE_URL="http://127.0.0.1:9/none.json")
core = subprocess.Popen([sys.executable, str(ROOT / "core/main.py"), "--wav", str(ROOT / "tests/silence90.wav"), "--null-audio"], env=env,
                        stdout=open(tmp / "core.log", "w"), stderr=subprocess.STDOUT)
for _ in range(150):
    time.sleep(0.2)
    if (cfg / "token").exists():
        break
time.sleep(2)
tok = (cfg / "token").read_text().strip()
b64 = base64.b64encode(doc1.encode("utf-8")).decode()


async def go():
    async with websockets.connect(f"ws://127.0.0.1:{PORT}", max_size=None) as w:
        await w.send(json.dumps({"cmd": "hello", "token": tok}))
        for n, (t, f) in enumerate((("Посмотри вложение и коротко скажи, что в нём.", [{"name": "обращения.txt", "b64": b64}]),
                                    ("дочитывай всё", None)), 1):
            await w.send(json.dumps({"id": n, "cmd": "say", "args": {"text": t, **({"files": f} if f else {})}}))
            end = time.time() + 25
            while time.time() < end:
                try:
                    e = json.loads(await asyncio.wait_for(w.recv(), 1))
                except asyncio.TimeoutError:
                    continue
                if e.get("type") == "answer" and e.get("done"):
                    break
            await asyncio.sleep(1)
try:
    asyncio.run(go())
finally:
    core.terminate(); mock.terminate()
reqs = [json.loads(x) for x in open(LOG, encoding="utf-8")] if LOG.exists() else []
r = next((x for x in reversed(reqs) if "дочитывай всё" in str((x["messages"] or [{}])[-1].get("content"))), None)
flat = json.dumps(r["messages"], ensure_ascii=False) if r else ""
ok(r is not None and "Продолжение файла «обращения.txt»" in flat and "Обращение 300" in flat,
   "живое ядро: «дочитывай всё» — продолжение присланного уже в вопросе модели")
ok(r is not None and ("read_file" in r["tools"] or "files" in r["tools"]), f"и чтение файлов под рукой: {(r or {}).get('tools', [])[:10]}")
print("—" * 40)
print("Провалов:", len(fails))
sys.exit(1 if fails else 0)
