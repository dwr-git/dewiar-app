"""Стенд владельца 08.12 (×5, облако Dewiar, судья Gemini): «Журнал хода», родная история действий, обязательное действие после
обещания и правила только к действиям хода — вместе не хуже ни в одной группе (210 прогонов: 187 → 193). С 1.1.55 они "auto":
включены у облака Dewiar, где измерены; у своей модели и сервиса по ключу — как раньше, пока не измерим. Один раз
переключаем всем, кто хранил «false» из умолчаний; выбор человека дальше сохраняется."""
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


import settings as ST  # noqa: E402
from answer_prompt import PromptMixin  # noqa: E402

KEYS = PromptMixin.QUALITY_SWITCHES
ok(set(KEYS) == {"history_native", "force_call", "rules_with_tools"}, "три переключателя стенда (turnlog — в коде с 1.2.10)")
ok(all(ST.DEFAULTS["llm"][k] == "auto" for k in KEYS), "по умолчанию — auto")

CLOUD = {"cloud": True, "model": "chat", "kind": "openai"}
OWN = {"kind": "openai", "base_url": "http://127.0.0.1:11434/v1", "model": "qwen3"}
KEY = {"kind": "openai", "base_url": "https://routerai.ru/api/v1", "model": "deepseek"}


class S:
    def __init__(self, v):
        self.v = v

    def get(self, *k, default=None):
        return self.v if k[0] == "llm" and k[1] in KEYS else default


class E(PromptMixin):
    def __init__(self, v, prof):
        self.s, self.prof = S(v), prof

    def persona_llm(self):
        return self.prof


for k in KEYS:
    ok(E("auto", CLOUD)._llm_switch(k) is True, f"{k}: auto у облака Dewiar — включён")
    ok(E("auto", OWN)._llm_switch(k) is False and E("auto", KEY)._llm_switch(k) is False, f"{k}: auto у своей модели и ключа — выключен")
    ok(E(True, OWN)._llm_switch(k) is True and E(False, CLOUD)._llm_switch(k) is False, f"{k}: True/False — всегда/никогда")
    ok(E("auto", OWN)._llm_switch(k, CLOUD) is True, f"{k}: профиль хода важнее общего")


e = E("auto", OWN)
e._turn_prof = CLOUD
ok(e._llm_switch("history_native") is True, "мозг хода (_turn_prof) важнее мозга персонажа: облако упало → запасной, пробный")
e = E("auto", CLOUD)
e._turn_prof = OWN
ok(e._llm_switch("rules_with_tools") is False, "ход идёт запасной своей моделью — опыты выключены, как и при подгрузке групп")
src_a = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok(src_a.count("self._turn_prof = prof") == 2, "мозг хода запоминается при сборке хода и при переходе на запасной")


class Broken(E):
    def persona_llm(self):
        raise RuntimeError("нет мозга")


ok(Broken("auto", None)._llm_switch("history_native") is False, "мозга нет — выключено, без падения")

# переключаем один раз: «false» из умолчаний до 1.1.55 -> auto; после — выбор человека
d = Path(tempfile.mkdtemp())
p = d / "settings.json"
p.write_text(json.dumps({"llm": {k: False for k in KEYS}}), encoding="utf-8")
s = ST.Settings(p)
ok(all(s.get("llm", k) == "auto" for k in KEYS) and s.get("llm", "quality_v") == 1, "старые настройки с false — auto (один раз)")
p.write_text(json.dumps({"llm": {"history_native": True, "force_call": False}}), encoding="utf-8")
s = ST.Settings(p)
ok(s.get("llm", "history_native") is True and s.get("llm", "force_call") == "auto", "явное True (правили руками) миграция не трогает")
p.write_text(json.dumps({"llm": dict({k: False for k in KEYS}, quality_v=1)}), encoding="utf-8")
s = ST.Settings(p)
ok(all(s.get("llm", k) is False for k in KEYS), "выключил сам после переключения — так и остаётся")

# все места, где читаются переключатели, — через _llm_switch
src = "".join((ROOT / f"core/{f}").read_text(encoding="utf-8") for f in ("engine.py", "engine_answer.py", "answer_prompt.py"))
for k in KEYS:
    ok(f'self.s.get("llm", "{k}") is True' not in src and (f'self._llm_switch("{k}"' in src or f'PromptMixin._llm_switch(self, "{k}"' in src),
       f"{k}: читается через _llm_switch")

print("\nИТОГ:", "всё прошло" if not fails else f"провалов {len(fails)}")
sys.exit(1 if fails else 0)
