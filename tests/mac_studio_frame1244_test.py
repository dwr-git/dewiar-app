"""№1244 (01.12, macOS 27): «окно нельзя перемещать по экрану — только менять размер кнопками по краям». Своя рамка студии
(чёрная полоса заголовка) двигается силами GTK (begin_move_drag) — на Mac GTK нет, окно стояло на месте. На Mac студия —
в системной рамке macOS; на Linux своя рамка остаётся, на Windows — как была (системная)."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
src = (ROOT / "ui/app.py").read_text(encoding="utf-8")
body = src[src.index("    def open_settings(self, page=\"\", query=\"\"):"):]
body = body[:body.index("\n    def ", 10)]
m = re.search(r"own = (.+)", body)
ok = bool(m) and "not MAC" in m.group(1) and "not WIN" in m.group(1)
print(("✅ " if ok else "❌ ") + f"студия на Mac — в системной рамке (двигается за заголовок): own = {m.group(1) if m else '—'}")
ok2 = "frameless=own" in body
print(("✅ " if ok2 else "❌ ") + "без своей рамки окно не безрамочное")
sys.exit(0 if ok and ok2 else 1)
