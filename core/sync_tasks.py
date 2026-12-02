"""Синхронизация — задачи между устройствами (часть Sync, чистое ядро 1.0.16): просьбы с телефона, файлы-результаты,
задача другому своему устройству."""
import httpx
import time
import uuid
from sync_base import log, SyncError, TASKS_SHOWN, _version
import sync_base as SB  # подменяемые в проверках имена — через основу


class TasksMixin:
    def _task_want(self, iid, d):
        """С телефона: «Удалить задачу», «Остановить», ответ на её вопрос (24.10, владелец: «Лира замучила напоминанием
        про задачу „Исследование“… попросил удалить — она не умеет, на телефоне не понятно, где удалить»). Телефон кладёт
        в облако запись задачи с want; задача не наша (другого компьютера) — молчим. Удалили — следующий снимок без неё,
        облако её забывает, телефон тоже."""
        tasks = getattr(self.host, "tasks", None)
        if tasks is None or iid not in tasks.tasks:
            return
        want = d.get("want")
        try:
            if want == "delete":
                title = tasks.tasks[iid].title
                tasks.delete(iid)
                log.info("🔄 Задача «%s» удалена с телефона", title)
            elif want == "stop":
                tasks.stop(iid)
            elif want == "answer" and str(d.get("text") or "").strip():
                tasks.answer(iid, str(d.get("text"))[:4000])
        except (KeyError, ValueError) as e:
            log.info("🔄 Задача с телефона (%s): %s", want, e)

    def _upload_outputs(self, url, token):
        """Файлы-результаты законченных задач (показанные show, до 10 МБ) — в облако (?p=/files), один раз каждый:
        телефон открывает и сохраняет их из «Задач» и из разговора. Облако старое (нет /files) — не пробуем сутки."""
        tasks = getattr(self.host, "tasks", None)
        if tasks is None or time.time() < float(self.state.get("files_off_until") or 0):
            return
        for t in list(tasks.tasks.values())[-TASKS_SHOWN * 2:]:
            if t.data.get("status") not in ("done", "failed", "stopped") or not t.data.get("outputs"):
                continue
            sent = t.data.setdefault("cloud_files", {})
            files, changed = [], False
            for o in (t.data.get("outputs") or [])[-8:]:
                p = t.dir / str(o.get("path") or "")
                try:
                    st = p.stat()
                except OSError:
                    continue
                if st.st_size > 10 * 1024 * 1024:
                    continue
                key = f"{o.get('path')}|{st.st_size}|{int(st.st_mtime)}"
                if key not in sent:
                    try:
                        r = httpx.post(url, params={"p": "/files", "name": p.name}, content=p.read_bytes(),
                                       headers={"Authorization": "Bearer " + token}, timeout=120)
                    except (httpx.HTTPError, OSError) as e:
                        log.info("Файл задачи не отправлен: %s", e)
                        return
                    if r.status_code == 404:
                        self.state["files_off_until"] = time.time() + 86400
                        return
                    if r.status_code >= 400:
                        continue
                    try:
                        sent[key] = r.json()["id"]
                    except (ValueError, KeyError):
                        continue
                    changed = True
                files.append({"name": p.name, "id": sent[key], "size": st.st_size, "title": str(o.get("title") or p.stem)[:120]})
            if changed or t.data.get("files") != files:
                t.data["files"] = files
                t.save()

    def _claim_tasks(self, url, headers, idx):
        """Задачи с телефона, увиденные в этом обмене: записать в облако taken_by с prev (версия, которую видели).
        Облако приняло — задача наша: создаём; отклонило (lost) — её уже взял другой компьютер. В следующем снимке
        записи нет — run_once пошлёт удаление, как и раньше."""
        claims, self._claims = self._claims, {}
        if not claims:
            return
        h = self.host
        now = int(time.time() * 1000)
        body = {"since": int(self.state.get("rev") or 0), "device": self.state["device"], "name": h.device_name(), "kinds": ["taskreq"],
                "changes": [{"kind": "taskreq", "id": iid, "data": dict(d, taken_by=self.state["device"]), "updated": now, "prev": prev}
                            for iid, (d, prev) in claims.items()]}
        try:
            r = httpx.post(url + "?p=/sync", json=body, headers=headers, timeout=30)
            lost = set(r.json().get("lost") or ()) if r.status_code < 400 else None
        except (httpx.HTTPError, ValueError):
            lost = None
        for iid, (d, prev) in claims.items():
            key = "taskreq:" + iid
            if lost is None:                                  # облако не ответило — попробуем занять в следующий обмен
                self._claims[iid] = (d, prev)
                idx.pop(key, None)
                continue
            if key in lost:                                   # уже взял другой компьютер
                idx[key] = {"h": None, "u": prev, "skip": True}
                self._q_seen(iid, add=True)
                continue
            idx[key] = {"h": None, "u": now}
            if self._q_seen(iid, add=True):                   # эту задачу этот компьютер уже взял по Wi-Fi — второй раз не начинаем
                log.info("🔄 Задача с телефона %s уже взята по Wi-Fi — второй раз не начинаю", iid)
                continue
            self._start_task(d, iid)

    PRINT_KEEP = 3 * 86400               # итог печати с телефона виден там в «Сделанном» трое суток

    def _start_task(self, d, iid=None):
        """Задача с телефона (или другого устройства) — в «Задачи» этого компьютера. -> задача или None.
        print — «распечатай» с телефона (идея №492): не задача для модели, а печать файла из «Облака Лиры» (_print_job)."""
        h = self.host
        try:                                                 # №507: сколько шла с телефона (ts — миллисекунды телефона)
            lag = time.time() - float(d.get("ts") or 0) / 1000
            if 0 <= lag < 30 * 86400 and d.get("ts"):
                log.info("🔄 С телефона дошло за %s", f"{lag:.0f} с" if lag < 120 else f"{lag / 60:.0f} мин")
                if hasattr(h, "health_lag"):
                    h.health_lag("task", lag)
        except (TypeError, ValueError):
            pass
        if isinstance(d.get("print"), dict) and d["print"].get("id"):
            import threading
            threading.Thread(target=self._print_job, args=(d, iid or str(d.get("ts") or time.time())), name="print", daemon=True).start()
            return None
        goal = str(d.get("goal") or d.get("title") or "").strip()
        try:
            who = str(d.get("from") or "").strip()[:40]
            t = h.tasks.create(str(d.get("title") or goal[:50]), goal + (f"\n\n(Задачу поставили с устройства «{who}».)" if who else "\n\n(Задачу поставили с телефона — результат он увидит.)"))
        except (OSError, ValueError, AttributeError) as e:     # не роняем весь обмен из-за одной задачи
            log.warning("Задача с телефона не создалась: %s", e)
            return None
        log.info("🔄 Задача с телефона: «%s»", t.title)
        try:
            h.push("Задача с " + (f"«{who}»" if who else "телефона"), f"Взялся: «{t.title}». Ход — в «Задачах», на телефоне тоже.", telegram=False)
        except Exception:  # noqa: BLE001
            pass
        return t

    def _print_job(self, d, iid):
        """Идея №492 (владелец 02.12: «прикрепил Лире PDF на телефоне, написал „распечатай“ — она синхронизировалась с моим
        компьютером и отдала документ на печать»). Файл — в «Облаке Лиры» шифром (телефон: printOnPc): скачать, положить во
        «Входящие», напечатать на принтере по умолчанию (printer.py), убрать из облака (он нужен был только для печати) и
        сказать телефону итог — записью задачи «Печать: …» (готово / не вышло), как у задач с телефона."""
        import printer as PR
        from pathlib import Path
        pr, h = d["print"], self.host
        name = Path(str(pr.get("name") or "файл")).name[:120] or "файл"
        rec = {"title": f"Печать: {name}", "goal": f"Распечатать «{name}» с телефона", "at": int(time.time())}
        try:
            drv = getattr(h, "drive", None)
            why = drv.ready() if drv is not None else "nokey"          # "" — можно; иначе почему нельзя
            if why:
                raise ValueError("на компьютере не подключено «Облако Лиры» — " + ("включите шифрование синхронизации" if why == "e2e"
                                                                              else "нужен вход в Dewiar"))
            rem, _ = drv.remote()
            info = rem.get(str(pr["id"]))
            if not info:
                raise ValueError("файл не дошёл до облака — отправьте его ещё раз")
            data = drv.download(str(pr["id"]), info)
            inbox = h.workspace.ensure() / "Входящие"
            inbox.mkdir(parents=True, exist_ok=True)
            dst, n = inbox / name, 2
            while dst.exists():
                dst, n = inbox / f"{Path(name).stem} ({n}){Path(name).suffix}", n + 1
            dst.write_bytes(data)
            r = PR.print_file(dst, pr.get("copies") or 1)
            pg = f", страниц: {r['pages']}" if r.get("pages") else ""
            if r["ok"]:
                rec.update(status="done", result=f"Отправила «{name}» на принтер «{r['printer']}»{pg}.")
            else:
                rec.update(status="done", result=f"«{name}» открыт на компьютере — для печати нажмите там Ctrl+P (у этого файла "
                                                 f"в Windows нет программы, которая печатает сама).")
            try:
                drv._req("POST", "/drive/del", json_body={"id": str(pr["id"])})      # файл был нужен только для печати
            except Exception as e:  # noqa: BLE001
                log.info("🖨 Файл печати из облака не убран: %s", e)
        except Exception as e:  # noqa: BLE001 — итог телефону важнее: любая беда — честным «не вышло»
            rec.update(status="failed", error=str(e)[:300])
        log.info("🖨 Печать с телефона «%s»: %s", name, rec.get("result") or rec.get("error"))
        with self._lock:
            self.state.setdefault("printed", {})[iid] = rec
        try:
            h.push("Печать с телефона", rec.get("result") or "Не вышло: " + rec.get("error", ""), telegram=False, quiet=True)
        except Exception:  # noqa: BLE001
            pass
        self.soon.set()

    def _snap_printed(self, out):
        """Итоги печати с телефона — записями задач (телефон покажет уведомление и «Сделанное»), трое суток."""
        pr = self.state.get("printed") or {}
        now = time.time()
        for iid in [i for i, x in pr.items() if now - int(x.get("at") or 0) > self.PRINT_KEEP]:
            pr.pop(iid, None)
        import datetime as dt
        for iid, x in pr.items():
            at = dt.datetime.fromtimestamp(int(x.get("at") or now)).isoformat(timespec="seconds")
            out["task:" + iid] = {"title": x.get("title", ""), "status": x.get("status", "failed"), "goal": x.get("goal", ""),
                                  "result": x.get("result", ""), "error": x.get("error", ""), "question": "", "activity": "",
                                  "updated": at, "created": at, "outputs": [], "files": []}

    def send_taskreq(self, data, sender=None, iid=None, updated=None):
        """Задача другому своему устройству («сделай на рабочем компьютере…», 0.56): запись taskreq сразу в облако.
        data — {title, goal, to (id компьютера) или cloud}; от кого — имя этого (или sender — телефон, чью задачу этот
        компьютер пересылает с Wi-Fi). Шифрование включено — запечатана (кроме задачи для облака: её читает сервер).
        iid и updated — повтор той же задачи (ответ облака потерялся): та же запись, с prev — если её уже занял тот
        компьютер, облако её не перепишет (lost), и второй раз он не возьмётся. -> id"""
        token, link, url = self.host.credentials()
        if not token:
            raise SyncError("нет входа в Dewiar — задачу другому устройству не передать")
        iid = iid or "p" + uuid.uuid4().hex[:12]
        upd = int(updated or SB._now_ms())
        d = dict(data, ts=upd, **{"from": str(sender or self.host.device_name())[:40]})   # sender — пересылаем чужую (телефона по Wi-Fi)
        ek = self.e2e_key()
        body_data = SB._seal(ek, d) if ek and self._sealable("taskreq", iid, d) else d
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        if link and link != token:
            headers["X-Sync-Link"] = link
        body = {"since": int(self.state.get("rev") or 0), "device": self.state["device"], "name": self.host.device_name(), "app": "pc", "ver": _version(),
                "kinds": ["taskreq"], "changes": [{"kind": "taskreq", "id": iid, "data": body_data, "updated": upd}]}
        if updated:
            body["changes"][0]["prev"] = upd
        try:
            r = httpx.post(url + "?p=/sync", json=body, headers=headers, timeout=30)
        except httpx.HTTPError as e:
            raise SyncError(f"облако не ответило: {e}") from e
        if r.status_code >= 400:
            raise SyncError(f"облако ответило {r.status_code}")
        with self._lock:                                # своё не забирать обратно как чужую задачу
            self.state.setdefault("idx", {})["taskreq:" + iid] = {"h": None, "u": body["changes"][0]["updated"], "skip": True}
            self._save()
        return iid
