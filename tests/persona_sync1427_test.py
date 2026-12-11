"""№1427 (пакет 11.12): «при создании большого количества своих персонажей ранее созданные исчезают». Телефон держал не больше 8
своих персонажей и срезал список, даже пришедший с компьютера; срезанных не было в его снимке — синхронизация считала это
удалением, и компьютер их удалял. Теперь: пришедших не срезаем; удаление персонажа уходит с телефона, только если его
удалили там руками («Удалить персонажа»)."""
import os, re, sys
from pathlib import Path
ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


app = (ROOT / "android/assets/www/app.js").read_text(encoding="utf-8")
m = re.search(r"const MY_MAX = (\d+);", app)
ok(m and int(m.group(1)) >= 40, f"на телефоне можно завести много своих персонажей: {m and m.group(1)}")
ok("l.slice(-MY_MAX)" not in app, "пришедших с другого устройства не срезаем")
ok('if (k.startsWith("persona:") && !myPersonaDeleted(k.slice(8))) continue;' in app,
   "нет персонажа в снимке, а руками не удаляли — удаление не уходит")
ok("myPersonaMarkDeleted(x.id, true);" in app and app.index("myPersonaMarkDeleted(x.id, true);") > app.index('$("#pe-del").onclick'),
   "«Удалить персонажа» — это удаление и на других устройствах")
ok("myPersonaMarkDeleted(v.id, false);" in app and "if (!del) myPersonaMarkDeleted(it.id, false);" in app,
   "заново создали или пришёл снова — метка удаления снята")
# компьютер своих персонажей не срезает
pc = (ROOT / "core/sync_snap.py").read_text(encoding="utf-8")
ok("for p in pers.all():" in pc and "[:8]" not in pc.split("for p in pers.all():")[1][:600], "компьютер отдаёт всех своих персонажей")
print("ИТОГ:", "OK" if not fails else f"{len(fails)} ошибок")
sys.exit(1 if fails else 0)
