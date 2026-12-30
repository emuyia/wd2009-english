"""Changes to the program itself: its strings, the text code and a few hard-coded positions."""
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
DATA_BASE = 0x01001000
HOOKS = {0x46A0: "text_convert", 0x4F90: "text_draw", 0x5014: "text_type"}
POPUP_HOOKS = {0x1DEEC: "popup_fill", 0x1DCDA: "popup_frame", 0x4F90: "popup_text"}
POPUPS = (0x6018, 0x6176), (0x30E4E, 0x30F96), (0x4AEE8, 0x4B074)  # scripts and both vending machines
BASE52 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"

R_ARM_ABS32 = 2
RELATIVE_RELOCATIONS = (10, 40, 102)  # THM_CALL, V4BX, THM_JUMP11


def patch_program(sections, strings, widths):
    """Returns the new text, data and relocations sections."""
    text, data = bytearray(sections["text"]), bytearray(sections["data"])
    long_strings, tiny = replace_strings(text, strings)
    base = len(text) + 3 & ~3
    code, symbols, pointers = compile_code(base, widths, long_strings)
    for start, end in POPUPS:
        redirect_calls(text, {old: symbols[new] for old, new in POPUP_HOOKS.items()}, start, end)
    redirect_calls(text, {old: symbols[new] for old, new in HOOKS.items()}, 0, len(text))
    widen_key_hints(text)
    widen_door_plate(text)
    text += bytes(base - len(text)) + code

    offsets = struct.unpack_from(f"<{len(long_strings)}H", text, symbols["string_start"])
    for address, i in tiny:
        replace_pointers(data, address, symbols["strings"] + offsets[i] * 2)
    return bytes(text), bytes(data), add_relocations(sections["relocations"], pointers, text)


def replace_strings(text, strings):
    """Overwrites the Korean strings.

    Strings that don't fit are replaced by "\\1" and a two letter index, which text.c looks up in
    a table. If there isn't even room for that, the pointer has to be changed instead. Returns
    the table, and (address, index) of the strings that need a new pointer.
    """
    long_strings, tiny = [], []
    for address, string in sorted(strings.items()):
        end = text.index(b"\0", address)
        room = end - address
        string = string.encode("ascii")
        if len(string) > room:
            i = len(long_strings)
            long_strings.append(string)
            if room < 3:
                tiny.append((address, i))
                continue
            string = b"\1" + (BASE52[i // 52] + BASE52[i % 52]).encode()
        text[address:end] = string.ljust(room, b"\0")
    return long_strings, tiny


def replace_pointers(data, old, new):
    found = [i for i in range(0, len(data) - 3, 4) if struct.unpack_from("<I", data, i)[0] == old]
    assert found, f"no pointer to {old:#x}"
    for i in found:
        struct.pack_into("<I", data, i, new)


def find_compiler():
    for path in (os.environ.get("DEVKITARM"), "/opt/devkitpro/devkitARM"):
        if path and Path(path, "bin", "arm-none-eabi-gcc").exists():
            return str(Path(path, "bin", "arm-none-eabi-gcc"))
    return shutil.which("arm-none-eabi-gcc")


def c_array(kind, name, values):
    return f"extern const {kind} {name}[]; const {kind} {name}[] = {{{','.join(map(str, values))}}};\n"


def compile_code(base, widths, long_strings):
    """Compiles src/ to run at base. Returns the code, its symbols and where its pointers are."""
    gcc = find_compiler()
    if not gcc:
        raise SystemExit("error: arm-none-eabi-gcc not found")

    offsets, blob = [], b""
    for string in long_strings:
        offsets.append(len(blob) // 2)
        blob += string + b"\0"
        blob += bytes(len(blob) % 2)
    assert len(blob) // 2 < 0x10000

    with tempfile.TemporaryDirectory() as tmp:
        tables, elf = Path(tmp, "tables.c"), Path(tmp, "text.elf")
        tables.write_text("#include <stdint.h>\n"
                          + c_array("uint8_t", "letter_width", widths)
                          + c_array("uint16_t", "string_start", offsets)
                          + c_array("char", "strings", blob))
        subprocess.run([gcc, "-mthumb", "-mcpu=arm7tdmi", "-Os", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-ffreestanding", "-fno-builtin", "-nostdlib",
                        "-Wl,--emit-relocs,--no-warn-rwx-segments,-e,text_convert",
                        f"-Wl,--defsym,TEXT_START={base:#x}", "-T", SRC / "text.ld",
                        SRC / "text.c", SRC / "game.s", tables, "-o", elf], check=True)
        return read_elf(elf.read_bytes())


def read_elf(elf):
    def string(offset):
        return elf[offset:elf.index(b"\0", offset)].decode()

    section_table, = struct.unpack_from("<I", elf, 0x20)
    count, names = struct.unpack_from("<HH", elf, 0x30)
    headers = [struct.unpack_from("<10I", elf, section_table + i * 40) for i in range(count)]
    # name: (file offset, size)
    sections = {string(headers[names][4] + h[0]): (h[4], h[5]) for h in headers}

    offset, size = sections[".text"]
    code = elf[offset:offset + size]

    symbols = {}
    offset, size = sections[".symtab"]
    for i in range(offset, offset + size, 16):
        name, value = struct.unpack_from("<II", elf, i)
        symbols[string(sections[".strtab"][0] + name)] = value

    pointers = []
    offset, size = sections[".rel.text"]
    for i in range(offset, offset + size, 8):
        address, info = struct.unpack_from("<II", elf, i)
        if info & 0xFF == R_ARM_ABS32:
            pointers.append(address)
        else:
            assert info & 0xFF in RELATIVE_RELOCATIONS, f"unexpected relocation type {info & 0xFF}"
    return code, symbols, sorted(pointers)


def redirect_calls(text, targets, start, end):
    """Changes every Thumb BL to one of the old functions to call its replacement."""
    for address in range(start, end - 3, 2):
        high, low = struct.unpack_from("<HH", text, address)
        if high >> 11 != 0x1E or low >> 11 != 0x1F:
            continue
        offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
        if offset & 0x400000:
            offset -= 0x800000
        target = targets.get(address + 4 + offset)
        if target:
            offset = (target & ~1) - (address + 4)
            struct.pack_into("<HH", text, address, 0xF000 | offset >> 12 & 0x7FF, 0xF800 | offset >> 1 & 0x7FF)


def set_immediate(text, old, new, *addresses):
    """Changes the 8-bit immediate of Thumb instructions such as "movs r0, #old"."""
    for address in addresses:
        assert text[address] == old and text[address + 1] >> 5 == 1, f"unexpected code at {address:#x}"
        text[address] = new


def widen_key_hints(text):
    """Where the hints at the bottom of the menus are in imgMenu_Text.png, see draw_menu."""
    # Select
    set_immediate(text, 0x00, 0, 0x1E8DC, 0x1EAE2)
    set_immediate(text, 0x27, 48, 0x1E8D0, 0x1EAD0)
    # Done
    set_immediate(text, 0x29, 49, 0x1EA18, 0x1EA98)
    set_immediate(text, 0x27, 43, 0x1EA0C, 0x1EA86)
    # Back
    set_immediate(text, 0x52, 93, 0x1E91C, 0x1E9CA, 0x1EA58)
    set_immediate(text, 0x2D, 49, 0x1E910, 0x1E9B8, 0x1EA4C)


def widen_door_plate(text):
    """Where the door plate is in hallway_UI.png, see draw_door_plate."""
    set_immediate(text, 0, 47, 0x177F8, 0x1785C)
    set_immediate(text, 68, 110, 0x177F2, 0x17854)
    set_immediate(text, 4, 7, 0x17846)
    set_immediate(text, 4, 9, 0x178B8)
    # r2 was 0 and used for x as well, r1 still is.
    assert text[0x17804:0x17806] == b"\x02\x92"  # str r2, [sp, #8]
    text[0x17805] = 0x91  # str r1, [sp, #8]


# Relocations are stored as the distance from the previous one. The high nibble of the first byte
# is the type, the low nibble the start of the distance:
#   bits 0-1    0: distance 0-15, 1: distance 16-31, 2: one more byte, 3: two more bytes
#   bit 2       points to data instead of text
#   bit 3       relative, distance continues in the next three bytes

def last_relocation(stream):
    address = i = 0
    while i < len(stream):
        kind, distance = stream[i] >> 4, stream[i] & 15
        i += 1
        if kind in (1, 5):
            distance += 16
        else:
            extra = 3 if kind & 8 else max((kind & 3) - 1, 0)
            distance = distance << 8 * extra | int.from_bytes(stream[i:i + extra], "big")
            i += extra
        address += distance
    return address


def add_relocations(section, pointers, text):
    text_size, data_size = struct.unpack_from("<II", section)
    stream, rest = bytearray(section[8:8 + text_size]), section[8 + text_size:]
    previous = last_relocation(stream)
    for address in pointers:
        kind = 4 if struct.unpack_from("<I", text, address)[0] >= DATA_BASE else 0
        distance = address - previous
        assert 0 < distance < 0x100000
        if distance < 16:
            stream.append(kind << 4 | distance)
        elif distance < 32:
            stream.append((kind | 1) << 4 | distance - 16)
        elif distance < 0x1000:
            stream += ((kind | 2) << 12 | distance).to_bytes(2, "big")
        else:
            stream += ((kind | 3) << 20 | distance).to_bytes(3, "big")
        previous = address
    section = struct.pack("<II", len(stream), data_size) + stream + rest
    return section + bytes(-len(section) % 4)
