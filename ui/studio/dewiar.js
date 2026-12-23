/* Студия Dewiar: раздел «Dewiar.pro» (сводка по сервису карточками), Dewiar Облако по ключу (карточка в «Мозге», заряд,
   пополнение, расход), подключение своего сервера моделей — и запуск студии: обработчик события hello.
   Файлы студии подключаются по порядку из ui/settings.html и делят одну глобальную область; этот файл последний, поэтому
   всё, что нужно всем разделам при старте, — здесь: core.on("hello") раздаёт снимок состояния ядра (S, personas,
   пресеты, голоса) функциям всех файлов, а bindFields() в конце вешает обработчики на поля data-k.
   hello приходит при каждом переподключении к ядру — обработчик должен выдерживать повторный запуск.
   Команды ядра: device, sync_*, cloud_*, account_*, net*, av_*, update_*, rag_scope, probe_server, phone_config. */
/* ---------- Dewiar.pro: всё о сервисе на одной странице ----------
   DW — последние ответы ядра по каждой карточке; dwRender() рисует всё из DW, dwLoad(full) обновляет DW
   (full — «Проверить всё»: заново спросить сайт, сеть и антивирус). dwSet — значок состояния карточки. */
const DW = { acc: null, cloud: null, dev: null, av: null, tg: null, mx: null, upd: null, kb: null, checked: {} };
const dwSet = (id, cls, text) => { const e = $("#dws-" + id); if (!e) return; e.className = "dws " + (cls || ""); e.textContent = text; };
function dwSyncRender() {
  const s = DW.sync; if (!s) return;
  const t = s.at ? new Date(s.at * 1000) : null, devs = (s.devices || []).map(d => d.name).filter(Boolean);
  $("#dw-sync-on").checked = !!s.on; $("#dw-sync-on").disabled = !s.available;
  $("#dw-sync-via").textContent = s.available ? "по " + s.via : "нужен вход аккаунтом или ключ Dewiar (карточки выше)";
  $("#dw-sync-now").disabled = !s.available || !s.on;
  $("#dw-sync-st").textContent = !s.available ? "" : !s.on ? "выключено" : s.ok === false ? s.error
    : t ? `в ${t.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}` + (devs.length ? ` · ещё: ${devs.join(", ")}` : " · других устройств пока нет") : "первая — в течение минуты";
  dwSet("sync", !s.available || !s.on ? "" : s.ok === false ? "bad" : s.ok ? "ok" : "", !s.available ? "нет входа" : !s.on ? "выключена" : s.ok === false ? "ошибка" : s.ok ? "работает" : "—");
  // шифрование на устройстве: включено, ждём ключ от своего устройства или выключено
  const e = s.e2e || {};
  $("#dw-e2e").checked = !!e.on; $("#dw-e2e").disabled = !s.available || !s.on;
  $("#dw-e2e-why").textContent = e.on ? "Включено: в облаке — только шифротекст; ключ — у ваших устройств. Новое устройство получит его само, когда эти будут на связи."
    : e.remote && !e.key ? `Ваши данные зашифрованы на другом устройстве — жду ключ от него (оно должно быть включено и на связи)${e.locked ? `; пока не открыто записей: ${e.locked}` : ""}.`
    : "Заметки, дела, деньги и память уходят в облако уже зашифрованными — ключ знают только ваши устройства, сервер dewiar.pro их не прочитает. Включите на одном — остальные получат ключ сами.";
}
$("#dw-e2e").onchange = async (ev) => {
  const on = ev.target.checked;
  if (!on && !await ask("Выключить шифрование на этом компьютере? Свои изменения он снова будет отправлять открытыми. На других устройствах выключите отдельно.")) { ev.target.checked = true; return; }
  ev.target.disabled = true;
  DW.sync = await core.call("sync_e2e", { on }).catch(x => (toast(x.message), DW.sync)); dwSyncRender();
};
$("#dw-sync-on").onchange = async (e) => { DW.sync = await core.call("sync_set", { on: e.target.checked }).catch(x => (toast(x.message), DW.sync)); dwSyncRender(); };
$("#dw-sync-now").onclick = async (e) => { e.target.disabled = true; $("#dw-sync-st").textContent = "синхронизирую…";
  DW.sync = await core.call("sync_now").catch(x => (toast(x.message), DW.sync)); dwSyncRender(); };
function dwRender() {
  dwSyncRender();
  const a = DW.acc || {}, c = DW.cloud || {}, d = DW.dev, st = (S && S.stt) || {}, tt = (S && S.tts) || {};
  // аккаунт
  $("#dw-acc-out").style.display = a.logged_in ? "none" : ""; $("#dw-acc-in").style.display = a.logged_in ? "" : "none";
  $("#dw-who").textContent = a.logged_in ? (a.user && a.user.login || a.login) : "";
  $("#dw-host").textContent = (a.server || "https://dewiar.pro").replace(/^https?:\/\//, "");
  if (!a.logged_in && a.login && !$("#dw-login").value) $("#dw-login").value = a.login;
  if (a.server && !/\/\/dewiar\.pro\/?$/.test(a.server)) $("#dw-server").placeholder = a.server;
  if (a.problem && !a.logged_in) { $("#dw-acc-res").className = "res bad"; $("#dw-acc-res").textContent = a.problem; }
  dwSet("acc", a.logged_in ? "ok" : a.problem ? "bad" : "", a.logged_in ? "вход выполнен" : a.problem ? "вход устарел" : "не выполнен");
  // модели
  const on = !!c.connected;
  $("#dw-cloud-on").style.display = on ? "" : "none"; $("#dw-cloud-off").style.display = on ? "none" : "";
  if (on) {
    // ключ облака показывает заряд в %, а вход аккаунтом (c.site) — общий счёт сайта в ИИ-талерах
    const err = c.error && c.percent === undefined, pct = Math.max(0, Math.min(100, c.percent ?? 0));
    const bal = c.balance_text || (c.balance != null ? String(c.balance).replace(".", ",") + " тал." : "");
    $("#dw-pct").textContent = err ? "—" : c.site ? bal : pct + "%"; $("#dw-fill").style.width = (err ? 0 : Math.max(pct, c.empty ? 0 : 2)) + "%";
    $("#dw-turns").textContent = err ? c.error : c.empty ? (c.site ? "на счёте закончились ИИ-талеры" : "заряд закончился")
      : c.site ? "общий счёт с сайтом" + (c.turns ? ` · примерно на ${c.turns.toLocaleString("ru-RU")} ${turnsWord(c.turns)}` : "") : `хватит примерно на ${(c.turns || 0).toLocaleString("ru-RU")} ${turnsWord(c.turns || 0)}`;
    $("#dw-cloud-who").textContent = (c.site ? "Счёт dewiar.pro" : c.account ? "По аккаунту dewiar.pro" : "Ключ …" + (c.tail || "")) + (c.active ? " · сейчас отвечают модели Dewiar" : " · сейчас отвечает ваша модель");
    $("#dw-cloud-use").style.display = c.active ? "none" : "";
    dwSet("cloud", err || c.frozen || c.empty ? "bad" : c.low ? "warn" : "ok", err ? "нет связи" : c.frozen ? "приостановлен" : c.empty ? "заряд 0" : c.low ? "мало заряда" : c.active ? "отвечают" : "в запасе");
  } else dwSet("cloud", a.logged_in ? "warn" : "", "не подключены");
  $("#dw-cloud-acc").style.display = !on && a.logged_in ? "" : "none";
  // речь на сервере
  const sttSrv = st.engine === "remote" && st.remote && (st.remote.cloud || st.remote.from_account);
  const canStt = !!(d && (d.cloud_stt || d.account_stt)), ttsSrv = tt.engine === "remote" && tt.remote && tt.remote.from_account;
  $("#dw-stt").checked = !!sttSrv; $("#dw-stt").disabled = !canStt && !sttSrv;
  $("#dw-stt-why").textContent = canStt || sttSrv ? "Быстро и точно даже на слабом компьютере; немного расходует заряд."
    : a.logged_in || (DW.cloud && DW.cloud.connected) ? "На сервере Dewiar распознавание речи сейчас не включено — компьютер распознаёт сам. Появится — переключатель станет доступен."
    : "Станет доступно после входа в аккаунт (или с ключом Dewiar).";
  const canTts = !!(a.logged_in && a.services && a.services.tts) || !!(d && d.cloud_tts);
  $("#dw-tts-row").style.display = canTts || ttsSrv ? "" : "none"; $("#dw-tts").checked = !!ttsSrv;
  dwSet("speech", sttSrv ? "ok" : canStt ? "" : "", sttSrv ? (ttsSrv ? "слух и голос" : "слух на сервере") : canStt ? "выключено"
    : a.logged_in || (DW.cloud && DW.cloud.connected) ? "нет на сервере" : "нужен вход");
  // знания
  const kbN = (personas || []).filter(p => (p.knowledge || []).length).length;
  if (!a.logged_in) { dwSet("kb", "", "нужен вход"); $("#dw-kb-text").textContent = "Ваши документы на dewiar.pro и публичная библиотека. Загружают их на сайте, ассистент ищет в них ответы. Нужен вход в аккаунт."; }
  else if (DW.kb && DW.kb.error) { dwSet("kb", "bad", "не отвечают"); $("#dw-kb-text").textContent = "Сайт Знаний не ответил: " + DW.kb.error + ". Нажмите «Проверить всё» ещё раз — если не поможет, проверьте «Сеть»."; }
  else {
    const n = DW.kb ? DW.kb.bases.length : null;
    dwSet("kb", n ? "ok" : n === 0 ? "warn" : "", n ? `баз: ${n}` : n === 0 ? "баз нет" : "подключены");
    $("#dw-kb-text").textContent = (n != null ? (n ? `Доступно баз: ${n} — ваши папки и разделы библиотеки.` : "На сайте пока нет ваших папок — загрузите документы на dewiar.pro.") : "Ваши документы и публичная библиотека.")
      + (kbN ? ` Базы подключены у персонажей: ${kbN}.` : " Подключите базу персонажу — он будет отвечать по ней, с цитатами.");
  }
  // мессенджеры
  const tg = DW.tg || {}, mx = DW.mx || {};
  $("#dw-tg").textContent = tg.paired ? `подключён: @${tg.bot}` : tg.connected ? "ждёт «Запустить» в Telegram" : "не подключён";
  $("#dw-mx").textContent = mx.paired ? "подключён" + (mx.bot ? ": " + mx.bot : "") : mx.connected ? "ждёт «Начать» в MAX" : "не подключён";
  $("#dw-tg-go").textContent = tg.paired ? "Настроить" : "Подключить"; $("#dw-mx-go").textContent = mx.paired ? "Настроить" : "Подключить";
  dwSet("chat", tg.paired || mx.paired ? "ok" : tg.connected || mx.connected ? "warn" : "", [tg.paired && "Telegram", mx.paired && "MAX"].filter(Boolean).join(" и ") || (tg.connected || mx.connected ? "ждут подтверждения" : "не подключены"));
  // компьютер
  if (d) {
    $("#dw-pc-kv").innerHTML = `<span>Память</span><div>${d.ram} ГБ${d.free ? ` (свободно ${d.free})` : ""}</div><span>Процессор</span><div>${d.cores} ${plural(d.cores, "ядро", "ядра", "ядер")}</div>`
      + `<span>Распознавание</span><div>${{ gigaam: "GigaAM (точное, тяжёлое)", vosk: "Vosk (лёгкое)", remote: "сервер" }[d.stt] || d.stt}</div><span>Голос</span><div>${{ vosk: "Vosk TTS", piper: "Piper (лёгкий)", remote: "сервер", espeak: "системный", off: "выключен" }[d.tts] || d.tts}</div>`;
    $("#dw-light").checked = !!d.light;
    $("#dw-pc-adv").textContent = d.advice || (d.level === "ok" ? "Мощности хватает — всё работает на этом компьютере." : "");
    dwSet("pc", d.level === "ok" ? "ok" : d.stt_server ? "ok" : "warn", d.level === "ok" ? "мощности хватает" : d.stt_server ? "слабый — помогает сервер" : d.level === "very_weak" ? "очень слабый" : "слабый");
    const weak = d.level !== "ok" && !d.stt_server, tight = !!(d.mem && d.mem.tight);
    $("#dw-weak").style.display = weak || tight ? "" : "none";
    if (tight && !weak) $("#dw-weak").innerHTML = `<b>Сейчас не хватает памяти</b><p>${escH(d.mem.text || "Открыто много других программ — окна и голос могут тормозить. Закройте лишнее.")}</p>`;
    if (tight) dwSet("pc", "warn", "мало свободной памяти");
    if (weak) $("#dw-weak").innerHTML = `<b>На этом компьютере мало мощности (${escH(d.why)})</b><p>${d.light ? "Включён лёгкий режим — ассистент работает, но распознаёт речь попроще." : "Ассистент может тормозить."}
      Чтобы стало быстро и точно, пусть думает и слушает сервер Dewiar:</p>
      <ol>${a.logged_in || d.cloud ? `<li>Включите ниже «Распознавать речь на сервере» — и всё.</li>` : `<li><a href="#" data-free>«Подключить мозг Dewiar»</a> — без регистрации, за минуту (или войдите в аккаунт dewiar.pro ниже, если он у вас есть).</li><li>Готово: модели и распознавание речи включатся на сервере сами.</li>`}</ol>`;
    $("#dw-dot").classList.toggle("on", weak || tight);
  }
  // антивирус
  const av = DW.av;
  $("#dwc-av").style.display = av && av.supported ? "" : "none";
  if (av && av.supported) {
    const m = av.main || {}, adv = av.advice || {};
    $("#dw-av-text").textContent = (av.products || []).length ? `Установлен: ${(av.products || []).map(p => p.name + (p.on ? "" : " (выключен)")).join(", ")}.` + (av.missing.length ? " Часть файлов Dewiar пропала — похоже, антивирус убрал их в карантин." : " Если он мешает Dewiar (ложная тревога), добавьте папку в исключения:")
      : "Если антивирус мешает Dewiar (ложная тревога), добавьте папку в исключения:";
    $("#dw-av-path").textContent = (av.paths || [])[0] || "";
    $("#dw-av-steps").innerHTML = (adv.steps || []).slice(0, 3).map(x => `<li>${escH(x)}</li>`).join("");
    $("#dw-av-ex").style.display = adv.auto ? "" : "none";
    dwSet("av", av.missing.length ? "bad" : "ok", av.missing.length ? "убрал файлы" : (m.name || "в порядке"));
  }
  // сеть: если dewiar.pro не открывается напрямую — свой прокси или прокси Dewiar; px.dataset.dirty — поле правят, не перетираем
  const n = DW.net;
  if (n) {
    const px = $("#dw-px");
    if (document.activeElement !== px && !px.dataset.dirty) px.value = n.proxy || "";
    $("#dw-px-dw").checked = !!n.dewiar;
    // №1229 (01.12): раздачу прокси Dewiar выключил администратор — «Использовать прокси Dewiar» и «Запасной путь» не
    // показываем (обещали то, чего нет); остаётся свой прокси — поле выше
    const dwOff = !!n.dewiar_off && !n.dewiar;
    $("#dw-px-dw").closest(".switch").style.display = dwOff ? "none" : ""; $("#dw-rv").closest(".switch").style.display = dwOff ? "none" : "";
    $("#dw-rv").checked = n.reserve !== false;
    $("#dw-rv").disabled = !!(n.proxy || n.dewiar);        // свой прокси или прокси Dewiar включены — и так всё через прокси
    $("#dw-rv-hint").dataset.state = n.reserve_used ? "used" : n.reserve_ready ? "ready" : "";
    $("#dw-rv-hint").textContent = n.proxy || n.dewiar ? "Не нужен: запросы к Dewiar уже идут через прокси."
      : n.reserve_used ? "Сейчас работает: dewiar.pro напрямую не открывался — программа ходит через прокси Dewiar."
      : n.reserve_ready ? "Готов: если провайдер или сеть не пустят к dewiar.pro, программа сама пойдёт через прокси Dewiar и скажет об этом."
      : "Сначала — напрямую. Если провайдер или сеть не пускают к dewiar.pro, программа сама идёт через прокси Dewiar, полученный заранее (нужен вход аккаунтом или ключ Dewiar).";
    $("#dw-web").checked = !(S && S.net && S.net.web_via === false);   // S ещё не пришло — без падения (studio1022 моргал)
    const ck = n.check, viaOk = ck && ck.proxy && ck.proxy[0], dirOk = ck && ck.direct[0];
    if (ck) { $("#dw-net-res").className = "res " + (dirOk || viaOk ? "ok" : "bad"); $("#dw-net-res").textContent = ck.advice; }
    if (ck) dwSet("net", ck.proxy ? (viaOk ? "ok" : "bad") : (dirOk ? "ok" : "bad"), ck.proxy ? (viaOk ? "через прокси" : "прокси не работает") : (dirOk ? "напрямую" : "сайт не открывается"));
    else dwSet("net", n.on ? "ok" : "", n.on ? (n.via === "dewiar" ? "прокси Dewiar" : "через прокси") : "напрямую");
    if (n.dewiar_error) { $("#dw-net-res").className = "res bad"; $("#dw-net-res").textContent = "Прокси Dewiar: " + n.dewiar_error; }
    else if (n.sys_socks4 && !(ck && (dirOk || viaOk))) { $("#dw-net-res").className = "res"; $("#dw-net-res").textContent = n.sys_socks4; }   // прокси Windows — SOCKS4
  }
  // обновления
  const u = DW.upd;
  if (u) {
    const d = u.downloading;
    $("#dw-upd-text").textContent = u.available ? `Доступна версия ${u.available.version} — уже скачана.` : d ? `Скачиваю ${d.version} — ${d.pct | 0} %${d.from ? " (с " + d.from + ")" : ""}`
      : `Dewiar ${u.current}` + (u.error ? ` · не проверилось: ${u.error}` : u.checked ? " — последняя версия." : "");
    $("#dw-upd-open").style.display = u.available ? "" : "none";
    dwSet("upd", u.available ? "warn" : d ? "run" : u.error ? "bad" : "ok", u.available ? "есть новая" : d ? "скачиваю" : u.error ? "ошибка" : "последняя");
  }
  // свёрнутый блок «Компьютер, сеть, антивирус и обновления»: в заголовке — их метки; что-то не так — раскрывается сам
  // (если человек сам его не сворачивал)
  const tech = ["pc", "net", "upd"].concat(av && av.supported ? ["av"] : []), more = $("#dw-more");
  const techBad = tech.filter(k => / (bad|warn)/.test($("#dws-" + k).className));
  $("#dw-more-sum").innerHTML = (techBad.length ? techBad : tech).map(k => $("#dws-" + k)).filter(e => e.textContent.trim() && e.textContent !== "—")
    .map(e => `<span class="${escH(e.className)}">${escH(e.textContent)}</span>`).join("");
  if (techBad.length && !more.dataset.user) more.open = true;
  const cards = ["acc", "cloud", "speech", "kb", "chat", "pc", "net", "upd"].concat(av && av.supported ? ["av"] : []);
  const okN = cards.filter(k => ($("#dws-" + k).className || "").includes(" ok")).length, badN = cards.filter(k => ($("#dws-" + k).className || "").includes(" bad")).length;
  $("#dw-sum").textContent = DW.checked.at ? `Работает ${okN} из ${cards.length}` + (badN ? ` · требует внимания: ${badN}` : "") + ` · проверено в ${new Date(DW.checked.at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}` : "";
}
/* Карточка «Рефералы» — только код, сколько приглашено и дорога в раздел «Рефералы» (studio/refs.js) */
const refTal = (x) => String(Math.round((+x || 0) * 100) / 100).replace(".", ",");
async function dwRef() {
  let d;
  try { d = await core.call("ref_info"); } catch (e) { dwSet("ref", "", "нужен вход"); $("#dw-ref-text").textContent = "Поделитесь Dewiar — подарки талерами и вам, и другу. Сначала войдите аккаунтом или подключите ключ Dewiar."; return; }
  const list = d.invited || [];
  dwSet("ref", list.some(x => x.paid) ? "ok" : list.length ? "run" : "", list.length ? `приглашено ${list.length}` : "никого");
  $("#dw-ref-text").textContent = `Ваш код — ${d.code}.` + (list.length ? ` Приглашено ${list.length}, засчитано ${list.filter(x => x.paid).length}` + (d.earned > 0 ? `, получено ${refTal(d.earned)} тал.` : ".")
    : d.bonus > 0 ? ` Вам +${refTal(d.bonus)} тал. за каждого друга, который попользуется Dewiar ${d.days} дн.` : "");
}
$("#dw-ref-open").onclick = () => $('nav button[data-p="ref"]').click();
/* «Сеть Лиры» (04.11, core/liranet.py → server/dwrapp/liranet.php): переключатель «Пускать мои общие вопросы», правила с
   проверенной подписью (отпечаток ключа сети), «Мой узел». Стать нодой (в программе или сервером на Ubuntu) — раздел
   «Нода Лиры» (0.87, studio/node.js). */
const lnTal = (x) => String(Math.round((+x || 0) * 10000) / 10000).replace(".", ",");
const lnDate = (ts) => ts ? new Date(ts * 1000).toLocaleDateString("ru-RU", { day: "numeric", month: "long" }) : "";
async function lnLoad(trustNew) {
  const box = $("#dwc-lnet"); if (!box) return;
  let d;
  try { d = await core.call("lnet_info", trustNew ? { trust_new: true } : {}); } catch (e) { dwSet("lnet", "", "—"); $("#dw-ln-rules").textContent = e.message; return; }
  $("#dw-ln-share").checked = !!d.share;
  const sg = d.signed || {}, r = sg.rules || {}, me = d.me || {};
  $("#dw-ln-trust").hidden = !(sg.error && /сменился/.test(sg.error));
  if (!sg.ok) { $("#dw-ln-rules").className = "hint bad"; $("#dw-ln-rules").textContent = sg.error || "правила сети не получены"; }
  else {
    $("#dw-ln-rules").className = "hint";
    $("#dw-ln-rules").textContent = (r.on ? "Сеть открыта" : "Сеть пока закрыта") + ` · правила подписаны сайтом Dewiar (ключ — у владельца), отпечаток ${sg.fp}` + (sg.first ? " (запомнила его)" : "")
      + (r.pay && r.pay.share != null ? ` · ноде — ${Math.round(r.pay.share * 100)} % от списанного за её ответ` + (r.rate_since ? ` с ${lnDate(r.rate_since)}` : "") : " · начислений пока нет");
  }
  const nodes = me.nodes || [];
  $("#dw-ln-mine").hidden = !nodes.length;
  if (nodes.length) {
    const kv = [["Мой узел", nodes.map(n => `${n.gpu || n.name} — ${n.state_text}`).join("; ")],
      ["Ответов за сутки", `${me.answers_day || 0} · токенов ${(me.tokens_day || 0).toLocaleString("ru-RU")}`],
      ["Начислено", `${lnTal(me.paid_total)} тал.` + (me.waiting > 0 ? ` · ещё ${lnTal(me.waiting)} ждут решения владельца` : "")],
      ["Доля ноде", me.pay_share != null ? `${Math.round(me.pay_share * 100)} % от списанного за её ответ` + (me.rate_since ? `, с ${lnDate(me.rate_since)}` : "") : "не задана — начислений нет"]];
    if (nodes.some(n => n.new)) kv.push(["Новый узел", "первые 7 дней начисления ×0,5"]);
    $("#dw-ln-kv").innerHTML = kv.map(([k, v]) => `<span>${escH(k)}</span><b>${escH(v)}</b>`).join("");
    $("#dw-ln-pause").checked = nodes.every(n => n.paused);
  }
  dwSet("lnet", nodes.some(n => n.state === "on" && !n.paused) ? "ok" : nodes.length ? "run" : d.share ? "ok" : "", nodes.length ? nodes[0].state_text : d.share ? "вопросы — в сеть" : "выключено");
}
$("#dw-ln-share").onchange = async (e) => {
  const on = e.target.checked, res = $("#dw-ln-res");
  try { await core.call("lnet_share", { on }); res.className = "res ok"; res.textContent = on ? "Общие вопросы иногда будет отвечать Сеть Лиры. Личное — только сервер Dewiar." : "Выключено: всё отвечает сервер Dewiar."; }
  catch (x) { e.target.checked = !on; res.className = "res bad"; res.textContent = x.message; }
  lnLoad();
};
$("#dw-ln-pause").onchange = async (e) => {
  const res = $("#dw-ln-res");
  try { await core.call("lnet_pause", { on: e.target.checked }); res.className = "res ok"; res.textContent = e.target.checked ? "Пауза: узел не берёт задания." : "Узел снова берёт задания."; }
  catch (x) { e.target.checked = !e.target.checked; res.className = "res bad"; res.textContent = x.message; }
  lnLoad();
};
$("#dw-ln-node").onclick = () => $('nav button[data-p="node"]').click();     // 0.87: ноды — свой раздел (studio/node.js)
$("#dw-ln-trust").onclick = async () => {
  if (!await ask("Доверять новому ключу сети? Делайте так, только если владелец Dewiar сам объявил о смене ключа — иначе правила могли подменить.")) return;
  lnLoad(true);
};
async function dwLoad(full) {
  dwRef();
  lnLoad();
  const tasks = [core.call("device").then(x => DW.dev = x), core.call("sync_status").then(x => DW.sync = x), core.call("cloud_status", { refresh: !!full }).then(x => DW.cloud = x), core.call("update_status").then(x => DW.upd = x)];
  if (!DW.av || full) tasks.push(core.call("av_status").then(x => DW.av = x));
  if (full) tasks.push(core.call("account_check").then(x => DW.acc = x));
  // net_check — медленная проверка соединения; без full оставляем её прошлый результат
  tasks.push(core.call(full ? "net_check" : "net").then(x => DW.net = full || !DW.net || !DW.net.check ? x : Object.assign(x, { check: DW.net.check })));
  await Promise.all(tasks.map(t => t.catch(() => {})));
  if (DW.acc && DW.acc.logged_in && (full || !DW.kb)) DW.kb = await core.call("rag_scope", { force: !!full }).catch(e => ({ error: e.message, bases: [] }));
  if (full) DW.checked.at = Date.now();
  dwRender();
  dwMeLoad();
}
/* «Как к вам обращаться» (0.69): автоподключение без анкеты — имя и контакт оставляют здесь, когда захотят (core contact_get/set
   → cloud.php /me/contact). Карточка — только у подключённых сами; у вошедших аккаунтом и по заявке её нет. */
async function dwMeLoad() {
  const box = $("#dw-me"); if (!box) return;
  const c = (S && S.cloud) || {};
  if (!c.auto || !c.key) { box.hidden = true; return; }
  box.hidden = false;
  try {
    const d = await core.call("contact_get");
    if (!$("#dw-me-name").dataset.dirty) $("#dw-me-name").value = d.name && d.name !== "Без имени" ? d.name : "";
    if (!$("#dw-me-contact").dataset.dirty) $("#dw-me-contact").value = d.contact || "";
  } catch (e) { }
}
["#dw-me-name", "#dw-me-contact"].forEach(id => { const i = $(id); if (i) { i.oninput = () => { i.dataset.dirty = "1"; }; i.onkeydown = (e) => { if (e.key === "Enter") $("#dw-me-go").click(); }; } });
if ($("#dw-me-go")) $("#dw-me-go").onclick = async (ev) => {
  const b = ev.target, res = $("#dw-me-res"), name = $("#dw-me-name").value.trim(), contact = $("#dw-me-contact").value.trim();
  if (!name && !contact) { res.className = "res bad"; res.textContent = "Напишите имя или контакт"; return; }
  b.disabled = true; res.className = "res"; res.textContent = "сохраняю…";
  try { await core.call("contact_set", { name, contact }); res.className = "res ok"; res.textContent = "Сохранено — спасибо!";
    $("#dw-me-name").dataset.dirty = $("#dw-me-contact").dataset.dirty = ""; }
  catch (e) { res.className = "res bad"; res.textContent = e.message; }
  b.disabled = false;
};
$("#dw-px").oninput = () => { $("#dw-px").dataset.dirty = "1"; };
$("#dw-px").onkeydown = (e) => { if (e.key === "Enter") $("#dw-px-save").click(); };
$("#dw-px-save").onclick = async (ev) => {
  const b = ev.target, res = $("#dw-net-res"), v = $("#dw-px").value.trim();
  b.disabled = true; res.className = "res"; res.textContent = v ? "проверяю, открывается ли dewiar.pro через этот прокси…" : "выключаю прокси…";
  try { DW.net = await core.call("net_proxy", { proxy: v }); $("#dw-px").dataset.dirty = ""; dwRender(); }
  catch (e) { res.className = "res bad"; res.textContent = e.message; dwSet("net", "bad", "не сохранён"); }
  b.disabled = false;
};
$("#dw-px-dw").onchange = async (ev) => {
  const on = ev.target.checked, res = $("#dw-net-res");
  ev.target.disabled = true; res.className = "res"; res.textContent = on ? "получаю прокси с dewiar.pro и проверяю…" : "выключаю…";
  try { DW.net = await core.call("net_dewiar", { on }); dwRender();
        if (on && DW.net.dewiar_off) { res.className = "res"; res.textContent = "Прокси Dewiar сейчас не раздаётся. Если провайдер блокирует dewiar.pro — укажите свой прокси в поле выше (HTTP или SOCKS5)."; } }
  catch (e) { res.className = "res bad"; res.textContent = e.message; }
  ev.target.disabled = false;
};
$("#dw-web").onchange = (ev) => save({ net: { web_via: ev.target.checked } });
$("#dw-rv").onchange = async (ev) => {
  const on = ev.target.checked; ev.target.disabled = true;
  try { DW.net = Object.assign(DW.net || {}, await core.call("net_reserve", { on })); dwRender(); }
  catch (e) { $("#dw-net-res").className = "res bad"; $("#dw-net-res").textContent = e.message; }
  ev.target.disabled = false;
};
core.on("account", e => { DW.acc = e.account; DW.kb = null; if ($("#p-dw").classList.contains("cur")) dwLoad(); });
core.on("cloud", e => { DW.cloud = e; if ($("#p-dw").classList.contains("cur")) dwRender(); });
core.on("telegram", e => { DW.tg = e; dwRender(); });
core.on("max", e => { DW.mx = e; dwRender(); });
core.on("device", e => { DW.dev = e; dwRender(); });
core.on("update", e => { DW.upd = e.update; if (e.update && $("#p-dw").classList.contains("cur")) dwRender(); });   // ход скачивания
$("#dw-check").onclick = async (ev) => {
  ev.target.disabled = true; $("#dw-sum").textContent = "проверяю…";
  ["acc", "cloud", "speech", "kb", "chat", "pc", "net", "upd", "av"].forEach(k => dwSet(k, "run", "проверяю…"));
  try {
    await core.call("update_check").then(x => DW.upd = x).catch(() => {});
    await dwLoad(true);
    const c = DW.cloud || {};
    if (c.connected && c.active) {                      // модели Dewiar действительно отвечают? (профиль облака ядро ведёт под id "dewiar-cloud")
      dwSet("cloud", "run", "спрашиваю модель…");
      const r = await core.call("llm_test", { profile: S.llm.profiles["dewiar-cloud"] }).catch(e => ({ error: e.message }));
      if (!r || r.error || r.ok === false) { dwSet("cloud", "bad", "не отвечают"); $("#dw-cloud-res").className = "res bad"; $("#dw-cloud-res").textContent = (r && r.error) || "модель не ответила"; }
      else { $("#dw-cloud-res").className = "res ok"; $("#dw-cloud-res").textContent = "Модель ответила — всё работает."; }
    }
  } finally { ev.target.disabled = false; dwRender(); }
};
$("#dw-go").onclick = async () => {
  const login = $("#dw-login").value.trim(), password = $("#dw-pass").value, r = $("#dw-acc-res");
  // 6 цифр вместо логина или пароля — это код «Добавить устройство» с другого устройства, а не вход (пакет 22.10, №167:
  // «код у меня перед глазами» — пять раз «неверный логин или пароль», потом сайт закрыл вход на 15 минут)
  const code = /^\d{6}$/.test(login.replace(/[\s-]/g, "")) ? login.replace(/[\s-]/g, "") : "";   // в поле логина — 6 цифр: это код
  const byCode = async () => {
    $("#dw-go").disabled = true; r.className = "res"; r.textContent = "Это код с другого устройства — подключаю по нему…";
    try { await core.call("pair_claim", { code }); $("#dw-pass").value = ""; r.className = "res ok"; r.textContent = "Подключено по коду — как на том устройстве."; setTimeout(() => dwLoad(), 1500); }
    catch (e) { r.className = "res bad"; r.textContent = e.message + " (код живёт 10 минут: возьмите новый — «Устройства» → «Подключить ещё устройство» на том устройстве)"; }
    finally { $("#dw-go").disabled = false; }
  };
  // №636 (пакет 11.11: «в браузере захожу, в программе не могу»): у аккаунтов, что выдаёт команда Dewiar, логин бывает из 6 цифр —
  // с паролем это вход, а не код. Код — когда пароля нет; есть пароль — сначала вход, «неверный логин или пароль» — тогда код
  if (code && !password) return byCode();
  if (!login || !password) { r.className = "res bad"; r.textContent = "Введите логин и пароль"; return; }
  $("#dw-go").disabled = true; r.className = "res"; r.textContent = "Вхожу…";
  // после входа ядро само подключает модели и Знания аккаунта — карточки перечитываем чуть позже
  try { const a = await core.call("account_login", { server: $("#dw-server").value.trim() || (DW.acc && DW.acc.server) || "", login, password }); $("#dw-pass").value = ""; renderAccount(a); DW.acc = a; r.className = "res ok"; r.textContent = "Вход выполнен — модели и Знания подключаются…"; setTimeout(() => dwLoad().then(() => { r.textContent = "Вход выполнен."; }), 2500); }
  catch (e) {
    r.className = "res bad"; r.textContent = e.message;
    if (code && /неверн|логин|пароль/i.test(e.message)) { await byCode(); return; }
    const pc = String(password).replace(/[\s-]/g, "");
    if (/^\d{6}$/.test(pc) && /неверн|логин|пароль/i.test(e.message))     // в поле пароля — 6 цифр: может, это код с другого устройства
      try { await core.call("cloud_connect", { key: pc }); $("#dw-pass").value = ""; r.className = "res ok"; r.textContent = "Это был код с другого устройства — подключено по нему."; setTimeout(() => dwLoad(), 1500); } catch (x) { }
  } finally { $("#dw-go").disabled = false; }
};
$("#dw-pass").onkeydown = (e) => { if (e.key === "Enter") $("#dw-go").click(); };
$("#dw-out").onclick = async () => { if (await ask("Выйти из аккаунта dewiar.pro? Модели и Знания по аккаунту отключатся.")) core.call("account_logout").then(a => { renderAccount(a); DW.acc = a; DW.kb = null; $("#dw-acc-res").textContent = ""; dwLoad(); }).catch(e => toast(e.message)); };
$("#dw-cloud-use").onclick = () => $("#cc-use").click();
$("#dw-cloud-go").onclick = async (ev) => { const r = $("#dw-cloud-res"); ev.target.disabled = true; r.className = "res"; r.textContent = "подключаю по аккаунту…";
  try { await cloudUse(); r.className = "res ok"; r.textContent = "Модели Dewiar подключены — отвечают они."; dwLoad(); } catch (e) { r.className = "res bad"; r.textContent = e.message; } ev.target.disabled = false; };
$("#dw-topup").onclick = () => openTopup();
/* «Пополнить» откуда угодно (0.82.1: кнопка в виджете после «талеры закончились», #topup в адресе): «Мозг», панель оплаты
   раскрыта и прокручена к себе */
function openTopup() {
  $('nav button[data-p="brain"]').click();
  setTimeout(() => { if ($("#cc-pay") && $("#cc-pay").style.display === "none") $("#cc-top").click(); if ($("#cloud-card")) $("#cloud-card").scrollIntoView({ behavior: "smooth" }); }, 200);
}
window.studioGo = (p) => {
  if (p === "topup") return openTopup();
  // «wxcity» (15.12): «смени город для погоды» голосом — «Главная» → «Утро с Лирой», поиск города открыт
  if (p === "wxcity") {
    window.MN_FORCE = true; ($('nav button[data-p="home"]') || { click() {} }).click();
    return setTimeout(() => { if (typeof mnLoad === "function" && !$("#mn-cedit") && !$("#mn-city")) mnLoad();
      const o = $("#mn-open"); if (o) o.click();                     // «Утро» свёрнуто на сегодня — раскрыть
      setTimeout(() => { const e = $("#mn-cedit"); if (e) e.click(); const i = $("#mn-city"); if (i) { i.scrollIntoView({ block: "center" }); i.focus(); } }, 500); }, 400);
  }
  // «plg:<id>» (26.11): событие плагина на «Пульте» или в виджете — сразу страница плагина
  if (/^plg:[\w-]+$/.test(String(p || "")) && typeof hmOpen === "function") return hmOpen(String(p));
  // «rem:<id>» (22.12): «Посмотреть» в карточке напоминания — эта запись в «Делах», подсвечена
  const rm = /^rem:([\w-]+)$/.exec(String(p || "")); if (rm) { p = "reminders"; REM_SEE = rm[1]; }
  // «insight:<id>» (12.11): весточка Радара в виджете — сразу материал в «читалке» Радара
  const m = /^insight:([\w-]+)$/.exec(String(p || "")); if (m) p = "insight";
  const sb = /^sites-blog:([\w-]+)$/.exec(String(p || "")); if (sb) p = "sites";      // 0.93: черновик статьи — сразу «Статьи» сайта
  // «close:<pid>» (владелец 01.12: «нажатие никуда не вело»): сообщение близкого в виджете или на «Пульте» — сразу его переписка
  const cp = /^close:([\w-]+)$/.exec(String(p || "")); if (cp) p = "close";
  ($(`nav button[data-p="${p}"]`) || { click() {} }).click();
  if (m) setTimeout(() => window.rdRead && rdRead(m[1]), 250);
  if (sb && typeof stOpen === "function") setTimeout(() => stOpen(sb[1]).then(() => stTab("blog")), 300);
  if (rm) setTimeout(() => { if (REM_SEE) loadReminders(); }, 700);          // раздел и так был открыт — перечитать
  if (cp && typeof clOpen === "function") setTimeout(() => clOpen(cp[1]), 300);
};
$("#dw-key-go").onclick = async () => { const r = $("#dw-cloud-res"), key = $("#dw-key").value.trim(); if (!key) return; r.className = "res"; r.textContent = "проверяю ключ…";
  try { const c = await core.call("cloud_connect", { key }); DW.cloud = c; cloudFill(c); renderProfiles(); $("#dw-key").value = ""; r.className = "res ok"; r.textContent = "Ключ подключён."; dwLoad(); } catch (e) { r.className = "res bad"; r.textContent = e.message; } };
$("#dw-stt").onchange = async (e) => {
  const on = e.target.checked, d = DW.dev || {}, r = $("#dw-speech-res");
  try {
    if (on) await core.call(d.cloud_stt ? "cloud_stt" : "account_stt", { on: true });
    else await core.call((S.stt.remote || {}).cloud ? "cloud_stt" : "account_stt", { on: false });
    r.className = "res ok"; r.textContent = on ? "Речь распознаёт сервер Dewiar." : "Речь распознаёт этот компьютер.";
  } catch (x) { e.target.checked = !on; r.className = "res bad"; r.textContent = x.message; }
  dwLoad();
};
$("#dw-tts").onchange = async (e) => { const on = e.target.checked;
  const d = DW.dev || {}, how = on ? (d.account_tts ? "account_tts" : "cloud_tts") : (S.tts.remote || {}).cloud ? "cloud_tts" : "account_tts";
  try { await core.call(how, { on }); $("#dw-speech-res").className = "res ok"; $("#dw-speech-res").textContent = on ? "Голос — с сервера Dewiar." : "Голос — этого компьютера."; }
  catch (x) { e.target.checked = !on; toast(x.message); } dwLoad(); };
$("#dw-light").onchange = async (e) => { const on = e.target.checked;
  try { const r = await core.call("device_light", { on }); DW.dev = r; toast(on ? "Лёгкий режим включён" : "Лёгкий режим выключен" + (r.done && r.done.length ? ": " + r.done.join(", ") : "")); }
  catch (x) { e.target.checked = !on; toast(x.message); } dwRender(); };
$("#dw-ask").onclick = async () => { const q = $("#dw-q").value.trim(); if (!q) return; $("#dw-ask").disabled = true; $("#dw-ans").textContent = "Ищу в Знаниях…";
  try { const r = await core.call("account_ask", { question: q }); $("#dw-ans").textContent = r.answer + (r.sources.length ? "\n\nИсточники: " + r.sources.join("; ") : ""); }
  catch (e) { $("#dw-ans").textContent = e.message; } finally { $("#dw-ask").disabled = false; } };
$("#dw-q").onkeydown = (e) => { if (e.key === "Enter") $("#dw-ask").click(); };
$("#dw-more > summary").addEventListener("click", () => { $("#dw-more").dataset.user = "1"; });
$("#dw-tts-sec").onclick = (e) => { e.preventDefault(); $('nav button[data-p="voice"]').click(); };
$("#acc-goto-btn").onclick = () => { $('nav button[data-p="dw"]').click(); setTimeout(() => { const f = $("#dw-login"); if (f && f.offsetParent) f.focus(); }, 200); };
$("#dw-kb-persona").onclick = () => $('nav button[data-p="personas"]').click();
const dwGoCard = (id) => { $('nav button[data-p="connect"]').click(); setTimeout(() => $(id).scrollIntoView({ behavior: "smooth", block: "start" }), 150); };
$("#dw-tg-go").onclick = () => dwGoCard("#tg-box");
$("#dw-mx-go").onclick = () => dwGoCard("#mx-box");
$("#dw-av-copy").onclick = async () => { const p = (DW.av && DW.av.paths || [])[0] || ""; let okc = false;
  // в окне pywebview буфер обмена страницы бывает недоступен — тогда копирует ядро (av_copy)
  try { await navigator.clipboard.writeText(p); okc = true; } catch (e) { okc = !!(await core.call("av_copy").catch(() => null) || {}).ok; }
  $("#dw-av-res").className = okc ? "res ok" : "res"; $("#dw-av-res").textContent = okc ? "Путь скопирован — вставьте его в антивирусе (Ctrl+V)." : "Выделите путь выше и скопируйте (Ctrl+C)."; };
$("#dw-av-ex").onclick = async () => { const r = $("#dw-av-res");
  const x = await core.call("av_exclude").catch(e => ({ error: e.message }));
  r.className = x && x.ok ? "res ok" : "res bad"; r.textContent = x && x.ok ? "Открыла настройки Защитника. «Исключения» → «Добавить исключение» → «Папка» → Ctrl+V (путь уже скопирован)." : (x && x.error) || "Не получилось открыть настройки Защитника — Пуск → «Безопасность Windows»."; };
$("#dw-upd-go").onclick = () => { dwSet("upd", "run", "проверяю…"); core.call("update_check").then(u => { DW.upd = u; dwRender(); }).catch(e => toast(e.message)); };
$("#dw-upd-open").onclick = () => $('nav button[data-p="about"]').click();
async function dwQr() {
  try { const c = await core.call("phone_config"); $("#dw-qr").innerHTML = qrSvg(c.apk); } catch (e) { $("#dwc-phone").style.display = "none"; }
}

/* ---------- Dewiar Облако по ключу ----------
   Карточка в «Мозге» и значок заряда в меню (#nav-cloud); данные — cloud_status и событие cloud. */
/* №542 (04.11: «на сколько хватает 1 талер?»): сколько обычных ответов в одном талере — с сервера (per_taler), у старого
   сервера — по остатку */
const perTaler = (c) => (c && +c.per_taler) || (c && +c.balance > 0 && +c.turns > 0 ? Math.max(1, Math.round(c.turns / c.balance)) : 0);
const turnsWord = (n) => { const a = n % 10, b = n % 100; return a === 1 && b !== 11 ? "ответ" : a >= 2 && a <= 4 && (b < 12 || b > 14) ? "ответа" : "ответов"; };
function cloudFill(c) {
  const card = $("#cloud-card"), chip = $("#nav-cloud");
  if (!c || !c.connected) { card.style.display = "none"; chip.style.display = "none"; DW.cloud = c || null; dkAccFill();
    if (typeof coFill === "function") coFill(c || { connected: false });   // 30.11: «Компания» без облака — экран запуска с кнопкой подключения
    return; }
  const pct = Math.max(0, Math.min(100, c.percent ?? 0)), err = c.error && c.percent === undefined;
  card.style.display = ""; chip.style.display = "";
  card.className = "cloudc" + (c.empty ? " empty" : c.low ? " low" : ""); chip.className = "cchip" + (c.empty ? " empty" : c.low ? " low" : "");
  const bal = c.balance_text || (c.balance != null ? String(c.balance).replace(".", ",") + " тал." : "");
  $("#cc-sub").textContent = (c.label ? c.label + " · " : "") + (c.site ? "счёт dewiar.pro" : c.account ? "по аккаунту dewiar.pro" : "ключ …" + (c.tail || "")) + (c.active ? " · отвечает облако" : "");
  $("#cc-pct").textContent = err ? "—" : c.site ? bal : pct + "%";
  $("#cc-fill").style.width = (err ? 0 : Math.max(pct, c.empty ? 0 : 2)) + "%";
  $("#cc-turns").textContent = err ? c.error
    : c.site ? (c.frozen ? "Доступ к ИИ на сайте приостановлен — напишите администратору." : c.empty ? "На счёте dewiar.pro закончились ИИ-талеры — пополните в личном кабинете."
      : `Общий счёт с сайтом dewiar.pro: на нём ${bal}` + (c.turns ? ` — примерно на ${c.turns.toLocaleString("ru-RU")} ${turnsWord(c.turns)}` : ""))
    : c.frozen ? "Ключ приостановлен — напишите администратору." : c.empty ? "Заряд закончился — пополните, и ассистент снова будет отвечать."
    : `Хватит примерно на ${c.turns.toLocaleString("ru-RU")} ${turnsWord(c.turns)}` + (c.low ? " — скоро понадобится пополнить" : "");
  if (c.error && !err) $("#cc-turns").textContent += ` · сейчас не обновилось: ${c.error}`;   // показано последнее известное — честно говорим
  const pt = perTaler(c); $("#cc-per").textContent = (pt ? `1 талер ≈ ${pt.toLocaleString("ru-RU")} ${turnsWord(pt)} — длинные ответы, размышления и картинки дороже.` : "") + monthGiftLine(c);
  if (!err && !c.empty && !c.frozen) $("#cc-turns").textContent += daysLine(c);
  limFill(c.limits); autoFill(c.autopay);
  // №544/№545 (04.11: «пополнил — ничего не пришло»): заявка видна прямо в карточке, со сроком
  if (c.pending) $("#cc-turns").textContent += ` · ${pendingLine()}`;
  // №567/569/571: переустановили с «удалить настройки» — новый ключ с нулём, а заряд остался на прежнем ключе этого
  // компьютера; не пугаем «баланс слетел»: говорим, где он, и переносим одной кнопкой (заявка администратору)
  // c.prev — «DW-N» (та же установка) или «?» (совпал только номер машины: номер чужого ключа сайт не называет)
  const pv = !c.site && !c.account && /^(DW-\d+|\?)$/.test(c.prev || "") && c.empty !== false && (c.percent ?? 0) < 5;
  const pn = /^DW-/.test(c.prev || "") ? c.prev : "";
  $("#cc-prev").hidden = !pv;
  if (pv) $("#cc-prev-t").textContent = c.pending
    ? "Заявка на перенос прежнего заряда отправлена — администратор проверит и перенесёт, баланс обновится сам."
    : pn ? `Это новый ключ. Прежний заряд этой программы не пропал — он остался на ключе ${pn} (так бывает после переустановки с удалением настроек). Перенести его сюда?`
      : "Это новый ключ. Если раньше на этом компьютере у вас был заряд Dewiar, он не пропал — администратор проверит, что это ваш ключ, и перенесёт его сюда.";
  $("#cc-prev-go").hidden = !!c.pending;
  ymFill(c.yoomoney); cxFill(payPick(c.pay, "crypto")); payArrange(c.pay); topupText(c.topup || "");
  $("#cc-use").style.display = c.active ? "none" : "";
  // по аккаунту ключа нет — «Убрать ключ» только у своего ключа dw-
  $("#cc-off").style.display = c.account || c.site ? "none" : "";
  DW.cloud = Object.assign({}, DW.cloud, c); dkAccFill();
  if (typeof coFill === "function") coFill(c);            // «Компания»: кто платит, код от компании (ui/studio/company.js)
  $("i b", chip).style.width = (err ? 0 : pct) + "%"; $("em", chip).textContent = err ? "?" : c.site ? bal : pct + "%";
  chip.title = c.site ? `ИИ-баланс — ваш счёт на dewiar.pro: ${bal}. Нажмите — подробности и пополнение`
    : `ИИ-баланс: заряд моделей Dewiar ${pct}%` + (c.turns ? `, примерно на ${c.turns} ${turnsWord(c.turns)}` : "") + ". Нажмите — подробности и пополнение";
  $("#cc-top").textContent = c.pending ? `Пополнить · заявка на проверке` : "Пополнить";
  // расход и список моделей — отдельные запросы к сайту: при открытом «Мозге» не чаще раза в 15 с
  if ($("#p-brain").classList.contains("cur") && Date.now() - (cloudFill._t || 0) > 15000) { cloudFill._t = Date.now(); ccUsage(); ccOpts(); }
}
/* 1.0.31 «Баланс» (владелец 18.11): на сколько дней хватит, подарок месяца, свои лимиты, история пополнений */
const daysWord = (n) => { const a = n % 10, b = n % 100; return a === 1 && b !== 11 ? "день" : a >= 2 && a <= 4 && (b < 12 || b > 14) ? "дня" : "дней"; };
function daysLine(c) {
  const n = c && c.days_left;
  if (n == null || n < 0) return "";
  return n > 365 ? " · при нынешних тратах — больше чем на год" : ` · при нынешних тратах — примерно на ${n.toLocaleString("ru-RU")} ${daysWord(n)}`;
}
function monthGiftLine(c) {
  const g = c && c.gift;
  if (!g || g.left == null) return "";
  const until = new Date(g.until + "T12:00").toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
  const num = (v) => (+v).toLocaleString("ru-RU", { maximumFractionDigits: 2 });
  return ` Подарок месяца: осталось ${num(g.left)} из ${num(g.amount)} тал. до ${until} — не копится, тратится первым.`;
}
function limFill(l) {
  if (!l) { $("#cc-lim").style.display = "none"; return; }
  $("#cc-lim").style.display = "";
  const put = (el, v) => { if (document.activeElement !== el) el.value = +v > 0 ? String(+v).replace(".", ",") : ""; };
  put($("#cc-lim-d"), l.day); put($("#cc-lim-m"), l.month);
}
function limSave() {
  const v = (el) => { const x = el.value.trim().replace(",", "."); return x === "" ? 0 : +x; };
  const day = v($("#cc-lim-d")), month = v($("#cc-lim-m"));
  if (!(day >= 0) || !(month >= 0)) { toast("Лимит — число талеров, например 0,5"); return; }
  core.call("cloud_limits", { day, month }).then(r => toast(r.day || r.month ? "Лимит сохранён — для всех ваших устройств" : "Без лимита")).catch(e => toast(e.message));
}
$("#cc-lim-d").onchange = limSave; $("#cc-lim-m").onchange = limSave;
/* 1.0.32 автопополнение (владелец 18.11: только по желанию, потолок по умолчанию 20 в месяц): виден, только когда на сайте
   есть способ оплаты с сохранением карты; правила — словами рядом с переключателем (честное согласие) */
const payLangOk = (m) => !m || !m.lang || (m.lang === "ru") === ((window.dwLang ? dwLang() : "ru") === "ru");
const numR = (v) => (+v || 0).toLocaleString("ru-RU", { maximumFractionDigits: 2 });
function autoFill(a) {
  const box = $("#cc-auto"); if (!box) return;
  box.style.display = a && a.available ? "" : "none"; if (!a || !a.available) return;
  $("#cc-auto-on").checked = !!a.on;
  const put = (el, v) => { if (document.activeElement !== el) el.value = String(v).replace(".", ","); };
  put($("#cc-auto-below"), a.below); put($("#cc-auto-amt"), a.amount); put($("#cc-auto-cap"), a.cap);
  $("#cc-auto-t").textContent = `Когда останется меньше ${numR(a.below)} тал. — пополним на ${numR(a.amount)} тал. (1 тал. = $1) с карты${a.card ? " " + a.card : ", которую сохраните при оплате"}, не больше ${numR(a.cap)} тал. в месяц. После каждого списания — строка в истории и чек на почту; выключить — здесь же.`;
  $("#cc-auto-st").textContent = a.stopped || (a.on ? `В этом месяце пополнено: ${numR(a.month_sum)} из ${numR(a.cap)} тал.` : "");
  $("#cc-auto-forget").hidden = !a.card;
}
function autoSave(extra) {
  const v = (id) => $(id).value.trim().replace(",", ".");
  return core.call("cloud_autopay", Object.assign({ on: $("#cc-auto-on").checked, below: v("#cc-auto-below"), amount: v("#cc-auto-amt"), cap: v("#cc-auto-cap") }, extra || {}))
    .then(r => { autoFill(r); if (r.need_card) { toast(r.message, 6000); if (r.setup && r.setup.url) openExt(r.setup.url); } else toast(r.on ? "Автопополнение включено" : "Автопополнение выключено"); })
    .catch(e => toast(e.message));
}
$("#cc-auto-on").onchange = () => autoSave();
["#cc-auto-below", "#cc-auto-amt", "#cc-auto-cap"].forEach(id => $(id).onchange = () => autoSave());
$("#cc-auto-forget").onclick = () => autoSave({ forget: true, on: false });
core.on("cloud", cloudFill);
$("#nav-cloud").onclick = () => $('nav button[data-p="brain"]').click();
$("#cc-top").onclick = () => { const t = $("#cc-pay"), open = t.style.display === "none"; t.style.display = open ? "" : "none"; if (open) cpLoad(); };
/* пополнение: сумма, комментарий, снимок оплаты → заявка администратору; снимок — data-URL, не больше 6 МБ */
let cpImage = "";
const RQ = { new: "на проверке", done: "зачислено", rejected: "отклонено" };
function cpList(reqs) {
  $("#cp-list").innerHTML = (reqs || []).map(r => `<div class="rqi ${r.status}"><span>${new Date(r.ts * 1000).toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
    ${r.amount ? " · " + r.amount + " тал." : ""}${r.reply ? " · «" + escH(r.reply) + "»" : ""}</span><b>${RQ[r.status] || r.status}${r.status === "done" ? " +" + r.credited : ""}</b></div>`).join("");
}
async function cpLoad() { try { const r = await core.call("cloud_topup"); ymFill(r.yoomoney); cxFill(payPick(r.pay, "crypto")); payArrange(r.pay); topupText(r.text || ""); cpList(r.requests); cpHist(r.history); } catch (e) { $("#cc-topup").textContent = e.message; } }
const HK = { paid: "пополнение", gift: "подарок", burn: "остаток подарка сгорел", minus: "списано" };
function cpHist(list) {                              // 1.0.31: история — пополнения, подарки, сгоревшие остатки
  if (!(list || []).length) return;
  $("#cp-list").insertAdjacentHTML("beforeend", `<div class="cp-hh">История</div>` + list.map(h => `<div class="rqi ${escH(h.kind)}"><span>${new Date(h.ts * 1000).toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
    · ${escH(HK[h.kind] || h.kind)}${h.note && h.kind === "paid" ? " · " + escH(h.note) : ""}</span><b>${h.amount > 0 ? "+" : "−"}${Math.abs(h.amount).toLocaleString("ru-RU", { maximumFractionDigits: 4 })}</b></div>`).join(""));
}
/* «Оплатить картой» (ЮMoney, 03.11; владелец: «пришли оплаты — только номера карт и суммы, как найти этих людей?»): сервер
   отдаёт ссылку перевода с меткой человека DW-… (yoomoney.url), суммы и курс; сумма дописывается, страница ЮMoney открывается
   в браузере, а талеры зачисляются сами (cloud.php ym_notify) — потом баланс обновляем несколько раз, чтобы «+N» было видно */
let ymCur = null, ymT = 0;
const ymTal = (y, s) => (Math.round(s * y.rate * 1e4) / 1e4).toLocaleString("ru-RU") + " тал.";
function ymFill(y) {
  ymCur = y && y.url && payLangOk({ lang: "ru" }) ? y : null;      // ЮMoney — только в русской программе (владелец 18.11)
  $("#cc-ym").style.display = ymCur ? "" : "none";
  if (!ymCur) return;
  $("#cc-ym-sums").innerHTML = (y.sums || []).map(s => `<button type="button" data-s="${+s}"><b>${(+s).toLocaleString("ru-RU")} ₽</b><small>${ymTal(y, +s)}</small></button>`).join("");
  $$("#cc-ym-sums button").forEach(b => b.onclick = () => ymPay(+b.dataset.s));
}
function ymPay(s) {
  const n = $("#cc-ym-note"), y = ymCur, lo = (y && y.min) || 10, hi = (y && y.max) || 100000;
  if (!y) return;
  if (!(s >= lo && s <= hi)) { n.className = "ym-n bad"; n.textContent = `Сумма — от ${lo} до ${hi.toLocaleString("ru-RU")} ₽`; return; }
  s = Math.round(s);
  openExt(y.url + "&sum=" + s);
  n.className = "ym-n ok"; n.textContent = `Открыла страницу ЮMoney: ${s.toLocaleString("ru-RU")} ₽ → ${ymTal(y, s)}. Оплатите — талеры придут сами, баланс обновится.`;
  payWatch();
}
function payWatch() {                               // ждём зачисления: 10 минут, раз в 20 секунд
  clearInterval(ymT); let k = 0;
  const was = +((DW.cloud || {}).balance || 0);
  ymT = setInterval(() => {
    if (++k > 30) { clearInterval(ymT); return payLate(); }
    core.call("cloud_status", { refresh: true }).then(c => { cloudFill(c); if ($("#cc-pay").style.display !== "none") cpLoad();
      if (+c.balance > was + 1e-6) { clearInterval(ymT); const n = $("#cc-ym-note"); n.className = "ym-n ok";
        n.textContent = `Пришло: +${(Math.round((+c.balance - was) * 1e4) / 1e4).toLocaleString("ru-RU")} тал. Спасибо!`; } }).catch(() => {});
  }, 20000);
}
/* №544/№545 (04.11: «пополнил DW-…, ничего не пришло»): 10 минут после оплаты картой талеров нет — перевод мог уйти без
   номера DW-… (переводом на кошелёк, а не со страницы оплаты). Говорим, что делать: снимок оплаты — заявкой, проверят вручную. */
function pendingLine() { return "заявка на пополнение на проверке — обычно зачисляем в течение дня"; }
function payLate() {
  const n = $("#cc-ym-note"); if (!n) return;
  n.className = "ym-n bad";
  n.textContent = "Талеры пока не пришли. Если вы оплатили — пришлите снимок оплаты ниже («Отправить заявку»): проверим вручную, обычно в течение дня.";
  const m = $("#cc-man"); if (m) { m.style.display = ""; const h = $("#cc-man-h"); if (h) h.style.display = ""; m.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
}
/* Способы пополнения (03.11, владелец: «что-то на будущее, не привязанное к одному платёжному сервису, возможно даже
   криптовалютой»): сервер отдаёт pay — включённые способы в порядке владельца; блоки встают в этом порядке.
   «Криптой»: TON или USDT в сети TON на кошелёк владельца с комментарием DW-… — адрес, комментарий, QR для телефона
   с кошельком и ссылка ton:// (сайт сам видит перевод и зачисляет — cloud.php cx_poll). */
let cxCur = null, cxAsset = "ton";
const payPick = (list, id) => (Array.isArray(list) ? list : []).find(m => m && m.id === id) || null;
const numRu = (v) => (+v || 0).toLocaleString("ru-RU", { maximumFractionDigits: 6 });
function payArrange(list) {
  const box = $("#cc-pay"), end = $("#cp-list"), map = { yoomoney: "#cc-ym", crypto: "#cc-cx", manual: "#cc-man" };
  if (!box || !end || !Array.isArray(list)) return;
  list.forEach(m => { const el = map[m.id] && $(map[m.id]); if (el) box.insertBefore(el, end); });
  $("#cc-man-h").style.display = list.some(m => m.id !== "manual") ? "" : "none";
}
function cxQr(text) {
  if (typeof qrPretty === "function") return qrPretty(text, "M");
  if (typeof qrcode !== "function") return "";
  const q = qrcode(0, "M"); q.addData(text); q.make(); return q.createSvgTag({ cellSize: 4, margin: 2, scalable: true });
}
function cxFill(x) {
  cxCur = x && x.address && (x.assets || []).length ? x : null;
  $("#cc-cx").style.display = cxCur ? "" : "none";
  if (!cxCur) return;
  if (!cxCur.assets.some(a => a.id === cxAsset)) cxAsset = cxCur.assets[0].id;
  const a = cxCur.assets.find(z => z.id === cxAsset);
  $("#cc-cx-seg").innerHTML = cxCur.assets.length > 1 ? cxCur.assets.map(z => `<button type="button" data-a="${escH(z.id)}" class="${z.id === cxAsset ? "on" : ""}">${escH(z.name)}</button>`).join("") : "";
  $$("#cc-cx-seg button").forEach(b => b.onclick = () => { cxAsset = b.dataset.a; cxFill(cxCur); });
  $("#cc-cx-addr").textContent = cxCur.address; $("#cc-cx-code").textContent = cxCur.code;
  $("#cc-cx-warn").innerHTML = `<b>⚠ ${escH(cxCur.warn)}</b>` + (a.note ? `<span>${escH(a.name)} — ${escH(a.note)}.</span>` : "");
  $("#cc-cx-rate").textContent = `1 ${a.name} = ${numRu(a.rate)} тал. · от ${numRu(a.min)} ${a.name} · проверяем раз в ${cxCur.every || 2} мин.`;
  const qr = $("#cc-cx-qr"); if (qr.dataset.u !== a.link) { qr.innerHTML = cxQr(a.link); qr.dataset.u = a.link; }
}
function cxCopy(what, btn) {
  if (!cxCur) return;
  const done = () => { const o = btn.textContent; btn.textContent = "Скопировано"; setTimeout(() => btn.textContent = o, 1500); };
  (navigator.clipboard ? navigator.clipboard.writeText(cxCur[what]) : Promise.reject()).then(done).catch(() => toast("Не скопировалось — выделите и скопируйте вручную"));
}
$("#cc-cx-addr-cp").onclick = (e) => cxCopy("address", e.target);
$("#cc-cx-code-cp").onclick = (e) => cxCopy("code", e.target);
$("#cc-cx-open").onclick = () => {
  const a = cxCur && cxCur.assets.find(z => z.id === cxAsset), n = $("#cc-cx-note"); if (!a) return;
  openExt(a.link);
  n.className = "ym-n ok"; n.textContent = `Если кошелёк не открылся — наведите на QR камеру телефона с кошельком TON или скопируйте адрес и комментарий ${cxCur.code}. Талеры придут сами.`;
  payWatch();
};
$("#cc-ym-go").onclick = () => ymPay(+String($("#cc-ym-own").value).replace(/\s/g, "").replace(",", "."));
$("#cc-ym-own").onkeydown = (e) => { if (e.key === "Enter") $("#cc-ym-go").click(); };
/* Как пополнить (текст администратора): выделяется и копируется, ссылки открываются в браузере (отзыв 11.10: «нельзя
   выделить, ссылка на донаты не нажимается»). pywebview по умолчанию запрещает выделение — здесь оно включено (CSS). */
function topupText(t) {
  const el = $("#cc-topup");
  if (ymCur) t = String(t).replace(/^[^\n]*\?p=\/pay\/card[^\n]*\n*/m, "");     // для «Оплатить картой» есть кнопка выше
  if (cxCur) t = String(t).replace(/^[^\n]*\?p=\/pay\/crypto[^\n]*\n*/m, "");   // и для «Криптой»
  el.innerHTML = topupHtml(t);
  $$("a[data-ext], button[data-ext]", el).forEach(a => a.onclick = (e) => { e.preventDefault(); openExt(a.dataset.ext); });
  $$("button[data-copy]", el).forEach(b => b.onclick = () => {
    const done = () => { const o = b.textContent; b.textContent = "Скопировано"; setTimeout(() => b.textContent = o, 1500); };
    (navigator.clipboard ? navigator.clipboard.writeText(b.dataset.copy) : Promise.reject()).then(done).catch(() => toast("Не скопировалось — выделите номер и скопируйте вручную"));
  });
}
/* 05.11 (владелец: «блок оплаты блеклый, серый, светлый текст; поле для снимка непонятно, что нажимается»): текст
   администратора — по смыслу: номер DW — крупно с «Скопировать», абзац со ссылкой на отдельной строке — способ оплаты
   (название из строки над ссылкой, сайт, «Открыть», пояснения под ним), остальное — обычным текстом. Ссылки внутри
   предложения остаются ссылками; незнакомый вид текста — просто абзацы, ничего не теряется. */
const TP_URL = /(https?:\/\/[^\s<>"]+[^\s<>".,;:!?)»])/g;
function tpLink(t) { return escH(t).replace(TP_URL, '<a href="#" data-ext="$1">$1</a>'); }
function tpHost(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return u; } }
function tpTitle(t) {
  t = String(t || "").replace(/[:：]\s*$/, "").replace(/^(?:пополнить\s+)?(?:можно\s+)?(?=через|по|с\s|картой|переводом)/i, "").trim();
  return t ? t[0].toUpperCase() + t.slice(1) : "";
}
function topupHtml(t) {
  const blocks = String(t || "").replace(/\r/g, "").split(/\n\s*\n/).map(b => b.split("\n").map(l => l.trim()).filter(Boolean)).filter(b => b.length);
  let out = "", opts = "";
  const flush = () => { if (opts) { out += `<div class="tp-opts">${opts}</div>`; opts = ""; } };
  for (const ls of blocks) {
    const code = ls[0].match(/^(.*?номер[^:]*):\s*(DW-\d+)\s*(?:[—–-]\s*(.*))?$/i);
    if (code) {
      flush();
      const more = [code[3] || "", ...ls.slice(1)].filter(Boolean).join(" ");
      out += `<div class="tp-code"><div class="tp-cv"><small>${escH(code[1])}</small><b>${escH(code[2])}</b></div>`
        + `<button type="button" class="btn small" data-copy="${escH(code[2])}">Скопировать</button>${more ? `<p>${tpLink(more)}</p>` : ""}</div>`;
      continue;
    }
    const ui = ls.findIndex(l => /^https?:\/\/\S+$/.test(l));
    if (ui >= 0) {
      const head = ls.slice(0, ui), urls = ls.filter(l => /^https?:\/\/\S+$/.test(l)), rest = ls.slice(ui + 1).filter(l => !/^https?:\/\/\S+$/.test(l));
      urls.forEach((u, i) => {
        const name = tpTitle(head.join(" ")) || tpHost(u);
        opts += `<div class="tp-opt"><span class="tp-oi" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10.5h18M7 15h4"/></svg></span>`
          + `<span class="tp-ot"><b>${escH(name)}${urls.length > 1 ? " · " + (i + 1) : ""}</b><small>${escH(tpHost(u))}</small>${i === urls.length - 1 && rest.length ? `<small class="tp-on">${rest.map(tpLink).join("<br>")}</small>` : ""}</span>`
          + `<button type="button" class="btn small primary" data-ext="${escH(u)}" title="${escH(u)}">Открыть</button></div>`;
      });
      continue;
    }
    flush();
    out += `<p class="tp-p">${ls.map(tpLink).join("<br>")}</p>`;
  }
  flush();
  return out;
}
function cpSet(file) {
  if (!file || !/^image\//.test(file.type)) return;
  if (file.size > 6 * 1024 * 1024) { toast("Снимок больше 6 МБ — сохраните его поменьше"); return; }
  const fr = new FileReader(); fr.onload = () => { cpImage = fr.result; $("#cp-img").src = cpImage; $("#cp-shot").classList.add("has"); cpShotText(true); };
  fr.readAsDataURL(file);
}
function cpShotText(has) {
  $("#cp-shot-t").textContent = has ? "Снимок приложен" : "Приложите снимок оплаты";
  $("#cp-shot-s").textContent = has ? "нажмите, чтобы заменить" : "нажмите, перетащите файл сюда или вставьте Ctrl+V";
}
$("#cp-shot").onclick = () => $("#cp-file").click();
$("#cp-shot").onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("#cp-file").click(); } };
$("#cp-shot").ondragenter = () => $("#cp-shot").classList.add("over");
$("#cp-shot").ondragleave = () => $("#cp-shot").classList.remove("over");
$("#cp-file").onchange = (e) => { cpSet(e.target.files[0]); e.target.value = ""; };
$("#cp-shot").ondragover = (e) => e.preventDefault();
$("#cp-shot").ondrop = (e) => { e.preventDefault(); $("#cp-shot").classList.remove("over"); cpSet(e.dataTransfer.files[0]); };
document.addEventListener("paste", (e) => {
  if ($("#cc-pay").style.display === "none") return;
  const it = [...(e.clipboardData || {}).items || []].find(x => x.type && x.type.startsWith("image/")); if (it) { cpSet(it.getAsFile()); e.preventDefault(); }
});
$("#cc-prev-go").onclick = async (ev) => {          // №567: перенос заряда с прежнего ключа — заявкой без суммы и снимка
  const prev = (DW.cloud && DW.cloud.prev) || ""; if (!prev) return;
  ev.target.disabled = true;
  try {
    // номер прежнего ключа сервер берёт из своей записи о подключении, а не из этой строки (рецензия 0.86)
    await core.call("cloud_topup_send", { amount: 0, note: "Перенести прежний заряд этого компьютера на этот ключ (переустановка программы)", image: "" });
    toast("Заявка отправлена — администратор перенесёт заряд, баланс обновится сам", 5000);
    core.call("cloud_status", { refresh: true }).then(cloudFill).catch(() => { });
  } catch (e) { toast(e.message, 5000); }
  ev.target.disabled = false;
};
$("#cp-send").onclick = async (ev) => {
  const r = $("#cp-res"), amount = $("#cp-amount").value.trim().replace(",", "."), note = $("#cp-note").value.trim();
  if (!cpImage && !amount) { r.className = "res bad"; r.textContent = "Укажите сумму или приложите снимок оплаты"; return; }
  ev.target.disabled = true; r.className = "res"; r.textContent = "отправляю…";
  try {
    const x = await core.call("cloud_topup_send", { amount: +amount || 0, note, image: cpImage });
    r.className = "res ok"; r.textContent = "Заявка отправлена — " + pendingLine().replace(/^заявка на пополнение /, "") + "; когда зачислим, баланс обновится сам."; cpList(x.requests);
    cpImage = ""; $("#cp-img").removeAttribute("src"); $("#cp-shot").classList.remove("has"); cpShotText(false);
    $("#cp-amount").value = ""; $("#cp-note").value = "";
  } catch (e) { r.className = "res bad"; r.textContent = e.message; }
  ev.target.disabled = false;
};
/* расход за 2 недели — столбики (ответов в день), без денег */
async function ccUsage() {
  try {
    const u = await core.call("cloud_usage"), days = u.days || [], mx = Math.max(1, ...days.map(d => d.answers));
    if (!days.length) { $("#cc-usage").innerHTML = ""; return; }
    const wd = (d) => ["вс", "пн", "вт", "ср", "чт", "пт", "сб"][new Date(d + "T12:00").getDay()];
    $("#cc-usage").innerHTML = `<div class="uh"><span>Расход за две недели</span><span>${u.answers} ${turnsWord(u.answers)}</span></div>
      <div class="ub">${days.map(d => `<i class="${d.answers ? "on" : ""}" style="height:${Math.max(6, d.answers / mx * 100)}%" title="${d.date}: ${d.answers} ${turnsWord(d.answers)}${d.minutes ? ", " + d.minutes + " мин речи" : ""}, ${d.percent}% заряда"></i>`).join("")}</div>
      <div class="ud">${days.map(d => `<span>${wd(d.date)}</span>`).join("")}</div>${ccParts(u.parts)}`;
  } catch (e) { $("#cc-usage").innerHTML = ""; }
}
/* на что ушёл заряд (№145, 20.10: «подключил свои мозги, а баланс Dewiar всё равно тает» — это речь и голос Dewiar) */
function ccParts(p) {
  if (!p || !(p.chat + p.stt + p.tts)) return "";
  const own = !((S.llm.profiles || {})[S.llm.active] || {}).cloud, sttC = S.stt.engine === "remote" && !!(S.stt.remote || {}).cloud,
    ttsC = S.tts.engine === "remote" && !!(S.tts.remote || {}).cloud;
  const bits = [["ответы модели", p.chat], ["распознавание речи", p.stt], ["голос Dewiar", p.tts]].filter(x => x[1] > 0).map(x => `${x[0]} — ${x[1]} %`);
  const why = own && (sttC || ttsC) ? `<p class="hint" style="margin:6px 0 0">Отвечает ваша модель — это бесплатно. С заряда сейчас ${[sttC && "распознавание речи (\u00abСлух\u00bb)", ttsC && "голос Dewiar (\u00abГолос\u00bb)"].filter(Boolean).join(" и ")} — их можно переключить на этот компьютер.</p>` : "";
  return `<div class="uparts">На что ушёл заряд: ${bits.join(", ")}.</div>${why}`;
}
/* модель облака, запасной мозг, распознавание в облаке */
async function ccOpts() {
  const profs = S.llm.profiles || {};
  $("#cc-fb").innerHTML = `<option value="">Никто — скажет, что облако недоступно</option>` +
    Object.entries(profs).filter(([k, p]) => !p.cloud).map(([k, p]) => `<option value="${k}">${escH(p.name || k)}</option>`).join("");
  $("#cc-fb").value = S.llm.fallback || "";
  $("#cc-stt").checked = S.stt.engine === "remote" && !!(S.stt.remote || {}).cloud;
  try {
    const m = await core.call("cloud_models"), list = m.data || [];
    $("#cc-stt-w").style.display = m.stt ? "" : "none";
    $("#cc-model-w").style.display = list.length > 1 ? "" : "none";
    const cur = (profs["dewiar-cloud"] || {}).model;
    $("#cc-model").innerHTML = list.map(x => `<option value="${escH(x.id)}">${escH(x.title || x.id)}${x.note ? " — " + escH(x.note) : ""}${x.factor > 1 ? ` (расход ×${x.factor})` : ""}${x.vision ? " · видит картинки" : ""}</option>`).join("");
    if (cur) $("#cc-model").value = cur;
  } catch (e) { }
}
$("#cc-model").onchange = () => core.call("cloud_model", { id: $("#cc-model").value }).then(() => toast("Модель облака: " + $("#cc-model").selectedOptions[0].textContent)).catch(e => toast(e.message));
$("#cc-fb").onchange = () => core.call("cloud_fallback", { id: $("#cc-fb").value }).then(() => toast($("#cc-fb").value ? "Запасной мозг выбран" : "Без запасного мозга")).catch(e => toast(e.message));
$("#cc-stt").onchange = (e) => core.call("cloud_stt", { on: e.target.checked }).then(() => toast(e.target.checked ? "Речь распознаёт облако" : "Речь распознаёт этот компьютер")).catch(x => { toast(x.message); e.target.checked = !e.target.checked; });
$("#cc-ref").onclick = () => core.call("cloud_status", { refresh: true }).then(c => { cloudFill(c);       // «Обновить» — заметно, что сейчас на счёте
  toast(c.error ? "Не обновилось: " + c.error : "Обновлено: " + (c.site ? (c.balance_text || c.balance + " тал.") + " на счёте dewiar.pro" : "заряд " + (c.percent ?? 0) + "%")); }).catch(e => toast(e.message));
$("#cc-off").onclick = async () => { if (await ask("Убрать ключ Dewiar Облака с этого компьютера? Баланс на сервере сохранится — ключ можно вставить снова.")) core.call("cloud_forget").then(c => { cloudFill(c); renderProfiles(); }).catch(e => toast(e.message)); };
// «Пусть отвечает облако»: переподключение сохранённым ключом снова делает профиль облака активным
// своим ключом dw-… или входом аккаунтом — ядро знает, чем (cloud_connect use); профиль облака снова активный
async function cloudUse(how) { const r = await core.call("cloud_connect", { use: how || true }); DW.cloud = r; cloudFill(r); renderProfiles(); if ($("#p-dw").classList.contains("cur")) dwRender(); return r; }
$("#cc-use").onclick = async () => { try { await cloudUse(); toast("Отвечают модели Dewiar"); } catch (e) { toast(e.message); } };
/* «Подключить ещё устройство» (0.56): всё про устройства — в разделе «Устройства» (код и QR там же) */
const dvGo = (code) => { const b = document.querySelector('nav button[data-p="devices"]'); if (b) b.click(); if (code) setTimeout(() => { const g = $("#dv-give-go"); if (g && !g.disabled) g.click(); }, 600); };
$("#cc-pair").onclick = () => dvGo(true);
$("#dw-devs").onclick = () => dvGo(false);
/* «Попробовать без регистрации»: заявка — ключ придёт сам (ядро спрашивает раз в минуту, _join_loop) */
function joinFill() {
  const j = (S && S.cloud && S.cloud.join) || {}, a = DW.acc || {}, box = $("#dk-join"); if (!box) return;
  box.style.display = a.logged_in || (DW.cloud && DW.cloud.connected) ? "none" : "";
  if (j.id) $("#jn-res").innerHTML = `Заявка №${escH(String(j.id))} ждёт проверки — ключ придёт сюда сам. <a href="#" id="jn-check">Проверить</a> · <a href="#" id="jn-forget">забыть</a>`, $("#jn-res").className = "res ok";
  const ck = $("#jn-check"), fg = $("#jn-forget");
  if (ck) ck.onclick = async (e) => { e.preventDefault(); try { const d = await core.call("join_check"); toast(d.text || "Пока ждёт проверки"); } catch (x) { toast(x.message); } };
  if (fg) fg.onclick = async (e) => { e.preventDefault(); await core.call("join_forget"); S.cloud.join = {}; $("#jn-res").textContent = ""; };
}
$("#jn-go").onclick = async (ev) => {
  const r = $("#jn-res"); ev.target.disabled = true; r.className = "res"; r.textContent = "отправляю…";
  try { const d = await core.call("join_send", { name: $("#jn-name").value, contact: $("#jn-contact").value, note: $("#jn-note").value });
    r.className = "res ok"; r.textContent = d.text || "Заявка отправлена — ключ придёт сам.";
    if (d.status === "ok") toast("Dewiar подключён"); }
  catch (e) { r.className = "res bad"; r.textContent = e.message; ev.target.disabled = false; }
};
/* «Мозг» → «Модели Dewiar»: вошли аккаунтом — одна кнопка, ключ не нужен; не вошли — войти (раздел Dewiar.pro) */
function dkAccFill() {
  const a = DW.acc || {}, c = DW.cloud || {}, box = $("#dk-acc"); if (!box) return;
  joinFill();
  const on = c.connected && c.active && (c.account || c.site);
  box.className = "dk-acc" + (on ? " ok" : "");
  if (a.logged_in) {
    // №1459: вошли аккаунтом, а модели — по прежнему ключу этого компьютера (заряд в процентах) — так и сказать, и кнопка
    // переводит на аккаунт (баланс в талерах, как на других устройствах), а не подключает тот же ключ снова
    const byKey = c.connected && !c.account && !c.site && c.tail;
    box.innerHTML = `<div>Вы вошли в аккаунт dewiar.pro как <b>${escH(a.user && a.user.login || a.login || "")}</b>.<br>`
      + (on ? "Сейчас отвечают модели Dewiar по вашему аккаунту — баланс в талерах."
        : byKey ? `Сейчас модели Dewiar работают по ключу …${escH(c.tail)} этого компьютера — поэтому заряд в процентах. По входу аккаунтом баланс будет в талерах, как на других устройствах; остаток ключа останется на ключе.`
        : "Модели Dewiar подключаются по этому входу одной кнопкой, ключ не нужен.") + `<span class="res" id="dk-acc-res"></span></div>`
      + (on ? "" : `<button class="btn primary" id="dk-acc-go">${byKey ? "Перейти на аккаунт" : "Думать моделями Dewiar"}</button>`);
    if (!on) $("#dk-acc-go").onclick = async (ev) => {
      const r = $("#dk-acc-res"); ev.target.disabled = true; r.className = "res"; r.textContent = "подключаю…";
      try { const c2 = await cloudUse("account"); r.className = "res ok"; r.textContent = "Готово."; await wizardCheck(c2.profile); dkAccFill(); }
      catch (e) { r.className = "res bad"; r.textContent = "Не получилось: " + e.message; ev.target.disabled = false; }
    };
  } else {
    box.innerHTML = `<div>Есть аккаунт на <b>dewiar.pro</b>? Войдите — модели подключатся сами, ключ не нужен.</div><button class="btn primary" id="dk-acc-in">Войти в аккаунт</button>`;
    $("#dk-acc-in").onclick = () => { $('nav button[data-p="dw"]').click(); setTimeout(() => { const f = $("#dw-login"); if (f) { f.scrollIntoView({ behavior: "smooth", block: "center" }); f.focus(); } }, 200); };
  }
  $("#dk-or").innerHTML = a.logged_in ? "Ключ от администратора (строка, которая начинается с <b>dw-</b>) нужен, только если вам выдали отдельный заряд:"
    : "Или ключ от администратора — строка, которая начинается с <b>dw-</b>:";
}
$("#dk-go").onclick = async (ev) => {
  const key = $("#dk-key").value.trim(), r = $("#dk-res");
  if (!key) { r.className = "res bad"; r.textContent = "Вставьте ключ (начинается с dw-) или код из 6 цифр с другого устройства"; return; }
  ev.target.disabled = true; r.className = "res"; r.textContent = "проверяю ключ…";
  let c = null;
  try { c = await core.call("cloud_connect", { key, url: $("#dk-url").value.trim() }); }
  catch (e) {
    r.className = "res bad"; r.textContent = "Не получилось: " + e.message;
    // №364 (27.10): «ввёл код — „не получилось, нет связи с ядром“». Связь со студией оборвалась посреди подключения —
    // но само подключение могло пройти: ждём ядро и спрашиваем, чем кончилось, а не пугаем «не получилось».
    if (/нет связи с ядром/.test(e.message)) {
      r.className = "res"; r.textContent = "связь с ядром прервалась — проверяю, подключилось ли…";
      for (let i = 0; i < 25 && !c; i++) {
        await new Promise(ok => setTimeout(ok, 1000));
        try { const s = await core.call("cloud_status"); if (s && s.connected) c = s; else if (s) break; } catch (x) { /* ядро ещё не вернулось */ }
      }
      if (!c) { r.className = "res bad"; r.textContent = "Связь с ядром прервалась, подключение не прошло. Нажмите «Подключить» ещё раз"
        + (/^\d[\d\s-]{4,8}\d$/.test(key) ? " — а если код уже не подходит, возьмите новый на том устройстве («Устройства» → «Подключить ещё устройство»)." : "."); }
    }
  }
  if (c) {
    $("#dk-key").value = ""; r.className = "res ok";
    r.textContent = `Подключено${c.label ? ": " + c.label : ""}${c.tail ? " · ключ …" + c.tail : ""}. Заряд ${c.percent ?? "—"}%.`
      + (S && S.cloud && S.cloud.net_share ? " " + dwTx("Общие вопросы без личного иногда отвечают компьютеры других людей — «Сеть Лиры» (выключить — карточка «Сеть Лиры» ниже).") : "");
    // подключение уже удалось — сбой перерисовки не выдаём за «не получилось» (24.10: так и было), а пишем в журнал
    try { cloudFill(c); renderProfiles(); await wizardCheck(c.profile); }
    catch (e) { console.error(e); window.__jsErr.push("после подключения: " + e.message); core.call("js_errors", { errors: window.__jsErr.splice(0) }).catch(() => {}); }
  }
  ev.target.disabled = false;
};
$("#dk-key").onkeydown = (e) => { if (e.key === "Enter") $("#dk-go").click(); };

/* ---------- свой сервер: адрес и порт ----------
   probe_server сам определяет, что отвечает по адресу (протокол, base_url, список моделей); профиль создаётся
   с disable_thinking, как пресет vLLM: модели с «размышлениями» (Qwen3 и подобные) иначе долго молчат перед ответом. */
let svFound = null;
$("#sv-go").onclick = async (ev) => {
  const r = $("#sv-res"); $("#sv-found").style.display = "none"; r.className = "res"; r.textContent = "ищу сервер…"; ev.target.disabled = true;
  try {
    svFound = await core.call("probe_server", { address: $("#sv-host").value, port: $("#sv-port").value });
    $("#sv-what").textContent = `Нашёл: ${svFound.server}`; r.textContent = "";
    $("#sv-model").innerHTML = ""; svFound.models.forEach(m => { const o = document.createElement("option"); o.value = o.textContent = m; $("#sv-model").appendChild(o); });
    $("#sv-model").value = svFound.model; $("#sv-found").style.display = "";
  } catch (e) { r.className = "res bad"; r.textContent = e.message; }
  ev.target.disabled = false;
};
$("#sv-host").onkeydown = $("#sv-port").onkeydown = (e) => { if (e.key === "Enter") $("#sv-go").click(); };
$("#sv-use").onclick = async () => {
  const id = uid(), host = $("#sv-host").value.trim().replace(/^https?:\/\//, "").replace(/[:/].*$/, "");
  S.llm.profiles[id] = { name: `Сервер ${host} — ${$("#sv-model").value}`, kind: svFound.kind, base_url: svFound.base_url,
                         api_key: "", model: $("#sv-model").value, disable_thinking: true };
  await save({ llm: { profiles: S.llm.profiles, active: id } });
  renderProfiles(); $("#sv-found").style.display = "none";
  $("#sv-res").textContent = "";
  await wizardCheck(id);
};

let S_presets = {}, S_voices = {}, S_fx = [];
/* «Подключение»: календари, умный дом (Яндекс, Home Assistant), коды для телефона — при первом открытии раздела (03.11) */
function connLoad() {
  core.call("cal_list").then(csFill).catch(() => {});
  core.call("home_get").then(shFill).catch(() => {});
  core.call("ha_get").then(haFill).catch(() => {});
  phFill();
}
secLazy("connect", connLoad);
/* оценка ядра «слабый компьютер» (device.level) — повод для «Облегчённого вида» в положении «сам» */
function liteDevice(x) { if (x && x.level && x.level !== "ok") liteAuto(x.why ? "слабый компьютер: " + x.why : "слабый компьютер"); }
core.on("hello", d => {
  S = d.settings; personas = d.personas; active = d.persona; S_presets = d.presets; S_voices = d.piper_voices; S_fx = d.voice_fx || [];
  $("#conn").classList.add("ok"); $("#conn span").textContent = "ядро на связи";
  $("#presets").innerHTML = ""; Object.entries(S_presets).forEach(([k, p]) => { const b = document.createElement("button"); b.className = "chip"; b.textContent = "+ " + p.name; b.onclick = () => addProfile(k); $("#presets").appendChild(b); });
  // №834: сначала масштаб, тема и видимые разделы (refreshStatic) — сбой отрисовки персонажей или профилей не должен
  // оставлять студию в чужом масштабе и с лишними пунктами меню до первого изменения настроек
  for (const f of [refreshStatic, renderPersonas, renderProfiles, () => renderStatus(d.status), fillNamePick])
    try { f(); } catch (e) { console.error(e); if (typeof jsErr === "function") jsErr("studio hello: " + (e && e.stack || e)); }
  renderCurrent();
  // раздел, открытый до связи с ядром (по #адресу или кликом), получает свои данные только теперь — кликаем снова
  const curNav = $("nav button.cur");
  if (curNav && ["skills", "hands", "sound", "about", "folder", "voice", "tasks", "me", "memory", "reminders", "calendar", "safety", "close"].includes(curNav.dataset.p)) curNav.click();
  renderUpdate(d.update);
  renderAccount(d.account);
  mlFill(d.mail);
  tgFill(d.telegram); mxFill(d.max);
  DW.acc = d.account; DW.tg = d.telegram; DW.mx = d.max; DW.upd = d.update;
  core.call("device").then(x => { DW.dev = x; dwRender(); liteDevice(x); }).catch(() => {});
  obFill(d.obsidian);
  if (secSeen("connect")) connLoad();               // календари, умный дом, телефон — при первом открытии «Подключения» (secLazy ниже)
  core.call("cloud_status").then(cloudFill).catch(() => {});
  if (d.account && d.account.logged_in) core.call("account_check").then(renderAccount).catch(() => {});
  if (secSeen("voice")) loadVosk();                 // голоса Vosk — когда открыли «Голос» или «Персонажей»
  studioLite();
  secHello();
  const q = dwQuery();
  // перенос настроек: ждущий в ядре импорт, файл (?import=) или адрес (?address=) из ссылки; нет ни модели, ни
  // #раздела — сразу в «Мозг», без модели ассистент не отвечает
  if (d.pending_import) showPreview(d.pending_import);
  else if (q.get("import")) preview({ path: q.get("import") });
  else if (/^dewiar:\/\/close/.test(q.get("address") || "")) {       // ссылка-приглашение в «Близкие» (браузер → dewiar://close?t=…)
    $('nav button[data-p="close"]').click(); $("#cl-link").value = q.get("address"); $(".cl-add").open = true; setTimeout(clAccept, 600); }
  else if (/^dewiar:\/\/ref/.test(q.get("address") || "")) {         // приглашение друга (dewiar://ref?c=КОД)
    $('nav button[data-p="dw"]').click(); setTimeout(() => { $("#dw-ref-use").open = true; $("#dw-ref-code").value = (/[?&]c=([A-Za-z0-9]+)/.exec(q.get("address")) || [])[1] || ""; }, 1200); }
  else if (q.get("address")) { $("#c-addr").value = q.get("address"); preview({ address: q.get("address") }); }
  else if (q.get("note") && !DW.noteShown) { DW.noteShown = true; ntGoto(q.get("note")); }    // заметка из окна напоминания
  else if (location.hash === "#topup") setTimeout(openTopup, 300);
  else if (!DW.hashLoaded && location.hash === "#wxcity") { DW.hashLoaded = true; setTimeout(() => window.studioGo("wxcity"), 300); }
  // адрес записи «вид:номер» (напоминание, переписка, статья, плагин, весточка) — любой, одним правилом: раньше виды были перечислены,
  // и «Посмотреть» у напоминания при закрытой студии открывало «Главную» (владелец 23.12)
  else if (!DW.hashLoaded && /^#[a-z-]+:[\w-]+$/.test(location.hash)) { DW.hashLoaded = true; setTimeout(() => window.studioGo(location.hash.slice(1)), 300); }
  else if (!S.llm.active && !location.hash) $('nav button[data-p="brain"]').click();
  // владелец 17.11: «из блокнота „Всё облако — в студии“ — „Мои файлы“ пустые, а через другой раздел — всё есть». Студию
  // открыли сразу на разделе (#docs): кнопку раздела нажали при загрузке, ещё до связи с ядром (S нет — данные раздела не
  // грузились) — после первой связи нажимаем её ещё раз
  else if (!DW.hashLoaded && /^#[\w-]+$/.test(location.hash) && $(`nav button[data-p="${location.hash.slice(1)}"]`)) {
    DW.hashLoaded = true; $(`nav button[data-p="${location.hash.slice(1)}"]`).click(); }
  wlcBoot(d);
})
.on("offline", () => { $("#conn").classList.remove("ok"); $("#conn span").textContent = "нет связи с ядром"; })
.on("voices", () => { if (secSeen("voice") || secSeen("personas")) loadVosk(); })
.on("persona", e => { active = e.persona; renderPersonas(); })
.on("personas", e => { personas = e.personas; renderPersonas(); fillNamePick(); })
.on("settings", e => { S = e.settings; refreshStatic(); renderCurrent(); profilesSync(); studioLite(); renderStatus(); })   // GitHub #18 (24.10); №513 — строка «Сейчас» в «Слухе»
.on("mcp", e => { if ($("#p-skills").classList.contains("cur")) renderMcp(e.status); })
.on("status", e => renderStatus(e.status));
bindFields();

/* «Подключить мозг Dewiar» из текста (data-free): регистрации на dewiar.pro нет — там вход для тех, кому выдали аккаунт
   (жалобы №88–89 и комментарии 19.10: «как пройти регистрацию? только окно входа»). Ведём в «Мозг» → плитка. */
document.addEventListener("click", (e) => {
  const a = e.target.closest && e.target.closest("[data-free]");
  if (!a) return;
  e.preventDefault();
  $('nav button[data-p="brain"]').click();
  setTimeout(() => { const t = $('#wz [data-w="dwkey"]'); if (t) { t.click(); t.scrollIntoView({ block: "center", behavior: "smooth" }); } }, 80);
});

/* «Dewiar уже есть на другом устройстве?» (№216, 23.10: компьютер и телефон — каждый со своей заявкой «Подключить
   бесплатно», два ключа — и ни заметок, ни блокнота друг у друга): не новая заявка, а код с того устройства */
if ($("#dk-have-go")) $("#dk-have-go").onclick = () => { const k = $("#dk-key"); if (k) { k.scrollIntoView({ block: "center" }); k.focus(); } };

/* №530 (04.11): последняя строка этого файла выполнилась — обработчик «hello» студии на месте (studio/core.js проверяет) */
window.__studioReady = true;
