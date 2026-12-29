"""Очередь в разговоре на настоящем слухе (1.4.0): `_listen`, `_on_utterance`, распознавание-очередь и плеер — настоящие, в реальном
времени по 32 мс на кадр; микрофон, «это речь», быстрый слух, распознаватель, модель и голос — подставные. Сцены — находки
проверяющего 29.12: каждую подставной движок (turns1400_test) не видел. Сцена: (начало с, длина с, слова, громкость, [(когда, слух)])."""
import collections, json, logging, os, re, sys, tempfile, threading, time, types
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
B = Path(tempfile.mkdtemp()); home = B / "home"
for d in ("Documents", "Desktop", "Downloads", ".config"):
    (home / d).mkdir(parents=True, exist_ok=True)
os.environ.update(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home / ".config"), DEWIAR_ROOT=str(ROOT), DEWIAR_CONFIG_DIR=str(B / "cfg"),
                  DEWIAR_STATE_DIR=str(B / "st"), DEWIAR_WORKSPACE=str(home / "Documents/Dewiar"), LANG="ru_RU.UTF-8",
                  http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9")
sys.path.insert(0, str(ROOT / "core"))
import numpy as np  # noqa: E402
import audio_io, llm  # noqa: E402
from engine import Engine  # noqa: E402
from personas import Personas  # noqa: E402
from settings import Settings  # noqa: E402
logging.disable(logging.CRITICAL)


class Bridge:
    def __getattr__(self, n):
        return lambda *a, **k: None


e = Engine(Settings(), Personas(), Bridge(), null_player=True, server=True)
fails = []


def ok(c, m, r=None):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)
        for x in (r or {}).get("log", []):
            print("     ", *x)


# ---------- подставные микрофон, слух, распознаватель, модель, голос (стенд проверяющего) ----------
FR=512
LOG=[]; T0=[0.0]
def L(*a): LOG.append((round(time.monotonic()-T0[0],2),)+a)
SEG=[]     # (id,start,end,text,amp,events)
class Cap:
    n=0
    def read(s):
        while not RUN[0]: 
            if DEAD[0]: return b""
            time.sleep(.005)
        s.n+=1; due=T0[0]+s.n*FR/16000; d=due-time.monotonic()
        if d>0: time.sleep(d)
        t=s.n*FR/16000; v=np.zeros(FR,dtype=np.int16); NOW[0]=None
        for g in SEG:
            if g["a"]<=t<g["b"]:
                v[:]=g["amp"]; v[1::2]*=-1; v[0]=20000+g["id"]; v[2]=int((t-g["a"])*31.25); v[1]=-7777; NOW[0]=g
        s.last=v; return v.tobytes()
    def close(s): pass
RUN=[False]; DEAD=[False]; NOW=[None]
class Vad:
    def prob(s,f): return .95 if NOW[0] else .02
    def reset(s): pass
class Spot:
    last_final=None; rec=types.SimpleNamespace(Reset=lambda:None); done=set()
    def feed(s,f):
        g=NOW[0]; t=time.monotonic()-T0[0]; out=[]
        if g:
            for i,(at,k,w) in enumerate(g.get("ev",[])):
                if t-g["a"]>=at and (g["id"],i) not in s.done: s.done.add((g["id"],i)); out.append((k,w)); L("слух",k,w)
        return out
    def feed_stop_only(s,f): return None
class Stt:
    name="stt"; ready=True; lag=.15; fail=False
    def transcribe(s,pcm):
        time.sleep(s.lag)
        if s.fail: raise RuntimeError("stt down")
        a=np.frombuffer(pcm,dtype=np.int16); idx=np.where((a[:-2]>=20000)&(a[1:-1]==-7777))[0]; pos={}
        for i in idx: pos.setdefault(int(a[i])-20000,[]).append(int(a[i+2]))
        out=[]
        for g in SEG:
            f=pos.get(g["id"]); w=g["text"].split()
            if f and w:
                full=(g["b"]-g["a"])*31.25; got=set(f); st=full/len(w)
                out.append(" ".join(x for k,x in enumerate(w) if sum(1 for q in got if k*st<=q<(k+1)*st)>=.5*st))
        return " ".join(x for x in out if x)
stt=Stt(); e.stt=stt; e.vosk_stt=stt; e.current_stt=lambda:stt; e.wake_checker=lambda:None; e.gigaam=None
e.vad=Vad(); e.spotter=Spot(); e._lang2=lambda p,t:t
e.status["aec"]=True; e.status["aec_real"]=True
e._aec_ok=lambda:True
e.player=audio_io.Player(null=True); e._default_mic_moved=lambda:False; e._mic_zero_step=lambda *a:None; e._own_word=lambda w:False
e.wav_input=True
def speak(turn,sentences,*a,**k):
    st=False
    while True:
        s=sentences.get()
        if s is None or turn.cancel.is_set(): break
        if isinstance(s,tuple): s[1].set(); continue
        if not st: e.player.start(16000); st=True; e.set_state("speaking"); L("ЗВУК начался")
        e._now_saying=s; e._said.append((time.monotonic(),s)); L("говорит",s[:60])
        okk=e.player.write(b"\0\0"*int(16000*max(.6,len(s)/14)))
        turn.spoken.append(s)
        if not okk: L("звук оборван",s[:30]); break
    if st and not turn.cancel.is_set(): e.player.finish(); L("ЗВУК кончился")
    if st: e.last_speak_end=time.monotonic()
try: e.aliases=e._build_aliases()
except Exception: e.aliases={e.s.get("persona"):["лира","лиру"]}
e._wake_aliases=lambda *a:e.aliases
e._speak_worker=speak; e._drain_worker=speak
HIST=[]; SEEN=[]; ANS=[]; Q=[]; DEL=[1.0]; JM={}
def fake(get,prof,system,msgs,cancel=None,tools=None,**k):
    last=str(msgs[-1].get("content")); us=[m for m in msgs if m.get("role")=="user"]
    n=sum(1 for m in msgs if m.get("role")=="tool" )
    L("МОДЕЛЬ",re.sub(r"\s+"," ",str(us[-1].get("content")))[-110:],"| роль последней:",msgs[-1].get("role")); Q.append(last); HIST.append([str(m.get('content'))[:150] for m in msgs[-5:-1]]); SEEN.append("Записала расход" in str(msgs) or "300" in str([m for m in msgs[:-1]]))
    r=ANS.pop(0) if ANS else "Хорошо."
    end=time.monotonic()+DEL[0]
    while time.monotonic()<end:
        if cancel is not None and cancel.is_set(): L("модель отменена"); return
        time.sleep(.02)
    if isinstance(r,list):
        L("ДЕЙСТВИЯ",[x["name"] for x in r]); yield ("tools",[dict(x,id="c%d_%d"%(len(Q),i)) for i,x in enumerate(r)]); return
    if isinstance(r,dict): L("ДЕЙСТВИЕ",r["name"],r["args"]); yield ("tools",[dict(r,id="c%d"%len(Q))]); return
    for w in r.split(" "): yield ("text",w+" ")
for m in list(sys.modules.values()):
    if m and hasattr(m,"_sev"): setattr(m,"_sev",fake)
def judge(prof,system,msgs,cancel=None,*a,**k):
    t=msgs[-1]["content"]; w=re.search(r"Прозвучало: «(.*)»",t); w=w.group(1) if w else ""
    v=next((x for kk,x in JM.items() if kk in w),"МНЕ"); L("СУДЬЯ",w[:60],v); time.sleep(.3); yield v
llm.stream_chat=judge
prof={"id":"p","name":"тест","kind":"openai","base_url":"http://127.0.0.1:1/v1","model":"m","api_key":"k","tools_mode":"native"}
e.s.active_llm=lambda *a,**k:dict(prof)
if hasattr(e,"persona_llm"): e.persona_llm=lambda *a,**k:dict(prof)
o_set=e.set_state
def ss(st):
    if e.state!=st: L("состояние",st)
    return o_set(st)
e.set_state=ss
o_ask=e.ask
def ask(t,*a,**k): L("ВОПРОС",t); return o_ask(t,*a,**k)
e.ask=ask
threading.Thread(target=e._stt_worker,daemon=True).start()
e.s.update({"audio":{"sounds":False,"asr_wake":False}})
def scene(name,segs,answers=(),total=15,delay=1.0,do=(),jm=None,aft=None,pre=None,show=True):
    e.cancel_turn(); e.set_state("idle"); e.history[:]=[]; e.follow_up_until=0; e.wake_time=0; e._last_final=None; e._hold_turn=None; e._turn_skip=None; e._barge_name_until=0; e._turn_other_at=-1e9; e.stop_utt=False; e.muted=False; e._typed_t=0; e._last_made=None; e._pause_debt=0
    e.s.update({"audio":{"end_silence_extra":0}}); e.barge_hit=e.barge_speech=e.barge_sent=-1; e.player.stop(); stt.fail=False
    LOG.clear(); SEG[:]=[]; JM.clear(); JM.update(jm or {}); ANS[:]=list(answers); DEL[0]=delay; e.spotter.done.clear(); base=e.utt_id
    for i,s in enumerate(segs): SEG.append(dict(id=i+1,a=s[0],b=s[0]+s[1],text=s[2],amp=s[3] if len(s)>3 else 6000,ev=s[4] if len(s)>4 else ([(0.35,"wake","лира")] if s[2].lower().startswith("лира") else [])))
    if pre: pre(e)
    e.capture=Cap(); T0[0]=time.monotonic(); DEAD[0]=False; RUN[0]=True; e.stopping.clear()
    th=threading.Thread(target=e._listen,daemon=True); th.start(); todo=list(do)
    while time.monotonic()-T0[0]<total:
        t=time.monotonic()-T0[0]
        if todo and t>todo[0][0]: L("ДЕЛАЮ",todo[0][1]); todo.pop(0)[2](e)
        time.sleep(.02)
    out = dict(log=[tuple(x) for x in LOG], state=e.state, held=e._hold_turn is not None, paused=e.player._pause_at != 0,
               asked=[x[2] for x in LOG if x[1] == "ВОПРОС"], sound=[x[0] for x in LOG if x[1] == "ЗВУК начался"], said=[x[2] for x in LOG if x[1] == "говорит"])
    e.restart_audio.set(); th.join(1); e.restart_audio.clear(); RUN[0]=False; DEAD[0]=True; sys.stdout.flush()
    return out


# ---------- сцены ----------
STORY = "Жил на берегу смотритель маяка. Каждый вечер он зажигал огонь. Однажды огонь погас и корабли сбились с пути."
FILM, MAYAK = (0.5, 2, "Лира, посоветуй фильм на вечер"), (0.5, 1.6, "Лира, расскажи про маяк")
r = scene("ага", [MAYAK, (6, .9, "ага понятно")], [STORY], 13)
ok(len(r["asked"]) == 1 and len(r["said"]) == 3 and not r["held"] and not r["paused"], "«ага, понятно» — рассказ дошёл до конца", r)
r = scene("просьба", [MAYAK, (6, 1.6, "расскажи лучше про космос")], [STORY, "Космос большой."], 12)
ok(r["asked"][-1:] == ["расскажи лучше про космос"] and r["said"][-1:] == ["Космос большой."], "просьба поверх рассказа — ответила на неё", r)
for at in (.3, .6):
    r = scene("имя", [FILM, (5.2, 2, "Лира, расскажи про космос", 6000, [(at, "wake", "лира")])], ["Ностальгия.", "Космос большой."], 13, delay=4)
    ok(r["asked"][-1:] == ["расскажи про космос"] and r["said"][-1:] == ["Космос большой."], f"думаю, а меня позвали снова (имя через {at} с) — новый вопрос не пропал", r)
r = scene("телевизор", [FILM] + [(4.6 + i * 3.6, 2.8, x) for i, x in enumerate(("в эфире вечерние новости страны", "ветер усилится до двадцати метров"))],
          ["Ностальгия."] * 3, 13, delay=2.6, jm={"": "ЛЮДЯМ"})
ok(r["asked"] == ["посоветуй фильм на вечер"] and r["said"] == ["Ностальгия."] and r["sound"][0] < 7, "телевизор после вопроса — ответ вовремя и без новостей", r)
r = scene("уточнил", [FILM, (4.6, 1, "только весёлый")], ["Ностальгия.", "Комедия."], 13, delay=4)
ok(r["asked"][-1:] == ["посоветуй фильм на вечер только весёлый"] and r["said"] == ["Комедия."], "уточнил, пока думаю, — один ответ на всё", r)
r = scene("оборвано", [(0.5, 1.8, "Лира, найди мне в интернете"), (3.5, 1.3, "рецепт яблочного пирога")], ["Нашла."] * 3, 11, delay=2)
ok(r["asked"][-1:] == ["найди мне в интернете рецепт яблочного пирога"] and r["said"] == ["Нашла."], "просьба с паузой посреди — целиком", r)
r = scene("стоп", [(0.5, 1.8, "Лира, найди мне в интернете"), (3.4, .6, "стоп", 6000, [(.3, "stop", "стоп")])], ["Нашла."], 9, delay=2)
ok(r["asked"] == [] == r["said"] and r["state"] == "idle", "недосказал и «стоп» — тишина", r)
r = scene("конец ответа", [FILM, (6, 1.5, "посоветуй ещё один фильм")], ["Ностальгия хороший фильм для вечера.", "Ещё Зеркало."], 13, delay=.6)
ok(r["said"][-1:] == ["Ещё Зеркало."] and not r["paused"] and not r["held"], "спросил на последних словах ответа — следующий ответ звучит", r)
r = scene("микрофон", [MAYAK, (6, 2, "там в накладной позиции не сходятся")], [STORY], 14, do=[(6.9, "выкл", lambda e: setattr(e, "muted", True))])
ok(len(r["said"]) == 3 and not r["paused"] and not r["held"], "микрофон выключили посреди чужой фразы — рассказ продолжился", r)
r = scene("вопрос звучит", [(0.5, 2.2, "Лира, мне грустно сегодня вечером"), (6.8, 1, "да хорошо")], ["Понимаю вас. Хотите включу спокойную музыку для вечера?", "Включаю."], 14)
ok("да хорошо" in r["asked"] and len(r["sound"]) == 2, "«да, хорошо» на ещё звучащий вопрос — ответ услышан", r)
stt.lag = 6
r = scene("медленно", [MAYAK, (12, .9, "ага понятно")], [STORY * 2], 27)
stt.lag = .15
gap = max([b[0] - a[0] for a, b in zip([x for x in r["log"] if x[1] == "говорит"], [x for x in r["log"] if x[1] == "говорит"][1:])] or [99])
ok(gap < 9 and len(r["asked"]) == 1 and not r["paused"], f"распознавание по 6 с — рассказ не замолкает надолго ({gap:.1f} с между фразами)", r)
TALK = (6, 7, "я отправил им договор вчера вечером а они молчат Лира который час теперь скажи", 6000, [(4.6, "wake", "лира")])
r = scene("позвали", [MAYAK, TALK], [STORY, "Сейчас два часа."], 18, jm={"договор": "ЛЮДЯМ"})
ok(r["asked"][-1:] and "который час" in r["asked"][-1] and r["said"][-1:] == ["Сейчас два часа."], "чужая речь, и в той же фразе «Лира, который час» — ответила", r)
e.s.update({"audio": {"asr_wake": True}}); e.wake_checker = lambda: stt
threading.Thread(target=e._check_worker, daemon=True).start()
r = scene("позвали-2", [MAYAK, TALK], [STORY, "Сейчас два часа."], 18, jm={"договор": "ЛЮДЯМ"})
ok(r["asked"][-1:] and "который час" in r["asked"][-1] and r["said"][-1:] == ["Сейчас два часа."], "…и с точной моделью имён", r)
e.s.update({"audio": {"asr_wake": False}}); e.wake_checker = lambda: None
e.s.update({"tools": {"confirm": {"save_note": True}}})
NOTE = {"name": "save_note", "args": {"title": "Идея", "text": "открыть пекарню"}}
notes = lambda: len([p for p in (home / "Documents/Dewiar").rglob("*.md") if "пекарн" in p.read_text(encoding="utf-8")])   # noqa: E731
n = notes()
r = scene("выполнить", [(0.5, 2.4, "Лира, будь добра сохрани мысль открыть пекарню"), (7.6, 1, "да конечно")], [NOTE, "Сохранила.", "Хорошо."], 15)
ok(notes() == n + 1 and len(r["asked"]) == 1, f"«да, конечно» на ещё звучащее «Выполнить?» — выполнено один раз (заметок +{notes() - n})", r)
REM = lambda s: {"name": "set_reminder", "args": {"text": s, "when": "завтра в 9"}}   # noqa: E731
CITY, n = {"name": "world_time", "args": {"city": "Токио"}}, len(e.reminders.items)
r = scene("дважды", [(0.5, 2.4, "Лира, не дай мне завтра в девять забыть отчёт и сколько сейчас в Токио"), (6.6, 1, "и сколько в Лондоне")],
          [[REM("Отчёт"), CITY], "Поставила. В Токио вечер.", "В Лондоне день."], 15, delay=2.2)
seen = " ".join(str(m.get("content")) for m in e.history)
ok(len(e.reminders.items) == n + 1 and any("Лондоне" in q and "отчёт" not in q for q in r["asked"][1:]), "дело уже сделано, человек добавил вопрос — напоминание одно, вопрос отдельно", r)
ok("уже сделано" in seen or "Поставила" in seen, f"в истории видно, что уже сделано: {seen[:160]}")
e.server = False                                          # сервер вслух не говорит — напоминанию нужен обычный компьютер
r = scene("напоминание поверх паузы", [MAYAK, (6, 5, "там в накладной три позиции не сходятся у кладовщика совсем")], [STORY], 20, jm={"накладной": "ЛЮДЯМ"},
          do=[(6.9, "напоминание", lambda e: threading.Thread(target=lambda: e.announce("Напоминание: выпить таблетку."), daemon=True).start())])
ok(any("таблетку" in x for x in r["said"]) and not r["held"] and not r["paused"], "сработало напоминание, пока ответ на паузе, — оно прозвучало", r)
e.s.update({"audio": {"turns": False}})
r = scene("выключено", [MAYAK, (6, .9, "ага понятно")], [STORY, "Хорошо."], 10)
ok(len(r["said"]) < 3 or "ага понятно" in r["asked"], "audio.turns выключен — прежнее поведение", r)
print("—" * 40); print("ИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}"); sys.stdout.flush(); os._exit(1 if fails else 0)
