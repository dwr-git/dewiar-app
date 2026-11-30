"""Текст старого Word (.doc, Word 97–2003) без сторонних библиотек (№1190, 30.11: «Мои файлы» не видит Word-файлы —
у людей в папках договоры и заявки годами лежат в .doc, а читали мы только .docx).

Файл .doc — составной файл OLE (CFB): сектора, таблица размещения (FAT), каталог потоков. Текст — в потоке WordDocument,
а где какой кусок — в таблице кусков (Clx → PlcPcd) из потока 0Table/1Table. Кусок — восьмибитный (cp1252) или UTF-16.
Берём только основной текст документа (ccpText), поля — их результат, без кодов. Зашифрованный — пусто.
Пределы: файл до 64 МБ, текст до 8 млн знаков, без циклов в цепочках секторов."""
import struct

MAX_FILE = 64 << 20
MAX_CHARS = 8_000_000
_END = 0xFFFFFFFE
_FREE = 0xFFFFFFFF


class DocError(Exception):
    pass


def _u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def _u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


class _CFB:
    def __init__(self, data):
        if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise DocError("не составной файл Word")
        self.d = data
        self.ss = 1 << _u16(data, 0x1E)
        self.mss = 1 << _u16(data, 0x20)
        if self.ss not in (512, 4096) or self.mss != 64:
            raise DocError("незнакомое устройство файла")
        self.cutoff = _u32(data, 0x38)
        fat_secs = [_u32(data, 0x4C + 4 * i) for i in range(109)]
        dif, ndif = _u32(data, 0x44), _u32(data, 0x48)
        per = self.ss // 4 - 1
        seen = set()
        while dif not in (_END, _FREE) and ndif > 0 and dif not in seen:
            seen.add(dif)
            s = self._sec(dif)
            fat_secs += [_u32(s, 4 * i) for i in range(per)]
            dif, ndif = _u32(s, 4 * per), ndif - 1
        fat = []
        for n in fat_secs[:_u32(data, 0x2C)]:
            if n in (_END, _FREE):
                continue
            s = self._sec(n)
            fat += struct.unpack_from(f"<{self.ss // 4}I", s, 0)
        self.fat = fat
        self.minifat, self.mini = [], b""
        self.dir = self._chain(_u32(data, 0x30))
        root = self._entry(0)
        if root and root[2] not in (_END, _FREE):
            self.mini = self._chain(root[2])[:root[3]]
        self.minifat = []
        mf = _u32(data, 0x3C)
        if mf not in (_END, _FREE):
            m = self._chain(mf)
            self.minifat = list(struct.unpack_from(f"<{len(m) // 4}I", m))

    def _sec(self, n):
        o = (n + 1) * self.ss
        if o + self.ss > len(self.d):
            raise DocError("файл обрезан")
        return self.d[o:o + self.ss]

    def _chain(self, n, mini=False):
        out, seen = [], set()
        table = self.minifat if mini else self.fat
        size = self.mss if mini else self.ss
        while n not in (_END, _FREE) and n < len(table) + (0 if mini else 1):
            if n in seen or len(seen) > (len(self.d) // 64 + 8):
                raise DocError("цепочка секторов зациклена")
            seen.add(n)
            out.append(self.mini[n * size:(n + 1) * size] if mini else self._sec(n))
            if n >= len(table):
                break
            n = table[n]
        return b"".join(out)

    def _entry(self, i):
        o = i * 128
        if o + 128 > len(self.dir):
            return None
        e = self.dir[o:o + 128]
        ln = _u16(e, 0x40)
        name = e[:max(0, ln - 2)].decode("utf-16-le", "replace")
        return name, e[0x42], _u32(e, 0x74), _u32(e, 0x78)

    def stream(self, want):
        for i in range(len(self.dir) // 128):
            e = self._entry(i)
            if e and e[1] == 2 and e[0] == want:
                _, _, start, size = e
                if size < self.cutoff:
                    return self._chain(start, mini=True)[:size]
                return self._chain(start)[:size]
        return None


def _clean(t):
    out, skip = [], []
    for ch in t:
        if ch == "\x13":                       # начало поля: дальше код поля (не показываем) до \x14
            skip.append(True)
            continue
        if ch == "\x14":                       # результат поля — показываем
            if skip:
                skip[-1] = False
            continue
        if ch == "\x15":
            if skip:
                skip.pop()
            continue
        if any(skip):
            continue
        if ch in "\r\x0b\x0c":
            out.append("\n")
        elif ch == "\x07":
            out.append("\t")
        elif ch == "\x1e":
            out.append("-")
        elif ord(ch) >= 32 or ch in "\t\n":
            out.append(ch)
    return "".join(out)


def text(path):
    """Путь к .doc -> текст (str). Не Word 97+, зашифрован, повреждён — DocError с понятной причиной."""
    try:
        return _text(path)
    except DocError:
        raise
    except (struct.error, IndexError, ValueError, OverflowError, MemoryError) as e:
        raise DocError("файл .doc повреждён") from e


def _text(path):
    with open(path, "rb") as f:
        data = f.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise DocError("файл .doc больше 64 МБ")
    cfb = _CFB(data)
    wd = cfb.stream("WordDocument")
    if not wd or len(wd) < 0x200 or _u16(wd, 0) != 0xA5EC:
        raise DocError("это не документ Word 97–2003")
    flags = _u16(wd, 0x0A)
    if flags & 0x0100:
        raise DocError("документ защищён паролем")
    tbl = cfb.stream("1Table" if flags & 0x0200 else "0Table")
    if not tbl:
        raise DocError("в документе нет таблицы текста")
    pos = 32
    csw = _u16(wd, pos)
    pos += 2 + csw * 2
    cslw = _u16(wd, pos)
    lw = pos + 2
    ccp_text = _u32(wd, lw + 3 * 4)
    pos = lw + cslw * 4
    pos += 2                                   # cbRgFcLcb
    fc_clx, lcb_clx = _u32(wd, pos + 33 * 8), _u32(wd, pos + 33 * 8 + 4)
    clx = tbl[fc_clx:fc_clx + lcb_clx]
    i = 0
    while i < len(clx) and clx[i] == 0x01:     # Prc — свойства, пропускаем
        i += 3 + struct.unpack_from("<h", clx, i + 1)[0]
    if i >= len(clx) or clx[i] != 0x02:
        raise DocError("не нашлась таблица кусков текста")
    lcb = _u32(clx, i + 1)
    plc = clx[i + 5:i + 5 + lcb]
    n = (len(plc) - 4) // 12
    if n <= 0:
        return ""
    cps = struct.unpack_from(f"<{n + 1}I", plc, 0)
    parts, total = [], 0
    for k in range(n):
        cp0, cp1 = cps[k], cps[k + 1]
        if cp0 >= ccp_text or cp1 <= cp0:
            continue
        cp1 = min(cp1, ccp_text)
        fc = _u32(plc, 4 * (n + 1) + 8 * k + 2)
        cnt = cp1 - cp0
        if fc & 0x40000000:                    # восьмибитный кусок
            o = (fc & 0x3FFFFFFF) // 2
            parts.append(wd[o:o + cnt].decode("cp1252", "replace"))
        else:
            parts.append(wd[fc:fc + 2 * cnt].decode("utf-16-le", "replace"))
        total += cnt
        if total > MAX_CHARS:
            break
    t = _clean("".join(parts))[:MAX_CHARS]
    return t.replace("\t\t", "\n").strip()                 # конец строки таблицы — две метки ячейки подряд
