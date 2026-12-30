import io
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from tools import font

FONTS = Path(__file__).resolve().parent.parent / "fonts"
SANS = FONTS / "LiberationSans-Regular.ttf"
SERIF = FONTS / "LiberationSerif-Bold.ttf"

# Centres of the rooms on the maps
LEFT, RIGHT = 53, 435
ROWS = [60, 124, 188, 252, 316, 380]

ROOMS = [
    {LEFT: ["Student|Records|Office", "Main|Office", "Class|2-4", "Class|2-3", "Class|2-2", "Class|2-1"],
     RIGHT: ["Music|Supplies|Room", "Music|Room", "Art Room", "Art|Supplies|Room", "Biology|Lab"]},
    {LEFT: ["Record-|ing Room", "Broad-|casting|Room", "Class|2-8", "Class|2-7", "Class|2-6", "Class|2-5"],
     RIGHT: ["Student|Dept|Office", "Faculty|Lounge", "Library", "Science|Supplies|Room", "Science|Lab"]},
    {LEFT: ["Coun-|sellor's|Office", "Nurse's|Office", "Class|2-12", "Class|2-11", "Class|2-10", "Class|2-9"],
     RIGHT: ["Lost|Property", "Principal's|Office", "Principal's|Counsel-|ling Room", "Faculty|Office", "Night|Duty|Room"]},
]
BOTTOM_ROOMS = [("Electrical|Room", "Home Ec|Room"), ("Club|Room", "Gym|Storage"), ("Audio-|visual Room", "?")]

RATING = [
    ("Title", "White Day"),
    ("Rating", "12 and over"),
    ("Date", "2009.07.15"),
    ("Company", "Ntreev Soft"),
    ("Rating no.", "MO-090715-008"),
    ("Reg. no.", "2006-000016"),
]

ENDINGS = ["Happiness", "Truth", "Dangerous Pleasure", "Friendship", "Passionate Love", "Hypocrisy", "Hypocrisy",
           "Forgiveness"]

# x, y and bitmap
CHARACTERS = {
    "不": (1, -4, "###########/.....#/.....#/....##/...#.#.#/..#..#..##/.#...#....#/.....#/.....#/.....#/.....#/.....#"),
    "有": (1, -5, "....#/...#/###########/...#/..#/.#..####.#/.##......#/#..#######/..#......#/..#......#/..#.####.#/..#......#/.......##"),
    "一": (1, 1, "###########"),
    "二": (2, -3, "#########////////#########"),
    "三": (1, -4, "..#######////.########/////###########"),
    "四": (1, -4, "###########/#..#..#...#/#..#..#...#/#..#..#...#/#.#...#..##/#.#....####/##........#/#.........#/#.........#/#.#########"),
    "五": (2, -4, ".#######/...#/...#/..#/.######/..#....#/..#....#/..#....#/.#.....#/#########"),
    "六": (1, -5, ".....#/.....#/.....#/.....#/.####.####////..#.....#/.#.......#/.#.......#/#.........#"),
    "七": (2, -4, "..#/..#/..#/..#....##/.######/#.#/..#/..#/..#/..#......#/..#.######"),
    "八": (1, -4, "...#####/.......#/.......#/.......#/..#....#/..#....#/..#.....#/.#......#/.#......#/.#.......#/#........#/..........#"),
    "九": (1, -4, "...#/...#/...#/.######/...#...#/...#...#/...#...#/...#...#/..#....#/..#....#...#/.#.....#..#/#.......###"),
}

TINY_LETTERS = {
    "A": "010/101/111/101/101",
    "C": "011/100/100/100/011",
    "D": "110/101/101/101/110",
    "E": "111/100/110/100/111",
    "F": "111/100/110/100/100",
    "H": "101/101/111/101/101",
    "I": "111/010/010/010/111",
    "M": "10001/11011/10101/10001/10001",
    "R": "110/101/110/101/101",
    "S": "011/100/010/001/110",
    "T": "111/010/010/010/010",
    "U": "101/101/101/101/111",
    "Y": "101/101/010/010/010",
}


class Font:
    def __init__(self, files):
        png, self.widths = font.make_font(files)
        self.sheet = Image.open(io.BytesIO(png)).convert("RGBA").getchannel("A")

    def draw(self, mask, text, x, y, centre=False):
        if centre:
            x -= (font.text_width(text, self.widths) - 1) // 2
        for c in text:
            i = ord(c) - 0x20
            width = self.widths[i]
            top = i * font.HEIGHT
            letter = self.sheet.crop((0, top, width - 1, top + font.HEIGHT))
            mask.paste(255, (x, y), letter)
            x += width


def load(files, name):
    return Image.open(io.BytesIO(files[name]))


def to_png(image, transparency=None):
    options = {} if transparency is None else {"transparency": transparency}
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True, **options)
    return out.getvalue()


def extend(image, width, height, x=0):
    """Copies a palette image onto a larger, transparent one."""
    out = Image.new("P", (width, height), image.info["transparency"])
    out.putpalette(image.getpalette())
    out.paste(image, (x, 0))
    return out


def rgb(palette, i):
    return palette[i * 3:i * 3 + 3]


def nearest(image, colour, skip=None):
    palette = image.getpalette()
    return min((i for i in range(len(palette) // 3) if i != skip),
               key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb(palette, i), colour)))


def pixels_in(pixels, left, top, right, bottom):
    return [pixels[x, y] for x in range(left, right) for y in range(top, bottom)]


def most_common(values):
    return max(set(values), key=values.count)


def draw_map(files, floor, letters):
    old = load(files, f"map[{floor}].png")
    clear = old.info["transparency"]
    white = nearest(old, (255, 255, 255), clear)

    labels = [(x, y, name) for x, names in ROOMS[floor].items() for y, name in zip(ROWS, names)]
    labels += [(x, 388, name) for x, name in zip((111, 174), BOTTOM_ROOMS[floor])]
    labels += [(257, 413, "Lobby"), (360, 413, "Lobby")]
    labels += [(125, 198, f"Section 1, {floor + 1}F"), (362, 198, f"Section 2, {floor + 1}F")]

    mask = Image.new("L", old.size, 0)
    for x, y, label in labels:
        lines = label.split("|")
        y -= 5 + (len(lines) - 1) * 6
        for i, line in enumerate(lines):
            letters.draw(mask, line, x, y + i * 12, centre=True)

    new = old.point(lambda i: clear if i == white else i)
    new.paste(white, (0, 0), mask)
    return new


def draw_small_map(files, floor, big_map):
    """Scales the rooms of the big map down. The section names are left out, as in the original."""
    small = load(files, f"smallmap[{floor}].png")
    scale = small.width / big_map.width

    def shrink(image):
        flat = Image.new("RGBA", image.size, "black")
        flat.alpha_composite(image.convert("RGBA"))
        return flat.convert("RGB").resize(small.size, Image.BICUBIC)

    def fill(value, *box):
        changed.paste(value, tuple(round(v * scale) for v in box))

    old, new = shrink(load(files, f"map[{floor}].png")), shrink(big_map)
    changed = ImageChops.difference(old, new).convert("L").point(lambda v: 255 if v > 6 else 0)
    fill(0, 85, 80, 402, 360)
    for x, rows in ((LEFT, ROWS), (RIGHT, ROWS[:5])):
        for y in rows:
            fill(255, x - 22, y - 26, x + 22, y + 26)

    out = small.copy()
    pixels, colours, mask = out.load(), new.load(), changed.load()
    cache = {}
    for y in range(small.height):
        for x in range(small.width):
            if mask[x, y]:
                colour = colours[x, y]
                if colour not in cache:
                    cache[colour] = nearest(small, colour)
                pixels[x, y] = cache[colour]
    return out


def draw_menu(files, letters):
    """The key hints. The main menu itself already has English in it."""
    old = load(files, "imgMenu_Text.png")
    clear = old.info["transparency"]
    grey = most_common([i for i in pixels_in(old.load(), 0, 50, 56, 63) if i != clear])
    ok, clr = old.crop((0, 162, 16, 172)), old.crop((82, 162, 103, 172))

    new = extend(old, 142, old.height)
    new.paste(clear, (0, 162, 142, 172))
    mask = Image.new("L", new.size, 0)
    for x, key, label in ((0, ok, "Select"), (49, ok, "Done"), (93, clr, "Back")):
        new.paste(key, (x, 162))
        letters.draw(mask, label, x + key.width + 2, 163)
    new.paste(grey, (0, 0), mask)
    return new


def draw_door_plate(files):
    """Adds a wider door plate below the original one."""
    old = load(files, "hallway_UI.png")
    white = nearest(old, (255, 255, 255), old.info["transparency"])
    new = extend(old, 129, 68)
    d = ImageDraw.Draw(new)
    d.rectangle((0, 47, 108, 48), fill=white)
    d.line((37, 49, 37, 52), fill=white)
    d.line((74, 49, 74, 52), fill=white)
    d.rectangle((5, 53, 108, 67), fill=white)
    d.rectangle((4, 54, 109, 66), fill=white)
    return new


def draw_rating(files, letters):
    old = load(files, "imgMenuGame.png")
    pixels = old.load()
    black, blue = nearest(old, (0, 0, 0)), nearest(old, (0, 180, 255))

    def gaps(lines):
        return [(a, b) for a, b in zip(lines, lines[1:]) if b > a + 1]

    rows = gaps([y for y in range(old.height) if all(pixels[x, y] == black for x in range(old.width))])
    columns = gaps([x for x in range(old.width) if all(pixels[x, y] == black for y in range(old.height))])

    new = old.copy()
    mask = Image.new("L", old.size, 0)
    for (top, bottom), texts in zip(rows, RATING):
        for (left, right), text in zip(columns, texts):
            new.paste(blue, (left + 1, top + 1, right, bottom))
            letters.draw(mask, text, (left + right + 1) // 2, (top + bottom) // 2 - 4, centre=True)
    new.paste(black, (0, 0), mask)
    return new


def draw_locations(files):
    """"Section 1 1F" and so on, in cells of 72x16."""
    old = load(files, "location.png")
    clear, palette = old.info["transparency"], old.getpalette()
    shades = sorted((i for _, i in old.getcolors() if i != clear), key=lambda i: (sum(rgb(palette, i)), i))
    dark, light = shades[0], shades[-1]

    new = Image.new("P", old.size, clear)
    new.putpalette(palette)
    serif = ImageFont.truetype(SERIF, 12)
    for section in range(2):
        for floor in range(3):
            cell = Image.new("1", (72, 16), 0)
            d = ImageDraw.Draw(cell)
            d.fontmode = "1"
            d.text((1, 12), f"Section {section + 1}", 1, font=serif, anchor="ls")
            d.text((70, 12), f"{floor + 1}F", 1, font=serif, anchor="rs")
            x, y = section * 72, floor * 16
            new.paste(dark, (x + 1, y + 1), cell.crop((0, 0, 71, 15)))
            new.paste(light, (x, y), cell)
    return new


def top_of_last_block(image):
    """Finds the lowest group of rows that aren't empty, and returns the first of them."""
    y = image.height
    empty = [image.crop((0, i, image.width, i + 1)).getextrema()[1] <= 60 for i in range(y)]
    while empty[y - 1]:
        y -= 1
    while not empty[y - 1]:
        y -= 1
    return y


def draw_ending(files, i):
    text = f"[ {ENDINGS[i]} ]"
    old = load(files, f"imgEnd_{i}.png").convert("L")
    width = max(old.width, {2: 100, 4: 90}.get(i, 0))
    left = (width - old.width) // 2
    bottom = top_of_last_block(old)
    rest = old.crop((0, 0, old.width, bottom))

    # Drawn at 8 times the size and scaled down
    size = 12
    while ImageFont.truetype(SANS, size * 8).getlength(text) / 8 > width - 2:
        size -= 0.5
    sans = ImageFont.truetype(SANS, size * 8)
    text_width = sans.getlength(text) / 8

    # Centred below the name of the flower
    box = rest.crop((0, top_of_last_block(rest), old.width, bottom)).getbbox()
    centre = (box[0] + box[2]) / 2 + left
    centre = min(max(centre, text_width / 2 + 1), width - text_width / 2 - 1)
    label = Image.new("L", (width * 8, old.height * 8), 0)
    ImageDraw.Draw(label).text((centre * 8, (bottom - 2) * 8), text, 255, font=sans, anchor="mt")
    label = label.resize((width, old.height), Image.BOX)
    box = label.getbbox()

    new = Image.new("L", (width, old.height), 0)
    new.paste(rest, (left, 0))
    new.paste(label.crop(box), (box[0], new.height - (box[3] - box[1])))
    return new.quantize(16)


def draw_bitmap(image, x, y, bitmap, colour):
    for dy, row in enumerate(bitmap.split("/")):
        for dx, dot in enumerate(row):
            if dot in "#1":
                image.putpixel((x + dx, y + dy), colour)


def draw_lock_memo(files, letters):
    """Adds a key to the Chinese characters below the riddle."""
    old = load(files, "UI_memo_txt.png")
    white = nearest(old, (255, 255, 255), old.info["transparency"])
    new = extend(old, 140, 150, (140 - old.width) // 2)
    mask = Image.new("L", new.size, 0)
    key = [(8, 94, "不", "without"), (80, 94, "有", "with")]
    key += [(2 + i * 28, 114, c, str(i + 1)) for i, c in enumerate("一二三四五")]
    key += [(2 + i * 28, 133, c, str(i + 6)) for i, c in enumerate("六七八九")]
    for x, y, character, meaning in key:
        left, top, bitmap = CHARACTERS[character]
        draw_bitmap(mask, x + left, y + 5 + top, bitmap, 255)
        letters.draw(mask, meaning, x + 16, y)
    new.paste(white, (0, 0), mask)
    return new


def draw_tiny_text(image, text, centre, y, colour):
    bitmaps = [TINY_LETTERS[c] for c in text]
    widths = [b.index("/") for b in bitmaps]
    x = centre - (sum(widths) + len(widths) - 1) // 2
    for bitmap, width in zip(bitmaps, widths):
        draw_bitmap(image, x, y, bitmap, colour)
        x += width + 1


def draw_alarm_panel(files):
    old = load(files, "zone6_1[6].png")
    new, pixels, palette = old.copy(), old.load(), old.getpalette()

    def is_red(i):
        r, g, _ = rgb(palette, i)
        return r > 60 and r > g * 1.6

    for text, x, y, width in (("THEFT", 41, 55, 23), ("SAFE", 79, 55, 24), ("FIRE", 41, 73, 23), ("METER", 79, 73, 24)):
        inside = pixels_in(pixels, x, y, x + width, y + 10)
        background = most_common([i for i in inside if not is_red(i)])
        red = min((i for i in inside if is_red(i)), key=lambda i: (sum(rgb(palette, i)), i))
        for px in range(x, x + width):
            for py in range(y, y + 10):
                if pixels[px, py] != old.info["transparency"]:
                    new.putpixel((px, py), background)
        draw_tiny_text(new, text, x + width // 2, y + 2, red)
    return new


def draw_vending_machine(files, name):
    old = load(files, name)
    new, palette = old.copy(), old.getpalette()
    box = (9, 122, 39, 134)
    inside = pixels_in(old.load(), *box)
    red = max(set(inside), key=lambda i: palette[i * 3] - palette[i * 3 + 1])
    new.paste(most_common(inside), box)
    draw_tiny_text(new, "READY", 24, 125, red)
    return new


def draw_pictures(files):
    """Returns {file name: PNG} for every picture with text in it."""
    letters = Font(files)
    images = {
        "imgMenu_Text.png": draw_menu(files, letters),
        "hallway_UI.png": draw_door_plate(files),
        "imgMenuGame.png": draw_rating(files, letters),
        "location.png": draw_locations(files),
        "UI_memo_txt.png": draw_lock_memo(files, letters),
        "zone6_1[6].png": draw_alarm_panel(files),
        "zone1_1[7].png": draw_vending_machine(files, "zone1_1[7].png"),
        "zone1_2[1].png": draw_vending_machine(files, "zone1_2[1].png"),
    }
    for floor in range(3):
        big_map = draw_map(files, floor, letters)
        images[f"map[{floor}].png"] = big_map
        images[f"smallmap[{floor}].png"] = draw_small_map(files, floor, big_map)
    pictures = {name: to_png(image, load(files, name).info.get("transparency")) for name, image in images.items()}
    for i in range(len(ENDINGS)):
        pictures[f"imgEnd_{i}.png"] = to_png(draw_ending(files, i))
    return pictures
