"""Быстрые пути ответа без модели (примесь AnswerMixin, core/engine_answer.py; чистое ядро 1.0.10): напоминание с файлами,
вложения к вопросу, «спасибо», «спи», музыка и радио словами, темп речи, «обновись», звонок, передача персонажу,
«запомни, что…»."""
from engine_base import *  # noqa: F401,F403 — общие импорты и помощники движка
from answer_rules import ATT_DEFAULT_Q, ATT_REF_RX, FIRST_OFF_RX, FIRST_ON_RX, LESSON_OFF_RX, REBUKE_RX, REF_RX, SPEED_RX, _thumb

# 1.1.85 «Память», шаг 4: «запомни это», «сохрани в память», «запиши себе» с вложением — файл в память кладёт программа
MEM_ATT_RX = re.compile(r"(?i)(?<![а-яё])(?:запомни(?:те)?|запиши\s+себе|(?:сохрани|положи|добавь|запиши|занеси)(?:\s+(?:это|его|её|ее|их|"
                        r"этот\s+\w+|эти\s+\w+))?\s+(?:себе\s+)?в\s+(?:свою\s+|мою\s+)?памят\w*|remember\s+(?:this|it))(?![а-яё])")
MEM_ATT_NOT = re.compile(r"(?i)(?<![а-яё])(?:не\s+запоминай|не\s+запоминать|не\s+сохраняй|забудь|не\s+надо\s+запоминать)(?![а-яё])")


class DirectMixin:
    def _reminder_with_files(self, text, files, via=None):
        """«Напомни завтра в 10» + снимки или файлы (вставлены из буфера, перетащены) — заметка с ними в «Заметки/
        Напоминания» и напоминание со ссылкой на неё (note): в срок окно-будильник покажет картинки, а телефон откроет
        заметку. Без модели — сразу. -> True, если это было такое напоминание."""
        import base64
        from when import parse as parse_when
        r = parse_when(text)
        if not r:
            return False
        data = []
        for f in files[:12]:
            raw = str(f.get("b64") or "")
            try:
                b = base64.b64decode(raw.split(",", 1)[1] if raw.startswith("data:") else raw)
            except ValueError:
                continue
            if b:
                data.append((Path(str(f.get("name") or "файл")).name or "файл", b))
        if not data:
            return False
        self._reminder_note_from(r, text, data)
        r["said"] = text + "\n\nВложения:\n" + "\n".join(f"[{n}]" for n, _ in data)
        self._set_reminder_fast(r, via)
        return True

    def _reminder_note_from(self, r, said, data, chat=True):
        """Напоминание r (when.parse) и вложения [(имя, байты)] -> заметка; r дополняется note (путь), text (если
        «напомни завтра в 10» без слов — «Посмотреть картинки») и att; лента «Чата» получает миниатюры."""
        from workspace import NOTE_IMG
        pics = sum(1 for n, _ in data if Path(n).suffix.lower() in NOTE_IMG)
        title = (r.get("text") or "").strip()
        if not title or title in ("Напоминание", "Будильник", "Таймер") or REF_RX.match(title) or ATT_REF_RX.match(title):
            title = "Посмотреть картинки" if pics == len(data) else "Посмотреть файлы" if not pics else "Посмотреть вложения"
        at = r["at"]
        months = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
        said0 = said.split("\n\nВложения:")[0].strip()
        body = f"Напоминание — {at.day} {months[at.month - 1]} в {at:%H:%M}." + (f"\n\n«{said0}»" if said0 else "")
        note = self.workspace.note_with_files(title, body, data)
        saved = []
        for f in note["att"]:
            x = dict(f)
            if f["kind"] == "image":
                try:
                    x["thumb"] = _thumb(self.workspace.safe(f["path"]).read_bytes())
                except OSError:
                    pass
            saved.append(x)
        if chat:
            self._chat_att = (time.monotonic(), saved)
        r.update(text=title, note=note["path"], att=note["att"])
        self.note_files_out(note["path"], [f["path"] for f in note["att"]])       # и на свой телефон — там та же заметка
        log.info("📎 Напоминание с вложениями (%d) → %s", len(note["att"]), note["path"])
        return note

    def _attach_files(self, text, files, images, local=()):
        """Файлы к вопросу: сохраняем во «Входящие» папки ассистента, текст документов — в вопрос модели,
        картинки — картинками (дописываются в images). local — пути на этом компьютере, найденные программой (acts_files; не из
        окон и не с других устройств): читаются на месте, без копии во «Входящих». -> текст вопроса с «\\n\\nВложения:». Не больше 10 файлов;
        текста документов всего ~24 000 символов (каждому не меньше 2000), остальное модель дочитает read_file."""
        import base64
        from eyes import prepare
        from knowledge import extract
        inbox = self.workspace.ensure() / "Входящие"
        inbox.mkdir(exist_ok=True)
        parts, budget = [], 24000
        texts = {}                                         # путь вложения → его текст (для «запомни это», 1.1.85)
        saved = []                                         # для «Чата» студии: что приложено (имя, путь, миниатюра картинки)
        blind, seen = [], 0                                # №1405: что прочитать не удалось / сколько прочитано
        for f in [{"name": p.name, "_path": p} for p in map(Path, local)] + [{k: v for k, v in f.items() if k != "_path"} for f in files[:10]]:
            name = Path(str(f.get("name") or "файл")).name or "файл"
            raw, own = f.get("b64", ""), f.get("_path")
            data = own.read_bytes() if own else base64.b64decode(raw.split(",", 1)[1] if raw.startswith("data:") else raw)
            dst, n = inbox / name, 2
            if own:                                        # найден программой — читаем на месте: копия потом мешала бы оригиналу
                dst = self.workspace.root / own.resolve().relative_to(self.workspace.root.resolve()) if self.workspace.root.resolve() in own.resolve().parents else own
            else:
                while dst.exists():
                    dst, n = inbox / f"{Path(name).stem} ({n}){Path(name).suffix}", n + 1
                dst.write_bytes(data)
            away = bool(own) and self.workspace.root not in dst.parents      # лежит не в папке ассистента: read_file туда не ходит
            rel = str(dst) if away else dst.relative_to(self.workspace.root).as_posix()
            if Path(name).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"):
                try:
                    images.append(prepare(data)[0])
                    parts.append(f"[Картинка «{name}» — приложена ниже, сохранена: {rel}]")
                    saved.append({"kind": "image", "name": dst.name, "path": rel, "thumb": _thumb(data)})
                    seen += 1
                    continue
                except Exception:  # noqa: BLE001
                    pass
            saved.append({"kind": "file", "name": dst.name, "path": rel, "size": len(data)})
            info = {}
            from knowledge import EXTS as KX
            try:
                # скан PDF (идея №68) — страницы без текста распознаёт локальный движок, если он есть (ocr.py)
                from knowledge import EXTS as KX                  # №892: и Excel, LibreOffice, PowerPoint — текстом
                body = extract(dst, ocr="local", info=info, partial=True) if dst.suffix.lower() in KX | {".xls"} \
                    else (data.decode("utf-8") if len(data) < 400_000 else "")
            except Exception as e:  # noqa: BLE001
                body = ""
                log.info("Вложение %s: текст не извлечён (%s)", name, e)
                if type(e).__name__ == "PdfTextError":       # №1532: «слишком тяжёлый», а не «текста в нём нет»
                    info["why"] = str(e)
                if isinstance(e, ValueError) and not isinstance(e, UnicodeDecodeError):   # понятная причина (sheets: «.xls — сохраните как .xlsx»)
                    info["why"] = str(e)
            body = (body or "").strip()
            if not body and info.get("scan"):
                # распознать нечем — первые страницы картинками: модель со зрением прочитает их сама (без зрения —
                # _drop_images оставит пометку, и модель честно скажет, что ей нужно), а не «текста в нём нет»
                pics = self._scan_pages(dst)
                if pics:
                    images.extend(pics)
                    parts.append(f"[Скан «{name}» без текстового слоя, сохранён: {rel} — первые {len(pics)} стр. приложены "
                                 "картинками ниже: прочитай текст с них]")
                    log.info("📎 %s → %s (скан, %d стр. картинками)", name, rel, len(pics))
                    seen += 1
                    continue
                import ocr as _ocr
                info.setdefault("why", "это скан без текста, а распознать страницы на этом компьютере нечем" if not _ocr.pdf_renderer()
                                else "это скан без текста, и его страницы не получилось нарисовать для распознавания")
            if body and info.get("ocr_pages"):
                body = f"(скан: текст распознан, возможны опечатки)\n{body}"
            if body:
                seen += 1
                texts[rel] = body
                cut = body[:max(2000, budget)]
                budget -= len(cut)
                parts.append((f"[Файл «{name}» на компьютере: {rel}]\n{cut}" if away else f"[Файл «{name}», сохранён в папке ассистента: {rel}]\n{cut}") +
                             (f"\n…(дальше файл обрезан: показано {len(cut)} знаков из {len(body)}; на «дочитай» продолжение даст "
                              "программа" + ("" if away else f", или read_file path={rel} part={len(cut) // 12000 + 1}") + ")" if len(cut) < len(body) else ""))
                import att_more                             # 1.2.1, №1520: что не дочитано — помнит программа
                att_more.record(self.__dict__.setdefault("_att_read", {}), rel, name, body, len(cut))
            elif dst.suffix.lower() in KX | {".xls"} or info.get("scan") or info.get("why"):
                # №1405 (10.12: скан заявления — модель пересказала выдуманное содержание по названию файла и старым записям):
                # документ не прочитан — так и пишем модели; все приложенные — нечитаемые документы — отвечает программа
                blind.append((name, info.get("why") or "текста в нём нет"))
                parts.append(f"[Файл «{name}» ({len(data) // 1024} КБ) сохранён в папке ассистента: {rel}; прочитать не удалось: "
                             f"{info.get('why') or 'текста в нём нет'}. Содержание документа тебе НЕ известно: не пересказывай его и "
                             "не угадывай по названию или по старым записям]")
            else:                                          # архив, звук, программа — не документ: файл лежит, с ним можно работать
                seen += 1
                parts.append(f"[Файл «{name}» ({len(data) // 1024} КБ) сохранён в папке ассистента: {rel}; это не текст — "
                             "с ним можно работать действиями (распаковать, расшифровать, отправить, напечатать)]")
            log.info("📎 %s → %s", name, rel)
        self._att_blind = blind if blind and not seen else []
        if not local:
            self._att_at = time.monotonic()                # «что в документах?» сразу после присланного — о нём, а не о папке
        self._chat_att = (time.monotonic(), [x for x in saved if not Path(x["path"]).is_absolute()])
        self._mem_att = ()
        if MEM_ATT_RX.search(text or "") and not MEM_ATT_NOT.search(text or ""):
            # 1.1.85: «запомни это» с вложением — в память кладёт программа (а не обещание модели): файл и его текст
            kept = []
            for it in saved:
                try:
                    src = self.workspace.root / it["path"]
                    kept.append(self.workspace.memory_attach(src, texts.get(it["path"], ""), it["name"]))
                except Exception as e:  # noqa: BLE001
                    log.info("📎 в память не сохранено (%s): %s", it.get("name"), e)
            if kept:
                self._mem_att = (time.monotonic(), kept)
                parts.append("[Программа уже сохранила это в память: " + ", ".join(kept) + " — потом найдётся поиском по памяти "
                             "по словам из документа. Скажи об этом коротко и сделай остальное, о чём просили]")
                log.info("🧠 Вложения — в память: %s", ", ".join(kept))
        q = text.strip() or ATT_DEFAULT_Q
        return q + "\n\nВложения:\n" + "\n\n".join(parts)

    def _att_blind_say(self, text, images, via=None):
        """№1405: ни одно вложение не прочитано — честно, без модели (она пересказала бы выдуманное по названию). -> сказано ли."""
        blind = getattr(self, "_att_blind", None)
        if not blind or images:
            return False
        names = ", ".join(f"«{n}»" for n, _ in blind[:3])
        why = re.sub(r"\s*\((?:[\w.]+\.)?\w*(?:Error|Exception)\b.*\)", "", str(blind[0][1]), flags=re.S)       # «(pypdf.errors…)» — в журнал, не человеку
        self._att_blind = []
        self._say_quick(self._g(f"Не смог прочитать {names}: {why}. Содержание не придумываю — пришлите фото "
                                "страниц (их я прочитаю) или текст."), text.split("\n\nВложения:")[0], via)
        return True

    @staticmethod
    def _scan_pages(path, n=3):
        """Первые n страниц скана PDF -> [JPEG base64] для модели со зрением."""
        try:
            import ocr
            out = []
            for i in range(n):
                im = ocr.page_image(path, i)
                if im is None:
                    break
                out.append(ocr.jpeg_b64(im))
            return out
        except Exception as e:  # noqa: BLE001
            log.info("Скан %s картинками: %s", path, e)
            return []

    def _thanks(self, text):
        """«Спасибо» — коротко ответить и уснуть до имени (без окна «можно без имени» и без модели)."""
        import random
        self.follow_up_until = 0.0
        log.info("🙏 «%s» — отвечаю и сплю до имени", text)
        self._say_quick(random.choice(THANKS_REPLIES), text, then=lambda: (setattr(self, "follow_up_until", 0.0), self.play_tone("sleep")))

    def go_sleep(self, word="", media=True):
        """Замолчать и уснуть до следующего имени: без «слушаю», без продолжения разговора. Звенит будильник —
        выключить; media и слово-«стоп» — ещё и поставить музыку на паузу."""
        if self.alarm:
            self.alarm_finish("ack")
        if hasattr(self, "_turn_drop"):
            self._turn_drop()                              # ответ на паузе или недосказанная просьба — тоже всё
        self.cancel_turn()
        self.follow_up_until = 0.0
        self.set_state("idle")
        log.info("💤 «%s» — сплю до имени", word or "стоп")
        self.emit("sleep", word=word)
        self.play_tone("sleep")
        w = re.sub(r"[^\w]", "", (word or "").lower())
        if media and w in MEDIA_STOP | {"stop", "останови"}:
            threading.Thread(target=self._media_stop_word, args=(w, False), daemon=True).start()

    MEDIA_STOP_LONE_S = 1.6           # «стоп» командой — короткая фраза с тишиной вокруг, а не слово посреди разговора

    def _media_stop_heard(self, word, now, in_speech):
        """Быстрый слух (Vosk) услышал одно слово-стоп без имени, пока Лира ждёт. Своё радио — на паузу сразу, как
        раньше. Чужую музыку (плеер в другой программе) — только если и точная проверка согласна: 20.11 (владелец:
        «ложное "стой"… всегда ставит музыку на паузу… пару раз за рабочий день») Vosk с грамматикой из одних команд
        натягивал на «стой» обрывок разговора рядом. Решаем по самой фразе — когда она закончится (_media_stop_utt)."""
        if self.radio.playing:
            threading.Thread(target=self._media_stop_word, args=(word,), daemon=True).start()
            return
        uid = getattr(self, "utt_id", 0)
        last = getattr(self, "_idle_utt_last", None)
        if not in_speech and last and last[2] == uid and now - last[1] < 2.5:
            self._media_stop_check(word, last[0])        # фраза уже кончилась — звук есть
        else:
            self._media_stop_cand = (word, now, uid)     # ещё звучит — проверим, когда кончится

    def _media_stop_utt(self, pcm, now):
        """Конец любой фразы: запомнить её (для «стоп», которое быстрый слух дослышит чуть позже) и, если по ней ждёт
        решение «стоп» для чужой музыки, — отдать на проверку."""
        uid = getattr(self, "utt_id", 0)
        self._idle_utt_last = (pcm, now, uid)
        cand = getattr(self, "_media_stop_cand", None)
        if cand and cand[2] == uid and now - cand[1] < 4:
            self._media_stop_cand = None
            self._media_stop_check(cand[0], pcm)

    def _media_stop_check(self, word, pcm):
        """Чужая музыка и «стоп» без имени: фраза длиннее ~1,6 с — это разговор, в котором мелькнуло слово, не команда.
        Короткую — перепроверяет точная модель (GigaAM, если стоит; в потоке проверок), её нет — верим короткой фразе."""
        dur = len(pcm) / 2 / RATE
        if dur > self.MEDIA_STOP_LONE_S:
            log.info("«%s» внутри разговора (%.1f с) — музыку не трогаю", word, dur)
            return
        if self._stop_checker() is None:
            threading.Thread(target=self._media_stop_word, args=(word,), daemon=True).start()
            return
        if self.check_q.qsize() < 3:
            self.check_q.put(("media_stop", pcm, word))

    def _media_stop_verify(self, pcm, word):
        """Поток проверок: точная модель слышит в короткой фразе только слово-стоп (одно-два слова) — пауза; слышит
        другое («с той стороны», «постой-ка, Вань») — нет. Не проверилось — верим быстрому слуху, как раньше."""
        text = None
        try:
            text = self._stop_checker().transcribe(pcm).strip()
        except Exception as e:  # noqa: BLE001
            log.debug("проверка «%s» для музыки не удалась: %s", word, e)
        if text is not None:
            ws = re.findall(r"[\wё]+", _norm(text))
            if not ws or len(ws) > 2 or not self._stop_hit(text):
                log.info("«%s» — точная проверка слышит «%s»: музыку не трогаю", word, text[:60])
                return
        self._media_stop_word(word)

    def _media_stop_word(self, word, force=False):
        """«Пауза» / «стоп» без имени, пока играет музыка — ставим её на паузу -> True, если поставили. Если ничего
        не играет — молчим (слово могли сказать не ассистенту). force — после имени: если узнать, играет ли что-то,
        нельзя (media_playing() → None, Windows), всё равно жмём «играть/пауза»."""
        from tools import media_playing, t_media
        if self.radio.playing:                          # своё радио — сразу, без MPRIS
            st = self.radio.pause()
            log.info("⏸ «%s» — радио «%s» на паузе", word, (st or {}).get("name", ""))
            self.emit("heard", text=word.capitalize())
            self.emit("answer", text="На паузе. Продолжить — «играй».", done=True)
            return True
        playing = media_playing()
        if not (playing or (force and playing is None)):
            return False
        try:
            t_media({"action": "pause" if playing else "play_pause"}, {})
            log.info("⏸ «%s» — музыка на паузе", word)
            self.emit("heard", text=word.capitalize())
            self.emit("answer", text="Пауза.", done=True)
            return True
        except Exception as e:  # noqa: BLE001
            log.info("Пауза не получилась: %s", e)
            return False

    def _speed_cmd(self, text, via=None):
        """«Говори помедленнее», «быстрее», «не так быстро» -> True (темп сменён и сказано), иначе False."""
        m = SPEED_RX.match((text or "").strip().replace("ё", "е").replace("Ё", "Е"))
        if not m:
            return False
        who = (m.group("who") or "").lower()
        if who and not m.group("sep") and who not in ("говори", "говорите", "можно", "пожалуйста", "читай", "разговаривай"):
            names = set()                                # «Лира медленнее» — да; «машина быстрее» — не просьба о темпе
            try:
                for p in self.personas.all():
                    names |= {str(x).lower() for x in [p.get("name")] + list(p.get("aliases") or p.get("wake") or [])}
            except Exception:  # noqa: BLE001
                pass
            if who not in names:
                return False
        slower = (m.group("how") or "").lower() == "медленнее" or bool(m.group("notfast"))
        if not slower and not re.search(r"(?i)говори|разговаривай|читай", text):
            return False                                 # «быстрее!» без «говори» — скорее «поторопись», чем о темпе голоса
        v = float(self.s.get("tts", "speed") or 1.25)
        nv = round(min(1.4, max(0.7, v + (-0.15 if slower else 0.15))), 2)
        if nv == round(v, 2):
            self._say_quick("Медленнее уже некуда — это самый спокойный темп." if slower else "Быстрее уже некуда — это самый быстрый темп.", text, via)
            return True
        self.s.update({"tts": {"speed": nv}})
        log.info("🗣 Темп речи: %.2f → %.2f («%s»)", v, nv, text)
        self.emit("settings", settings=self.s.snapshot())    # студия: ползунок «Темп речи» — на новом месте
        self._say_quick("Хорошо, говорю медленнее." if slower else "Хорошо, говорю быстрее.", text, via)
        return True

    def _first_word_cmd(self, text, via=None):
        """№1282: «не начинай разговор первой», «молчи, пока не позову» — выключить приветствие при возвращении и
        предложение урока (настройка, а не обещание модели); «можешь снова заговаривать первой» — включить. -> True, если это оно."""
        t = (text or "").strip().replace("ё", "е").replace("Ё", "Е")
        if not t or len(t) > 200:
            return False
        if re.search(r"(?i)\b(?:напиши|написать|отправь|передай|скажи|сообщи|запиши|ответь|черновик)\b|:", t):
            return False                                 # «напиши Андрею: не начинай разговор…» — это текст для другого
        on = bool(FIRST_ON_RX.match(t))
        # №1354: «Я тебя звал?» сразу после её же приветствия при возвращении (5 минут) — тоже «не начинай первой»
        rebuke = not on and time.time() - float(getattr(self, "_greeted_at", 0) or 0) < 300 and bool(REBUKE_RX.search(t))
        if not on and not rebuke and not FIRST_OFF_RX.search(t):
            if not LESSON_OFF_RX.search(t) or getattr(self, "course", None) is None:
                return False
            self.course.set_offer(False)                 # «не предлагай уроки» — только курс, приветствие остаётся
            log.info("🎓 Предлагать урок: нет («%s»)", text)
            self._say_quick("Хорошо, уроков больше не предлагаю. Курс остаётся в «Обучении» — откроете, когда захотите.", text, via)
            return True
        was = self.s.get("welcome", "on") is not False
        self.s.update({"welcome": {"on": on}})
        try:
            if getattr(self, "course", None) is not None:
                self.course.set_offer(on)
        except Exception:  # noqa: BLE001
            log.debug("курс: предложение урока", exc_info=True)
        log.info("👋 Заговаривать первой: %s → %s («%s»)", "да" if was else "нет", "да" if on else "нет", text)
        self.emit("settings", settings=self.s.snapshot())
        if on:
            msg = "Хорошо: когда вернётесь к компьютеру, коротко скажу главное."
        else:
            msg = (("Простите. " if rebuke else "Хорошо: ") + "первой больше не заговорю и уроков не предложу — только когда "
                   "позовёте. Напоминания, которые вы сами поставили, прозвучат. Вернуть: «Персонажи» → «Сам замечает, что вы вернулись».")
            self._greeted_at = 0
        self._say_quick(msg, text, via)
        return True

    def _music_view(self):
        """Открыт плеер «Образы» → «Музыка» (владелец 02.12: «чтобы команды работали и там, где плеер есть управляющий»):
        сцена спрашивает спектр раз в ~0,1 с — значит, открыта последние 3 с."""
        return time.monotonic() - float(getattr(self, "_music_view_at", 0) or 0) < 3

    def _media_live(self):
        """Слова музыки без имени («дальше», «громче», «назад») слушаем: играет своё радио или открыт плеер «Образов»."""
        return bool(self.radio.playing) or self._music_view()

    def _media_ext(self, act, word):
        """Плеер «Образов» открыт, своё радио молчит — кнопка открытого плеера (как ⏮ ⏯ ⏭ на сцене)."""
        try:
            from tools_media import t_media
            said = t_media({"action": act}, {"radio": None})
        except Exception as e:  # noqa: BLE001
            log.info("«%s» — плеер не ответил: %s", word, e)
            return
        log.info("🎵 «%s» без имени — плеер на компьютере: %s", word, said)
        self.emit("heard", text=word.capitalize())
        self.emit("answer", text=str(said or word.capitalize()).rstrip(".") + ".", done=True)

    def _media_word(self, word):
        """Пока играет радио (или открыт плеер «Образов») — одно слово без имени, как у колонки: «дальше», «громче», «тише»."""
        if not self.radio.playing:
            if not self._music_view():
                return
            if word in ("громче", "погромче", "тише", "потише"):
                self._pc_cmd(word.capitalize())                  # громкость компьютера
            else:
                self._media_ext("previous" if word in ("назад", "предыдущая") else "next", word)
            return
        log.info("📻 «%s» без имени — радио", word)
        if word in ("громче", "погромче", "тише", "потише"):
            if not self._radio_step(word in ("громче", "погромче"), word.capitalize()):
                # радио уже на 100 % (или на 10 %) — владелец 02.12: «говорю „громче“ — и нет реакции»: громкость системы
                self._pc_cmd(word.capitalize())
        elif word in ("назад", "предыдущая"):
            self._music_cmd("назад")
        else:
            self._music_cmd("дальше")

    def _media_resume(self, word):
        """«Играй», «продолжи» без имени — недолго после паузы своего радио (владелец 02.12: «„Играй“ не работает»)."""
        st = self.radio.resume() if self.radio.paused and not self.radio.playing else None
        if not st:
            if self._music_view() and not self.radio.playing:
                self._media_ext("play_pause", word)           # открыт плеер «Образов» — продолжить то, что играло
            return
        log.info("▶ «%s» без имени — радио «%s» снова играет", word, st.get("name", ""))
        self.emit("heard", text=word.capitalize())
        self.emit("answer", text=f"Снова играет «{st.get('name', '')}».", done=True)
        self.emit("radio", **self.radio.status())

    def _radio_step(self, up, said):
        """Громче / тише своего радио (шаг 20%). Уже на максимуме или минимуме — False: дальше решит громкость системы."""
        v = self.radio.volume
        if (up and v >= 0.99) or (not up and v <= 0.11):
            return False
        nv = self.radio.set_volume(round(v + (0.2 if up else -0.2), 2))
        self.s.update({"audio": {"radio_volume": nv}})
        log.info("📻 Громкость радио: %d%% → %d%%", round(v * 100), round(nv * 100))
        self.emit("heard", text=said)
        self.emit("answer", text=f"Радио {'громче' if up else 'тише'}: {round(nv * 100)}%.", done=True)
        self.emit("radio", **self.radio.status())
        self.set_state("idle")
        return True

    def _direct_update(self, text, via=None):
        """«Обновись», «проверь обновления» — проверить сайт сейчас же и сказать итог, без модели (модель обещала «сейчас
        посмотрю» и не вызывала app_update). Новое скачивается и проверяется, в виджете — плашка «Доступна версия …»:
        ставит человек одним нажатием. -> True, если это была такая просьба."""
        from engine_base import UPDATE_RX
        up = getattr(self, "updater", None)
        if up is None or not UPDATE_RX.match(text or ""):
            return False

        def run():
            try:
                info = up.check(wait=False)      # 0.82.2: скачивание — в фоне, с ходом в виджете
                st = up.public()
            except Exception as e:  # noqa: BLE001
                info, st = None, {"error": str(e)}
            cur = st.get("current") or ""
            if info and not info.get("path"):
                msg = (f"Есть новая версия — {info['version']}. Скачиваю — ход видно в виджете; когда скачается, нажмите на плашку "
                       "«Доступна версия» — обновление встанет за минуту, разговор и настройки сохранятся.")
            elif info:
                msg = (f"Есть новая версия — {info['version']}, она уже скачана. Нажмите на плашку «Доступна версия» в виджете — "
                       "обновление встанет за минуту, разговор и настройки сохранятся.")
            elif st.get("error"):
                msg = "Сейчас не получилось проверить обновления — сайт не ответил. Проверю позже ещё раз; можно и в студии: «О программе» → «Проверить обновления»."
            else:
                msg = f"Обновлений нет — у вас последняя версия{(' ' + cur) if cur else ''}."
            self._say_quick(msg, text, via)
        threading.Thread(target=run, name="update-now", daemon=True).start()
        return True

    def _direct_call(self, text):
        """«Позови Лиру», «дай слово Эве», «переключись на Кодера, …» — сразу, без языковой модели."""
        m = CALL_RX.match(text)
        if not m:
            return False
        pid = self.find_persona(m.group(1))
        if not pid or pid == self.s.get("persona"):
            return False
        prev = self.personas.get(self.s.get("persona"))["name"]
        log.info("👥 %s → %s (без модели)", prev, self.personas.get(pid)["name"])
        last = next((m for m in reversed(self.history) if m.get("role") == "assistant"), None)
        if last is not None and last.get("who") == self.s.get("persona"):
            last["handoff"] = pid                     # «позови Лиру» — человек сам передаёт слово: ей — разговор справкой
        self.emit("heard", text=text)
        with self._turn_lock:
            self._cancel_locked()
        self.switch_persona(pid)
        rest = m.group(2).strip(" ,.!?:;—-")
        if len(re.sub(r"\W", "", rest)) >= 2:
            self.ask(rest)
        else:
            self.ask(f"({prev} позвал(а) тебя в разговор. Поздоровайся одной короткой фразой от себя и спроси, "
                     f"чем помочь.)", quiet=True)
        return True

    def _tool_call_persona(self, name, task=""):
        """Инструмент «позвать персонажа»: сама передача — после ответа (turn.switch_to, конец _run_turn).
        task — поручение (идея №137, Gray: «передать задачу, а не только слово — второй начинает с чистого листа»):
        уходит новому персонажу явной вводной. -> текст для модели: что сказать сейчас."""
        pid = self.find_persona(name)
        added = ""
        if not pid:
            # №715 (14.11: «попросила подключить Гастона — Лира пишет, что не понимает, о ком речь»): готовый персонаж,
            # которого ещё нет в команде, — добавить в команду и позвать
            try:
                gal = [g for g in self.personas.gallery() if not g.get("installed")]
                gid = self._match_persona(name, gal)
                if gid:
                    pid = self.personas.gallery_add(gid)
                    added = self.personas.get(pid)["name"]
                    log.info("👥 «%s» добавлен(а) в команду из готовых по просьбе", added)
                    self.emit("personas", personas=self.personas.public())
            except Exception as e:  # noqa: BLE001
                log.warning("Готовый персонаж «%s» не добавился: %s", name, e)
        if not pid:
            names = ", ".join(p["name"] for p in self.personas.all())
            ready = ", ".join(g["name"] for g in self.personas.gallery() if not g.get("installed"))
            raise ToolError(f"нет персонажа «{name}». В команде: {names}" + (f". Готовые (добавятся сами, если позвать): {ready}" if ready else ""))
        if pid == self.s.get("persona"):
            return "Это ты сам(а). Просто продолжай разговор."
        t = self.turn
        if t is not None:
            t.switch_to = pid
            t.switch_task = str(task or "").strip()[:1500]
        who = self.personas.get(pid)["name"]
        return ((f"{who} добавлен(а) в команду (студия → «Персонажи»). " if added else "")
                + f"Готово: как только ты договоришь, {who} откликнется сам(а) своим голосом" + (" и возьмётся за поручение" if task else "")
                + f". Скажи одну короткую фразу, что передаёшь слово, и не отвечай за {who}.")

    def _maybe_learn(self, said, prof):
        """Учиться на ошибках: человек поправил ассистента («нет, я же просил коротко», «опять не то») — в фоне модель выводит
        общее правило из прошлого ответа и поправки, оно ложится в «Память/Уроки.md» и дальше идёт в подсказку разговоров и
        задач (quality.learn_from_correction). Не поправка — модель отвечает НЕТ, ничего не пишется."""
        import quality as Q
        if not Q.looks_like_correction(said) or not prof:
            return
        prev = next((m.get("content") for m in reversed(self.history[:-1]) if m.get("role") == "assistant" and m.get("content")), "")
        if not prev:
            return
        if hasattr(self, "day_miss"):
            self.day_miss("correction", said, prev)         # «Ум Лиры», шаг 3 — замер: человек поправил

        def run():
            from llm import stream_chat
            ask = lambda q: "".join(stream_chat(dict(prof, max_tokens=120, temperature=0.2), "Отвечай кратко.",   # noqa: E731
                                                [{"role": "user", "content": q}]))
            try:
                rule = Q.learn_from_correction(ask, prev, said, self.workspace.root / Q.TALK_LESSONS_FILE)
            except Exception as e:  # noqa: BLE001
                log.info("📘 Урок из поправки не получился: %s", e)
                return
            if rule:
                log.info("📘 Урок из поправки: %s", rule)
                self.emit("lesson", text=rule)
        threading.Thread(target=run, name="learn", daemon=True).start()


# «Лира, смени образ», «надень локоны», «образ „Шёлк“», «выбирай образ сама», «верни обычный образ» (1.0.55)
# 21.11 (владелец: «Смени облик» — ответ «не могу сменить собственный облик», позвала персонажа): говорят не только «образ»
LOOK_W = r"(?:образ\w*|облик\w*|внешност\w*|наряд\w*|прич[её]ск\w*)"
LOOK_RX = re.compile(r"(?i)^(?:[а-яё]+,?\s+)?(?:(?P<next>(?:(?:смени|поменяй|измени|другой|другую|новый|новую|следующий|следующую)\s+"
                     r"(?:(?:свой|свою|себе)\s+)?" + LOOK_W + r")|переоденься)"
                     r"|(?P<auto>(?:выбирай|меняй|подбирай)\s+" + LOOK_W + r"\s+(?:сама?|по\s+(?:сезону|погоде|времени))"
                     r"|" + LOOK_W + r"\s+(?:сама?|по\s+сезону))"
                     r"|(?P<plain>(?:верни|сними)\s+(?:обычн\w+\s+" + LOOK_W + r"|" + LOOK_W + r")|обычн\w+\s+" + LOOK_W + r")"
                     r"|(?:надень|переоденься\s+в|образ|облик)\s+[«\"]?(?P<name>[а-яё]+))[»\".!? ]*$")


class LookMixin:
    def set_look(self, pid, look=None, auto=None):
        """Образ персонажа: look — id или "" (обычный), "next" — следующий по кругу; auto — «Сама — по времени дня».
        Хранится в настройках (looks: {pid: {look, auto}}), персонажи заново — окнам. -> public-персонаж или None."""
        p = self.personas.get(pid)
        cur = next((x for x in self.personas.public() if x["id"] == p["id"]), None)
        if not cur or not cur.get("looks"):
            return None
        all_ = self.s.get("looks") or {}
        pref = dict(all_.get(p["id"]) or {})
        ids = [x["id"] for x in cur["looks"]]
        if look == "next":
            look = ids[(ids.index(cur.get("look") or "") + 1) % len(ids)]
            auto = False
        if look is not None and look in ids:
            pref["look"] = look
            if auto is None:
                pref["auto"] = False
        if auto is not None:
            pref["auto"] = bool(auto)
        self.s.update({"looks": {**all_, p["id"]: pref}})
        pub = self.personas.public()
        self.emit("personas", personas=pub)
        return next((x for x in pub if x["id"] == p["id"]), None)

    def _direct_look(self, text, via=None):
        """Смена образа словами — сразу, без модели. -> True, если это была такая просьба."""
        m = LOOK_RX.match((text or "").strip())
        if not m:
            return False
        pid = self.s.get("persona")
        cur = next((x for x in self.personas.public() if x["id"] == pid), None)
        if not cur or not cur.get("looks"):
            return False
        names = {x["name"].lower(): x["id"] for x in cur["looks"]}
        if m.group("next"):
            q = self.set_look(pid, "next")
        elif m.group("auto"):
            q = self.set_look(pid, auto=True)
        elif m.group("plain"):
            q = self.set_look(pid, "")
        else:
            w = m.group("name").lower().replace("ё", "е")         # «шелковый» — «Шёлк», «домашний» — «Дома»
            hit = next((i for n, i in names.items() if n.replace("ё", "е")[:3] == w[:3]), None)
            if hit is None:
                return False
            q = self.set_look(pid, hit)
        if not q:
            return False
        name = next((x["name"] for x in q["looks"] if x["id"] == q.get("look")), "Обычная")
        msg = ("Хорошо, образ буду выбирать сама — каждый час новый. Сейчас — «" + name + "».") if q.get("look_auto") \
            else ("Вернула обычный образ." if not q.get("look") else f"Готово — образ «{name}».")
        self._say_quick(msg, text, via)
        return True
