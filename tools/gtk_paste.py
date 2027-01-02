#!/usr/bin/env python3
"""Вставка, копирование и раскладки — в настоящем движке окна Ubuntu (WebKitGTK), а не в браузере проверок (02.01.2027, «перестал вставляться текст»).
Нужно: gir1.2-webkit2-4.1 python3-gi xvfb xdotool xclip dbus-x11. Запуск:
  WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 LIBGL_ALWAYS_SOFTWARE=1 GDK_BACKEND=x11 xvfb-run -a dbus-run-session -- /usr/bin/python3.12 tools/gtk_paste.py
Печатает по строке на случай: что в листе, какие вставки пришли, какие клавиши увидела страница."""
LOCK = '''import ctypes,sys
X=ctypes.CDLL("libX11.so.6"); X.XOpenDisplay.restype=ctypes.c_void_p; d=X.XOpenDisplay(None); X.XkbLockGroup.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_uint]; X.XkbLockGroup(d,0x100,int(sys.argv[1])); X.XSync.argtypes=[ctypes.c_void_p,ctypes.c_int]; X.XSync(d,0)
'''
SLOW = '''import gi,sys,time
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Gdk,GLib
w=Gtk.Window(); w.realize(); d=float(sys.argv[1])
Gtk.selection_add_target(w,Gdk.SELECTION_CLIPBOARD,Gdk.Atom.intern("UTF8_STRING",False),1)
Gtk.selection_add_target(w,Gdk.SELECTION_CLIPBOARD,Gdk.Atom.intern("text/plain",False),1)
def get(wi,sd,info,t): time.sleep(d); sd.set_text("МЕДЛЕННО",-1)
w.connect("selection-get",get); Gtk.selection_owner_set(w,Gdk.SELECTION_CLIPBOARD,0); Gtk.main()
'''
import gi, json, os, subprocess, sys, time, urllib.parse as up
gi.require_version("Gtk","3.0"); gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, GLib, WebKit2, Gdk
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import tempfile
HERE=tempfile.mkdtemp()
open(HERE+"/lock.py","w").write(LOCK); open(HERE+"/slow.py","w").write(SLOW)
src=open(ROOT+"/tests/scene1130_test.py",encoding="utf-8").read(); i=src.index('CORE = """')+10; CORE=src[i:src.index('"""',i)]
API="""window.pywebview={api:new Proxy({},{get:(t,k)=>(...a)=>{(window.apiCalls=window.apiCalls||[]).push(k); if(k==='clip_read')return new Promise(r=>{window._cr=r; document.title='CLIP'+Math.random()}); return Promise.resolve(k==='clipboard_image'?'':true)}})};
window.P=[];document.addEventListener('paste',e=>P.push({t:(e.clipboardData.getData('text/plain')||'').slice(0,30),types:[...e.clipboardData.types]}),true);
window.K=[];document.addEventListener('keydown',e=>K.push([e.key,e.code,e.ctrlKey]),true);"""
ucm=WebKit2.UserContentManager()
for s in (API,CORE): ucm.add_script(WebKit2.UserScript.new(s,WebKit2.UserContentInjectedFrames.TOP_FRAME,WebKit2.UserScriptInjectionTime.START,None,None))
v=WebKit2.WebView.new_with_user_content_manager(ucm); st=v.get_settings(); st.set_property("allow-file-access-from-file-urls",True); st.set_property("allow-universal-access-from-file-urls",True); st.set_property("hardware-acceleration-policy",WebKit2.HardwareAccelerationPolicy.NEVER)
w=Gtk.Window(title="T"); w.set_default_size(900,640); w.add(v); w.show_all()
v.load_uri("file://"+ROOT+"/ui/pad.html?skin=brand&cfg="+up.quote(json.dumps({"side":"left","gap":14,"clips":[]})))
def titled(*a):
    if (v.get_title() or "").startswith("CLIP"):
        t=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or ""
        v.evaluate_javascript("window._cr("+json.dumps(t)+")",-1,None,None,None,None)
v.connect("notify::title",titled)
def spin(s):
    t=time.time()
    while time.time()-t<s:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.01)
def js(code):
    out=[]
    def cb(o,r):
        try: out.append(o.evaluate_javascript_finish(r).to_string())
        except Exception as e: out.append("ERR "+str(e))
    v.evaluate_javascript("(()=>{"+code+"})()",-1,None,None,None,cb)
    t=time.time()
    while not out and time.time()-t<5: spin(.02)
    return out[0] if out else None
def sh(*a,**k): return subprocess.run(a,**k)
def clip(t): 
    subprocess.Popen(["xclip","-selection","clipboard"],stdin=subprocess.PIPE).communicate(t.encode()); spin(.3)
def key(k): subprocess.Popen(["xdotool","key","--clearmodifiers",k]); spin(1.2)
def state(): return js("const r=JSON.stringify([ED0().innerText.trim().slice(0,120),P,K.slice(-3),document.activeElement&&document.activeElement.id,(document.querySelector('#st')||{}).textContent||'',(window.apiCalls||[]).slice(-4)]);P.length=0;K.length=0;return r")
spin(3); wid=w.get_window().get_xid(); sh("xdotool","windowfocus",str(wid)); spin(.5)
js("window.ED0=()=>document.querySelector('[contenteditable=true]')")
print("ред.:",js("return ED0()?ED0().id+'|'+ED0().className:'нет'"))
foc="const e=ED0();e.innerHTML='<p><br></p>';e.focus();const s=getSelection();s.selectAllChildren(e.firstChild);s.collapseToEnd();"
def case(name,pre="",layout=None,group=None,text="ВСТАВКА-1",press="ctrl+v",focus=True):
    if layout: sh("setxkbmap",*layout.split()); spin(.3)
    if group is not None: sh(sys.executable,HERE+"/lock.py",str(group)); spin(.3)
    clip(text)
    js(foc if focus else "ED0().innerHTML='<p><br></p>';"); 
    if pre: js(pre)
    spin(.3); key(press); print(name,"=>",state())

js("window.PP=[];document.addEventListener('paste',e=>PP.push((e.clipboardData.getData('text/plain')||'').slice(0,20)),true)")
s0=state
def state(): return js("const r=JSON.stringify([ED0().innerText.trim().slice(0,60),PP,K.slice(-2),document.activeElement&&document.activeElement.id,(document.querySelector('#st')||{}).textContent.slice(0,40),(window.apiCalls||[]).slice(-3)]);PP.length=0;K.length=0;(window.apiCalls||[]).length=0;return r")
def key(k):
    subprocess.Popen(["xdotool","keydown","37","key","55","keyup","37"] if k=="ctrl+v" else ["xdotool","key",k]); spin(float(os.environ.get("W","1.5")))
case("us",layout="us")
sh("setxkbmap","-layout","us,ru"); spin(.5)
case("us,ru: группа us",group=0)
case("us,ru: группа ru",group=1)
case("ru одна",layout="ru")
sh("setxkbmap","-layout","ru,us"); spin(.5)
case("ru,us: группа ru",group=0)
case("ru,us: группа us",group=1)
case("us",layout="us",group=0)
case("без фокуса",pre="document.activeElement.blur();getSelection().removeAllRanges();",focus=False)
def outc():
    p=subprocess.Popen(["xclip","-o","-selection","clipboard"],stdout=subprocess.PIPE,text=True); spin(1.5); p.kill() if p.poll() is None else 0; return p.stdout.read()
js(foc); clip("# Заголовок\n- раз\n- два"); sh("setxkbmap","-layout","ru"); spin(.5); key("ctrl+v"); print("ru: Markdown =>",js("return ED0().innerHTML.slice(0,160)"))
js("ED0().innerHTML='<p>копия слова</p>';ED0().focus();getSelection().selectAllChildren(ED0().firstChild)"); subprocess.Popen(["xdotool","keydown","37","key","54","keyup","37"]); spin(1.5)
print("ru: Ctrl+С =>",outc())
js("getSelection().collapseToEnd()"); subprocess.Popen(["xdotool","keydown","37","key","38","keyup","37"]); spin(1); print("ru: Ctrl+Ф =>",js("return String(getSelection())"))
subprocess.Popen(["xdotool","keydown","37","key","53","keyup","37"]); spin(1.2); print("ru: Ctrl+Ч =>",repr(js("return ED0().innerText.trim()")),outc())
sh("setxkbmap","-layout","us"); spin(.4)
js("ED0().innerHTML='<p>первая строка</p><p>вторая</p>';ED0().focus();const s=getSelection();s.collapse(ED0().firstChild.firstChild,6);"); spin(.3); js("document.querySelector('button').focus()"); clip(" ВСТАВКА"); key("ctrl+v"); print("курсор был посреди строки, нажата кнопка =>",js("return ED0().innerText"))
# медленный владелец буфера
slow=subprocess.Popen([sys.executable,HERE+"/slow.py",os.environ.get("D","3")]); spin(1.5)
js(foc); key("ctrl+v"); print("владелец буфера отвечает медленно (сразу) =>",state()); spin(5); print("  через 5 с =>",state())
slow.kill(); spin(.5); js(foc); key("ctrl+v"); print("владелец буфера закрылся =>",state())
