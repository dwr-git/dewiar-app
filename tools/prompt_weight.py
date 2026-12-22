#!/usr/bin/env python3
"""Вес системной части подсказки без модели (веха 1.3, шаг 1.2.1 → 1.2.2 «Короткая подсказка»): поднимает ядро с пустой
папкой и моделью-заглушкой, берёт подсказку целиком (ctx_view — та же, что уходит модели) и раскладывает её по кускам:
сколько токенов весит каждый абзац правил и откуда он. Бесплатно и за полминуты — сокращаем то, что весит, а не наугад.

    python3 tools/prompt_weight.py                # 25 самых тяжёлых кусков и итог
    python3 tools/prompt_weight.py --all          # все куски
    python3 tools/prompt_weight.py --json out.json
    python3 tools/prompt_weight.py --set llm.short_prompt=true   # с другим значением настройки"""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOK = 3.0                     # русский текст — около трёх знаков на токен (как llm.est_tokens для оценки)


def free():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def full_prompt(extra=None):
    import websockets
    tmp = Path(tempfile.mkdtemp())
    llm, port = free(), free()
    mock = subprocess.Popen([sys.executable, str(ROOT / "tests/mock_llm.py"), str(llm)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cfg = tmp / "cfg"
    cfg.mkdir()
    st = {"persona": "lira", "audio": {"sounds": False}, "ui": {"news_seen": "99.0.0", "welcome": "done"}, "stt": {"engine": "vosk"},
          "tts": {"engine": "off"}, "updates": {"auto_check": False},
          "llm": {"active": "m", "profiles": {"m": {"name": "Мок", "kind": "openai", "base_url": f"http://127.0.0.1:{llm}/v1", "model": "mock"}}}}
    for k, v in (extra or {}).items():
        if "." not in k:                       # верхний уровень: persona=patrick
            st[k] = v
            continue
        sec, key = k.split(".", 1)
        st.setdefault(sec, {})[key] = v
    (cfg / "settings.json").write_text(json.dumps(st), encoding="utf-8")
    env = dict(os.environ, DEWIAR_CONFIG_DIR=str(cfg), DEWIAR_STATE_DIR=str(tmp / "st"), DEWIAR_PORT=str(port), DEWIAR_ASSUME_AEC="1",
               DEWIAR_WORKSPACE=str(tmp / "ws"), DEWIAR_WORKSPACE_DIR=str(tmp / "ws"), DEWIAR_UPDATE_URL="http://127.0.0.1:9/none.json")
    core = subprocess.Popen([sys.executable, str(ROOT / "core/main.py"), "--wav", str(ROOT / "tests/silence90.wav"), "--null-audio"],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            time.sleep(0.2)
            if (cfg / "token").exists():
                break
        time.sleep(2)
        tok = (cfg / "token").read_text().strip()

        async def go():
            async with websockets.connect(f"ws://127.0.0.1:{port}", max_size=None) as w:
                await w.send(json.dumps({"cmd": "hello", "token": tok}))
                await w.send(json.dumps({"id": 1, "cmd": "ctx_view", "args": {}}))
                end = time.time() + 20
                while time.time() < end:
                    e = json.loads(await asyncio.wait_for(w.recv(), 20))
                    if e.get("type") == "reply" and e.get("id") == 1:
                        return e.get("data") or {}
            return {}
        return asyncio.run(go())
    finally:
        core.terminate()
        mock.terminate()


def blocks(text):
    """Подсказка -> куски: абзацы (через пустую строку); подряд идущие короткие строки списка — одним куском."""
    out = []
    for i, b in enumerate(x for x in text.split("\n\n") if x.strip()):
        head = b.strip().splitlines()[0][:90]
        out.append({"n": i + 1, "head": head, "chars": len(b), "tokens": round(len(b) / TOK), "text": b})
    return out


def main():
    extra = {}
    if "--set" in sys.argv:
        k, v = sys.argv[sys.argv.index("--set") + 1].split("=", 1)
        extra[k] = json.loads(v)
    d = full_prompt(extra)
    full = d.get("full") or ""
    bl = blocks(full)
    total = round(len(full) / TOK)
    print(f"== Системная часть подсказки: {len(full)} знаков ≈ {total} токенов, кусков {len(bl)}")
    for p in d.get("parts") or []:
        print(f"   часть «{p['title']}»: {p['chars']} знаков")
    show = sorted(bl, key=lambda x: -x["chars"]) if "--all" not in sys.argv else bl
    for b in show[:None if "--all" in sys.argv else 25]:
        print(f"{b['tokens']:6d} ток. · №{b['n']:3d} · {b['head']}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps({"chars": len(full), "tokens": total, "blocks": bl},
                                                                            ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
