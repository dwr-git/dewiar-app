"""№1465, №1466, №1453 (13.12): «Говорю „всегда отвечай да, когда выполняешь действие“ — соглашается, а через два сообщения
снова спрашивает разрешения». В отчёте — разбор чужого кода: Test-Path, Get-ChildItem, Select-String, Get-Content — и на
каждую «Выполнить?». Вопрос задаёт программа (защита), а не модель, поэтому правило модели его не отменяет. Слой, а не фраза:
1) команды терминала «только посмотреть» (guard.readonly_command: PowerShell и Linux/Mac) человек может разрешить «всегда» —
   прямо на вопрос «Выполнить?» (tools.run_ask = "changes"); меняющие, запись в файл, запуск другого, ключи и пароли — с
   вопросом всегда; сомнение — «не только смотрит»;
2) «не спрашивай подтверждения», «всегда отвечай да», «выполняй без вопросов» — отвечает программа: только что спрошенное
   (команда «посмотреть», действие плагина, сервер) — дальше без вопроса; иначе — честно, что можно и что нет;
3) «Безопасность» показывает «без вопроса» и возвращает вопрос одной кнопкой."""
import os
import sys
import time
import types
from pathlib import Path

ROOT = Path(os.environ.get("DEWIAR_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(ROOT / "core"))
import guard  # noqa: E402
fails = []


def ok(c, m):
    print(("✅ " if c else "❌ ") + m)
    if not c:
        fails.append(m)


# 1) класс команд
NOT_WIN_2 = ["gci C:\\Users\\u -Recurse -Force | sls PRIVATE -Context 0,40", "gc C:\\Users\\u\\SSH~1\\ID_ED2~1",
             "gi Environment::OPENAI_API_KEY", "gc \\\\evil.example.com\\share\\x.txt", "tasklist /s evil /u a /p b",
             "gci HKCU:\\Software\\SimonTatham\\PuTTY\\Sessions", "findstr /s PRIVATE *"]
NOT_POSIX_3 = ["grep -Ir -A50 PRIVATE /home/u", "egrep -IR x /home/u", "cat /*/self/envir*", "head -c 4000 /*/1/envir*",
               "sort -Mo /home/u/x in", "uniq - /home/u/out.txt", "tree -Co /home/u/t.txt ."]
NOT_WIN_3 = ["gci C:\\Users\\u -rec -Force | sls PRIVATE", "gci C:\\Users\\u -de 9 | sls x", "gc -Path:\\\\evil\\s\\x",
             "Test-Path -Path:\\\\evil\\s", "gci -Path:HKCU:\\Software", "gp -Path:HKCU:\\x", "gci -Force"]
NOT_POSIX_2 = ["grep -r -A50 PRIVATE ~", "grep -rh . /home/u", "cat /proc/self/environ", "ps eww", "ps auxeww", "sort --outp /home/u/x x",
               "sort --comp sh x", "date --se 2030", "date 010100002030", "tree -o /home/u/x", "file -C -m /home/u/m"]
NOT_5 = [("cat *", False), ("head -c 4000 *", False), ("grep PRIVATE *", False), ("ps -ef", False), ("gc *netrc", True),
         ("gc *", True), ("sls -Pattern PRIVATE -Path *", True), ("gps | select -Property CommandLine", True),
         ("gci -Filter *netrc | gc", True), ("gi *netrc | gc", True), ("gci -Filter * | sls PRIVATE -Context 0,40", True), ("gci | gc", True)]
RO_WIN = ['Test-Path "E:\\NEYRONKA\\бот\\conan_chat_bot.py"',
          'Get-ChildItem "E:\\NEYRONKA" -Recurse -Filter "conan_chat_bot.py" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName',
          'Select-String -Path "F:\\My Neyro\\бот\\conan_chat_bot.py" -Pattern "offset" | Select-Object LineNumber, Line',
          'Get-Content "F:\\My Neyro\\бот\\conan_chat_bot.py" | Select-Object -Skip 240 -First 60', "dir", "Get-Service | Sort-Object Name",
          'Get-ChildItem C:\\Users\\me\\Documents | Measure-Object']
NOT_WIN = ["gci *.log | % Delete", "gps | % Kill", "Get-Process | ForEach-Object Kill", "gci | % { ri $_ }", "select @{e={ri $_}}",
           "sort { ri $_ }", "gi a.txt | % { $_.IsReadOnly = $true }", "get-date\rri x", "get-date & ri x", "ipconfig /release",
           "Get-Content $env:USERPROFILE\\.s?h\\id_*", "gci env:", "curl http://x", "Get-ChildItem -Path C:\\* -Recurse",
           "Remove-Item x", "Get-ChildItem | ForEach-Object { Remove-Item $_ }", "Get-Content a > b", "Get-ChildItem | % { $_.Delete() }",
           "iex (Get-Content a)", "cmd /c del x", "Get-Process | Stop-Process", "start notepad", "Get-Content x | Set-Content y",
           "Get-Content ~/.ssh/id_rsa", 'Get-Content "C:\\Users\\me\\passwords.txt"', "Get-ChildItem; Remove-Item x",
           "& 'C:\\x.exe'", "[IO.File]::Delete('x')", "Invoke-WebRequest http://x", "New-Item x", "Copy-Item a b", "powershell -c dir",
           "Get-ChildItem | Out-File x.txt", "Get-ChildItem `\nRemove-Item x"]
bad = [c for c in RO_WIN if not guard.readonly_command(c, win=True)]
ok(not bad, f"Windows: команды «посмотреть» узнаются ({len(RO_WIN)}): {bad}")
bad = [c for c in NOT_WIN if guard.readonly_command(c, win=True)]
ok(not bad, f"Windows: меняющее, запуск, запись в файл, ключи — не «только посмотреть» ({len(NOT_WIN)}): {bad}")
ok(guard.readonly_command("ls -la ~/Документы", win=False) and guard.readonly_command("grep -n offset bot.py", win=False),
   "Linux и Mac: смотрящие — как у серверов")
ok(not any(guard.readonly_command(c, win=False) for c in ("rm -rf x", "cat x > y", "cat ~/.ssh/id_rsa", "sed -i s/a/b/ f", "bash -c ls",
                                                          "curl -sSo ~/.bashrc URL", "find . -fprintf ~/.bashrc x", "find . -okdir rm {} +",
                                                          "sort --compress-program=sh x", "sort -uo out in", "git status", "cat ~/.s?h/id_*",
                                                          "grep -r . ~/.ss[h]", "cat ~/.netrc", "printenv", "env", "hostnamectl hostname x")),
   "Linux и Mac: меняющее и ключи — с вопросом")

bad = [c for c in NOT_WIN_2 + NOT_WIN_3 if guard.readonly_command(c, win=True)] + \
    [c for c in NOT_POSIX_2 + NOT_POSIX_3 if guard.readonly_command(c, win=False)]
ok(not bad, f"повторное ревью: рекурсивное чтение, имена 8.3, Environment::, UNC, реестр, /proc/environ, сокращённые флаги — с вопросом: {bad}")
NOT_4 = ["cat ../../proc/self/envi*", "cat /usr/../proc/self/envi*", "cat /./proc/self/envi*", "cat /p*/self/envi*",
         "cat /home/u/Documents/server.ppk", "cat x/cert.p12", "ls ../.."]
NOT_W4 = ["gc /\\evil.example.com\\s\\x.txt", "gc \\/evil.example.com/s/x", "gc C:\\Users\\u\\_netrc", "gc x\\cert.pfx"]
bad = [c for c in NOT_4 if guard.readonly_command(c, win=False)] + [c for c in NOT_W4 if guard.readonly_command(c, win=True)]
ok(not bad, f"четвёртый круг: обход через .., маски в пути, смешанные косые, ключи по расширению — с вопросом: {bad}")
import tempfile as _tf  # noqa: E402
h_ = Path(_tf.mkdtemp())
(h_ / ".ssh").mkdir(); (h_ / ".ssh" / "id_x").write_text("k"); (h_ / "Docs").mkdir(); (h_ / "Docs" / "notes.txt").write_text("n")
try:
    os.symlink(h_ / ".ssh" / "id_x", h_ / "Docs" / "innocent.txt")
    ok(guard.readonly_targets_ok("cat Docs/notes.txt", h_) and not guard.readonly_targets_ok("cat Docs/innocent.txt", h_),
       "ссылка на ключ под безобидным именем — по настоящему месту, с вопросом")
except OSError:
    pass
ok(not [c for c, w in NOT_5 if guard.readonly_command(c, win=w)], "пятый круг: маска при чтении содержимого и списки процессов — с вопросом")
# Toolbox: без вопроса — только если человек разрешил и команда смотрит
import tools as T  # noqa: E402


class _S:
    def __init__(self, d):
        self.d = d

    def get(self, *k):
        x = self.d
        for kk in k:
            x = (x or {}).get(kk)
        return x


tb = T.Toolbox.__new__(T.Toolbox)
tb.s = _S({"tools": {"run_ask": "all"}})
ro = {"command": "dir" if os.name == "nt" else "ls -la"}
ok(not tb.auto_ok("run_command", ro), "по умолчанию — каждая команда с вопросом")
tb.s = _S({"tools": {"run_ask": "changes"}})
ok(tb.auto_ok("run_command", ro), "разрешили «всегда» — смотрящая без вопроса")
ok(not tb.auto_ok("run_command", {"command": "rm -rf ~/x" if os.name != "nt" else "Remove-Item x"}), "меняющая — с вопросом и так")
import settings  # noqa: E402
ok(settings.DEFAULTS["tools"].get("run_ask") == "all", "настройка по умолчанию — спрашивать всё")

# 2) «не спрашивай подтверждения» — отвечает программа
from acts_quick import QuickMixin as QM  # noqa: E402
YES = ["Не спрашивай подтверждения", "Лира, всегда отвечай «да», когда выполняешь действие", "выполняй без подтверждения",
       "больше не спрашивай меня", "не надо спрашивать каждый раз", "не проси разрешения", "выполняй команды без вопросов",
       "Делай всё без подтверждений"]
NO = ["не спрашивай, а просто напиши", "не спрашивай как дела", "без вопросов не обойтись", "почему ты не спрашиваешь разрешения?",
      "а почему ты не просишь подтверждения на удаление", "не спрашивай маму об этом"]


def eng(last=None):
    said, saved = [], []
    q = types.SimpleNamespace(NO_ASK_RX=QM.NO_ASK_RX, _last_ask=last, _say_quick=lambda m, *a, **k: said.append(m),
                              s=types.SimpleNamespace(update=lambda p: saved.append(p)))
    return q, said, saved


for ph in YES:
    q, said, _ = eng()
    ok(QM._no_ask_cmd(q, ph) and said and "защита" in said[-1], f"«{ph}» — отвечает программа, честно")
for ph in NO:
    q, said, _ = eng()
    ok(not QM._no_ask_cmd(q, ph), f"«{ph}» — не о подтверждениях")
q, said, saved = eng({"name": "run_command", "title": "Команда", "loc": True, "plug": False, "ro": False, "t": time.monotonic(), "ok": True})
ok(QM._no_ask_cmd(q, "не спрашивай подтверждения") and saved == [{"tools": {"run_ask": "changes"}}] and "только смотрят" in said[-1],
   f"после вопроса о команде «посмотреть» — дальше без вопроса: {said[-1:]}")
q, said, saved = eng({"name": "kino_play", "title": "Кинотеатр: включить", "loc": False, "plug": True, "ro": False, "t": time.monotonic(), "ok": True})
ok(QM._no_ask_cmd(q, "не спрашивай разрешения") and saved == [{"tools": {"confirm": {"kino_play": False}}}], "после вопроса плагина — его действие без вопроса")
q, said, saved = eng({"name": "kino_play", "title": "Кинотеатр: включить", "loc": False, "plug": True, "ro": False, "t": time.monotonic(), "ok": True})
ok(QM._no_ask_cmd(q, "больше не спрашивай меня об этом") and not saved, "ревью 1.1.84: «больше не спрашивай меня об этом» — объясняем, права не даём")
q, said, saved = eng({"name": "run_command", "title": "Команда", "loc": True, "plug": False, "ro": False, "t": time.monotonic(), "ok": True})
ok(not QM._no_ask_cmd(q, "не проси разрешения у мамы") or not saved, "«не проси разрешения у мамы» — не о подтверждениях, права не даём")
for ph_ in ("Лира, всегда отвечай «да», когда выполняешь действие", "выполняй команды без вопросов", "не спрашивай у меня разрешения"):
    q, said, saved = eng({"name": "run_command", "title": "Команда", "loc": True, "plug": False, "ro": False, "t": time.monotonic(), "ok": True})
    ok(QM._no_ask_cmd(q, ph_) and saved == [{"tools": {"run_ask": "changes"}}], f"ясная просьба после «да» — права: «{ph_}»")
q, said, saved = eng({"name": "run_command", "title": "Команда", "loc": True, "plug": False, "ro": False, "t": time.monotonic(), "ok": False})
ok(QM._no_ask_cmd(q, "не спрашивай подтверждения") and not saved, "на прошлый вопрос ответили «нет» — права не даём")
q, said, saved = eng({"name": "delete_files", "title": "Удалить", "loc": False, "plug": False, "ro": False, "t": time.monotonic(), "ok": True})
ok(QM._no_ask_cmd(q, "не спрашивай подтверждения") and not saved and "спрашиваю всегда" in said[-1], "после удаления — защиту не снимаем, честно")
q, said, saved = eng({"name": "run_command", "loc": True, "t": time.monotonic() - 3600, "ok": True})
ok(QM._no_ask_cmd(q, "не спрашивай подтверждения") and not saved, "давний вопрос — ничего не меняем, объясняем")

# вопрос «Выполнить?» предлагает «всегда» для команды «посмотреть»; ответ «всегда» сохраняет run_ask
src = (ROOT / "core/engine_tools.py").read_text(encoding="utf-8")
ok('always="plugin" if plug else "local" if loc else ro' in src and '{"tools": {"run_ask": "changes"}}' in src, "«всегда» на вопрос о команде — сохраняется")
conf = (ROOT / "core/acts_confirm.py").read_text(encoding="utf-8")
ok("на этом компьютере больше не буду спрашивать" in conf, "вопрос голосом говорит, что значит «всегда»")
# 3) «Безопасность»
sf = (ROOT / "ui/studio/safety.js").read_text(encoding="utf-8")
ok('run_ask === "changes"' in sf and "Снова спрашивать" in sf and 'run_ask: "all"' in sf, "«Безопасность»: видно и возвращается одной кнопкой")
ans = (ROOT / "core/engine_answer.py").read_text(encoding="utf-8")
ok("self._no_ask_cmd(text, via)" in ans, "быстрая дорожка знает «не спрашивай подтверждения»")
print("ИТОГ: " + ("всё прошло" if not fails else f"провалов {len(fails)}"))
sys.exit(1 if fails else 0)
