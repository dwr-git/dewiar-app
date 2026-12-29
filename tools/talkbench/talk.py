import sys,json,time,os,asyncio,subprocess,tempfile,wave,numpy as np
from pathlib import Path
sys.path.insert(0,'/home/claude/vs'); from tts import say
ROOT=Path(os.environ.get("DEWIAR_ROOT","/home/claude/w1217"))
def track(parts,total):      # parts: (сек, фраза, голос, громкость)
    x=np.random.normal(0,.0015,int(total*16000)).astype(np.float32); ends=[]
    t=0
    for p in parts:
        at,txt,who,g=p; y=say(txt,who); i=int((at if at>=0 else t-at)*16000); y=y*g/max(.2,np.abs(y).max())*.6
        n=min(len(y),len(x)-i); x[i:i+n]+=y[:n]; t=(i+n)/16000; ends.append((round(i/16000,1),round(t,1),txt))
    return x,ends
def run(name,parts,total,typed=(),port=8911,barge=None):
    x,ends=track(parts,total); tmp=Path(tempfile.mkdtemp()); w=wave.open(str(tmp/'a.wav'),'wb'); w.setparams((1,2,16000,0,'NONE','')); w.writeframes((np.clip(x,-1,1)*32767).astype(np.int16).tobytes()); w.close()
    (tmp/'cfg').mkdir(); lp=port+1; au={"sounds":False}
    if barge: au["barge_in"]=barge
    (tmp/'cfg/settings.json').write_text(json.dumps({"llm":{"active":"t","profiles":{"t":{"name":"M","kind":"openai","base_url":f"http://127.0.0.1:{lp}/v1","model":"m","disable_thinking":True}}},"stt":{"engine":"remote","remote":{"base_url":f"http://127.0.0.1:{lp}/v1","model":"gigaam"}},"tts":{"engine":"espeak"},"audio":au,"ui":{"intro":"done","welcome":"done"}}))
    env=dict(os.environ,DEWIAR_CONFIG_DIR=str(tmp/'cfg'),DEWIAR_STATE_DIR=str(tmp/'st'),DEWIAR_PORT=str(port),DEWIAR_ASSUME_AEC="1",PYTHONDONTWRITEBYTECODE="1")
    sl=open(tmp/'srv.log','w'); s=subprocess.Popen([sys.executable,'/home/claude/vs/srv.py',str(lp)],stdout=sl,stderr=sl); time.sleep(6)
    cl=open(tmp/'core.log','w'); c=subprocess.Popen([sys.executable,str(ROOT/'core/main.py'),'--wav',str(tmp/'a.wav'),'--null-audio'],env=env,stdout=cl,stderr=cl); ev=[]
    async def go():
        import websockets
        for _ in range(150):
            await asyncio.sleep(.2)
            if (tmp/'cfg/token').exists():
                try: ws=await websockets.connect(f'ws://127.0.0.1:{port}'); break
                except OSError: continue
        await ws.send(json.dumps({"cmd":"hello","token":(tmp/'cfg/token').read_text().strip()})); t0=time.time(); todo=list(typed)
        while time.time()-t0<total+25:
            if todo and time.time()-t0>todo[0][0]: await ws.send(json.dumps({"id":77,"cmd":"say","args":{"text":todo.pop(0)[1],"typed":True}}))
            try: e=json.loads(await asyncio.wait_for(ws.recv(),.2))
            except asyncio.TimeoutError: continue
            except Exception: break
            e['t']=round(time.time()-t0,1)
            if e.get('type')!='level': ev.append(e)
            if e.get('type')=='eof': 
                break
    try: asyncio.run(go())
    finally:
        c.terminate(); s.terminate(); c.wait(); s.wait()
    print('\n=====',name); print('сказано:',ends, 'набрано:',list(typed))
    import re
    for l in open(tmp/'core.log',encoding='utf8',errors='replace'):
        if re.search(r'📝|❓|⏹|Фраза \d|⏱ от конца|⚡|🎧|👂|⏸|🔇|не тебе|чужой|молчу|Traceback|Error|🔊|💬|answer|⏭|не вопрос|пропуск|отбрас|Слушаю|💤|⏰|✏️|Очередь|Поверх',l): print('  ',re.sub(r'(INFO|WARNING) +dewiar\.\w+: ','',l.strip())[:200])
    for e in ev:
        if e.get('type')=='interrupted' or (e.get('type')=='answer' and e.get('done')): print('   событие',e['t'],e['type'],e.get('reason') or e.get('text','')[:110])
    return tmp
if __name__=='__main__':
    D='irina'; I='dmitri'; N='denis'
    S={'pause':dict(parts=[(4,'Лира, напомни мне завтра',D,1),(-.5,'в шесть вечера',D,1),(-.5,'позвонить маме',D,1),(22,'Лира, найди мне в интернете',D,1),(-1.0,'рецепт яблочного пирога',D,1),(-1.0,'без яиц',D,1)],total=44),
       'uhu':dict(parts=[(4,'Лира, расскажи мне историю про маяк',D,1),(13,'угу',D,1),(17,'ага, понятно',D,1),(21,'интересно',D,1)],total=40),
       'office':dict(parts=[(4,'Лира, расскажи мне историю про маяк',D,1),(11,'Слушай, а ты отправил им вчера договор, или мне самому это сделать до обеда?',I,.35),(-.4,'Я отправил, но они ещё не подписали, давай подождём до завтра.',N,.35),(-.5,'Хорошо, тогда я поеду на склад, там привезли новые столы.',I,.35)],total=38),
       'near':dict(parts=[(4,'Лира, расскажи мне историю про маяк',D,1),(11,'Слушай, а ты отправил им вчера договор, или мне самому это сделать до обеда?',I,1),(-.4,'Я отправил, но они ещё не подписали, давай подождём до завтра.',N,1)],total=38),
       'cut':dict(parts=[(4,'Лира, расскажи мне историю про маяк',D,1),(12,'Подожди, расскажи лучше про космос',D,1)],total=34),
       'talkback':dict(parts=[(4,'Лира, расскажи мне историю про маяк',D,1),(12,'А почему огонь погас?',D,1)],total=32),
       'typed':dict(parts=[(10.5,'Там в накладной договор не сходится, надо на склад позвонить',I,1),(16,'расскажи лучше про космос',D,1)],total=30,typed=[(7,'расскажи историю про маяк')]),
       'think':dict(parts=[(4,'Лира, найди мне в интернете',D,1),(-1.0,'рецепт яблочного пирога',D,1),(-1.0,'без яиц',D,1)],total=24),
       'fix':dict(parts=[(4,'Лира, поставь будильник на семь утра',D,1),(-.9,'ой нет, на восемь',D,1)],total=22),
       'tv':dict(parts=[(4,'Лира, посоветуй фильм на вечер',D,1),(-1.6,'В столице сегодня прошёл сильный дождь, на дорогах большие пробки, водителей просят быть внимательнее.',N,.8)],total=30),
       'second':dict(parts=[(4,'Лира, посоветуй фильм на вечер',D,1),(-1.6,'Маша, иди, суп остынет.',I,.9)],total=24),
       'rest':dict(parts=[(4,'Лира, расскажи мне историю про маяк',D,1),(11,'Я отправил им договор вчера, но они ещё не подписали.',I,1),(-.15,'Лира, который час?',D,1)],total=34),
       'hello':dict(parts=[(4,'Лира, привет.',D,1),(-.7,'Как у тебя дела?',D,1),(16,'Лира, привет.',D,1),(-.9,'Как у тебя дела?',D,1)],total=28),
       'chat':dict(parts=[(4,'Лира, привет, как у тебя дела?',D,1),(14,'А чем ты сегодня занималась?',D,1),(24,'Посоветуй мне фильм на вечер.',D,1),(34,'Нет, что-нибудь повеселее.',D,1)],total=46)}
    for k in sys.argv[1:] or S: run(k,**S[k])
