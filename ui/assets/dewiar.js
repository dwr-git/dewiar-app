/* Связь страниц интерфейса с ядром по WebSocket — общий объект window.core для всех окон.
   Протокол описан в core/bridge.py: первым сообщением {cmd:"hello", token}, ядро отвечает снимком состояния
   (core.snapshot, событие "hello"); затем вызовы core.call(cmd, args) -> Promise по {id → reply} и поток событий
   (core.on(type, fn), "*" — любое событие, "offline" — связь пропала).
   token и port приходят в адресе страницы (?token=…&port=…, их подставляет ui/app.py).
   При разрыве ждущие вызовы отклоняются, переподключение — каждые 1,5 с, пока ядро не ответит.
   window.api() — методы окна pywebview (там, где окно открыто через него), иначе null. */
/* Ключ моста окна и параметры адреса — в assets/boot.js (первый скрипт каждой страницы): адрес окна там же очищается. */
(function () {
  // №814 (пакет 17.11): «почему нет связи с ядром?» — ядро так и не ответило: сказать, что делать, а не только что случилось.
  // Внутри обёртки: файл может подключиться к странице второй раз (№566) — повторное const снаружи ломало бы весь скрипт
  const NO_CORE = "нет связи с ядром — фоновая часть Dewiar не отвечает. Подождите полминуты; не поможет — закройте Dewiar (значок у часов → «Выход») и откройте снова";
  const q = window.dwQuery ? dwQuery() : new URLSearchParams(location.search);
  class Core {
    constructor() {
      this.token = q.get("token") || ""; this.port = q.get("port") || "8765";
      this.handlers = {}; this.pending = {}; this.n = 0; this.snapshot = null; this.connected = false;
      this.later = [];                   // сообщения, написанные без связи (sendLater) — уйдут, когда ядро вернётся
      this.connect();
    }
    on(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn);
      /* 30.11 (№1184): сокет открывается в конструкторе, и «hello» может прийти между двумя <script> — подписчик из
         следующего файла (лента студии) снимок пропускал, студия оставалась пустой до обновления. Поздний подписчик
         получает текущий снимок сразу (один раз, если к тому времени не отписался). */
      if (type === "hello" && this.connected && this.snapshot) {
        const snap = this.snapshot;
        setTimeout(() => { if ((this.handlers.hello || []).includes(fn)) { try { fn(snap); } catch (err) { console.error(err);
          if (window.__jsErr) window.__jsErr.push(`hello: ${err && err.message}`); } } }, 0);
      }
      return this; }
    off(type, fn) { this.handlers[type] = (this.handlers[type] || []).filter(f => f !== fn); return this; }
    emit(type, e) { (this.handlers[type] || []).forEach(fn => { try { fn(e); } catch (err) { console.error(err);
      if (window.__jsErr) window.__jsErr.push(`${type}: ${err && err.message}`); } }); }   // №530: и в журнал ядра (studio/news.js)
    connect() {
      let ws;
      try { ws = new WebSocket(`ws://127.0.0.1:${this.port}`); } catch (e) { return this.retry(); }
      this.ws = ws;
      /* №819 (17.11: виджет полчаса «Подключаюсь…», перезапуск не помог — студия при этом работала): попытка подключиться,
         начатая, пока ядро перезапускалось после обновления, может зависнуть навсегда — ни ответа, ни закрытия, а новая
         попытка шла только после закрытия. Сторож: за 8 с соединение не открылось или за 40 с нет «hello» (слабый компьютер
         собирает снимок долго — не торопим) — бросаем эту попытку и пробуем снова. */
      const W = window.DEWIAR_WS_WAIT || 8000;
      let guard;
      const drop = () => {
        if (this.ws !== ws || this.connected) return;
        ws.onclose = ws.onerror = ws.onmessage = null;
        try { ws.close(); } catch (e) { /* уже закрыт */ }
        this.retry();
      };
      guard = setTimeout(() => { if (ws.readyState === 0) drop(); else guard = setTimeout(drop, W * 4); }, W);
      ws.onopen = () => ws.send(JSON.stringify({ cmd: "hello", token: this.token }));
      ws.onmessage = (m) => {
        const e = JSON.parse(m.data);
        if (e.type === "hello") { clearTimeout(guard); this.snapshot = e.data; this.connected = true; this.emit("hello", e.data); this._flush(); return; }
        if (e.type === "reply") {
          const p = this.pending[e.id]; delete this.pending[e.id];
          if (p) e.ok ? p.resolve(e.data) : p.reject(new Error(e.error || "ошибка"));
          return;
        }
        this.emit(e.type, e); this.emit("*", e);
      };
      ws.onclose = () => {
        clearTimeout(guard);
        if (this.connected) this.emit("offline", {});
        this.connected = false;
        // lost — запрос ушёл, ответ потерян: сделано или нет, неизвестно (блокнот, GitHub №34, так и пишет)
        Object.values(this.pending).forEach(p => p.reject(Object.assign(new Error("нет связи с ядром"), { lost: true }))); this.pending = {};
        this.retry();
      };
      ws.onerror = () => {};
    }
    retry() { clearTimeout(this._rt); this._rt = setTimeout(() => this.connect(), 1500); }
    /* Сообщение человека (виджет, чат студии): нет связи — не теряем, а отправляем, как только ядро вернётся (пакет 23.10,
       №200: «теряется связь с ядром — большое сообщение пропадает, набираю заново»). Старше 10 минут — уже не отправляем. */
    sendLater(cmd, args = {}) {
      if (this.connected) return this.call(cmd, args);
      return new Promise((resolve, reject) => { this.later.push({ cmd, args, resolve, reject, t: Date.now() }); });
    }
    _flush() {
      const q = this.later; this.later = [];
      q.forEach(x => Date.now() - x.t < 600000 ? this.call(x.cmd, x.args).then(x.resolve, x.reject)
        : x.reject(Object.assign(new Error("не отправлено: ядро долго не отвечало"), { stale: true })));
    }
    get waiting() { return this.later.length; }
    /* Нет связи — подождать её до 6 с, а не отказать сразу (владелец 27.10 и №308: «с виджета в заметки — первый раз
       пустая страница и „нет связи с ядром“, второй раз всё открывается»: студия звала ядро раньше, чем успела
       подключиться). Ядро так и не ответило — тогда «нет связи с ядром». */
    /* Снимок экрана для жалобы (bug_shot) — как есть, вместе с виджетом. Прятали его на время снимка (№559) — владелец, 01.12 и
       02.01: «виджет исчезает», а ошибка чаще всего в нём самом. Экран снимаем таким, каким его видит человек. */
    async shot(args = {}) {
      const a = window.api && window.api();
      // №1454 (Mac): снимок — из процесса окон (у него разрешение «Запись экрана»), ядру — готовая картинка
      let img = "";
      if (!args.image && a && a.screen_png) { try { img = await a.screen_png(); } catch (e) { img = ""; } }
      return this.call("bug_shot", img ? Object.assign({}, args, { image: img }) : args);
    }
    call(cmd, args = {}) {
      if (!this.connected) return new Promise((resolve, reject) => {
        let done = false;
        const go = () => { if (done) return; done = true; clearTimeout(t); this.off("hello", go); this.call(cmd, args).then(resolve, reject); };
        const t = setTimeout(() => { if (done) return; done = true; this.off("hello", go); reject(new Error(NO_CORE)); }, window.DEWIAR_CALL_WAIT || 6000);
        this.on("hello", go);
      });
      return new Promise((resolve, reject) => {
        const id = ++this.n; this.pending[id] = { resolve, reject };
        this.ws.send(JSON.stringify({ id, cmd, args }));
      });
    }
  }
  window.core = new Core();
  window.api = () => (window.pywebview && window.pywebview.api) || null;
  /* Linux, одна русская раскладка (02.01; проверено в настоящем WebKitGTK): Ctrl+М, Ctrl+С, Ctrl+Ч, Ctrl+Ф движок окна за вставку, копирование,
     вырезание и «выделить всё» не считает — клавиша приходит, а события нет. Одно место на все окна: событие не пришло — делаем сами; вставка —
     тем же событием paste, поэтому картинки, код и ссылки поле разбирает как обычно. */
  const EDIT = { KeyV: "paste", KeyC: "copy", KeyX: "cut", KeyA: "selectAll" }, came = {};
  ["paste", "copy", "cut"].forEach(n => document.addEventListener(n, (e) => { if (e.isTrusted) came[n] = Date.now(); }, true));      // своё событие — не в счёт
  const canType = (n) => !!n && (n.isContentEditable || (/^(INPUT|TEXTAREA)$/.test(n.tagName) && !n.readOnly && !n.disabled));
  if (/Linux|X11/.test(navigator.userAgent) && !/Android|Chrome/.test(navigator.userAgent)) window.addEventListener("keydown", (e) => {
    const what = EDIT[e.code];
    if (!what || !e.ctrlKey || e.altKey || e.metaKey || e.defaultPrevented || !/^[а-яёіїўґ]$/i.test(e.key)) return;
    if (what === "selectAll") { const a = document.activeElement; if (a && a.select) a.select(); else if (canType(a)) document.execCommand("selectAll"); return; }
    const t0 = Date.now(), plain = e.shiftKey;
    setTimeout(async () => {
      if ((came[what] || 0) >= t0) return;             // движок справился сам
      if (what !== "paste") { document.execCommand(what); return; }
      const el = document.activeElement || document.body, a = window.api();
      let t = ""; if (a && a.clip_read) try { t = await a.clip_read() || ""; } catch (er) { }
      if ((document.activeElement || document.body) !== el) return;      // пока читали буфер, ушли в другое поле
      const dt = new DataTransfer(); if (t) dt.setData("text/plain", t);
      const ev = new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true });
      if ((!plain || !canType(el)) && !el.dispatchEvent(ev) || !t || !canType(el)) return;
      document.execCommand("insertText", false, t);
    }, 60);
  });
  // №566: файл, брошенный мимо поля приёма, окно открывало вместо себя (Linux — «кракозябры» во всё окно). Последний рубеж
  // для всех окон: никто не принял — не открываем (поля приёма и страницы сами решают раньше, на document)
  const files = (e) => !!(e.dataTransfer && [...(e.dataTransfer.types || [])].includes("Files"));
  window.addEventListener("dragover", (e) => { if (files(e) && !e.defaultPrevented) { e.preventDefault(); e.dataTransfer.dropEffect = "none"; } });
  window.addEventListener("drop", (e) => { if (files(e) && !e.defaultPrevented) e.preventDefault(); });
})();
