#!/usr/bin/env python3
"""Подписать «где сейчас Лира» (core/where.py) ключом подписи Android и записать where.txt в корень репозитория.

    python3 tools/where_sign.py dewiar.pro              # текущий адрес (файл лежит всегда — программы проверяют его раз в сутки)
    python3 tools/where_sign.py new-domain.com          # переезд: новый адрес; затем выпуск открытой копии (public_export)

Ключ — /home/claude/dewiar-keys/dewiar-release.jks (или DEWIAR_KEYSTORE), пароль — файл рядом (….jks.pass) или
DEWIAR_KEYPASS; пароль не печатается. Закрытый ключ на диск не пишется: keytool отдаёт PKCS12 во временную папку с
правами 700, файл читается и сразу удаляется. После подписи файл проверяется тем же разбором, что в программе."""
import base64
import datetime
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import where  # noqa: E402


def private_key():
    from cryptography.hazmat.primitives.serialization import pkcs12
    ks = Path(os.environ.get("DEWIAR_KEYSTORE") or "/home/claude/dewiar-keys/dewiar-release.jks")
    pw = os.environ.get("DEWIAR_KEYPASS") or (Path(str(ks) + ".pass").read_text(encoding="utf-8").strip() if Path(str(ks) + ".pass").is_file() else "")
    if not ks.is_file() or not pw:
        sys.exit(f"нет ключа подписи или пароля ({ks}) — см. CLAUDE.md, «Ключ подписи Android»")
    with tempfile.TemporaryDirectory() as td:
        os.chmod(td, 0o700)
        p12 = Path(td) / "k.p12"
        r = subprocess.run(["keytool", "-importkeystore", "-noprompt", "-srckeystore", str(ks), "-srcstoretype", "JKS",
                            "-destkeystore", str(p12), "-deststoretype", "PKCS12", "-srcalias", "dewiar",
                            "-srcstorepass:env", "DWK", "-deststorepass:env", "DWK", "-srckeypass:env", "DWK", "-destkeypass:env", "DWK"],
                           env=dict(os.environ, DWK=pw), capture_output=True, text=True)
        if r.returncode:
            sys.exit("keytool не отдал ключ: " + (r.stderr or r.stdout).strip().splitlines()[-1][:200])
        key, cert, _ = pkcs12.load_key_and_certificates(p12.read_bytes(), pw.encode())
        p12.unlink()
    if cert.public_key().public_numbers().n != where.PUB_N:
        sys.exit("это не тот ключ: его открытая часть не совпадает с core/where.py")
    return key


def main():
    if len(sys.argv) < 2 or not where.HOST_RX.match(sys.argv[1].lower()):
        print(__doc__.strip().splitlines()[0]); print("использование: tools/where_sign.py <домен>"); return 2
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    host, since = sys.argv[1].lower(), datetime.date.today().isoformat()
    msg = where.body(host, since)
    sig = private_key().sign(msg, padding.PKCS1v15(), hashes.SHA256())
    text = msg.decode("utf-8") + "sig=" + base64.b64encode(sig).decode() + "\n"
    assert where.parse(text) == {"host": host, "since": since}, "подпись не проверилась"
    (ROOT / "where.txt").write_text(text, encoding="utf-8")
    print(f"where.txt: {host} с {since} — подписано, проверено")
    return 0


if __name__ == "__main__":
    sys.exit(main())
