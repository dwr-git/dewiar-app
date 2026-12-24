//@ Телефон и веб-версия, часть 24: «Каркас хода» — ответ не утверждает сделанного, которого нет в журнале хода.
//@ Собирается в android/assets/www/app.js (tools/app_join.py) — порядок частей = порядок исполнения; шапка «//@» в app.js не попадает.
/* ---------- «Каркас хода» на телефоне (план «Качество», шаг 3; как core/ledger.py на компьютере, 06.12).
   Телефон — половина людей, а «сказала, что сделала, — а не сделала» ловили только разрозненные проверки (claimedAction,
   remindClaim, savedClaim…): «трата не записана» (№1332), «отменила» без отмены. Журнал хода — вызовы этого ответа с
   результатами (doneCalls). Ворота в конце хода: ответ говорит о сделанном (грубый отбор LG_MAYBE) — и каждое «сделала»
   подкреплено удавшимся действием того же рода (LG_FAMILY) — тогда правда видна и так; иначе решает модель коротким
   вопросом с журналом перед глазами. Расхождение — «Поправлюсь: …» правдой. Как и на компьютере (llm.ledger "auto") —
   только у облака Dewiar: там проверка быстрая и ничего не стоит человеку; S.ledger = false — выключить. */
const LG_CYR = "\\u0430-\\u044f\\u0451";   // [а-яё] без кириллицы в строке (взгляд назад собирается строкой — LBRX)
const LG_MAYBE = LBRX("(?<![" + LG_CYR + "a-z])" + /(?:готов[аоы]?|сделал[а-яё]*|отменил[а-яё]*|отмен[её]н[а-яё]*|перенес[а-яё]*|перенёс[а-яё]*|запомнил[а-яё]*|напомнил[а-яё]*|заказал[а-яё]*|забронировал[а-яё]*|скачал[а-яё]*|распечатал[а-яё]*|убрал[а-яё]*|погасил[а-яё]*|выключил[а-яё]*|закрыл[а-яё]*|переименовал[а-яё]*|передвинул[а-яё]*|сдвинул[а-яё]*|поменял[а-яё]*|изменил[а-яё]*|переставил[а-яё]*|выполнил[а-яё]*|включил[а-яё]*|запустил[а-яё]*|отправил[а-яё]*|написал[а-яё]*|записал[а-яё]*|внесл[а-яё]*|занесл[а-яё]*|передал[а-яё]*|переслал[а-яё]*|нашл[аи]?(?![а-яё])|сохранил[а-яё]*|поставил[а-яё]*|добавил[а-яё]*|удалил[а-яё]*|открыл[а-яё]*|позвонил[а-яё]*|создал[а-яё]*|напомню|включаю|отправляю|запускаю|открываю|звоню|ставлю|done|sent|added|saved|opened|created|deleted|started|turned on|playing|cancell?ed|moved|i(?:'ve| have) (?:set|sent|added|saved|opened|created|cancell?ed|moved))(?![а-яёa-z])/.source, "gi");   // «взгляд назад» — через LBRX (старый Safari)
const LG_DO_ASK = LBRX("(?<![" + LG_CYR + "a-z])" + /(?:постав|включ|выключ|отправ|напиш|запиш|сохран|откр|удал|добав|созда|позвон|напомн|сдела|запуст|убер|помен|измен|отмет|отмен|перенес|закаж|переда|скажи|пришл|скин|купи|заплат|оплат|забронир|переведи|play|send|set|open|turn|call|remind|save|add|delete|create|start)[а-яёa-z]*(?![а-яёa-z])/.source, "i");   // «взгляд назад» — через LBRX (старый Safari)
const LG_QUESTION = /^\s*(?:а\s+|и\s+|так\s+|слушай,?\s+)?(?:что|где|как|какие|какой|какая|какое|почему|зачем|сколько|когда|кто|чем|откуда|можно ли|правда ли|ты\s+(?:умеешь|можешь|знаешь|помнишь)|what|where|how|why|which|who|when)(?![а-яёa-z])/i;
const LG_READ_ASK = /^\s*(?:[а-яё]+[,!]\s+)?(?:а\s+|и\s+)?(?:покаж|найд|прочита|прочти|расскаж|перескаж|посмотр|глян|выведи|перечисл|напомни,?\s+(?:что|какие|о чём|о чем)|show|find|read|list|tell)[а-яёa-z]*(?![а-яёa-z])/i;
const LG_DONE = LBRX("(?<![" + LG_CYR + "])" + /(?:сохранил|записал|поставил|отправил|создал|добавил|удалил|перенесл|перенёсл|перенес|перенёс|передвинул|сдвинул|поменял|изменил|переставил|включил|выключил|запустил|отметил|отменил|переименовал|скачал|загрузил|настроил|завел|завёл)(?:а|и)?(?![а-яё])/.source, "gi");   // «взгляд назад» — через LBRX (старый Safari)
const LG_NOT_ME = /(?:^|\s)(?:ты|вы|он|она|они|кто-то|человек)\s+(?:уже\s+|сам[аи]?\s+|тогда\s+)?$/i;
// 1.1.86: «Не перенесла: такого нет», «Ничего нового не записала» — не «сделала» (как _NEG_BEFORE в core/ledger.py)
const LG_NEG_BEFORE = /(?:^|[^а-яё])(?:не|ни|ничего\s+не|никак\s+не|пока\s+не|ещё\s+не|еще\s+не)\s+$/i;
const LG_HINT = /[;,]?\s*(?:Подтверди[^.]*|Скажи (?:это|так)[^.]*|можно так и сказать|так и скажи)[.;]?/gi;
// «сделала» какого рода — каким действием телефона подкрепляется (имена — инструменты телефона, 10–12-*.js; «руки» —
// phone_type / phone_tap: «написала маме в Telegram» руками в приложении — тоже отправлено)
const LG_FAMILY = [
  [/^(?:записал|запомнил|сохранил|занесл|внесл|зафиксировал|сохранено|записано)/, ["remember", "save_note", "money_add", "money_fix", "set_reminder", "calendar_add", "done_report", "mark_done"]],
  [/^(?:постав|напомню|ставлю|назначил|перенес|перенёс|передвинул|сдвинул|переставил)/, ["set_reminder", "calendar_add", "start_task", "change_reminder"]],
  [/^(?:поменял|изменил)/, ["set_reminder", "change_reminder", "money_fix", "save_note", "remember"]],
  [/^отметил/, ["mark_done", "done_report"]],
  [/^(?:отправил|отправляю|написал|переслал|передал|предложил)/, ["send_message", "send_sms", "close_send", "suggest_idea", "start_task", "answer_task", "print_file", "phone_type", "phone_tap"]],
  [/^(?:включил|включаю|запустил|запускаю)/, ["play_radio", "radio_control", "media_control", "open_app", "open_url", "smart_home", "flashlight", "start_task", "set_volume"]],
  [/^(?:открыл|открываю)/, ["open_app", "open_url", "open_made", "phone_nav", "phone_settings", "show_photo", "phone_tap"]],
  [/^(?:удалил|убрал|отмен)/, ["cancel_reminder", "remove_task", "money_fix"]],
  [/^добавил/, ["money_add", "remember", "save_note", "set_reminder", "calendar_add", "suggest_idea"]],
  [/^создал/, ["save_note", "make_app", "start_task", "calendar_add"]],
  [/^(?:позвонил|звоню|набрал)/, ["call", "close_call"]],
];
// текст проверки — ключом ledger.prompt (data/i18n): на языке программы, как и ответ
/* 1.1.53: просьба записать трату (moneyDo в 09-brain-ask.js) — и сама запись, и «купил/потратил/заплатил»; итог говорит
   программа — если в просьбе нет вопроса и «и расскажи / найди / покажи…» (на это отвечает модель) */
const MONEY_DO_RX = /(?:^|[^а-яё])(?:запиш|добав|внес|занес)[а-яё]*\s+(?:[^.?!]*\s)?(?:расход|трат)|(?:^|[^а-яё])(?:купил|потратил|заплатил|оплатил|покушал|пообедал)[а-яё]*(?![а-яё])/i;
const PROG_SAY_SKIP_RX = /\?|(?:^|[^а-яё])(?:и\s+расскажи|и\s+скажи|и\s+найди|и\s+покажи|и\s+открой|и\s+узнай|и\s+посмотри|и\s+проверь|и\s+объясни|расскажи|объясни|почему|зачем|сколько)(?![а-яё])/i;
// фразы текста: конец — . ! ? … перед заглавной (или «) и в конце текста, перевод строки; «21,00 руб., «Продукты»» — одна фраза
function lgSentences(text) {
  const t = String(text || ""), out = []; let from = 0;
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (c === "\n" || (/[.!?…]/.test(c) && (i + 1 >= t.length || (/\s/.test(t[i + 1]) && /^\s+[А-ЯЁA-Z«"(]/.test(t.slice(i + 1, i + 6)))))) {
      let j = i + 1; while (j < t.length && /\s/.test(t[j])) j++;
      out.push(t.slice(from, j)); from = j; i = j - 1;
    }
  }
  if (from < t.length) out.push(t.slice(from));
  return out;
}
const LG_KEEP_MS = 15 * 60000;                       // «Раньше в разговоре» — сделанное за последние 15 минут (как xray.earlier)
let lgTurns = [];

// llm.ledger=false — и со стенда (exam.js берёт только llm.…). С 1.1.68 (стенд 10.12 ×5, как core/ledger.on) — и у модели по
// ключу; своя модель в своей сети — пока нет (ещё один запрос к медленной модели, на стенде не мерили)
const LG_LOCAL = /^(?:localhost|127\.|0\.0\.0\.0|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.|\[?::1)|\.local$|\.lan$/;
function lgOn() {
  if (S.ledger === false || S.llm.ledger === false) return false;
  if (S.llm.cloud) return true;
  const host = (/^\w+:\/\/\[?([^/:?#\]]+)/.exec(String(S.llm.base_url || "")) || [])[1] || "";
  return !!host && !LG_LOCAL.test(host);
}
function lgActs(doneCalls) {                         // вызовы хода -> журнал: имя, получилось ли, чем кончилось
  return (doneCalls || []).filter(c => c.name !== "more_tools")
    .map(c => { const r = String(c.result || ""), noop = /^(?:Не (?:записано|отправлено) повторно|Такое напоминание уже стоит|Такая заметка уже есть)/.test(r);   // «уже записана» — сейчас ничего не сделано (как op exists на компьютере)
      return { name: c.name, ok: !noop && !/^(?:Ошибка|Error)/i.test(r), noop, result: r }; });
}
function lgInfoAsk(ask) {                            // вопрос о сведениях или «покажи / найди» без просьбы сделать
  const a = String(ask || "").trim();
  return !!a && !LG_DO_ASK.test(a) && (a.endsWith("?") || LG_QUESTION.test(a) || LG_READ_ASK.test(a));
}
function lgNotMe(a, at) { return LG_NOT_ME.test(a.slice(Math.max(0, at - 24), at)); }
function lgSaysDone(answer) {
  const a = String(answer || ""); LG_DONE.lastIndex = 0;
  for (let m; (m = LG_DONE.exec(a));) if (!lgNotMe(a, m.index) && !LG_NEG_BEFORE.test(a.slice(Math.max(0, m.index - 24), m.index))) return true;
  return false;
}
function lgBacked(answer, acts) {                    // каждое «сделала» — с удавшимся действием того же рода
  const ok = new Set((acts || []).filter(x => x.ok).map(x => x.name));
  if (!ok.size) return false;
  const a = String(answer || ""); LG_MAYBE.lastIndex = 0;
  for (let m; (m = LG_MAYBE.exec(a));) {
    if (lgNotMe(a, m.index)) continue;
    const w = m[0].toLowerCase(), fam = LG_FAMILY.find(([rx]) => rx.test(w));
    if (fam && !fam[1].some(n => ok.has(n))) return false;
    if (!fam && !/^(?:готов|сделал|выполнил|done)/.test(w)) return false;
  }
  return true;
}
/* 22.12 (№1544): «задача … запущена на ПК», «передана на выполнение», «отправила задачу компьютеру» — без единой переданной
   задачи. Это утверждение проверяет программа, а не модель: оно верно, только если start_task удался в этом ходе (или
   раньше в разговоре, а сейчас новую не просили) */
const LG_TASK_CLAIM = LBRX("(?<![" + LG_CYR + "a-z])" + /(?:задач[ауи]|поручени[ея])(?![а-яё])[^.!?\n]{0,60}?(?:запущен[аоы]?|передан[аоы]?|отправлен[аоы]?|поставлен[аоы]?\s+(?:в\s+очередь|на\s+компьютер|компьютеру)|ушла|принят[аоы]?|уже\s+выполняется)(?![а-яё])/.source
  + "|(?<![" + LG_CYR + "a-z])" + /(?:запустил|передал|отправил|поручил|поставил)[аи]?\s+(?:[а-яё]+\s+){0,2}?(?:задач[ауи]|поручение|(?:компьютеру|на\s+(?:компьютер|пк))(?![а-яё]))/.source, "gi");
const LG_TASK_DID = ["start_task", "answer_task", "pc_documents", "print_file"];
function lgTaskClaim(answer) {                       // -> фраза-утверждение или ""; «будет запущена», «когда включится» — не утверждение
  for (const p of lgSentences(answer)) {
    LG_TASK_CLAIM.lastIndex = 0;
    const m = LG_TASK_CLAIM.exec(p);
    if (!m || /(?:^|[^а-яё])(?:будет|будут)(?![а-яё])/i.test(m[0]) || /(?:^|[^а-яё])(?:если|когда|как\s+только|могу|можно|хотите|хочешь)(?![а-яё])/i.test(p.slice(0, m.index))) continue;
    if (!LG_NEG_BEFORE.test(p.slice(Math.max(0, m.index - 24), m.index)) && !/(?:^|[^а-яё])(?:не|ещё\s+не|еще\s+не)\s+(?:был[аои]?\s+)?[а-яё]+$/i.test(m[0])) return p.trim();
  }
  return "";
}
/* -> утверждение без основания или "". Без модели решаем только про компьютер: просили поручить ему — или ответ сам говорит,
   что задача ушла компьютеру; статус уже идущих задач, дела и сообщения — обычной проверке (ревью 1.2.9: поправляла правду) */
function lgTaskFalse(ask, answer, acts) {
  const c = lgTaskClaim(answer), asked = typeof pcTaskAsk === "function" && pcTaskAsk(ask), ok = (acts || []).filter(x => x.ok);
  if (!c || lgInfoAsk(ask) || ok.some(x => LG_TASK_DID.includes(x.name))) return "";
  if (asked) return c;
  if (!/(?:^|[^а-яё])(?:компьютер[а-яё]*|пк)(?![а-яё])/i.test(c) || ok.length) return "";
  if (Object.values((mind() || {}).tasks || {}).some(t => t && !["done", "failed", "error", "cancelled"].includes(t.status))) return "";
  const now = Date.now();
  return lgTurns.some(e => now - e.ts < LG_KEEP_MS && e.acts.some(x => LG_TASK_DID.includes(x.name))) ? "" : c;
}
function lgJournal(acts) {
  if (!acts.length) return "- " + window.t("ledger.j.none");
  return acts.slice(0, 12).map(x => `- ${x.name}: ${window.t(x.ok ? "ledger.j.ok" : x.noop ? "ledger.j.noop" : "ledger.j.fail")}` + (x.result ? ` (${x.result.replace(LG_HINT, "").trim().slice(0, 400)})` : "")).join("\n");
}
function lgEarlier() {
  const now = Date.now(); lgTurns = lgTurns.filter(e => now - e.ts < LG_KEEP_MS);
  const rows = lgTurns.map(e => `- ${new Date(e.ts).toTimeString().slice(0, 5)} «${clip(e.q, 120)}» → ` + e.acts.map(x => x.name + (x.result ? ` (${x.result.slice(0, 160)})` : "")).join("; "));
  return rows.length ? "\n" + window.t("ledger.j.earlier") + ":\n" + rows.join("\n") : "";
}
function lgParse(raw) {
  const m = String(raw || "").match(/\{[\s\S]*\}/); if (!m) return [];
  try { const v = JSON.parse(m[0]).unbacked || []; return (Array.isArray(v) ? v : []).map(lgClaim).filter(Boolean).slice(0, 3); }
  catch (e) { return []; }
}
// в русском ответе английское слово сразу после другого английского — часть названия («Getting Started»), само по себе — нет
function lgRuClaim(ans) {
  LG_MAYBE.lastIndex = 0; let hit = false;
  for (let m; !hit && (m = LG_MAYBE.exec(ans));) hit = /[а-яё]|i(?:'ve| have)\b/i.test(m[0]) || !/[a-z][\w']*[ -]$/i.test(ans.slice(0, m.index + (/^[^a-zа-яё]/i.test(m[0]) ? 1 : 0)));
  LG_MAYBE.lastIndex = 0; return hit;
}
// пояснение проверки («…, которого нет в журнале») — не часть утверждения, человеку не идёт (как _claim в core/ledger.py; 23.12)
function lgClaim(x) {
  return String(x).trim().replace(/\s*(?:\([^()]*(?:журнал|утвержд|основани|подтвержд)[^()]*\)|[—–-]\s+[^—–]*(?:журнал|без\s+основани|не\s+подтвержд)[^—–]*$)/gi, "").trim().slice(0, 160);
}
/* call(system, user) -> Promise<текст модели>. -> что утверждается без основания ([] — всё сходится или проверка не нужна) */
async function lgCheck(ask, answer, acts, call) {
  const a = String(ask || ""), ans = String(answer || "").trim();
  { const t_ = lgTaskFalse(a, ans, acts); if (t_) return [t_]; }
  LG_MAYBE.lastIndex = 0;
  if (!ans || ans.length > 1500 || !LG_MAYBE.test(ans)) return [];
  // экзамен 23.12: русский пересказ с разделом «Getting Started» — «started» не «сделала» (как need_check в core/ledger.py)
  if (/^[^а-яёa-z]*[а-яё]/i.test(ans) && !lgRuClaim(ans)) return [];
  if (lgInfoAsk(a) && !(lgSaysDone(ans) && !LG_QUESTION.test(a) && !LG_READ_ASK.test(a))) return [];
  if (lgBacked(ans, acts)) return [];
  // стенд 18.12 (как core/ledger.check): просьбы сделать сейчас нет, а «сделала» подкреплено сделанным раньше в разговоре
  // (быстрой командой или моделью) — правда, модель-проверку не спрашиваем
  if (lgSmallTalk(a)) { const now = Date.now(), old = lgTurns.filter(e => now - e.ts < LG_KEEP_MS).flatMap(e => e.acts);
    if (old.length && lgSameWhen(ans, lgTurns.filter(e => now - e.ts < LG_KEEP_MS)) && lgBacked(ans, acts.concat(old))) return []; }
  const user = window.t("ledger.user", { ask: a.slice(0, 600), answer: ans, log: lgJournal(acts) }) + lgEarlier();
  try { return lgParse(await call(window.t("ledger.prompt"), user)); } catch (e) { return []; }   // проверка не должна ломать ответ
}
const LG_ASK_MODEL = /^[^а-яёa-z]*(?:ошибка:\s*)?(?:скажи|спроси|уточни|укажи|не понял[аи]?)(?![а-яё])/i;
function lgHonest(bad, acts, answer) {
  // отказ-подсказка модели («спроси, когда напомнить», «нужен query») — не причина для человека, а вопрос к нему (как core/ledger.honest, 24.12)
  const asks = (acts || []).filter(x => !x.ok && LG_ASK_MODEL.test(String(x.result || "")));
  if (asks.length && (acts || []).every(x => asks.includes(x))) return window.t(/\?/.test(String(answer || "")) ? "ledger.wait" : "ledger.need");
  const failed = (acts || []).filter(x => !x.ok && !asks.includes(x)).slice(0, 2);
  const fail = failed.length ? " " + window.t("ledger.failed", { list: failed.map(x => x.name + " — " + clip(x.result || "", 120)).join("; ") }) : "";
  // №1374: «Поправлюсь: на самом деле это не сделано — Записала: продукты… Записала трату: −21,00…» — неправда второй раз.
  // Утверждение уже есть в ответе (проверка вернула саму фразу) — не цитируем: коротко, что это не сделано
  const n = (x) => String(x || "").toLowerCase().replace(/ё/g, "е").replace(/[^а-яa-z0-9]+/g, "");
  const quoted = bad.some(b => (n(b).length >= 12 || (n(b) && String(b).trim().split(/\s+/).length === 1)) && n(answer).includes(n(b).slice(0, 40)));
  // стенд 11.12: «…не сделано — поставила напоминание на завтра» — цитата от первого лица спорила с «не сделано»: слова
  // проверки — только в кавычках; что-то сделано, а сказанное дословно не всё — «часть не сделана», а не «я этого не сделал»
  if (quoted) return window.t((acts || []).some(x => x.ok) ? "ledger.fix_part" : "ledger.fix_short", { fail });
  return window.t("ledger.fix", { what: bad.map(b => String(b).replace(/^[\s«»".]+|[\s«»".]+$/g, "")).join("; "), fail });
}
// ревью 1.2.0 (как core/ledger.same_subject): ответ о сделанном — о том же, что сделано раньше (предметные слова)
const LG_MORE_DO = /(^|[^а-яёa-z])(?:перешл|вычеркн|сдвин|потратил|запомн|перенеси|верни)[а-яёa-z]*/i;
// реплика без нового дела (привет, спасибо, как дела) — «сделала» может быть только о прошлом (как core/ledger.small_talk)
const LG_WHEN = /\d{1,2}|(?:сегодня|завтра|послезавтра|понедельник|вторник|сред[ау]|четверг|пятниц|суббот|воскресень)/gi;
function lgWhens(t) { return new Set((String(t || "").match(LG_WHEN) || []).map(x => x.toLowerCase().slice(0, 6).replace(/^0+/, "") || "0")); }
function lgSameWhen(answer, turns) {           // дни и числа в ответе о прошлом — те же, что тогда (как core/ledger.same_when)
  const was = new Set(); turns.forEach(e => { lgWhens(e.q).forEach(x => was.add(x)); e.acts.forEach(a => lgWhens(a.result).forEach(x => was.add(x))); });
  return [...lgWhens(answer)].every(x => was.has(x));
}
const LG_SMALL = /^(?:(?:привет|здравствуй(?:те)?|доброе\s+утро|добрый\s+(?:день|вечер)|спасибо|благодарю|ок|окей|хорошо|отлично|понятно|ясно|супер|класс|ага|угу|да|ну|ну\s+что|ну\s+как|ну\s+что\s+там|как\s+дела|как\s+ты|как\s+у\s+тебя\s+дела|как\s+поживаешь|ты\s+тут|ты\s+здесь|слышишь|лира|молодец|умница|вс[её]|вс[её]\s+понятно)[\s,!.?…)]*)+$/i;
function lgSmallTalk(a) { a = String(a || "").trim().toLowerCase(); return !!a && LG_SMALL.test(a); }   // белым списком (как core/ledger.small_talk)
// быстрая команда сделала дело без модели (fast.say «Напомню…», «Записала трату…») — тоже в «Раньше в разговоре»: каким
// действием модели она была бы (по карточке и словам ответа)
function lgQuick(ask, fast) {
  const say = String((fast && fast.say) || ""), card = String((fast && fast.card) || "");
  if (!say || /\?\s*$/.test(say) || !QUICK_DONE_RX.test(say)) return;
  const low = say.toLowerCase();
  const name = /^\W*(?:удалил|отменил|снял|таймер\s+отмен|будильник[а-яё]*\s+сня)/.test(low) || /напоминание\s+«[^»]+»(?:\s+\([^)]*\))?\s+удалено/.test(low) ? "cancel_reminder"
    : /уже\s+записан|второй\s+раз\s+не/.test(low) ? "" : /[🔔⏰⏱]/u.test(card) || /напомн|будильник|таймер/.test(low) ? "set_reminder" : /трат|расход|доход|по\s+чеку|руб/.test(low) ? "money_add"
    : /заметк|списо?к/.test(low) ? "save_note" : /включ/.test(low) ? "play_radio" : /отправил/.test(low) ? "close_send" : "";
  if (name) lgTurns.push({ ts: Date.now(), q: String(ask || ""), acts: [{ name, ok: true, result: clip(say, 200) }] });
}
function lgRemember(ask, acts) {                     // сделанное в этом ходе — для «Раньше в разговоре» следующих ходов
  if (acts.some(x => x.ok)) lgTurns.push({ ts: Date.now(), q: String(ask || ""), acts: acts.filter(x => x.ok) });
}
