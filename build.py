#!/usr/bin/env python3
"""Builds the English patch for White Day 2009 (SKT, 1.0.5) into out/.

usage: build.py KOREAN.zip
"""
import sys
import zipfile
from pathlib import Path

from patcher import NAME, VERSION, PatchError, patch_zip
from tools.delta import make_patch
from tools.font import COLOUR_CODES, make_font
from tools.game import Game, is_korean, strip_field, text_lines, write_archive
from tools.pictures import draw_pictures
from tools.program import patch_program

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
MAX_LINE = 151


class TextError(Exception):
    pass


def read_text(pattern, base):
    """Reads "number text" lines into {number: (text, location)}."""
    table = {}
    for path in sorted((ROOT / "text").glob(pattern)):
        for i, row in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
            location = f"{path.name}:{i}"
            number, _, text = row.partition(" ")
            try:
                key = int(number, base)
            except ValueError:
                raise TextError(f"{location}: line doesn't start with a number") from None
            if not text:
                raise TextError(f"{location}: no text")
            if not text.isascii():
                raise TextError(f"{location}: only ASCII is supported")
            if key in table:
                raise TextError(f"{location}: {number} is already used at {table[key][1]}")
            table[key] = text, location
    return table


def read_script_text(korean):
    """Returns {Korean line: English line}."""
    english = read_text("part*.txt", 10)
    for i in range(len(korean)):
        if i not in english:
            raise TextError(f"part*.txt: line {i} is missing")
    for i, (_, location) in english.items():
        if i >= len(korean):
            raise TextError(f"{location}: there is no line {i} in the game")

    table = {}
    for i, line in enumerate(korean):
        line = strip_field(line)
        text, location = english[i]
        text = add_colour(line, text)
        if len(text) > MAX_LINE:
            raise TextError(f"{location}: {len(text)} characters, the limit is {MAX_LINE}")
        table[line] = text
    return table


def add_colour(korean, english):
    """Starts the line in the same colour as the Korean one, unless it sets its own."""
    colour = korean[0]
    if english[0] in COLOUR_CODES or colour not in COLOUR_CODES:
        return english
    if colour == "}" and "}" in english:
        # Only the first word is highlighted, so use the colour that comes after it.
        colour = next((c for c in korean[1:] if c in "`{"), "{")
    return colour + english


def translate_script(raw, table):
    lines = raw.split(b"\r\n")
    for i, line in enumerate(lines):
        for fields, text in text_lines(line):
            if is_korean(text):
                lines[i] = fields + b"@" + table[text].encode("ascii")
    return b"\r\n".join(lines)


def build(source):
    game = Game(source)
    script_text = read_script_text(game.lines())
    program_text = {address: text for address, (text, _) in read_text("program*.txt", 16).items()}

    files = dict(game.files)
    for name in game.scripts():
        files[name] = translate_script(files[name], script_text)
    pictures = draw_pictures(game.files)
    pictures["alpha.png"], widths = make_font(game.files)
    files.update(pictures)

    english = dict(game.sections)
    english["text"], english["data"], english["relocations"] = patch_program(game.sections, program_text, widths)
    english["archive"] = write_archive(game.sections["archive"], files)
    patch = make_patch(game.sections, english)

    (OUT / "pictures").mkdir(parents=True, exist_ok=True)
    for name, png in pictures.items():
        (OUT / "pictures" / name).write_bytes(png)
    with zipfile.ZipFile(OUT / f"{NAME}-patch-v{VERSION}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT / "patcher.py", "patcher.py")
        z.writestr("english.patch", patch)
    patch_zip(source, OUT / f"{NAME}-v{VERSION}.zip", patch)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__.strip())
    try:
        build(sys.argv[1])
    except (PatchError, TextError) as e:
        sys.exit(f"error: {e}")
    print(f"Done, see {OUT}")


if __name__ == "__main__":
    main()
