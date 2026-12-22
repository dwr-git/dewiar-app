/* «Память»: «забудь, что…» и «откуда ты это знаешь?» — ровно как core/mem_ask.py (1.2.13; ворота — tests/corpus_memory1224_test.py).
   DewiarMemAsk.parse(text) → {op: "forget", what, one} | {op: "wipe"} | {op: "source", what} | null (решает модель);
   pick(what, факты, one) → номера; отрицательные (-1-i) — спорно, спросить точнее; pickSaid(ответ, факты) — о каком факте шла речь. */
(function () {
  const FORGET = new RegExp("^(?:можешь\\s+)?(?:забудь(?:те)?|забыть|сотри(?:те)?|удали(?:те)?|убери(?:те)?|вычеркни|выкинь)(?![а-яё])\\s*((?:(?:это\\s+)?(?:из|в)\\s+(?:своей\\s+|твоей\\s+)?(?:памяти(?!\\s+(?:телефона|компьютера|устройства|ноутбука|планшета))|головы)(?![а-яё])|(?:из\\s+)?(?:того|то),?\\s+что\\s+(?:ты\\s+)?(?:знаешь|помнишь|запомнила?)(?:\\s+обо\\s+мне)?)?)[\\s,:]*((?:(?:этот\\s+|мой\\s+|один\\s+)?(?:факт|запись)(?![а-яё])[\\s,:]*)?)([\\s\\S]*)$", "i");
  const TAIL = new RegExp("[\\s,]*(?:(?:из|в)\\s+(?:своей\\s+|твоей\\s+)?(?:памяти|головы)|пожалуйста|больше\\s+не\\s+(?:помни|вспоминай)|навсегда|совсем)[\\s.!]*$", "i");
  const ALL = new RegExp("^(?:вс[её](?:[\\s,]+что\\s+(?:ты\\s+)?(?:обо\\s+мне\\s+)?(?:знаешь|помнишь|запомнила?|я\\s+(?:тебе\\s+)?говорила?|рассказывала?)(?:\\s+обо\\s+мне)?|\\s+обо\\s+мне|\\s+про\\s+меня)?|меня|(?:всю\\s+)?(?:свою\\s+|мою\\s+)?память|все\\s+факты(?:\\s+обо\\s+мне)?)$", "i");
  const NOT = new RegExp("^(?:(?!(?:дочь|мать|смерть|кровать|память|речь|болезнь)(?![а-яё]))[а-яё]+(?:ть|ться|чь|сти)(?:\\s|$)|(?:об?\\s+|про\\s+)?(?:этом|это|этого|него|нее|неё|них|всем|том|нем|нём|ней|вопрос|тему)[\\s.!]*$|(?:наш\\s+|этот\\s+|весь\\s+)?(?:разговор|диалог|чат|переписк|истори)|(?:напоминани|будильник|таймер|задач|дел[оа]?(?![а-яё])|заметк|список|файл|папк|письм|трат|расход|встреч|событи|песн|радио|музык|слов[оа]|фраз|команд|пароль|сообщени)|[«\\\"„“])", "i");
  const SRC = new RegExp("^(?:а\\s+)?(?:откуда\\s+(?:ты\\s+|у\\s+тебя\\s+)?(?:это\\s+)?(?:знаешь|помнишь|взял[а]?|узнал[а]?|известно|информация|такая\\s+информация|сведения)|(?:когда|в\\s+какой\\s+день)\\s+(?:это\\s+)?я\\s+(?:тебе\\s+)?(?:это\\s+|такое\\s+|об?\\s+этом\\s+)?(?:говорил[а]?|сказал[а]?|рассказывал[а]?|рассказал[а]?|упоминал[а]?))(?![а-яё])[\\s,]*([\\s\\S]*?)[\\s?.!]*$", "i");
  const ABOUT = new RegExp("^(?:что|про(?:\\s+то,?\\s+что)?|об?|о\\s+том,?\\s+что|насч[её]т)\\s+", "i");
  const THAT = new RegExp("^(?:,\\s*)?(?:о\\s+том,?\\s+|про\\s+то,?\\s+|то,?\\s+)?(?:что|(?=(?:где|как|кем|когда|сколько|кто)\\s+))\\s*", "i");
  const STOP = new Set("а больше бы был была были было в во всегда вы где год года давно для до есть еще же за зовут и из к как кем ко когда кто лет ли меня мне мной мое моего моей моему мои моим моими моих мой мою моя мы на наш наша наше наши не нет но о об обо он она они от очень по пользователь про раньше с сейчас сколько со там тебе теперь то тут ты у уже что эта эти это этот я".split(" "));
  const SUF = "ться тся ить ать ять еть ила ала яла или али яли ил ал ял иями ями ами ией иям ием иях ого его ому ему ыми ими ой ей ий ый ая яя ое ее ую юю ом ем ам ям ах ях ов ев ия ие ию ии ет ит ют ут ат ят а я о е у ю ы и ь й".split(" ");
  const IRREG = {"мама": "мам", "мамы": "мам", "маме": "мам", "маму": "мам", "мамой": "мам", "мать": "мам", "матери": "мам", "дочь": "доч", "дочка": "доч", "дочки": "доч", "дочери": "доч", "дочку": "доч", "дочкой": "доч", "дочке": "доч", "дочерью": "доч", "отец": "пап", "отца": "пап", "отцу": "пап", "отцом": "пап", "отце": "пап", "папа": "пап", "папу": "пап", "папы": "пап", "папе": "пап", "папой": "пап", "профессия": "работа", "профессию": "работа", "профессии": "работа", "учусь": "уч", "учится": "уч", "училась": "уч", "учился": "уч", "пеку": "пек", "печет": "пек", "люблю": "люб", "любит": "люб", "ем": "ест", "ест": "ест", "адрес": "жив", "адреса": "жив", "адресе": "жив", "сын": "сын", "сыне": "сын", "сына": "сын", "живу": "жив", "живет": "жив", "пью": "пь", "пьет": "пь", "кот": "кот", "кота": "кот", "коте": "кот", "день": "дн", "дня": "дн", "дне": "дн", "дни": "дн", "рождении": "рожд", "рождения": "рожд", "развожусь": "развод", "разводится": "развод", "развод": "развод", "развода": "развод", "разводе": "развод", "учу": "уч", "учит": "уч", "учил": "уч", "учила": "уч", "учить": "уч", "еду": "ед", "едет": "ед", "ехать": "ед", "боюсь": "бо", "боится": "бо", "ненавижу": "ненавид", "ненавидит": "ненавид", "хожу": "ход", "ходит": "ход", "вожу": "вод", "водит": "вод", "курю": "кур", "курит": "кур", "сплю": "сп", "спит": "сп", "иду": "ид", "идет": "ид", "хочу": "хот", "хочет": "хот", "пишу": "пис", "пишет": "пис", "вижу": "вид", "видит": "вид", "езжу": "езд", "ездит": "езд", "ношу": "нос", "носит": "нос", "плачу": "плат", "платит": "плат", "сижу": "сид", "сидит": "сид", "жду": "жд", "ждет": "жд", "еда": "ед", "еды": "ед", "еде": "ед", "бегать": "бега", "бегал": "бега", "бегала": "бега", "развелся": "развод", "развелась": "развод"};
  const trim = (s) => s.replace(/^[\s,.?!]+|[\s,.?!]+$/g, "");
  function parse(text) {
    let t = String(text || "").replace(/\s+/g, " ").trim(); if (!t || t.length > 200) return null;
    t = window.DewiarLead.strip(t).trim().replace(/^(?:(?:а|и|ну|так|давай|тогда|слушай|ладно)[\s,]+)+/i, ""); if (/^не\s/i.test(t)) return null;
    let m = SRC.exec(t); if (m) return { op: "source", what: trim(m[1]).replace(ABOUT, "").trim() };
    if (/^(?:сотри|удали|очисти|забудь)\s+(?:всю\s+)?(?:свою\s+|мою\s+)?память[\s.!]*$/i.test(t)) return { op: "wipe" };
    m = FORGET.exec(t); if (!m || t.endsWith("?")) return null;
    let mem = !!m[1].trim(), rest = m[3].trim(), tail;
    while ((tail = TAIL.exec(rest))) { mem = mem || /памят|голов/i.test(tail[0]); rest = rest.slice(0, tail.index).trim(); }
    rest = rest.replace(/^[ ,.!]+|[ ,.!]+$/g, "");
    if (!/^(?:можешь\s+)?забы|^(?:можешь\s+)?забудь/i.test(t) && !mem) return null;     // «удали …» без «из памяти» — это не про память
    rest = rest.replace(/^вс[её]\s+(?=(?:про|об?)\s+(?!меня|мне))/i, "");        // «забудь всё про маму»
    if (ALL.test(rest) || (mem && !rest && /вс[её]/i.test(t))) return { op: "wipe" };
    const one = THAT.test(rest), what = one ? rest.replace(THAT, "") : rest.replace(ABOUT, "");
    if (/^я\s+(?:тебе\s+|это\s+|только\s+что\s+|сейчас\s+)*(?:сказал|говорил|написал|просил|рассказал|спросил)а?(?![а-яё])/i.test(what)) return null;
    if (!one && !mem && !ABOUT.test(rest) && !/^(?:мо[йяеёию]|мою|мои)(?![а-яё])/i.test(rest)) return null;     // «забудь, проехали» — не про факт
    if (!what || what.length < 3 || (!mem && !one && NOT.test(rest)) || NOT.test(what)) return null;
    return { op: "forget", what: what.trim(), one };
  }
  function stems(text) {
    const out = [];
    for (let w of String(text || "").toLowerCase().replace(/ё/g, "е").match(/[а-яa-z0-9]+/g) || []) {
      if (STOP.has(w) || (w.length < 2 && !/^\d$/.test(w))) continue;
      let s = Object.prototype.hasOwnProperty.call(IRREG, w) ? IRREG[w] : w;
      if (s === w && w.length > 5 && !w.endsWith("ться")) w = s = w.replace(/(?:ся|сь)$/, "");
      if (s === w && w.length > 3) for (const x of SUF) if (w.endsWith(x) && w.length - x.length >= 3) { s = w.slice(0, -x.length); break; }
      out.push(s);
    }
    return out;
  }
  function hit(a, b) {
    if (a === b) return true;
    let k = 0; while (k < Math.min(a.length, b.length) && a[k] === b[k]) k++;
    return k >= 4 && k >= Math.min(a.length, b.length) && Math.max(a.length, b.length) - k <= 2;
  }
  const uniq = (a) => [...new Set(a)];
  /* о ком факт: «забудь, что я работаю врачом» — не «Жена работает врачом»; «мой адрес» — не мамин */
  const KIN = {"мам": "мам", "мать": "мам", "матер": "мам", "пап": "пап", "отец": "пап", "отц": "пап", "жен": "жен", "супруг": "муж", "муж": "муж", "сын": "сын", "доч": "доч", "брат": "брат", "сест": "сест", "бабу": "баб", "деду": "дед", "внук": "внук", "внуч": "внук", "тет": "тет", "дяд": "дяд", "друг": "друг", "подру": "подр", "коллег": "колл", "начальн": "нач", "шеф": "нач", "сосед": "сос", "тещ": "тещ", "свекр": "свек", "ребен": "реб", "дет": "реб", "кошк": "кот", "кот": "кот", "собак": "соб", "пес": "соб", "щен": "соб"};
  const KIN_NO = new RegExp("^(?:женск|матер[^и]|тетрад|котл|котел|мужск|братск|дружб|дружн|друго|другу[юя]|другие|котор|детал|детект|песн|песк|песо|материал|сестрорец)");
  function kin(text) {
    const out = new Set();
    for (const w of String(text || "").toLowerCase().replace(/ё/g, "е").match(/[а-я]+/g) || []) if (!KIN_NO.test(w)) for (const k in KIN) if (w.startsWith(k)) out.add(KIN[k]);
    return out;
  }
  /* о ком факт (правила — как в core/mem_ask.py, менять вместе): подлежащее, чужое имя, владелец; сомнение — спросить */
  const NAMES = new Set("азамат айгул айдар алевтин алекс александр ален алин алис алишер алл альберт альбин амин ан анастас анатол ангелин андр андрюш анн антон антонин арин арсен арт артур ахмед бор борис булат вадим вал валентин валер ван вар варвар вас васил вер вероник вик виктор вит витал владимир владислав вов всеволод вячеслав гал галин ген геннад георг герман глеб горд гош гузел даниил данил дар дарин даш денис джон диан дим динар дмитр евген егор екатерин елен елизавет есен жанн жен жор зарин захар зин зинаид злат зо иван игнат игор ил ильдар инн ир ирин ислам камил карим карин кат катерин кир кирилл клавд кол константин кост кристин ксен ксюш ларис лев лейл лен леонид лех леш ли лид лиз лук люб любов люд людмил ма магомед макс максим мар марат маргарит марин марк марф марьян матв маш мил милан мирон мит михаил миш мурат над надежд наст натал натах наташ нелл никит никол нин оксан ол олег ольг павел паш пелаг пет петр платон полин прохор равил раис рамил рафаэл регин ренат римм ринат рит родион роз ром роман руслан рустам сабин савел сан саш свет светлан семен серг серег сереж слав снежан сон соф станислав стас степан тагир тамар тан татьян тимоф тимур тол том тон ульян фаин фарид федор филипп шур эдуард эльвир эльдар эмил эмм юл юлиан юр ян ярослав".split(" "));
  const MALE = new Set("азамат айдар александр алексей алишер альберт анатолий андрей антон арсений артем артур ахмед борис булат вадим валентин валерий василий виктор виталий владимир владислав всеволод вячеслав геннадий георгий герман глеб гордей даниил денис дмитрий евгений егор захар иван игнат игорь ильдар карим кирилл константин лев леонид магомед максим марат марк матвей мирон михаил мурат николай олег павел петр платон прохор равиль рамиль рафаэль ренат ринат родион роман руслан рустам савелий семен сергей станислав степан тагир тимофей тимур фарид федор филипп эдуард эльдар эмиль юрий ярослав".split(" "));
  const KIN_NOM = new Set("бабушка брат внук внучка дедушка дочка дочь друг дядя жена коллега кот кошка мама мать муж начальник начальница отец папа пес племянник племянница подруга свекровь сестра собака сосед соседка сын тетя теща щенок".split(" ")), STREET = new Set("бульвар бульваре г город городе д деревне деревня дом кв квартира корп корпус метро набережная набережной области область пер переулке переулок площади площадь поселке поселок пр проспект проспекте район районе селе село станции станция ул улица улице улицу улицы шоссе".split(" "));
  const PLACE = new Set("без в во возле вокруг для до за из к между на над о об около от перед по под при про с со у через".split(" ")), HEAD = new Set("зовут имя ник отчество фамилия".split(" "));
  const KIN_F = new Set("бабушка внучка дочка дочь жена мама мать начальница племянница подруга свекровь сестра соседка тетя теща".split(" "));
  const OWN = new Set("адрес аллергия бюджет вера вес возраст город диагноз знак имя любимая любимое любимый мечта отчество пароль профессия работа размер рост страна телефон фамилия хобби цвет цель язык".split(" "));
  const PART = new Set("больше всегда иногда не обычно очень почти раньше редко сейчас теперь тоже уже часто".split(" ")), MONTH = new Set("августа апреля года декабря июля июня лет марта мая ноября октября сентября февраля января".split(" "));
  const CUT = /(?:ем|ом|ой|ей|а|я|у|ю|ы|и|е|й|ь)$/, VERB3 = /(?:ет|ит|ат|ят|ут|ют)(?:ся)?$/, WAS = /[аеиоуыя]л[аои]?(?:ся|сь)?$/, GEN = /(?:а|я|ы|и|ов|ев|ей|ого|его|ой|их|ых)$/, CAP = /^[А-ЯЁ][а-яё]/;
  const lo = (w) => String(w || "").toLowerCase().replace(/ё/g, "е");
  function keyOf(w) { w = lo(w); while (w.length > 2 && CUT.test(w) && w.replace(CUT, "").length >= 2) w = w.replace(CUT, ""); return w; }
  function tok(text) {
    const re = /([^А-Яа-яЁёA-Za-z0-9]*)([А-Яа-яЁё]+|[A-Za-z0-9]+)/g, out = []; let m;
    while ((m = re.exec(String(text || "")))) out.push([m[2], lo(m[2]), m[1].replace(/[\s«"„]+/g, "")]);
    return out;
  }
  const verb = (w) => w.length > 3 && (VERB3.test(w) || WAS.test(w));
  const nom = (w) => !/[ыиуюео]$/.test(w) && !(/[ая]$/.test(w) && ["", "й", "ь"].some(e => MALE.has(w.slice(0, -1) + e)));
  const persons = (text) => new Set(tok(text).filter(([w, lw]) => !STOP.has(lw) && !kin(w).size && NAMES.has(keyOf(w)) && CAP.test(w)).map(x => keyOf(x[0])));
  function named(fact) {
    const t = tok(fact), out = new Set(); let street = false, run = false;
    t.forEach(([w, lw, sep], i) => {
      if (STREET.has(lw)) { street = true; return; }
      if (!CAP.test(w)) { street = street && /^\d+$/.test(lw); return; }
      const prev = i && !sep.includes(".") ? t[i - 1][1] : "";
      if (street || kin(w).size || HEAD.has(prev) || PART.has(lw)) return;
      const known = NAMES.has(keyOf(w)); let ok;
      if (prev && known) ok = !(prev === "из" || (["в", "во", "на"].includes(prev) && lw.endsWith("е")));
      else if (prev) { run = (PLACE.has(prev) && !["у", "с", "со", "к", "от", "для"].includes(prev)) || (run && CAP.test(t[i - 1][0]) && !sep); ok = !run; }
      else {
        const rest = t.slice(i + 1, i + 4); while (rest.length && PART.has(rest[0][1])) rest.shift();
        const nx = rest.length ? rest[0][1] : "", v3 = nx.length > 3 && VERB3.test(nx), was = nx.length > 3 && WAS.test(nx), dash = !!(rest.length && /^[—–-]$/.test(rest[0][2]));
        ok = known || (!OWN.has(lw) && !lw.endsWith("о") && (v3 || (was && !verb(lw)) || (dash && !verb(lw))));
      }
      if (ok) out.add(keyOf(w));
    });
    return out;
  }
  function afterKin(fact, ks) {
    const t = tok(fact), out = new Map();
    t.slice(0, -1).forEach(([w, lw], i) => {
      const k = kin(w), z = t[i + 1][1] === "зовут", j = z ? i + 2 : i + 1; if (!k.size || j >= t.length) return;
      const n = t[j][1], pet = [...k].every(x => x === "кот" || x === "соб");
      if ((!ks || [...k].some(x => ks.has(x))) && (z || KIN_NOM.has(lw)) && nom(n) && CAP.test(t[j][0])
        && (z || pet || (NAMES.has(keyOf(n)) && (/[ая]$/.test(n) || MALE.has(n)) && (!KIN_F.has(lw) || /[ая]$/.test(n))))) out.set(keyOf(t[j][0]), k);
    });
    return out;
  }
  function owner(fact, said) {
    const t = tok(fact), own = afterKin(fact);
    return t.slice(0, -1).some(([w, lw], i) => {
      const [nw, n, sep] = t[i + 1];
      return (!i || t[i - 1][1] !== "у") && said(w) && !verb(lw) && !sep && /^[а-я]{3}/.test(n) && GEN.test(n) && !said(nw) && !verb(n)
        && !PLACE.has(n) && !PART.has(n) && !MONTH.has(n) && !STREET.has(n) && !own.has(keyOf(nw)) && !(HEAD.has(lw) && nom(n));
    });
  }
  function other(what, fact, said, one, mine) {
    const asked = persons(what), who = kin(what), words = new Set(tok(what).map(x => keyOf(x[0]))), own = afterKin(fact, who), t = tok(fact), fk = kin(fact);
    const here = t.length > 1 && /^[—–:-]$/.test(t[1][2]) && said(t[0][0]) && !KIN_NOM.has(t[0][1]) ? new Set() : named(fact);
    if ([...here].some(k => !words.has(k) && !own.has(k))) return true;
    const caps = new Set(t.filter(x => CAP.test(x[0])).map(x => keyOf(x[0])));
    if ([...asked].some(k => !caps.has(k))) return true;
    let extra = new Set([...fk].filter(k => !who.has(k)));
    for (const [k, ks] of afterKin(fact)) if (asked.has(k)) for (const x of ks) extra.delete(x);
    if (t.length && asked.has(keyOf(t[0][0])) && nom(t[0][1])) extra = new Set();
    if ([...who].some(k => !fk.has(k)) || extra.size) return true;
    if ((one || mine || who.size || asked.size) && owner(fact, said)) return true;
    if (one && /(?:^|[^а-яё])зовут(?![а-яё])/i.test(what) && !/(?:^|[^а-яё])(?:зовут|имя)(?![а-яё])/i.test(fact)) return true;
    const first = t.length ? t[0][0] : "";
    return !!(one && (asked.size || who.size) && verb(first.toLowerCase()) && stems(first).length && !said(first));
  }
  /* факт целиком сводится к сказанному — можно стереть сразу (core/mem_ask._plain): правило — что можно, а не чего нельзя */
  const ADJ = /(?:ый|ий|ой|ая|яя|ое|ее|ую|юю|ом|ем|ых|их|ым|им|ей|ого|его|ому|ему)$/, INS = /(?:ом|ем|ой|ей|ью|ами|ями)$/, OBL = /(?:[аеиоуыюя]|ом|ем|ой|ей|ах|ях|ым|им|ам|ям)$/;
  const COPULA = new Set("есть зовут работает служит является".split(" ")), FREE = new Set("без в во до из на около по под с со".split(" "));
  function plain(what, fact, said, one, mine) {
    let t = tok(fact).filter(x => x[1] !== "не"); while (t.length > 1 && PART.has(t[0][1])) t = t.slice(1);
    const who = kin(what), asked = persons(what), dg = (x) => /^\d+$/.test(x); if (!t.length) return false;
    if (/(?:^|[^а-яё])(?:зовут|имя)(?![а-яё])/i.test(what) && !who.size) return t[0][1] === "имя" && t.length >= 2 && t.length <= 4 && t.slice(1).every(x => CAP.test(x[0]));
    const own = afterKin(fact), at = t[0][1] === "у";
    if (at) { if (!(t.length > 1 && (who.size || asked.size) && said(t[1][0]))) return false; t = t.slice(1); }
    else if (OWN.has(t[0][1]) && t.length > 1 && /^[—–:-]$/.test(t[1][2]) && !who.size && !said(t[0][0])) t = [[t[1][0], t[1][1], ""]].concat(t.slice(2));
    const first = t[0], second = t.length > 1 ? t[1][1] : "", k1 = keyOf(t.length > 1 ? t[1][0] : "");
    if (t.slice(1).some(x => ["у", "их", "ее", "его"].includes(x[1]))) return false;
    if (/адрес/i.test(what) && verb(first[1]) && !(t.length > 2 && ["в", "во", "на"].includes(second) && (CAP.test(t[2][0]) || STREET.has(t[2][1])))) return false;
    if ((who.size || asked.size) && !one) {
      const head = said(first[0]) || (own.has(k1) && asked.size && asked.has(k1)), rest = t.slice(1).filter(x => !own.has(keyOf(x[0])) && x[1] !== "зовут");
      return !!head && (!rest.length || at || verb(rest[0][1]) || /[—–-]/.test(rest[0][2]));
    }
    const topic = !one && !mine && first[1].length > 3 && VERB3.test(first[1]), v = verb(first[1]);
    if (!(said(first[0]) || topic || (asked.size && own.has(k1)))) return false;
    let left = 0, street = false; const raw = new Set(tok(what).map(x => x[1]));
    for (let i = 1; i < t.length; i++) {
      const [w, lw, sep] = t[i], plw = t[i - 1][1], nx = i + 1 < t.length ? t[i + 1] : null;
      if (STREET.has(lw)) { left = 0; street = true; }
      else if (said(w) || raw.has(lw) || dg(lw) || MONTH.has(lw) || PART.has(lw) || (street && CAP.test(w)) || (dg(plw) && lw.length <= 3)) left = 0;
      else if (own.has(keyOf(w)) || (COPULA.has(lw) && ((one && i < t.length - 1) || lw === "зовут"))) { /* имя родного, связка */ }
      else if (FREE.has(lw) && (v || topic || lw === "на" || ((lw === "в" || lw === "во") && nx && (dg(nx[1]) || MONTH.has(nx[1]))))) left = 2;
      else if (left === 2 && FREE.has(plw) && !/[^,]/.test(sep)) left = ADJ.test(lw) ? 1 : 0;
      else if (left === 1 && !sep && OBL.test(lw) && !verb(lw)) left = 0;
      else if (!sep && nx && !nx[2] && ADJ.test(lw) && said(nx[0])) { /* «крепкий кофе» */ }
      else if (i === 1 && v && !sep && INS.test(lw) && stems(what).length === 1) { /* «Работает бухгалтером» */ }
      else return false;
      if (!STREET.has(lw) && !(street && (CAP.test(w) || dg(lw)))) street = false;
    }
    return true;
  }
  const notOf = (t) => (String(t || "").toLowerCase().replace(/[^а-яё]+/g, "  ").match(/(?:^| )не(?:т)?(?= |$)/g) || []).length % 2;
  /* стереть можно только то, где есть КАЖДОЕ слово просьбы, та же «не» и тот же человек; «забудь про …» — до трёх таких об одном
     человеке. Похоже, но не то (или спорно) — отрицательные номера: показать и спросить */
  function pick(what, facts, one, look) {
    const q = uniq(stems(what)); if (!q.length) return [];
    const mine = /(?:^|[^а-яё])(?:я|мне|меня|мной|мо[йяеёию]|мою|мои|моего|моей|моем|моём|моих)(?![а-яё])/i.test(what), no = notOf(what), keys = new Map(), full = [], near = [], unsure = [];
    for (const [w] of tok(what)) for (const a of stems(w)) if (!keys.has(a)) keys.set(a, keyOf(w));
    const vals = new Set(keys.values()), said = (w) => { const s = stems(w); return q.some(a => s.some(b => hit(a, b))) || (CAP.test(w) && NAMES.has(keyOf(w)) && vals.has(keyOf(w))); };
    facts.forEach((f, i) => {
      f = f.replace(/^(?:меня\s+)?зовут\s+/i, "Имя: ");
      const fs = stems(f), caps = new Set(tok(f).filter(x => CAP.test(x[0])).map(x => keyOf(x[0])));
      const n = q.filter(a => fs.some(b => hit(a, b)) || (NAMES.has(keys.get(a)) && caps.has(keys.get(a)))).length;
      const nums = q.filter(x => /^\d+$/.test(x)).every(x => fs.includes(x)), x = [-Math.abs(fs.length - q.length), i];
      if (n === q.length && nums && (!one || notOf(f) === no) && !(kin(f).size && (mine || one) && !kin(what).size && !persons(what).size) && !other(what, f, said, one, mine)) (look || plain(what, f, said, one, mine) ? full : unsure).push(x);
      else if (n * 5 >= q.length * 3 && (n >= 2 || q.length === 1)) near.push(x);
    });
    const ord = (a, b) => b[0] - a[0] || a[1] - b[1]; full.sort(ord);
    if ((full.length && look && (full.length === 1 || full[0][0] !== full[1][0])) || (full.length === 1 && !unsure.length)) return [full[0][1]];
    return (full.length || unsure.length ? full.concat(unsure) : near).sort(ord).slice(0, 5).map(x => -1 - x[1]);
  }
  function pickSaid(answer, facts) {
    const a = stems(String(answer || "").slice(0, 1200)); let best = [], top = 0;
    facts.forEach((f, i) => { const fs = uniq(stems(f)), n = fs.filter(x => a.some(y => hit(x, y))).length, c = fs.length ? n / fs.length : 0;
      if (c >= 0.6 && (c > top || (c === top && n > (best.length ? best[1] : 0)))) { best = [i, n]; top = c; } });
    return best.slice(0, 1);
  }
  const FORGET_V = ["забудь", "сотри", "удали", "убери", "забывай", "стирай", "удаляй"], YESW = new Set("ага верно да давай именно конечно точно угу".split(" ")), ITW = new Set("его ее запись пожалуйста файл это этот эту".split(" "));
  const UNDO = /^(?:(?:ой|нет|стой|ошибся|ошиблась|не\s+то|не\s+надо)[\s,.!]+)*(?:undo|верни|верните|отмени|отмена|восстанови)(?:[\s,]+(?:обратно|назад|все|всё|это|её|ее|его|запись|факт|как\s+было|пожалуйста))*[\s.!]*$/i;
  const WHICH = /^(?:перв(?:ый|ая|ую|ое|ой|ого)|1|один|одну|втор(?:ой|ая|ую|ое|ого)|2|два|трет(?:ий|ья|ью|ье|ьего|ьей)|3|три|четверт(?:ый|ая|ую|ое|ой|ого)|4|четыре|пят(?:ый|ая|ую|ое|ой|ого)|5|пять|последн(?:яя|юю|ий|ее|его|ей))$/;
  const ORD = [["перв", "1", "один", "одну"], ["втор", "2", "два"], ["трет", "3", "три"], ["четверт", "4", "четыре"], ["пят", "5", "пять"]], ALLOF = new Set(["все", "обе", "оба"]);
  const FILLER = new Set("ага вариант да давай записи запись и их номер обои пожалуйста сразу файл факт".split(" "));
  /* ответ на «Какую забыть?» (n похожих): «да», «вторую», «номер 3», «первую и вторую», «все» -> [номера с нуля] или [] */
  function choice(text, n, verbs) {
    verbs = verbs || FORGET_V;
    const t = String(text || "").replace(/\s+/g, " ").trim();
    const ws = lo(t).match(/[а-я]+|\d+/g) || []; if (!ws.length || ws.length > 8 || t.includes("?") || /[a-z]/i.test(t)) return [];
    if (n === 1 && (YESW.has(ws[0]) || verbs.includes(ws[0])) && ws.every(w => YESW.has(w) || ITW.has(w) || verbs.includes(w))) return [0];
    const out = new Set();
    for (const w of ws) {
      if (ALLOF.has(w)) { for (let i = 0; i < n; i++) out.add(i); }
      else if (WHICH.test(w)) { const i = w.startsWith("последн") ? n - 1 : ORD.findIndex(v => v.includes(w) || w.startsWith(v[0])); if (i < 0 || i >= n) return []; out.add(i); }
      else if (!FILLER.has(w) && !verbs.includes(w)) return [];
    }
    return [...out].sort((a, b) => a - b);
  }
  window.DewiarMemAsk = { parse, pick, pickSaid, choice, undo: (t) => { t = String(t || "").replace(/\s+/g, " ").trim(); try { t = window.DewiarLead.strip(t).trim(); } catch (e) { } return UNDO.test(t); } };
})();
