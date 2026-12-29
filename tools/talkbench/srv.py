import sys,json,time,re,io,wave,os,numpy as np
sys.path.insert(0,'/home/claude/vs')
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from tts import hear
import threading; L=threading.Lock()
LAT=float(os.environ.get('LAT','1.2'))
LONG="Расскажу. Жил на берегу старый смотритель маяка, и каждый вечер он зажигал огонь. Однажды в бурю огонь погас, и тогда он вышел на скалу с фонарём. Корабли увидели слабый свет и повернули в бухту. Утром рыбаки принесли ему хлеб и новую лампу. С тех пор маяк не гас ни разу."
class H(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def j(s,o):
        b=json.dumps(o,ensure_ascii=False).encode(); s.send_response(200); s.send_header('Content-Type','application/json'); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s): s.j({"data":[{"id":"m"}]})
    def do_POST(s):
        b=s.rfile.read(int(s.headers.get('Content-Length',0)))
        if 'transcriptions' in s.path:
            i=b.find(b'RIFF'); w=wave.open(io.BytesIO(b[i:])); x=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
            with L: t=hear(x,w.getframerate()).strip()
            t=t[:1].upper()+t[1:]
            print(json.dumps({"t":time.time(),"stt":t,"sec":round(len(x)/16000,1)},ensure_ascii=False),flush=True); return s.j({"text":t})
        d=json.loads(b); u=[m for m in d.get('messages',[]) if m['role']=='user'][-1]['content']; u=u if isinstance(u,str) else str(u)
        q=u.split('\n\n')[-1].replace('(Сообщение пользователя)\n','').strip()[-160:]
        print(json.dumps({"t":time.time(),"llm":q,"tools":len(d.get('tools') or []),"stream":bool(d.get('stream'))},ensure_ascii=False),flush=True)
        sysm=str((d.get('messages') or [{}])[0].get('content') or '')
        if 'слух голосовой помощницы' in sysm:
            sp=u.split('Прозвучало:')[-1].lower(); a='ЛЮДЯМ' if re.search('договор|склад|подпис|обед|отправил|дожд|пробк|водител|маша|суп',sp) else 'ДАЛЬШЕ' if len(sp.split())<=3 and 'понятно' in sp else 'МНЕ'
            print(json.dumps({'judge':a,'sp':sp[:80]},ensure_ascii=False),flush=True)
            s.send_response(200); s.send_header('Content-Type','text/event-stream'); s.end_headers(); s.wfile.write(('data: '+json.dumps({'choices':[{'delta':{'content':a}}]},ensure_ascii=False)+'\n\ndata: [DONE]\n\n').encode()); return
        a=LONG if re.search('истори|сказк',q.lower()) else "Хорошо, поняла: "+q[-60:]+"."
        if not d.get('stream'): return s.j({"choices":[{"message":{"role":"assistant","content":a},"finish_reason":"stop"}]})
        time.sleep(LAT); s.send_response(200); s.send_header('Content-Type','text/event-stream'); s.end_headers()
        try:
            for w in re.findall(r'\S+\s*',a):
                s.wfile.write(('data: '+json.dumps({"choices":[{"delta":{"content":w}}]},ensure_ascii=False)+'\n\n').encode()); s.wfile.flush(); time.sleep(.02)
            s.wfile.write(b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
        except OSError: pass
hear(np.zeros(16000,dtype=np.float32))
ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1])),H).serve_forever()
