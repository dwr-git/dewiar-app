"""Длинный разговор: о чём говорили час назад, ассистент не забывает.

Последние реплики (llm.history_turns, по умолчанию 8 пар) уходят модели дословно. Всё, что раньше, сама модель в фоне
сворачивает в краткое содержание разговора — темы, факты и числа, решения и договорённости, что просили и что сделано,
открытые вопросы, на чём остановились. Содержание идёт в системную подсказку, поэтому подсказка не растёт с длиной
разговора, а важное из начала не теряется. Разговор переживает перезапуск программы (STATE_DIR/conversation.json) и
заканчивается после долгой тишины (llm.history_reset_seconds, по умолчанию 8 часов) или словами «начнём новый разговор».
Перерыв дольше 20 минут модель видит («перерыв 45 мин») — новая просьба не путается с прежней темой.

Сцена разговора («Ум Лиры», шаг 1; владелец 20.11: «максимально важное»; переключатель llm.scene_on: авто — у облака Dewiar):
живой лист на полстраницы — цель сейчас, что решили и что известно, что ассистент обещал, чего ждём от человека, открытые
вопросы. Пишет модель в фоне после ответа (не задерживает голос), идёт в справку к вопросу (turn_note), а не в системную
подсказку — кэш облака цел. Замер — экзамен «Понимание ситуации» (стенд llm.scene_on=true); всем — только если лучше.
"""
import json
import logging
import re
import threading
import time
from pathlib import Path

log = logging.getLogger("dewiar.conversation")
SUMMARY_MAX = 3000            # символов: содержание — сжатое, не стенограмма
PAUSE = 20 * 60               # перерыв, о котором стоит сказать модели
MARGIN = 4                    # сворачиваем, когда сверх окна накопилось столько пар реплик

SUMMARIZE = (
    "Ты ведёшь краткое содержание долгого разговора голосового ассистента с пользователем — чтобы ассистент не забыл "
    "важное из начала. Обнови содержание по новым репликам: о чём говорили; факты, имена, числа, даты; решения и "
    "договорённости; что пользователь просил и что сделано; открытые вопросы; на чём остановились. Пиши по-русски, "
    "коротко, пунктами, от третьего лица («Пользователь…», «Ассистент…»). Ничего не выдумывай и не добавляй советов. "
    "Не больше 18 пунктов, самое старое и мелкое — сокращай. Верни только содержание, без вступлений.")

SCENE_MAX = 900              # символов: сцена — ориентир, не пересказ
SCENE = (
    "Ты ведёшь «сцену» разговора голосового ассистента с пользователем — короткий лист, по которому ассистент сразу "
    "понимает, где они сейчас. Обнови сцену по последним репликам. Ровно эти строки, каждая — коротко, по-русски:\n"
    "Цель сейчас: чего пользователь добивается в этом разговоре (одна фраза).\n"
    "Известно и решено: факты, имена, числа, предпочтения пользователя, варианты с их номерами («1 — паста, 2 — суп»), "
    "поправки (что заменили на что).\n"
    "Ассистент обещал: что ассистент сказал, что сделает или к чему вернётся (или «—»).\n"
    "Ждём от пользователя: что пользователь обещал уточнить (или «—»).\n"
    "Открыто: о чём ещё не договорились; если пользователь отвлёкся на другое — к какой теме вернуться.\n"
    "Ничего не выдумывай, без советов и оценок. Верни только эти пять строк.")

NEW_RX = re.compile(r"^(?:давай(?:те)?\s+)?(?:начн(?:ем|ём|и)|начать)\s+(?:новый\s+разговор|разговор\s+заново|сначала|заново|с\s+чистого\s+листа)$|"
                    r"^(?:забудь|сотри|очисти)\s+(?:наш\s+|этот\s+|весь\s+)?разговор$|^новый\s+разговор$|^новая\s+тема$")


def is_new_conversation(text):
    """«Начнём новый разговор», «забудь разговор», «Лира, новая тема»."""
    t = " ".join(re.sub(r"[^\w\s-]", " ", (text or "").lower().replace("ё", "е")).split())
    t = re.sub(r"\s+пожалуйста$", "", t)
    return bool(NEW_RX.match(t) or NEW_RX.match(re.sub(r"^\S+\s+", "", t)))


class Conversation:
    def __init__(self, path):
        self.path = Path(path)
        self.summary = ""
        self.scene = ""                # сцена разговора (llm.scene_on): цель, известное, обещания, открытое — scene_update()
        self._scene_busy = threading.Event()
        self.turns = 0                 # сколько пар реплик было в этом разговоре (вместе со свёрнутыми)
        self.folded = 0                # сколько из них — в содержании
        self.started = 0.0
        self.last = 0.0                # время последней реплики (по часам, переживает перезапуск)
        self._lock = threading.Lock()
        self._busy = False
        self._restored = []
        self.archive_to = None         # (имя, текст) -> записать законченный разговор в «Память/Разговоры» (engine.py)
        self._load()

    # ---------- хранение ----------
    def archive_pending(self):
        """Разговор, который кончился, пока программа была выключена (restored), — в архив, когда папка ассистента готова."""
        pend, self._pending = getattr(self, "_pending", None), None
        if not pend:
            return False
        keep = (self.summary, self.started, self.last)
        self.summary, self.started, self.last = pend[0], pend[1], pend[2]
        try:
            return self.archive(pend[3])
        finally:
            self.summary, self.started, self.last = keep

    def archive(self, history=()):
        """Разговор кончился (долгая тишина, «новый разговор») — его содержание и последние реплики в «Память/Разговоры»
        (владелец 12.11: «как я с тобой в одной беседе два месяца — ответы не деградируют, ты хранишь и делаешь пометки»).
        Раньше содержание просто стиралось; теперь его находит поиск по записям (recall): «о чём мы говорили во вторник?».
        Короткие разговоры (меньше 3 пар и без содержания) не архивируются."""
        f = self.archive_to
        if not callable(f):
            return False
        tail = [m for m in history or () if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
        if not self.summary and len(tail) < 6:
            return False
        lines = []
        if self.summary.strip():
            lines += ["## Кратко", "", self.summary.strip(), ""]
        if tail:
            lines += ["## Последние реплики", ""] + [f"- **{'Человек' if m['role'] == 'user' else 'Ассистент'}:** "
                                                     f"{re.sub(chr(10) + '+', ' ', m['content']).strip()[:600]}" for m in tail[-16:]]
        when = time.localtime(self.started or self.last or time.time())
        try:
            f(time.strftime("%Y-%m-%d %H%M", when), f"# Разговор {time.strftime('%d.%m.%Y %H:%M', when)}\n\n" + "\n".join(lines) + "\n")
            return True
        except Exception as e:  # noqa: BLE001
            log.info("Разговор не записался в «Память/Разговоры»: %s", e)
            return False
    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self.summary = str(d.get("summary") or "")
        self.scene = str(d.get("scene") or "")
        self.turns, self.folded = int(d.get("turns") or 0), int(d.get("folded") or 0)
        self.started, self.last = float(d.get("started") or 0), float(d.get("last") or 0)
        self._restored = [m for m in d.get("history") or [] if isinstance(m, dict) and m.get("role") in ("user", "assistant")
                          and isinstance(m.get("content"), str)]

    def restored(self, max_age):
        """История с прошлого запуска, если разговор ещё не закончился (тишина не дольше max_age секунд); отдаётся
        один раз. Закончился — состояние сбрасывается, файл перезапишет первое сохранение."""
        if not self.last or time.time() - self.last > max_age:
            if self.last and (self.summary or len(self._restored) >= 6):   # кончился, пока программа была выключена —
                self._pending = (self.summary, self.started, self.last, list(self._restored))   # в архив, когда готова папка
            self.reset(save=False)
            return []
        h, self._restored = self._restored, []
        return h

    def reload(self):
        """Беседа «Чата» сменилась (chatlog.thread_open/thread_new): conversation.json уже другой — прочитать его и
        продолжить ту беседу. -> её история (дословные реплики). Открыли — значит, разговор идёт: «долгую тишину» не
        считаем (иначе старая беседа обнулилась бы на первом же вопросе)."""
        with self._lock:
            self.summary, self.turns, self.folded, self.started, self.last = "", 0, 0, 0.0, 0.0
            self.scene = ""
        self._restored = []
        self._load()
        h, self._restored = self._restored, []
        if self.last:
            self.last = time.time()
        return h

    def save(self, history):
        """conversation.json: содержание, счётчики и до 80 последних текстовых сообщений (role, content, who, model)."""
        d = {"summary": self.summary, "scene": self.scene, "turns": self.turns, "folded": self.folded, "started": self.started, "last": self.last,
             "history": [{k: v for k, v in m.items() if k in ("role", "content", "who", "model", "relay")} for m in history
                         if isinstance(m.get("content"), str)][-80:]}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
        except OSError as e:
            log.info("Разговор не сохранился: %s", e)

    def reset(self, save=True):
        with self._lock:
            self.summary, self.turns, self.folded, self.started, self.last = "", 0, 0, 0.0, 0.0
            self.scene = ""
        if save:
            self.save([])

    # ---------- ход разговора ----------
    def expired(self, max_age):
        return bool(self.last) and time.time() - self.last > max_age

    def touch(self, history, pairs=1):
        """Отметить новые реплики (pairs пар) и сохранить разговор."""
        now = time.time()
        if not self.started:
            self.started = now
        self.last = now
        self.turns += pairs
        self.save(history)

    def prompt(self):
        """Кусок системной подсказки: содержание раньше сказанного. Только то, что меняется редко (при свёртке), — без
        минут и счётчиков: подсказка должна оставаться той же от вопроса к вопросу, иначе свой сервер модели не может
        переиспользовать уже прочитанное и перечитывает её целиком (отзыв 19.10: «на своём сервере долго отвечает»).
        Сколько идёт разговор и был ли перерыв — turn_note(), в справке к самому вопросу."""
        if not self.summary:
            return ""
        return ("\n\nЭто продолжение долгого разговора. Раньше в нём было (кратко):\n" + self.summary.strip()
                + "\nОпирайся на это, если пользователь возвращается к прежнему, — не переспрашивай то, что уже известно. "
                "Последние реплики — ниже, дословно.")

    def turn_note(self):
        """Меняющееся о разговоре — в справку к вопросу: сколько идёт и был ли перерыв перед этим сообщением."""
        out = []
        if self.summary:
            mins = int((time.time() - self.started) / 60) if self.started else 0
            out.append("Разговор идёт " + (f"{mins // 60} ч {mins % 60} мин" if mins >= 60 else f"{mins} мин") + f", {self.turns} реплик.")
        if self.last:
            gap = time.time() - self.last
            if gap > PAUSE:
                g = int(gap / 60)
                out.append((f"Перед этим сообщением в разговоре был перерыв {g // 60} ч {g % 60} мин" if g >= 60 else
                            f"Перед этим сообщением в разговоре был перерыв {g} мин")
                           + ". Если новая просьба не связана с прежней темой — просто выполни её, не возвращаясь к старому.")
        return " ".join(out)

    def scene_note(self):
        """Сцена — в справку к вопросу (если включена и уже есть)."""
        if not self.scene:
            return ""
        return ("Сцена разговора (ориентир; дословные реплики — выше, они главнее): " + self.scene.strip().replace("\n", "; ")
                + ". Короткие отсылки («второй вариант», «ей», «продолжим», «а если…») понимай по ней, не переспрашивая.")

    def scene_due(self, history):
        """Обновлять ли сцену: в разговоре уже есть пара реплик и обновление не идёт."""
        return len(history) >= 2 and not self._scene_busy.is_set()

    def scene_wait(self, timeout):
        """Подождать, пока допишется сцена (экзамен: следующий шаг сразу после ответа). Людям — 0: голос не ждёт."""
        if timeout and self._scene_busy.is_set():
            t = time.time() + timeout
            while self._scene_busy.is_set() and time.time() < t:
                time.sleep(0.1)

    def scene_update(self, history, ask_model, pairs=6):
        """Обновить сцену по последним pairs парам реплик (и содержанию начала). Вызывать в фоне. -> True, если обновили."""
        if self._scene_busy.is_set():
            return False
        self._scene_busy.set()
        try:
            started = self.started
            lines = []
            for m in history[-2 * pairs:]:
                who = "Пользователь" if m.get("role") == "user" else "Ассистент"
                lines.append(f"{who}: {str(m.get('content', ''))[:1200]}")
            if not lines:
                return False
            msg = ((("Содержание раньше:\n" + self.summary.strip() + "\n\n") if self.summary else "")
                   + (("Сцена до сих пор:\n" + self.scene.strip() + "\n\n") if self.scene else "")
                   + "Последние реплики:\n" + "\n".join(lines))
            text = (ask_model(SCENE, [{"role": "user", "content": msg[-12000:]}]) or "").strip()
            text = re.sub(r"^\s*сцена[^\n:]*:\s*\n", "", text, flags=re.I).strip()
            if len(text) < 20 or self.started != started:          # пусто — или пока писали, разговор начали заново
                return False
            with self._lock:
                self.scene = text[:SCENE_MAX]
            log.info("🎬 Сцена разговора обновлена (%d символов)", len(self.scene))
            return True
        except Exception as e:  # noqa: BLE001
            log.info("Сцена разговора не обновилась (%s)", e)
            return False
        finally:
            self._scene_busy.clear()

    def window(self, history, turns):
        """Что отдать модели дословно: всё ещё не свёрнутое, но не больше окна с запасом (если свернуть не вышло)."""
        return history[-2 * (turns + 2 * MARGIN):]

    def needs_fold(self, history, turns):
        """Сверх окна накопилось MARGIN пар — пора сворачивать (сворачиваем пачкой, а не после каждой реплики)."""
        return len(history) > 2 * (turns + MARGIN) and not self._busy

    def fold(self, history_ref, turns, ask_model):
        """Свернуть старые реплики в содержание. history_ref() -> текущий список (общий с ядром);
        ask_model(system, messages) -> текст. Вызывать в фоне. -> сколько реплик свернули.
        Свёрнутые реплики удаляются из того же списка (del cur[...]), только если пока шёл запрос модели его начало
        не изменилось; при любой неудаче реплики остаются как были."""
        with self._lock:
            if self._busy:
                return 0
            self._busy = True
        try:
            h = history_ref()
            keep = 2 * turns
            old = h[:-keep] if keep else list(h)
            if len(old) < 2:
                return 0
            lines = []
            for m in old:
                who = "Пользователь" if m.get("role") == "user" else "Ассистент"
                lines.append(f"{who}: {str(m.get('content', ''))[:1500]}")
            msg = (("Содержание разговора до сих пор:\n" + self.summary.strip() + "\n\n") if self.summary else "") + \
                "Новые реплики:\n" + "\n".join(lines)
            text = (ask_model(SUMMARIZE, [{"role": "user", "content": msg[-24000:]}]) or "").strip()
            text = re.sub(r"^\s*(?:Краткое\s+)?содержание[^\n:]*:\s*", "", text, flags=re.I).strip()   # модели любят «Содержание:»
            if len(text) < 20:
                log.info("Разговор: модель не вернула содержание — оставляю реплики как есть")
                return 0
            cur = history_ref()
            if len(cur) < len(old) or any(a is not b for a, b in zip(cur, old)):
                return 0                                   # пока сворачивали, разговор начали заново
            try:                                           # числа, имена с цифрами, ссылки из прежнего содержания не теряем
                from quality import keep_facts
                text = keep_facts(self.summary, text, head="Из прежнего содержания")
            except Exception:  # noqa: BLE001
                pass
            with self._lock:
                self.summary = text[:SUMMARY_MAX]
                self.folded += len(old) // 2
            del cur[:len(old)]
            self.save(cur)
            log.info("🧵 Разговор: %d реплик свёрнуто в содержание (%d символов), дословно — %d", len(old), len(self.summary), len(cur))
            return len(old)
        except Exception as e:  # noqa: BLE001
            log.info("Разговор: свернуть не вышло (%s) — оставляю реплики как есть", e)
            return 0
        finally:
            self._busy = False

    def public(self, history):
        return {"turns": self.turns, "folded": self.folded, "verbatim": len(history) // 2, "summary": self.summary, "scene": self.scene,
                "started": int(self.started), "last": int(self.last)}
