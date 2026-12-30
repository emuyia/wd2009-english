import io

from PIL import Image

HEIGHT = 11
LETTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
SYMBOLS = "!\"#$%&\0()*+,-./:;<=>?@[\\]^_'{|}~"
DESCENDERS = "gjpqy"
SPACE_WIDTH = 4
STOPS = {".": 2, ",": 3}  # drawn as bars of this height, the originals are too faint
COLOUR_CODES = "`{}$^;"


def glyph(c, letters, symbols):
    if c in STOPS:
        cell = Image.new("L", (1, HEIGHT), 0)
        cell.paste(255, (0, 7, 1, 7 + STOPS[c]))
        return cell
    if c in LETTERS:
        y = LETTERS.index(c) * 9
        return letters.crop((0, y, 5, y + 9))
    if c in SYMBOLS:
        y = SYMBOLS.index(c) * 9
        return symbols.crop((0, y, 7, y + 9))
    return None


def make_font(files):
    """Builds a proportional font from the game's own letters.

    Returns the replacement for alpha.png (ASCII 0x20 to 0x7E, one below the other) and the
    advance width of each letter.
    """
    original = Image.open(io.BytesIO(files["alpha.png"]))
    letters = original.convert("RGBA").getchannel("A")
    symbols = Image.open(io.BytesIO(files["symbol.png"])).convert("RGBA").getchannel("A")
    sheet = Image.new("P", (7, HEIGHT * 95), 0)
    sheet.putpalette(original.getpalette())
    widths = []
    for i in range(95):
        c = chr(0x20 + i)
        cell = glyph(c, letters, symbols)
        box = cell.getbbox() if cell else None
        if not box:
            widths.append(SPACE_WIDTH)
            continue
        left, _, right, _ = box
        cell = cell.crop((left, 0, right, cell.height)).point(lambda a: 1 if a else 0)
        sheet.paste(cell, (0, i * HEIGHT + (2 if c in DESCENDERS else 0)))
        widths.append(right - left + 1)
    out = io.BytesIO()
    sheet.save(out, "PNG", transparency=0, optimize=True)
    return out.getvalue(), widths


def text_width(text, widths):
    return sum(widths[ord(c) - 0x20] for c in text if c not in COLOUR_CODES)
