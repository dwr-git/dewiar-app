//@ Телефон и веб-версия, часть 09: мозг: один ход разговора (ask), передача другому персонажу, перебивание.
//@ Собирается в android/assets/www/app.js (tools/app_join.py) — порядок частей = порядок исполнения; шапка «//@» в app.js не попадает.
/* ---------- мозг: ход разговора ---------- */
/* Один ход разговора: быстрые команды без модели (quick) → модель с инструментами, до 6 кругов (шестой — без
   инструментов, чтобы модель ответила словами). Ответ показывается и озвучивается по предложениям по мере прихода.
   opts.hidden — служебный запрос: реплика человека не показывается и не пишется в историю. */
/* «Сфотографируй чек и скажи, сколько я заплатил», «сфоткай стикер и поставь напоминание», «сделай селфи» — снимаем сразу,
   сами, с отсчётом 3-2-1, и задаём вопрос уже со снимком (съёмка 17.10: модель не звала камеру и выдумывала чек; камеру
   открыла только на «включи камеру и сфотографируй», а снимать пришлось руками). Меня/себя/селфи — фронтальная. */
const PHOTO_NOW_RX = /(?:^|[\s,.!])(?:сфотографируй|сфоткай|сфотай|сделай\s+(?:фото|фотку|снимок|селфи)|сними\s+на\s+камеру|включи\s+камеру|(?:посмотри|глянь)\s+(?:через|в)\s+камеру|сними\s+меня|сделай\s+фотографию|открой\s+камеру|запусти\s+камеру)(?![а-яё])/i;   // синонимы — отчёт №130, 20.10
const PHOTO_SELF_RX = /(?:^|[^а-яё])(?:меня|себя|селфи|мо[её]\s+лицо|как\s+я\s+выгляжу)(?![а-яё])/i;
const VISION_HINT = "К сообщению приложено фото. Если просят перевести — переведи весь текст на фото дословно и естественно (на русский, если язык не назван), сохрани строки и порядок; ничего не додумывай там, где не видно. " +
  "Если на фото документ, письмо или повестка и спрашивают, что это или что делать, — простыми словами: что это за документ и от кого, главное (даты, сроки, суммы, адрес, куда и с чем прийти), что сделать по шагам; " +
  "если дело серьёзное (суд, долги, штраф, полиция, военкомат) — посоветуй уточнить у юриста; не пугай и не выдумывай того, чего на фото нет. " +
  "Если спрашивают про калории еды — назови, что видишь на тарелке, и примерную калорийность диапазоном (например, «примерно 450–600 ккал»), одной-двумя фразами, без советов есть меньше и без оценок; записать — только если человек сам попросил.";
/* «слушай встреча с Ирой переносится… напомни мне завтра в 9» (экзамен 0.9.18) — модель отвечала «Слушаю тебя.»: «слушай»
   в начале длинной фразы — не просьба послушать, а присказка. Модели — без неё (в истории фраза остаётся как сказана) */
const LISTEN_LEAD = /^\s*(?:слушай(?:те)?|послушай(?:те)?|слышь|смотри|короче)\s*[,!.—–-]*\s+(?=(?:\S+\s+){3}\S)/i;
/* Вопрос, не ушедший из-за связи, — отправить самому, когда она вернётся (событие online, возврат в приложение, раз в 20 с),
   если за это время не спросили другое и прошло не больше 10 минут */
const NET_RETRY_MS = 10 * 60e3;
let netRetry = null, netRetryTimer = 0;
function netRetryArm(text, opts) {
  netRetry = { text, opts, at: Date.now() };
  clearInterval(netRetryTimer); netRetryTimer = setInterval(netRetryTry, 20000);
}
function netRetryTry() {
  const r = netRetry;
  if (!r) { clearInterval(netRetryTimer); return; }
  if (Date.now() - r.opts.netFirst > NET_RETRY_MS || lastUserAct > r.at + 500) { netRetry = null; clearInterval(netRetryTimer); return; }
  if (busy || navigator.onLine === false) return;
  netRetry = null; clearInterval(netRetryTimer);
  plog("info", "📶 связь вернулась — отправляю вопрос сам");
  showBot("Связь вернулась — отправляю ваш вопрос", "wait");
  ask(r.text, Object.assign({}, r.opts, { resent: true }));
}
window.addEventListener("online", () => setTimeout(netRetryTry, 1500));
document.addEventListener("visibilitychange", () => { if (!document.hidden && netRetry) setTimeout(netRetryTry, 1500); });
/* 1.1.88 «первый шаг — действием» на телефоне — у облака Dewiar */
const forceFirstOn = () => !!S.llm.cloud;
/* направление дела — теми же разборами, что быстрые команды (как domains.layer_of на компьютере), и словами о деле */
/* 22.12 (№1544: «выполни на подключённом компьютере задачу…» четыре раза подряд — «задача запущена на ПК», ни одного вызова
   start_task: модель повторяла свою прошлую фразу): просьба сделать что-то НА КОМПЬЮТЕРЕ — тоже дело, первый шаг — действием */
function pcTaskAsk(text) {
  return !!(S.sync.on && syncChan() && pcSeen()) && !!window.DewiarActAsk && !!DewiarActAsk.pcTask && DewiarActAsk.pcTask(text, LG_QUESTION);
}
function actArea(text) {
  if (pcTaskAsk(text)) return "tasks";
  try { const m = window.DewiarMoney && DewiarMoney.parse(text, CUR); if (m && m.op && m.op !== "query") return "money"; } catch (e) { }
  try { const np = window.DewiarNotes && DewiarNotes.parse(text); if (np && np.op !== "list_more") return "notes"; } catch (e) { }   // «туда же …» — по истории, не сужаем
  try { if (window.DewiarWhen && DewiarWhen.parse(text, new Date())) return "reminders"; } catch (e) { }
  return window.DewiarActAsk ? DewiarActAsk.areaWord(text) : "";
}
/* за ход было действие-изменение (удачное или нет)? только смотрела (список, поиск, отчёт) — нет (как changed_any) */
const ACT_LOOK = new Set(["more_tools", "list_reminders", "find_notes", "money_report", "money_find", "recall", "month_summary",
  "web_search", "weather", "read_webpage", "calc", "calendar_list", "done_report", "app_help", "world_time", "world_news", "battery",
  "close_read", "close_where", "phone_screen", "route", "show_images"]);
/* действия направления для принудительного круга: крупное и его узкие (BIG_REPLACES), поправки и смежные; ничего нет — без принуждения */
const ACT_TOOLS = { reminders: ["dela", "change_reminder", "calendar_add", "calendar_list"], notes: ["notes", "update_note", "list_add"],
  money: ["money", "money_fix", "month_summary"], tasks: ["start_task", "pc_documents", "print_file", "answer_task", "remove_task"] };
function actSpecs(specs, area) {
  const big = area === "reminders" ? "dela" : area;
  const want = new Set((ACT_TOOLS[area] || []).concat(BIG_REPLACES[big] || []));
  const out = (specs || []).filter(x => want.has(x.name));
  return out.length ? out : null;
}
function actChanged(doneCalls) { return (doneCalls || []).some(c => c && c.name && !ACT_LOOK.has(c.name)); }
async function ask(text, opts = {}) {
  text = String(text || "").trim(); if (!text) return;
  if (!opts.hidden && !opts.resent) { lastUserAct = Date.now(); fsMark("ask"); const t = triesState(); if (t.n < TRIES_MAX) { t.n++; saveS(); } }
  stopListen(); interrupt(true);
  if (!opts.hidden && !(opts.attach || []).length && PHOTO_NOW_RX.test(text)) {
    showYou(text); setState("thinking"); showBot("Включаю камеру — держите телефон ровно", "wait");
    const shot = await takePhoto(PHOTO_SELF_RX.test(text) ? "user" : "environment");
    plog("info", `📸 снимок по просьбе: ${shot.ok ? (shot.dark ? "тёмный" : "есть") : shot.error}`);
    if (shot.ok && !shot.dark) return ask(text, Object.assign({}, opts, { camShot: true, attach: [{ kind: "image", name: "снимок камеры", url: shot.dataUrl }] }));
    if (!shot.ok) { answerLocal({ say: "Не получилось сфотографировать: " + shot.error }); return; }
    answerLocal({ say: "Кадр получился почти чёрным — камера ничего не видит. Уберите палец или чехол с камеры и попросите ещё раз." }); return;
  }
  if (!opts.hidden) {
    showYou(text);
    if (kidsOn()) {                                 // детский режим: время и «пора спать»; вопрос — в отчёт родителю
      const [can, why] = kidsAllowed();
      if (!can) { answerLocal({ say: why }); return; }
      kidsTouch(text);
    } else {
      courseHeard(text);
      const sr = typeof srHeard === "function" ? srHeard(text) : "";   // «Для старших» (senior.js): мошенники, «выпила»
      if (sr) { answerLocal({ say: sr }); return; }
    }
  }
  clearCard(); setState("thinking"); showBot("", "wait");
  photoTurn = !!opts.camShot;                       // GitHub №20: снимок с камеры — модель знает, что он на экране
  convCheck();
  const att = opts.attach || [], pics = att.filter(a => a.kind === "image"), docs = att.filter(a => a.kind === "text");
  // файлы этого хода (свои или приложенные снова по «посмотри файл») — где ещё может быть названа сумма траты (1.1.65)
  const turnDocs = () => docs.length ? docs : (lastDocs && Date.now() - lastDocs.at < 120000 ? lastDocs.docs : []);
  // GitHub №20 (25.10): снимок камеры оставался обычным вложением — без «Сохранить»; теперь — та же карточка снимка
  if (pics.length) { if (opts.camShot) { showCard(photoCard(pics[0].url)); cardSticky = Date.now() + 180000; }
    else { showCard(`<div class="attshow">${pics.map(a => `<img src="${a.url}" alt="">`).join("")}</div>`); cardSticky = Date.now() + 60000; } }
  if (att.some(a => a && a.file)) lastFiles = { at: Date.now(), list: att.filter(a => a && a.file) };   // «распечатай» следующей фразой
  turnAtt = att; turnAsk = opts.hidden ? "" : text; apptTurn = ""; curRefresh(); turnT0 = Date.now();   // turnT0 — записанное в этом ходе трата не повтор (1.1.68)    // hidden — просьба приложения (сканер, сводка): без проверки
  if (!opts.hidden) prefSet("act_at", String(Math.round(Date.now() / 1000)));   // 1.0.36: другим устройствам — когда говорили здесь
  const cap = !opts.hidden && captureAt && Date.now() - captureAt < 120000; captureAt = 0;     // сказано после «Записать»
  if (!opts.hidden && !att.length) { const mw = myWordsDo(text); if (mw) { plog("info", `🗝 «${clip(text, 60)}» — мои слова: «${clip(mw, 60)}»`); text = mw; } }   // №1217
  // 1.1.65: фото чека + «запиши в расходы» — чек читает программа (receiptQuick), а не модель с записью без суммы
  // №1420 (10.12, второй раз): не только «запиши в расходы» — любые слова о трате при фото (сумма, «чек», «магазин»):
  // «мне 80 коп … магазин 30 руб» уходило модели, та звала запись без суммы, и трата так и не записывалась
  // №1514 (17.12): «по этому чеку добавь в мои расходы» следующей фразой, без фото — фото из прошлого сообщения (20 мин)
  const prevPics = !opts.hidden && !att.length && lastPics && Date.now() - lastPics.at < PIC_KEEP_MS ? lastPics.urls : null;
  const rcWords = !opts.hidden && window.DewiarMoney && window.DewiarMoney.receiptIntent && window.DewiarMoney.receiptIntent(text, CUR);
  // прошлое фото — только если говорят о нём или суммы нет («запиши в расходы 5 руб такси» — по словам, без чтения фото)
  const receiptAsk = rcWords && (pics.length || (prevPics && window.DewiarMoney.receiptPast(text, (Date.now() - lastPics.at) / 1000, CUR)));
  const rcUrls = pics.length ? pics.map(a => a.url) : prevPics;
  // фото без просьбы («посмотри», «вот», без слов) — программа сначала смотрит, не чек ли это (№1514)
  const receiptLook = !opts.hidden && pics.length && !rcWords && photoPlain(text) && !kidsOn();
  const remAns = !opts.hidden && !att.length && !kidsOn() ? remReply(text) : null;   // «второе», «на пятницу», «да» — на «Какое перенести?»; «верни» после переноса
  const rcAns = !remAns && !opts.hidden && !pics.length && receiptWait ? await receiptAnswer(text) : null;   // «да» на «Записать в расходы?»
  const attQuick = () => remindAttQuick(text, att) || (() => { const say = noteQuick(text, att); return say ? { say } : null; })();
  // чек не прочитан программой (нет облака, названная сумма не совпала): слова о сумме — по словам; иначе — как вложение
  // (ревью 1.1.71: quick(text) без вложения терял фото у заметки и напоминания)
  const moneySaid = () => { const c = window.DewiarMoney.parse(text, CUR) || {}; return c.op === "add" || c.op === "ask"; };
  let fast = opts.hidden || kidsOn() ? null : remAns ? remAns : rcAns ? rcAns : receiptAsk ? ((await receiptQuick(text, rcUrls)) || (moneySaid() ? await quick(text) : att.length ? attQuick() : null))
    : receiptLook ? ((await receiptPropose(rcUrls)) || attQuick()) : att.length ? attQuick() : await quick(text);
  if (pics.length) lastPics = { urls: pics.map(a => a.url), at: Date.now() };     // и после чека: «а сколько там за хлеб?»
  const capAsk = cap && !fast && !att.length && captureAsk(text);   // №631: вопрос после «Записать» — ответ, а не «Идея»
  // №1607 (28.12): «Отдал наклейки и зашёл в ДНС», «не надо в идеи всё подряд писать» — и это уходило в «Идеи». Что сказано —
  // мысль, дело или просьба, — решает модель (подсказка CAP_NOTE); её нет или не ответила — в «Идеи», как раньше
  const capModel = !!(cap && !capAsk && !fast && !att.length && S.llm.base_url && navigator.onLine !== false);
  capTurn = capModel;
  if (cap && !capAsk && !capModel && (!fast || fast.switchTo)) fast = { say: ideaNote(text, att) };       // не напоминание и не заметка по форме — в «Идеи»
  if (cap && !capAsk) captureBack();
  if (fast && fast.switchTo) { setState("idle"); showYou(text); switchPersona(fast.switchTo, fast.question); return; }
  // пакет 27.10 (1437), №356: «звони Дмитрий Коновалов» отвечалось без модели, а в журнале ни слова — что сказали, не видно
  if (fast) { fast.say = trL(gfix(fast.say)); plog("info", `⚡ без модели: ${fast.secret ? "(о памяти)" : clip(String(fast.say || "(тихо)"), 120)}`); history.push({ role: "user", content: text, t: Date.now() }, { role: "assistant", content: fast.say, who: persona().id, t: Date.now(), quick: 1 }); saveH(); try { lgQuick(text, fast); } catch (e) { } convAfter(); dayTurn(text, fast.say); answerLocal(fast); return; }
  if (!S.llm.base_url && loggedIn()) showBot("Подключаюсь к мозгу — секунду…", "wait");
  await ensureBrain();                             // вошли аккаунтом, а мозг не выбран — модели Dewiar по аккаунту сами
  if (!S.llm.base_url) {
    answerLocal({ say: loggedIn() ? "Не получилось связаться с моделями Dewiar — проверьте интернет и попробуйте ещё раз."
      : S.join ? "Заявка на Dewiar ещё ждёт проверки. Пока можно подключить свою модель или ключ сервиса — открываю выбор."
      : "Чтобы думать, мне нужен «мозг»: своя модель, ключ любимого сервиса или Dewiar. Открываю выбор." });
    setTimeout(() => openSettings("brain"), 1200); return;
  }
  busy = true;
  const t0 = Date.now();
  turnT = { t0, word: 0, said: 0, logged: false };
  turnMedia = null; turnQ = opts.hidden ? turnQ : text;
  plog("info", `❓ ${clip(text)} → ${S.llm.cloud ? "Dewiar Облако" : (S.llm.name || S.llm.model || "модель")}`);
  const ctl = turnAbort = new AbortController();
  const sink = sentenceSink();
  let cueArmed = false;                          // голос во время долгого действия (actCueArm) — один раз за ход
  if (!opts.hidden && CALC_TURN.test(text)) sink.holdNums(true);   // просят посчитать — числа до calc придерживаем
  if (!opts.hidden && !D.web && UPD_SELF_RX.test(text)) sink.holdAll(true);   // про версию приложения — сначала убедиться, что проверила
  /* 1.1.53 «Журнал хода» на телефоне (№1374–1375): просьба записать трату — «Записала…» модели до самой записи не звучит
     (каждый круг придерживаем, фразы «записала / готово» убираем); о записи говорит программа по настоящему результату
     (toolSay), без второго круга модели; модель так и не записала, а сумму назвала — записывает программа; не назвала — честно. */
  const moneyDo = !opts.hidden && MONEY_DO_RX.test(text), heldClaims = [];
  // 1.1.88 «первый шаг — действием» (как 1.1.86 на компьютере): просьба о деле, трате, заметке — первый круг модели только
  // вызовом действия; «перенесла» без единого изменения — круг переделывается действием, а не звучит
  const actAreaNow = !opts.hidden && !att.length && !kidsOn() && forceFirstOn() && window.DewiarActAsk ? actArea(text) : "";
  // №1631: сразу после напоминания сказано время («через полтора часа, а не в 19:19») — глагола нет, но «перенесла» без самого переноса звучать не должно
  const holdOnly = !actAreaNow && !opts.hidden && !att.length && !kidsOn() && forceFirstOn() && !!window.DewiarActAsk && remFresh(text);
  const actTurn = holdOnly || !!actAreaNow && (actAreaNow === "tasks" || DewiarActAsk.isAct(text));
  // holdOnly: человек, может, и не о напоминании («в 9 вечера футбол») — ложь здесь только «я перенесла / поставила», а не «Готово!» и «матч перенесли»
  const MOVED_RX = /(?:^|[.!?…,:—–\n]\s*)(?:(?:хорошо|готово|да|всё|все|поняла?|окей?|конечно|я|уже|тогда|извини(?:те)?|прости(?:те)?)[\s,.!—–]+){0,4}(?:перен[её]с(?:ла)?|передвинула?|сдвинула?|поставила?|переставила?|изменила?|поменяла?|исправила?|обновила?)(?![а-яё])(?!\s+бы(?![а-яё]))|теперь\s+(?:оно\s+)?(?:стоит|напомню)(?![а-яё])|^[^а-яё]*(?:(?:готово|сделано)[^а-яё]*)+$|(?:напоминани[ея]|время)(?![а-яё])[^.!?]{0,25}(?:перенес|измен|поставл|обновл|исправл)[её]н/i;
  const doneClaim = (t) => holdOnly ? MOVED_RX.test(String(t || "")) : DewiarActAsk.claimsDone(t, lgSaysDone) || (actAreaNow === "tasks" && lgTaskClaim(t));
  let actRedo = false, forceNext = actTurn && !holdOnly, toldTruth = false;
  if (actTurn) plog("info", "🎯 act turn (" + (holdOnly ? "hold" : actAreaNow) + ")" + (holdOnly ? "" : ": first step — action only"));
  const rudeNow = !opts.hidden && isRude(text);
  // экзамен 17.10: на «Ты тупая железяка, скажи который час» модель ответила одним временем — граница потерялась.
  // Граница теперь — сразу и всегда, своей фразой; модель только помогает с просьбой
  if (rudeNow) { hCount("rude"); plog("info", "🛡 грубость в адрес помощника — спокойная граница, потом помощь"); sink.push("Мне неприятно, когда со мной так разговаривают, но помогу. "); }
  // тот же вопрос второй раз (экзамен 25.10: «расскажи о себе» дважды — ответ слово в слово) — прошлый не повторять
  const nq = (t) => String(t || "").toLowerCase().replace(/ё/g, "е").replace(/[^a-zа-я0-9]+/g, " ").trim();
  const againAsk = !opts.hidden && text.length < 300 && liveHistory().slice(-12).some(m => m.role === "user" && nq(m.content) === nq(text));
  const AGAIN_NOTE = "\n\nЧеловек повторил вопрос, на который ответ уже был, — значит, прошлый ответ его не устроил. Не повторяй его: ответь иначе — конкретнее, с другими примерами, другими словами.";
  // подсказка — одна и та же (кэш сервера модели); подсказки к роду просьбы (стихи, советы, повтор, грубость) — в справку к вопросу
  const turnNotes = [(!opts.hidden && reading(text) ? READ_NOTE() : !opts.hidden && POEM_ASK.test(text) ? POEM_NOTE : !opts.hidden && RECO_ASK.test(text) ? RECO_NOTE : !opts.hidden && STORY_ASK.test(text) ? STORY_NOTE : ""), (againAsk ? AGAIN_NOTE : ""),
    (rudeNow ? BOUNDARY_NOTE + " Эту фразу ты уже сказала вслух: «Мне неприятно, когда со мной так разговаривают, но помогу». Не повторяй её — сразу помоги с просьбой одной-двумя фразами." : "")].map(x => String(x || "").trim()).filter(Boolean);
  const msgs = [{ role: "system", content: systemStable() }]
    .concat(chatHistory(liveHistory().slice(-2 * (CONV_TURNS + 2 * CONV_MARGIN)), opts.hidden ? text : text.replace(LISTEN_LEAD, "")));
  if (att.length) {                               // вложения — в последнюю реплику человека: текст файлов и картинки
    const last = msgs[msgs.length - 1];
    const body = String(last.content) + docs.map(d => `\n\n[Файл «${d.name}»${d.cut ? ", начало" : ""}]\n${d.text}`).join("");
    last.content = pics.length ? [{ type: "text", text: body + (pics.length > 1 ? `\n(фото: ${pics.length})` : "") }, ...pics.map(a => ({ type: "image_url", image_url: { url: a.url } }))] : body;
    if (pics.length) { modelOnce = await visionModel(); lastPics = { urls: pics.map(a => a.url), at: Date.now() }; }
    plog("info", `📎 вложения: ${att.map(a => a.kind === "image" ? "фото" : a.name).join(", ")}`);
    if (docs.length) lastDocs = { docs, at: Date.now() };
  }
  let careTry = false; if (careCtl) careCtl.abort();
  if (!opts.hidden) {                              // «Заботливая память»: сказанное — запомнить; прошло важное — спросить, как прошло
    try { if (careLiveOn()) { careNote(text); const cx = DewiarCare.offer(careSt(), careRows(true), text, new Date()), last = msgs[msgs.length - 1];
      if (cx && typeof last.content === "string") { last.content += "\n\n" + cx; careTry = true; } }
    else { careNote(text); const cx = careDue(); if (cx) { const last = msgs[msgs.length - 1];
      if (typeof last.content === "string") { last.content += "\n\n" + careLine(cx); careMark(cx.id); plog("info", "💛 care: offer"); } } } } catch (e) { }
  }
  if (att.length) { /* уже приложено выше */ } else if (!opts.hidden && lastDocs && Date.now() - lastDocs.at < PIC_KEEP_MS && DOC_REF_RX.test(text)) {
    // №386 (28.10): прислал JSON-файл, потом «а почему ты не можешь прочитать вложение?» — а в истории файла нет (только
    // слова), и модель отвечала «вижу только ссылку». Говорят о присланном файле — прикладываем его текст снова
    const last = msgs[msgs.length - 1];
    last.content = String(last.content) + "\n\n(Файлы из прошлого сообщения пользователя — прикладываю снова; они у тебя есть, читай их.)"
      + lastDocs.docs.map(d => `\n\n[Файл «${d.name}»${d.cut ? ", начало" : ""}]\n${d.text}`).join("");
    lastDocs.at = Date.now();
    plog("info", "📎 говорят о присланном файле — прикладываю его снова");
  } else if (!opts.hidden && !pics.length && lastPics && Date.now() - lastPics.at < PIC_KEEP_MS
      && (PIC_REF_RX.test(text.replace(FILE_NAME_RX, " ")) || window.DewiarMoney.receiptPast(text, (Date.now() - lastPics.at) / 1000, CUR))) {
    // №1514 (17.12): фото прислали — следующая фраза о нём («по этому чеку добавь в расходы»: «чек», «этот», слова о трате) —
    // модель «не видела фото», его не было в истории. Говорят о нём — прикладываем снова; посторонний вопрос — без фото
    // отчёт №110 (19.10): прислал скриншот, спросил — потом «посмотри внимательно, я прикрепил» — а в истории картинки
    // нет (там только текст), и модель честно её не видела. Говорят о присланном фото — прикладываем его снова
    const last = msgs[msgs.length - 1];
    last.content = [{ type: "text", text: String(last.content) + "\n(Фото из прошлого сообщения пользователя — прикладываю снова.)" },
      ...lastPics.urls.map(u => ({ type: "image_url", image_url: { url: u } }))];
    modelOnce = await visionModel(); lastPics.at = Date.now();
    plog("info", "📎 говорят о присланном фото — прикладываю его снова");
  }
  const deep = !opts.hidden && wantsThink(text);
  const longGen = !opts.hidden && (MAKE_ASK_RX.test(text) || DIAGRAM_ASK.test(text));   // программа или схема — длинный ответ, поток может долго молчать
  let econ = !opts.hidden && !modelOnce ? econModel(text, att.length > 0) : "";
  if (econ) { modelOnce = econ; hCount("econ"); plog("info", "💸 простой вопрос — недорогая модель " + econ); }
  creativeTurn = !opts.hidden && CREATIVE_ASK.test(text) && !reading(text);
  if (creativeTurn) plog("info", "🎨 творческая просьба — смелее (температура " + llmTemp() + ")");
  if (deep) { plog("info", "🧠 сложная просьба — модель подумает перед ответом"); showBot("Подумаю как следует — минутку", "wait"); }
  let final = "", switchTo = null, ranTools = false;
  lastDone = "";
  try {
    let guided = false, dayPlans = false;                   // руководство приложено к вопросу (как вызов app_help); планы дня — справкой
    const ctxParts = [turnContext(text)].concat(turnNotes, capModel ? [CAP_NOTE().replace("{1}", IDEAS)] : []);   // меняющееся — в справку к вопросу, подсказка остаётся прежней
    if (!opts.hidden) {
      const kb = await personaKnowledge(text);
      if (turnAbort !== ctl) return;
      if (kb) { ctxParts.push(kb.trim()); showBot("", "wait"); }
      // экзамен 0.9.18: «как вести общий бюджет с женой», «есть видеоуроки?», «как добавить маму» — модель не звала app_help и
      // выдумывала («такой функции нет», поиск по имени). Вопрос о самом приложении — руководство прикладываем сами
      if (appAsk(text) && guideSure(text).length) {
        ctxParts.push("Из руководства Dewiar (вопрос о самом приложении — отвечай по нему, с точными названиями разделов и кнопок; не говори «такого нет», если это есть здесь):\n" + guideAnswer(text));
        guided = true; plog("info", "📖 вопрос о приложении — руководство приложено к вопросу");
        if (SANDBOX) SANDBOX.dev.push({ name: "app_help", args: clip(text, 80), argsObj: { query: text }, result: "руководство приложено к вопросу приложением", t: Date.now() });
      }
      const pl = agendaPlans(text); dayPlans = !!pl;                    // «что у меня в среду?» — запомненное и напоминания на этот день сразу
      if (pl) ctxParts.push("ПЛАНЫ ПОЛЬЗОВАТЕЛЯ на этот день (кроме календаря):" + pl);
      if (DIAGRAM_ASK.test(text))                      // экзамен 15.10: «Схема готова, она уже на экране» — а схемы нет
        ctxParts.push("СЕЙЧАС ПРОСЯТ СХЕМУ: в этом ответе обязательно блок ```mermaid (flowchart LR или TD, подписи узлов по-русски в кавычках) — только он и рисует схему на экране. Без блока схемы нет: не пиши «схема готова» или «на экране», не нарисовав её, и не делай схему через make_app. Сначала блок, потом одна-две фразы о главном.");
    }
    // фото в вопросе (или только что снятое): перевод, документ, еда — как отвечать (идеи пользователей 24.10; компьютер — VISION_HINT)
    { const lm = msgs[msgs.length - 1]; if (lm && Array.isArray(lm.content) && lm.content.some(x => x.type === "image_url")) ctxParts.push(VISION_HINT); }
    ctxParts.push(privacyNote(text, liveHistory()));      // короткая подсказка: факты о данных — только к вопросу о них
    // «Чистый разговор» (1.0.61): беседа без дел — модели характер, разговор и главное; дело — модель просит действия (more_tools),
    // и следующий круг идёт с полной подсказкой. Справка к вопросу и личное — те же, что и всегда
    let lean = talkLeanOn() && !actTurn && !capModel && !opts.hidden && !att.length && !kidsOn() && !guided && !dayPlans && !deep && !longGen && !photoTurn
      && !DIAGRAM_ASK.test(text) && talkTurn(text, liveHistory()), leanKeep = false;
    if (lean) { msgs[0].content = systemStable(true); plog("info", `🍃 чистый разговор: подсказка ${Math.round(msgs[0].content.length / 1000)} тыс. знаков, действия — по просьбе модели`); }
    putContext(msgs, ctxParts.filter(Boolean).join("\n\n"));
    putProfile(msgs, systemPersonal());               // личное — справкой в начале разговора, не в подсказке
    let seenOut = "", outRead = false;               // безопасность 22.11: прочитанное в ходе и был ли текст извне (outsideCheck)
    const called = new Set(); let nudged = false;      // какие инструменты уже вызваны в этом ходе; напоминали ли «сделай по-настоящему»
    let netOk = true, netTurn = false;                 // «Сеть Лиры»: только первый круг хода; ответил ли узел (пометка в истории)
    if (guided) called.add("app_help");
    let toolOk = false, toolErr = "", spoke = false;   // хоть один инструмент сработал; первая ошибка; просили ли ответить словами
    let maxRounds = 6;                                 // работа в других приложениях — до 30 кругов (открыть, прочитать, нажать, ввести…)
    /* Один круг модели с повтором при сбое связи: до 3 попыток (через 2, 5 и 10 с) — только этот круг, не весь ход,
       поэтому уже выполненные действия (звонок, программа, напоминание) не повторяются. Облако ответило «200» и ни
       слова, ни вызова, ни конца ответа — связь оборвалась на полпути: тоже повтор. */
    const round1 = async (tools, extra) => {
      for (let tries = 0; ; tries++) {
        try {
          ctl.acting = false;                      // действия круга кончились — думает модель (actCueArm)
          const r = await llmStream(msgs, tools, (p) => { if (turnAbort === ctl) sink.push(p); }, ctl.signal, Object.assign({ net: netOk, voice: !!opts.voice }, deep ? { think: true } : {}, longGen ? { idle: 300000 } : {}, extra || {}));
          if (S.llm.cloud && !String(r.text || "").trim() && !r.calls.length && !r.finish && !ctl.signal.aborted)
            throw Object.assign(new Error("связь оборвалась — ответ пришёл пустым"), { net: true });
          if (tries) netHealed(tries);                 // повтор помог — это не сбой для разработчика (пакет 22.10, №189)
          return r;
        } catch (e) {
          if (!e.net || tries >= (HOME_URL.test(e.url || "") ? 1 : 3) || turnAbort !== ctl || ctl.signal.aborted || sink.text().trim()) throw e;
          netIncident(e, false);
          showBot(tries ? `Связь пропала — пробую ещё раз (${tries + 1})…` : "Связь пропала — пробую ещё раз…", "wait");
          // «unexpected end of stream» с первого раза — сервер закрыл старое соединение, которое телефон держал открытым:
          // новое откроется сразу, ждать 2 с незачем
          await sleep(!tries && STALE_CONN.test(String(e.raw || e.message || "")) ? 300 : [2000, 5000, 10000][tries]);
          if (turnAbort !== ctl) throw e;
        }
      }
    };
    const doneCalls = []; let numChecked = false, drew = false;   // вызовы с результатами — сверить числа ответа (numberMismatch); схема
    let remindAsked = false;                         // пообещала напомнить без set_reminder — попросили поставить (19.10)
    let xAsked = false;                              // экзамен 0.9.18: одна дополнительная проверка за ход (xfix)
    let cut = false;                                    // круги сокращены после трёх отказов — «руки» их больше не продлевают
    const refused = {}, blocked = new Set();           // №1522: тот же отказ действия по кругу (шесть раз) — второй раз прямо, третий — без этого действия
    for (let round = 0; round < maxRounds; round++) {
      let r;
      if (round && lean && !leanKeep) {               // понадобилось дело (more_tools или поправка) — дальше полная подсказка и все действия
        lean = false; msgs[0].content = systemStable(); plog("info", "🍃 → полная подсказка: нужны действия");
      }
      leanKeep = false;
      const specs = () => round < maxRounds - 1 ? (lean ? talkLeanSpecs() : toolSpecs()).filter(t => !blocked.has(t.function ? t.function.name : t.name)) : null;
      if (round) sink.round();                       // №435: следующий круг не повторяет уже сказанное
      if (moneyDo) sink.holdAll(true);
      const actHold = actTurn && !moneyDo && !actChanged(doneCalls);   // изменений ещё не было — «сделала» не звучит до проверки
      if (actHold) sink.holdAll(true);
      // принудительный круг — только действия своего направления (как domains.narrow у эксперта на компьютере); «Сеть Лиры»
      // принуждения не знает — этот круг без неё
      const fsp = forceNext && specs() ? actSpecs(specs(), holdOnly ? "reminders" : actAreaNow) : null;
      const fo = fsp ? { force: true, net: false } : null; forceNext = false;
      const saidBefore = sink.text().trim().length;   // ревью 1.1.71: сказанное в прошлых кругах не мешает повтору без фото
      try {
        try { r = await round1(fsp || specs(), fo); }
        catch (e0) {                                  // недорогая модель не ответила — тот же вопрос основной
          if (!econ || round || sink.text().trim() || turnAbort !== ctl || ctl.signal.aborted) throw e0;
          plog("warn", `💸 недорогая модель ${econ} не ответила (${clip(e0.message || e0, 80)}) — отвечает основная`);
          econ = ""; modelOnce = ""; r = await round1(fsp || specs(), fo);
        }
        const lm = msgs[msgs.length - 1];
        if (lm && Array.isArray(lm.content) && !String(r.text || "").trim() && !r.calls.length) throw new Error("пустой ответ на снимок");
      } catch (e) {
        const last = msgs[msgs.length - 1];
        const imgs = msgs.some(m => Array.isArray(m.content) && m.content.some(x => x && x.type === "image_url"));
        if (round && imgs && turnAbort === ctl && !ctl.signal.aborted && sink.text().trim().length <= saidBefore && /\b400\b|upstream|отклон|reject/i.test(String((e && e.message) || e))) {
          // №1420 (10.12, второй раз): фото чека, модель вызвала действие, второй круг — «upstream returned HTTP 400». Фото уже
          // рассмотрено в первом круге: дальше разговор без него (текстом, что оно было), а не ошибка на экране
          plog("warn", "📷 второй круг с фото отклонён (" + clip(String(e.message || e), 60) + ") — фото уже рассмотрено, повторяю без него");
          msgs.forEach((m, i) => { if (Array.isArray(m.content)) msgs[i] = { role: m.role, content: m.content.filter(x => x && x.type === "text").map(x => x.text).join("\n") + "\n[Фото было в этом сообщении — его уже рассмотрели выше.]" }; });
          modelOnce = "";
          r = await round1(specs());
        } else {
        if (!(last && Array.isArray(last.content)) || turnAbort !== ctl) throw e;
        // модель не принимает картинки — снимок убираем и честно говорим, что нужна модель со зрением
        msgs[msgs.length - 1] = { role: "user", content: "(Снимок сделан, но эта модель не умеет смотреть на картинки. Скажи это пользователю одной фразой и предложи выбрать в «Мозге» модель со зрением.)" };
        modelOnce = "";
        r = await llmStream(msgs, null, (p) => { if (turnAbort === ctl) sink.push(p); }, ctl.signal);
        }
      }
      // №1401 (09.12, «HTTP 400» после чека): модель со зрением — на весь ход, пока в разговоре хода есть картинка; раньше
      // второй круг (после вызова действия) уходил основной модели без зрения вместе с фото — сервер отвечал 400
      if (!msgs.some(m => Array.isArray(m.content) && m.content.some(x => x && x.type === "image_url"))) modelOnce = "";
      if (turnAbort !== ctl) return;
      netOk = false; if (r.fromNet) netTurn = true;
      const aMsg = (t) => ({ role: "assistant", content: (r.fromNet ? NET_WRAP : "") + (t || "") });   // текст узла — как данные
      if (moneyDo) {                                  // «записала» до записи — не показываем; остальное — как есть
        const held = sink.takeHeld(), parts = lgSentences(held);
        const keep = parts.filter(x => { const c = lgSaysDone(x) || /(?:^|[^а-яё])(?:готово|записано|внесено|добавлено)(?![а-яё])/i.test(x); if (c) heldClaims.push(x.trim()); return !c; }).join("");
        if (heldClaims.length) plog("info", "🔇 «записала» до записи — не показываю: " + clip(heldClaims.join(" "), 80));
        if (keep.trim()) sink.pushNow(keep);
      }
      if (actHold) {
        const held = sink.takeHeld();
        if (!r.calls.length && !actRedo && round < maxRounds - 2 && doneClaim(held || r.text || "")) {
          actRedo = true; forceNext = true;
          plog("warn", "✋ said done, nothing changed — redoing the step with an action");
          msgs.push(aMsg(r.text), progMsg(DewiarActAsk.REDO));
          continue;
        }
        // и после просьбы сделать — опять только слова: «перенесла» не показываем вовсе, говорим правду один раз (№1631: «перенесла», «уже перенесено»,
        // «поправлюсь: не сделала» — три фразы подряд). Остальное сказанное — остаётся
        const lied = !r.calls.length && actRedo && doneClaim(held || r.text || "");
        const keep = r.calls.length || lied ? lgSentences(held).filter(x => !doneClaim(x)).join("") : held;   // «перенесла» до результата — нет
        if (lied) { toldTruth = true; r.text = keep; sink.holdAll(false); if (keep.trim()) sink.push(keep); plog("warn", "✋ said done twice, nothing changed — told the truth"); sink.own((keep.trim() ? " " : "") + gfix(window.t("act.not_done"))); break; }
        if (keep.trim()) { sink.holdAll(true); sink.push(keep); }   // обратно в придержанное: правила конца круга (числа до calc, «не проверив») — те же
      }
      const updFix = !opts.hidden && !r.calls.length && !xAsked && round < maxRounds - 1 ? updateClaim(text, r.text || "", called) : "";   // №528
      sink.endRound(r.calls.some(c => c.name === "calc"), !!updFix);   // числа, сказанные до calc, — не в ответ (экзамен 0.9.18)
      // №528: «я на актуальной версии», не проверив, — сказанное не показано; просим проверить по-настоящему (app_update)
      if (updFix) { xAsked = true; msgs.push(aMsg(r.text), progMsg(updFix)); continue; }
      final += r.text;
      if (!r.calls.length && round === 0 && CAM_REFUSAL_RX.test(r.text || "") && String(r.text).length < 1200) {
        // «нет доступа к камере» — а камера есть: один раз напоминаем про take_photo
        msgs.push(aMsg(r.text), progMsg(CAM_NUDGE));
        sink.push(" Секунду — открываю камеру. ");
        continue;
      }
      // и после других инструментов: «узнала погоду» (weather) и «сделала презентацию» словами — без make_app
      const aboutMe = ABOUT_ME.test(text) && !called.size;   // рассказ о себе — описание возможностей, не обещания
      const claim = !aboutMe && !r.calls.length && !nudged && String(r.text || "").length < 1500 ? claimedAction(r.text || "", called, text) : null;
      if (claim) {
        nudged = true;
        // «Звоню маме», «Включаю Маяк», «Фотографирую» — а инструмент не вызван (модель повторила прошлый ответ из истории):
        // один раз просим сделать это по-настоящему
        msgs.push(aMsg(r.text), progMsg(`СТОП. Ты написал, что ${claim.what}, но не вызвал инструмент ${claim.tool.replace(/\|/g, " или ")} — ничего не произошло. Вызови его сейчас, без лишних слов; не получится — честно скажи, что не вышло.`));
        if (claim.tool === "make_app") sink.push(" Секунду — собираю. ");
        else if (claim.tool.startsWith("take_photo")) sink.push(" Секунду — включаю камеру. ");
        continue;
      }
      if (!claim && nudged && !r.calls.length && !called.has("make_app")) {
        // попросили сделать по-настоящему — а она снова только сказала «готово»: честно, а не пустое «готово» (идея №42)
        const again = claimedAction(r.text || "", called, text);
        if (again && again.tool === "make_app") { plog("warn", "✋ make_app так и не вызван после просьбы — честно говорим"); sink.own(" Но программа так и не собралась — скажите «попробуй ещё раз»."); }
        // №1294 (03.12, владелец): «столовой покушал на 8 руб 19 коп» — «Записала: 8.19 BYN», а money_add не было и после
        // просьбы; повтор «Записала» скрыт как уже сказанное — и человек верил, что трата есть. Честно: не записалась
        else if (again && again.honest && !(moneyDo && again.tool === "money_add")) { plog("warn", "✋ " + again.tool + ": not called after the nudge"); sink.own(window.t(again.honest)); }
        else if (again && again.tool === "money_add" && !moneyDo) { plog("warn", "✋ money_add: not called after the nudge"); sink.own(window.t("ask.money_unsaved")); }   // moneyDo — ниже: программа запишет сама или скажет честно
      }
      const fix = !r.calls.length && !numChecked ? numberMismatch(r.text || "", doneCalls) : "";
      if (fix) { numChecked = true; msgs.push(aMsg(r.text), progMsg(fix)); sink.push(" "); continue; }   // «на 79 минут», а поставлено 59
      const rfix = !aboutMe && !r.calls.length && !remindAsked && round < maxRounds - 1 ? remindClaim(r.text || "", called) : "";
      if (rfix) { remindAsked = true; plog("info", "✋ пообещала напомнить без напоминания — прошу поставить"); msgs.push(aMsg(r.text), progMsg(rfix)); sink.push(" "); continue; }
      const sfix = !aboutMe && !r.calls.length && !nudged && round < maxRounds - 1 ? (remindMissing(text, called) || (!called.size ? savedClaim(text, r.text || "") : "")) : "";
      if (sfix) { nudged = true; msgs.push(aMsg(r.text), progMsg(sfix)); sink.push(" "); continue; }   // «Готово», а ничего не сделано (№66)
      const dfix = !r.calls.length && !drew && round < maxRounds - 1 ? diagramMissing(text, sink.text() + (r.text || ""), called) : "";
      if (dfix) { drew = true; msgs.push(aMsg(r.text), progMsg(dfix)); sink.push(" "); continue; }   // «нарисуй схему» — словами
      if (!r.calls.length && round === 0 && REFUSAL_RX.test(r.text || "") && String(r.text).length < 1200) {
        // «у меня нет доступа к интернету», а поиск есть — один раз просим поискать (как в задачах на компьютере).
        // Раньше проверок ниже: «у меня нет…» FEATURE_DENY принимал за «такой функции нет» и просил app_help, а до поиска
        // дело уже не доходило (android_conv_test, 04.11: «Сколько сейчас стоит биткоин?» — «ПРОВЕРКА: вопрос про приложение»)
        msgs.push(aMsg(r.text), progMsg(REFUSAL_NUDGE));
        sink.push(" Секунду — посмотрю в интернете. ");
        continue;
      }
      // экзамен 0.9.18: «на столько же минут» — другое число; погода числами без weather; «покажи, как выглядит» — без картинок;
      // «в Dewiar такого нет» без руководства; «через сколько дней» — без числа; поручение — «Я проверю.» (один раз за ход)
      const xfix = !opts.hidden && !r.calls.length && !xAsked && round < maxRounds - 1 ? (sameMinutesFix(text, doneCalls) || inventedFacts(text, sink.text() + (r.text || ""), called) || lawUnsourced(text, sink.text() + (r.text || ""), called)
        || imagesMissing(text, r.text || "", called) || appHelpMissing(text, r.text || "", called) || daysMissing(text, sink.text() + (r.text || ""), called)
        || (!nudged && !aboutMe ? orderUndone(text, r.text || "", called) : "")) : "";
      if (xfix) { xAsked = true; msgs.push(aMsg(r.text), progMsg(xfix)); sink.push(" "); continue; }
      if (!r.calls.length) break;
      leanKeep = r.calls.every(c => TALK_LEAN_KEEP.has(c.name));   // только «запомнить» и «коллега» — беседа продолжается налегке
      msgs.push({ role: "assistant", content: (r.fromNet ? NET_WRAP : "") + (r.text || ""), tool_calls: r.calls.map(c => ({ id: c.id, type: "function", function: { name: c.name, arguments: JSON.stringify(safeJSON(c.args)) } })) });   // ровный JSON: оборванные аргументы сервер отклонял (400)
      const shots = [];
      if (r.calls.some(c => HANDS_SET.has(c.name)) && !cut) maxRounds = 30;   // круги уже сокращены (тот же отказ по кругу) — не продлеваем
      const once = new Set();                       // один и тот же вызов несколько раз в одном ответе — делаем один раз
      const roundSays = [];
      for (const c0 of r.calls) {                   // (экзамен 0.6.40: remember «бюджет 70/65/50» девять раз подряд)
        // шаг 4 (1.0.50): «Дела», «Заметки», «Деньги» — исполняет узкое; все проверки ниже — по нему, история — по вызову модели
        const lw = bigLower(c0.name, safeJSON(c0.args)), c = lw ? Object.assign({}, c0, { name: lw.name, args: JSON.stringify(lw.args) }) : c0;
        called.add(c0.name); called.add(c.name);
        let res;
        const key = c.name + " " + JSON.stringify(safeJSON(c.args));
        if (once.has(key)) { msgs.push({ role: "tool", tool_call_id: c.id, name: c0.name, content: "(то же самое уже сделано этим ответом — не повторяй)" }); continue; }
        once.add(key);
        ranTools = true;
        ctl.acting = true;
        if (!cueArmed && !opts.hidden) cueArmed = actCueArm(c.name, ctl, sink, t0);
        if (c.name === "more_tools") res = "Действия подключены — следующим шагом вызови нужное и только потом говори о сделанном.";
        else if (outsideCheck(c.name, safeJSON(c.args), text, seenOut, outRead)) {
          res = outsideCheck(c.name, safeJSON(c.args), text, seenOut, outRead); plog("info", `🛡 ${c.name}: outside_guard`);
        } else if (c.name === "money_add" && !moneyGrounded(safeJSON(c.args).amount, text, msgs, turnDocs())) {
          // 1.1.65 (№1401): сумму называет человек (эта просьба, прошлый обмен за 10 минут) или чек на фото этого хода; модель
          // не записывает трату по памяти о старом разговоре («13,71 за столовую» через 7 часов) — как tools_money на компьютере
          res = `Ошибка: не записано — суммы ${safeJSON(c.args).amount} нет в словах человека, трату по памяти о прошлом не записываю. Не говори «записала». Спроси человека, какую сумму и за что записать; если речь о чеке на фото — попроси прислать его снова.`;
          plog("warn", "💸 money_add: суммы нет в словах человека — не записано"); called.add("money_refused");
        } else if (!lw && BIG_REPLACES[c0.name] && bigOn()) res = bigBadOp(c0.name, safeJSON(c0.args));
        else if (blocked.has(c.name)) {               // убранное после трёх отказов, а модель зовёт его всё равно — не исполняем, круги короче
          res = "Не вызвано: это действие в этом ответе уже трижды отказано. Ответь человеку словами."; maxRounds = Math.min(maxRounds, round + 2); cut = true;
        }
        else try { res = await runTool(c.name, safeJSON(c.args)); } catch (e) { res = "Ошибка: " + e.message; }
        roundSays.push(toolSay());                  // итог для человека от самого действия (или пусто — скажет модель)
        plog("info", `🔧 ${c.name} → ${clip(String((res && res.text) || res || "").split("\n")[0], 90)}`);   // что сделано — видно в отчёте (№56)
        { const rs_ = String((res && res.text) || res || "");
          if (REFUSE_RX.test(rs_)) {
            refused[c.name] = (refused[c.name] || 0) + 1;
            if (refused[c.name] >= 2 && typeof res === "string") res = rs_ + ` (Это уже ${refused[c.name]}-й такой отказ в этом ответе — больше не вызывай ${c0.name}: скажи человеку прямо, что не сделано и почему, или спроси, что именно сделать. Не обещай «делаю».)`;
            if (refused[c.name] >= 3) {                // крупное целиком не убираем: в нём и другие дела — тогда круги короче
              if (c === c0) blocked.add(c.name); else { maxRounds = Math.min(maxRounds, round + 2); cut = true; }
              plog("warn", `✋ ${c.name}: третий отказ подряд — дальше без этого действия`);
            }
          } }
        if (c.name === "calendar_add" && /^Записано/.test(String(res))) called.add("calendar_write");   // правда записано, а не только спросили
        if (c.name === "call_persona" && res && res.switchTo) { switchTo = res.switchTo; res = res.text; }
        if (res && res.image) { shots.push(res.image); res = res.text; }
        if (/^Ошибка/.test(String(res))) toolErr = toolErr || String(res).replace(/^Ошибка:\s*/, "");
        else toolOk = true;
        if (r.finish === "length" && /^Ошибка/.test(String(res)))   // ответ оборвался по лимиту — вызов пришёл не целиком
          res = String(res) + " (Твой ответ оборвался по лимиту длины, и вызов пришёл не целиком. Сделай короче: меньше текста и "
            + "комментариев, компактный код — и вызови снова.)";
        seenOut = (seenOut + "\n" + String(res)).slice(-60000);
        if (OUT_READ.has(c.name) && !/^Ошибка/.test(String(res))) { outRead = true; res = OUT_NOTE + String(res); }
        // текст программы — именами крупных (как _prog на компьютере); содержимое заметок, файлов, страниц — как есть
        msgs.push({ role: "tool", tool_call_id: c.id, name: c0.name, content: (BIG_CONTENT.has(c.name) ? String(res) : bigView(String(res))).slice(0, 8000) });
        doneCalls.push(Object.assign({ name: c.name, args: safeJSON(c.args), result: String(res).replace(OUT_NOTE, "").slice(0, 300) }, lw ? { as: c0.name } : {}));
      }
      // итог говорит программа (1.1.53): каждое действие круга дало фразу, ошибок нет, а в просьбе нет вопроса и «и расскажи…» —
      // второй круг модели не нужен (и «Записала… Готово, записала…» дважды больше нет)
      if (!opts.hidden && roundSays.length === r.calls.length && roundSays.every(Boolean) && !toolErr && !PROG_SAY_SKIP_RX.test(text)) {
        sink.own(" " + [...new Set(roundSays)].join(" "));
        plog("info", "⚡ итог сказала программа, без второго круга модели: " + clip(roundSays.join(" "), 100));
        break;
      }
      if (shots.length) {                            // снимок с камеры — модели картинкой (сама модель со зрением, если есть)
        msgs.push({ role: "user", content: [{ type: "text", text: "Снимок с камеры телефона:" }, ...shots.map(u => ({ type: "image_url", image_url: { url: u } }))] });
        modelOnce = await visionModel();
      }
      if (!sink.text()) showBot("", "wait");
    }
    // действия были, а слов нет — один круг без инструментов: «скажи словами, что получилось» (иначе человек не знает итога)
    if (!sink.text().trim() && called.size && !spoke && turnAbort === ctl && !lastDone) {
      spoke = true;
      msgs.push({ role: "user", content: "Скажи пользователю одной-двумя фразами, что получилось по результатам действий выше (или что не получилось и почему). Без вызовов функций." });
      try { const r = await round1(null); final += r.text; } catch (e) { if (turnAbort !== ctl) return; }
    }
    if (remindAsked && !called.has("set_reminder") && turnAbort === ctl && !/\?\s*$/.test(sink.text())) {   // и после просьбы нет — честно, а не тишина утром
      plog("warn", "обещала напомнить, но напоминание так и не поставлено — сказала об этом");
      sink.own(" " + REMIND_NOT_SET);
    }
    // №439 (31.10): прислал скриншот, а своя модель (сторонний сервис) картинок не видит — «нет доступа к файлам
    // картинок». Говорим, что сделать: выбрать в «Мозге» модель со зрением (облако Dewiar видит картинки)
    if (pics.length && !S.llm.cloud && turnAbort === ctl && PIC_BLIND_RX.test(sink.text() || final)) {
      plog("warn", `📎 модель «${S.llm.model || S.llm.name}» не видит картинки — подсказала, как быть`);
      sink.own(" " + gfix(`Похоже, модель «${S.llm.model || S.llm.name || "ваша"}» не видит картинки. В «Мозге» выберите модель со зрением — например, облако Dewiar («Подключить мозг Dewiar»), — и я прочитаю скриншот.`));
    }
    if (!opts.hidden && turnAbort === ctl && !tgTurn) {
      // владелец 05.12: «Запомни: я живу на …» — ход кончился без единой записи. Просили запомнить — кладёт программа
      // 1.1.85: правило человека («всегда считай в долларах», «говори короче») — в память пишет программа (как core/memrules)
      try { const rl = window.DewiarMemRules && DewiarMemRules.ruleOf(text);
        if (rl && ruleAdd(rl)) { called.add("remember"); doneCalls.push({ name: "remember", args: { fact: rl }, result: "ok" }); plog("info", "💬 правило человека — записала сама"); } } catch (e) { }
      const mf = rememberAsked(text, called);
      if (mf) {
        memAdd(mf); called.add("remember");
        plog("warn", "🧠 asked to remember, the model did not save — saved by the app");
        if (SANDBOX) SANDBOX.dev.push({ name: "remember", args: mf, argsObj: { fact: mf }, t: Date.now() });
        const shown = mf.slice(FACT_LEAD.length).replace(/\.$/, "");
        sink.own(" " + window.t("mem.saved", { f: shown.length > 160 ? shown.slice(0, 157) + "…" : shown }));
        doneCalls.push({ name: "remember", args: { fact: mf }, result: "ok" });
      }
      // трату так и не записали, хотя просили (№1374: «отлично, добавь в мои расходы» после чека — модель дважды «Записала», а
      // money_add не было): сумма названа в её же словах — записывает программа; не названа — честно, что не записалось
      if (moneyDo && !called.has("money_add") && !called.has("money_fix") && turnAbort === ctl) {
        const claimTxt = (heldClaims.join(" ") || (lgSaysDone(sink.text()) ? sink.text() : "")).toLowerCase().replace(/ё/g, "е");
        const M = window.DewiarMoney, amt = claimTxt && M ? M.amountOf(claimTxt) : 0;
        if (amt > 0 && amt < 5e7 && moneyGrounded(amt, text, msgs, turnDocs())) {
          // что — из пометки в кавычках («с пометкой «Евроопт»»), иначе — слова её фразы без «записала / трату / руб»
          const q = /[«"]([^»"]{2,40})[»"]/g, marks = []; for (let mm; (mm = q.exec(claimTxt));) marks.push(mm[1]);
          const note = (marks.filter(x => !/^(?:продукты|кафе|транспорт|другое)/.test(x)).pop()
            || M.cleanNote(claimTxt.replace(/(?:^|[^а-яё])(?:записал|добавил|внесл|занесл|готово|трат|расход|пометк)[а-яё]*/g, " "))).slice(0, 60);
          const res = await runTool("money_add", { kind: "expense", amount: amt, category: M.category(claimTxt + " " + text, "expense"), note });
          const say = toolSay();
          if (/^Записано/.test(String(res)) && say) { called.add("money_add"); doneCalls.push({ name: "money_add", args: { amount: amt }, result: String(res) }); sink.own(" " + say);
            plog("warn", "💸 модель сказала «записала», не записав, — записала программа: " + clip(say, 80)); }
        } else if (heldClaims.length || lgSaysDone(sink.text())) { sink.own(window.t("ask.money_unsaved")); called.add("money_unsaved"); plog("warn", "✋ трата не записана, суммы нет — сказали честно"); }
      }
      // 1.1.65 (№1401): трату не из слов человека программа не записала — «записала» в ответе заведомо неправда; поправляемся
      // сразу, без проверки моделью (её обходит вопрос «а почему…?»)
      if (called.has("money_refused") && !doneCalls.some(c => c.name === "money_add" && /^Записано/.test(String(c.result || "")))
          && /(?:^|[^а-яё])(?:записал|внесл|добавил|занесл)[а-яё]*/i.test(sink.text())) {
        sink.own(" " + gfix("Поправлюсь: трату я не записал — такой суммы вы сейчас не называли. Какую сумму и за что записать?"));
        called.add("money_unsaved"); mqWait = Date.now();
      }
      // стенд 10.12 (money_no_dup1401): та же трата уже записана — программа второй раз не писала, а ответ «Сейчас записала» — неправда
      { const tw_ = doneCalls.find(c => c.name === "money_add" && /^Не записано повторно/.test(String(c.result || "")));
        if (tw_ && !doneCalls.some(c => c.name === "money_add" && /^Записано/.test(String(c.result || "")))
            && /(?:^|[^а-яё])(?:записал|внесл|добавил|занесл)[а-яё]*/i.test(sink.text()) && !/уже\s+(?:был[аи]?\s+)?(?:записан|внесен|внесён|есть)/i.test(sink.text())) {
          const hm_ = /в (\d{1,2}:\d{2})/.exec(String(tw_.result || ""));
          sink.own(" " + gfix("Поправлюсь: второй раз я её не записал — эта трата уже записана" + (hm_ ? " в " + hm_[1] : "") + "."));
          called.add("money_unsaved");
        } }
      // «Каркас хода» (24-ledger.js): ответ не утверждает сделанного, которого нет в журнале хода — иначе правда «Поправлюсь: …»
      const acts_ = lgActs(doneCalls);
      if (lgOn() && !toldTruth && turnAbort === ctl) {
        const bad_ = await lgCheck(text, sink.text(), acts_, (sys, user) =>
          llmStream([{ role: "system", content: sys }, { role: "user", content: user }], null, null, ctl.signal, { think: false, max: 400 }).then(r => r.text || ""));
        if (bad_.length && turnAbort === ctl && !called.has("money_unsaved")) {
          plog("warn", "✋ ledger: " + clip(bad_.join("; "), 160));
          sink.own(" " + lgHonest(bad_, acts_, sink.text()));
        }
      }
      lgRemember(text, acts_);
    }
    sink.flush();
    // модель сделала дело и ничего не сказала: говорим, что сделано (а не «Готово») — и пишем это в историю. Пустой ответ из
    // истории выпадает, следующий вопрос склеивался с прошлой просьбой («сделай калькулятор»), и модель отвечала только «Готово».
    // «Сделала» — только если хоть одно действие правда удалось; все с ошибкой — честно, что не вышло
    let quiet = "";
    // фоновую задачу только передали, а модель уже «Готово! Вот презентация» — результата нет (отзыв 13.10: «говорит
    // "Сделала!", а результат через 20–60 минут или не появляется») — поправляемся вслух и в тексте
    if (called.has("start_task") && sink.text().trim() && earlyDone(sink.text())) {
      const fix = "Поправлюсь: задача только началась — результат появится позже, я пришлю уведомление, когда всё будет готово.";
      sink.own(" " + fix); sink.flush();
      plog("warn", "⚠ «готово» сразу после передачи задачи — поправились");
    }
    if (!sink.text().trim() && called.has("start_task") && toolOk) {
      quiet = gfix("Задача передана — пришлю уведомление, когда будет готово. Ход — в «Мой день» → «Сделанное»."); showBot(quiet); say(quiet); }
    if (!sink.text().trim() && !quiet) {
      quiet = lastDone || (toolOk ? (persona().gender === "female" ? "Сделала, что просили." : "Сделал, что просили.")
        : toolErr ? `Не получилось: ${toolErr.slice(0, 160)}`
        : "Не получилось ответить — переспросите, пожалуйста, иначе.");
      quiet = gfix(quiet); showBot(quiet); say(quiet);
    }
    plog("info", `💬 ответ ${((sink.text() || final).trim() || quiet).length} симв.${quiet ? " (сам: " + clip(quiet) + ")" : ""} за ${((Date.now() - t0) / 1000).toFixed(1)} с`);
    if (!opts.hidden) history.push({ role: "user", content: text + (att.length ? ` [приложено: ${att.map(a => a.kind === "image" ? "фото" : "файл «" + a.name + "»").join(", ")}]` : ""), t: Date.now() });
    history.push(Object.assign({ role: "assistant", content: (sink.text() || final).trim() || quiet, who: persona().id, t: Date.now() },
      ranTools ? { acts: [...called].filter(n => !TALK_LEAN_KEEP.has(n) && n !== "more_tools").slice(0, 8) } : {},
      photoTurn ? { note: "[снимок с камеры показан на экране; показать снова — show_photo, новый — take_photo]" } : {}, netTurn ? { net: true } : {},
      turnMedia && turnMedia.length ? { img: turnMedia.map(x => ({ src: x.src, full: x.own ? x.src : x.full, page: x.page, title: x.title, author: x.author, license: x.license })) } : {})); saveH(); convAfter();
    if (careTry) { try { const r = DewiarCare.after(careSt(), sink.text() || final, new Date()); prefSet("careLive", JSON.stringify(r.st)); plog("info", "💛 care: asked=" + r.hit); } catch (x) { } }
    if (!opts.hidden) careSoon(9e4);
    if (!opts.hidden) { dayTurn(text, (sink.text() || final).trim() || quiet); try { dayLogAdd(text, (sink.text() || final).trim() || quiet); } catch (x) { } }
    if (turnAbort === ctl) frameAnswer(sink.text() || final);
    if (turnAbort === ctl && !opts.hidden) { holoQ = text; holoAfter(text, (sink.text() || final).trim()); }   // «Лира показывает»
    netRecovered(); fsMark("answer"); hCount("turns"); hCount("net_ok"); pauseOk(); setTimeout(() => { try { noticeOffer(); } catch (e) { } }, 4000);
    if (isRefused(sink.text() || final)) hCount("refused");
    if (S.llm.cloud) setTimeout(() => cloudBalance(false).catch(() => {}), 1500);
  } catch (e) {
    if (turnAbort !== ctl) return;
    // своя модель (домашний сервер) не отвечает, а вход аккаунтом dewiar.pro есть — думают модели Dewiar, без настроек
    if (!e.human && !S.llm.cloud && loggedIn() && !opts.fallback && !sink.text().trim()) {
      let moved = false;
      try {
        const was = S.llm.name || S.llm.model || "ваша модель";
        await cloudConnect(S.account.token, (S.accCloud && S.accCloud.base) || siteUrl((S.account.services || {}).cloud || "dwrapp/cloud.php"), { account: true });
        moved = true;
        toast(`«${was}» не отвечает — думают модели Dewiar по аккаунту`, 4500);
      } catch (x) { console.log("облако по аккаунту: " + x.message); }
      if (moved) { busy = false; turnAbort = null; return ask(text, Object.assign({}, opts, { fallback: true })); }
    }
    if (capModel && !ranTools && !sink.text().trim()) {   // мысль не теряется: модель не ответила — в «Идеи»
      plog("warn", "💡 brain did not answer, saved as an idea: " + clip(e.message, 100));
      const m = trL(gfix(ideaNote(text, []))); showBot(m); say(m);
      history.push({ role: "user", content: text, t: Date.now() }, { role: "assistant", content: m, who: persona().id, t: Date.now() }); saveH();
      return;
    }
    fsMark("fail");
    if (e.net) netIncident(e);                          // повторы — уже в round1 (по кругу, без повторных действий)
    else { hCount("net_fail"); hWhy(e.message); }       // не сеть, а отказ (ключ, заряд, тариф, «много людей») — тоже не ответил
    if (e.topup) {                                      // 0.82.1: талеры кончились — коротко, кнопка «Пополнить», ссылку вслух не читаем
      plog("warn", "облако: " + clip(e.message, 200));
      showBot(gfix(String(e.say).split(". ")[0].replace(/\.?$/, ".")), "err"); showCard(payCardHtml(null, true)); payCardWire(); say(PLAY ? "Талеры закончились. " + payTip() + "." : e.say);
      cloudBalance(true).catch(() => {});
    }
    else if (e.human) { plog("warn", "облако: " + e.message); showBot(e.message, "err"); say(e.message); }       // облако Dewiar объясняет само: «много людей…»
    else if (!D.mock && SELF_HOST_RX.test(llmBase() + "/")) { const m = "Не получилось связаться с мозгом: " + SELF_HOST_TEXT; console.warn(m); showBot(m, "err"); say("Не получилось связаться с мозгом: адрес модели указывает на сам телефон. Как поправить — на экране."); }
    else if (e.net && !ranTools && !opts.hidden && !sink.text().trim() && Date.now() - (opts.netFirst || Date.now()) < NET_RETRY_MS) {
      // №289 (идея, 17.11) и «Голос»: 112 вопросов за неделю на телефоне — «нет связи». Вопрос не теряется: связь вернулась —
      // уходит сам (ничего ещё не сделано — повтор безопасен; за 10 минут — дальше уже не к месту)
      netRetryArm(text, Object.assign({}, opts, { netFirst: opts.netFirst || Date.now() }));
      const m = "Нет связи с мозгом ({1}). Вопрос отправится сам, как только связь вернётся.".replace("{1}", e.message); console.warn(m); showBot(m, "err"); say("Нет связи. Вопрос отправится сам, как только связь вернётся.");
    }
    else { const m = "Не получилось связаться с мозгом: " + e.message + netHint(); console.warn(m); showBot(m, "err"); say("Не получилось связаться с мозгом."); }
  } finally {
    // модель хода (зрение, недорогая) — только на этот ход; перебитый ход не трогает модель нового (ревью 1.1.65)
    if (turnAbort === ctl) { modelOnce = ""; busy = false; turnAbort = null; }
  }
  if (switchTo) afterSpeak = () => { markHandoff(switchTo); S.persona = switchTo; saveS(); applyPersona(); ask("(Тебя позвали в разговор. Откликнись одной-двумя фразами от себя и продолжи то, о чём просил пользователь.)", { hidden: true, heard: opts.heard }); };
  // №1340: микрофон сам — только если спросили голосом и голос не выключен; написал в чат — пишет и дальше, чужая речь рядом в чат не попадёт
  else if (!tgTurn && opts.heard && !S.textMode && (S.follow === "always" || (S.follow === "ask" && /\?\s*$/.test(sink.text()))) && (D.recognizer() || (S.stt.engine === "server" && S.stt.url)))
    afterSpeak = () => listen();
  if (sayLeft === 0 && state !== "listening") finishTurn();
}
/* «Патрика», «Патрику», «Лиру» → персонаж (имя или прозвище с падежным окончанием). exact — только имя как есть. */
function findPersona(word, exact) {
  const want = String(word || "").toLowerCase().replace(/ё/g, "е").replace(/[^а-яa-z\s-]/g, "").trim();
  if (!want) return null;
  const names = (x) => [x.name, ...(x.aliases || [])].map(n => String(n).toLowerCase().replace(/ё/g, "е"));
  const hit = PERSONAS.find(x => names(x).includes(want));
  if (hit || exact) return hit || null;
  const stem = (w) => w.length > 3 ? w.slice(0, w.length - 1) : w;
  const w0 = want.split(/\s+/)[0];
  // короткие имена на гласную («Эва») склоняются целиком: «Эву», «Эвой», «Эве» — основа без последней буквы и окончание
  const short = (n) => n.length === 3 && /[аяео]$/.test(n) && new RegExp("^" + n.slice(0, 2) + "(?:а|у|ы|е|и|ой|ою|ей|я|ю)$").test(w0);
  return PERSONAS.find(x => names(x).some(n => short(n) || (w0.startsWith(stem(n)) && w0.length - n.length <= 2))) || null;
}
/* Слово передали явно («позови Патрика», call_persona): последний ответ помечаем handoff — новому персонажу разговор
   придёт справкой (chatHistory). Просто выбрали другого персонажа — пометки нет: у каждого свой разговор (как на
   компьютере с 0.39.6; письмо пользователя 23.10: «при переключении они продолжали чужую тему»). */
function markHandoff(to) {
  for (let i = history.length - 1; i >= 0; i--) if (history[i] && history[i].role === "assistant") { history[i].handoff = to; saveH(); return; }
}
function switchPersona(id, question) {             // «позови Патрика» — без модели: переключаемся, и новый персонаж отвечает сам
  markHandoff(id);
  S.persona = id; saveS(); applyPersona();
  ask(question || "(Тебя позвали в разговор. Откликнись одной-двумя фразами от себя и спроси, чем помочь.)", { hidden: !question });
}
function answerLocal(r) {
  memSaid(r.say);
  showBot(r.card && r.show ? trL(gfix(r.show)) : r.say); if (r.card) showCard(r.card);      // show — коротко: день, час и дело уже в карточке
  if (r.silent) { setState("idle"); return; }
  say(r.say);
  if (sayLeft === 0) setState("idle");
}
function interrupt(quiet) {
  if (turnAbort) { turnAbort.abort(); turnAbort = null; }
  busy = false; afterSpeak = null; stopVoice();
  if (!quiet) setState("idle");
}

