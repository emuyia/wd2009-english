#!/usr/bin/env python3
"""Applies the English patch to White Day 2009 (SKT, 1.0.5).

usage: patcher.py KOREAN.zip [ENGLISH.zip]
"""
import hashlib
import struct
import sys
import zipfile
import zlib
from pathlib import Path

VERSION = "1.0.1"
NAME = "whiteday2009-skt-1.0.5-english"

DAF_SHA256 = "bb06c08486ea31876bd156cc1e18a08db3c7ef8347050f34361a21c3c677f5f4"
MAGIC = b"WD09EN1\n"
SECTIONS = ("header", "text", "data", "relocations", "archive")


class PatchError(Exception):
    pass


def read_zip(path):
    """Returns [(name, date, contents)] and the index of the .daf."""
    try:
        with zipfile.ZipFile(path) as z:
            files = [(i.filename, i.date_time, z.read(i)) for i in z.infolist() if not i.is_dir()]
    except (OSError, zipfile.BadZipFile) as e:
        raise PatchError(f"{path}: {e}") from None

    for i, (name, _, contents) in enumerate(files):
        if name.endswith(".daf"):
            if hashlib.sha256(contents).hexdigest() != DAF_SHA256:
                raise PatchError(f"{path}: wrong version, only an unmodified SKT 1.0.5 is supported")
            return files, i
    raise PatchError(f"{path}: no .daf file found")


def set_sizes(header, text=0, packed_text=0, relocations=0, archive=0):
    sizes = {7: text, 10: relocations, 12: archive, 20: packed_text, 23: relocations, 25: archive}
    for word, size in sizes.items():
        struct.pack_into("<I", header, 0x20 + word * 4, size)


def split_daf(daf):
    """Splits a .daf into its sections, with the text section decompressed and the sizes zeroed."""
    header_size = 0x20 + struct.unpack_from("<I", daf, 0x28)[0]
    words = struct.unpack_from("<27I", daf, 0x20)
    header = bytearray(daf[:header_size])
    set_sizes(header)

    sections = {"header": bytes(header)}
    pos = header_size
    for name, size in (("text", words[20]), ("data", words[8]), ("relocations", words[10]), ("archive", words[12])):
        sections[name] = daf[pos:pos + size]
        pos += size
    sections["text"] = zlib.decompress(sections["text"])
    return sections


def join_daf(sections):
    text, relocations, archive = sections["text"], sections["relocations"], sections["archive"]
    packed = zlib.compress(text, 9)
    packed += bytes(-len(packed) % 4)
    header = bytearray(sections["header"])
    set_sizes(header, len(text), len(packed), len(relocations), len(archive))
    return bytes(header) + packed + sections["data"] + relocations + archive


def read_varint(buf, pos):
    value = shift = 0
    while True:
        byte = buf[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return value, pos


def apply_patch(patch, korean):
    """Patch layout: magic, SHA-256 of the result, then a zlib stream with the five section sizes
    followed by (insert length, inserted bytes, copy length, zigzag seek) until the end.
    """
    body = len(MAGIC) + 32
    if not patch.startswith(MAGIC):
        raise PatchError("english.patch is damaged")
    digest, ops = patch[len(MAGIC):body], zlib.decompress(patch[body:])

    old = b"".join(korean[name] for name in SECTIONS)
    new = bytearray()
    pos = old_pos = 0
    sizes = {}
    for name in SECTIONS:
        sizes[name], pos = read_varint(ops, pos)

    while pos < len(ops):
        length, pos = read_varint(ops, pos)
        new += ops[pos:pos + length]
        pos += length
        length, pos = read_varint(ops, pos)
        seek, pos = read_varint(ops, pos)
        old_pos += (seek >> 1) ^ -(seek & 1)
        new += old[old_pos:old_pos + length]
        old_pos += length

    if len(new) != sum(sizes.values()) or hashlib.sha256(new).digest() != digest:
        raise PatchError("checksum mismatch, english.patch may be damaged")

    english = {}
    pos = 0
    for name, size in sizes.items():
        english[name] = bytes(new[pos:pos + size])
        pos += size
    return english


def patch_zip(source, target, patch):
    files, daf = read_zip(source)
    if Path(target).exists() and Path(target).samefile(source):
        raise PatchError("the output can't overwrite the original zip")

    name, date, contents = files[daf]
    files[daf] = name, date, join_daf(apply_patch(patch, split_daf(contents)))
    with zipfile.ZipFile(target, "w") as z:
        for name, date, contents in files:
            z.writestr(zipfile.ZipInfo(name, date), contents, zipfile.ZIP_DEFLATED)


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__.strip())
    source = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) == 3 else f"{NAME}-v{VERSION}.zip"
    try:
        patch_zip(source, target, Path(__file__).with_name("english.patch").read_bytes())
    except (zlib.error, struct.error, IndexError):
        sys.exit("error: english.patch is damaged")
    except (PatchError, OSError) as e:
        sys.exit(f"error: {e}")
    print(f"Saved {target}")


if __name__ == "__main__":
    main()
