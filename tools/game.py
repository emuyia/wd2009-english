import re
import struct
from itertools import islice

from patcher import read_zip, split_daf

SCRIPT_ORDER = ["DARK", "EVENT", "OBJECT", "LOCATION"]


class Game:
    def __init__(self, path):
        files, daf = read_zip(path)
        self.sections = split_daf(files[daf][2])
        self.files = read_archive(self.sections["archive"])

    def scripts(self):
        """Names of the scripts that contain text, in the order their lines are numbered."""
        def key(name):
            kind = re.match("[A-Z]+", name)[0]
            return SCRIPT_ORDER.index(kind), [int(n) for n in re.findall(r"\d+", name)]

        return sorted((n for n in self.files if n.endswith(".dat") and not n.startswith("TARGET")), key=key)

    def lines(self):
        """All unique Korean lines. The index of a line is its number in text/part*.txt."""
        scripts = [self.files[name] for name in self.scripts()]
        used = dict.fromkeys(s for raw in scripts for s in used_text(raw) if is_korean(s))
        known = {strip_field(s) for s in used}
        unused = dict.fromkeys(s for raw in scripts for _, s in text_lines(raw) if is_korean(s) and s not in known)
        return [*used, *unused]


def read_archive(archive):
    count, = struct.unpack_from("<I", archive, 0x18)
    contents = struct.unpack_from("<I", archive, 0x10)[0] + 0x10
    name = 0x1C + count * 8
    files = {}
    for i in range(count):
        offset, size = struct.unpack_from("<II", archive, 0x1C + i * 8)
        end = archive.index(b"\0", name)
        files[archive[name:end].decode("cp949")] = archive[contents + offset:contents + offset + size]
        name = end + 1
    return files


def write_archive(original, files):
    """Rebuilds the archive with the same names in the same order."""
    count, = struct.unpack_from("<I", original, 0x18)
    contents = struct.unpack_from("<I", original, 0x10)[0] + 0x10
    header, body = bytearray(original[:contents]), bytearray()
    names = list(files)
    for i in sorted(range(count), key=lambda i: struct.unpack_from("<I", original, 0x1C + i * 8)[0]):
        data = files[names[i]]
        struct.pack_into("<II", header, 0x1C + i * 8, len(body), len(data))
        body += data
    body += bytes(-(len(header) + len(body)) % 4)
    return bytes(header + body)


def is_korean(s):
    return any("가" <= c <= "힣" for c in s)


def strip_field(s):
    """A few lines have an extra "X" field in front of the text."""
    return s[2:] if s.startswith("X@") else s


def text_lines(raw):
    """Yields (fields, text) for every line of a script that has text."""
    for line in raw.split(b"\r\n"):
        if line.count(b"@") >= 9 and not line.lstrip().startswith(b"/"):
            fields, text = line.rsplit(b"@", 1)
            yield fields, text.decode("cp949")


def used_text(raw):
    """Yields the text the game actually reads from a script.

    A script has a number of blocks, each with conditions, actions and lines. All of them are
    preceded by their count, and anything after the last block is ignored.
    """
    rows = iter([row for row in re.split("[\r\n]+", raw.decode("cp949")) if row])

    def count():
        return int(re.match(r"\s*(\d*)", next(rows, ""))[1] or 0)

    for _ in range(count()):
        for _ in range(2):
            list(islice(rows, count()))
        for row in list(islice(rows, count())):
            fields = row.split("@", 9)
            if len(fields) == 10:
                yield fields[9]
