import hashlib
import zlib

from patcher import MAGIC, SECTIONS

MIN_COPY = 12
MAX_GAP = 16


def varint(n):
    out = bytearray()
    while n > 0x7F:
        out.append(n & 0x7F | 0x80)
        n >>= 7
    out.append(n)
    return out


def zigzag(n):
    return n * 2 if n >= 0 else -n * 2 - 1


def match_length(a, i, b, j):
    length, step = 0, 64
    while step:
        chunk = a[i + length:i + length + step]
        if len(chunk) == step and chunk == b[j + length:j + length + step]:
            length += step
            step = min(step * 2, 0x10000)
        else:
            step //= 2
    return length


def make_patch(korean, english):
    """Creates a patch for patcher.apply_patch."""
    old = b"".join(korean[name] for name in SECTIONS)
    new = b"".join(english[name] for name in SECTIONS)
    index = {}
    for i in range(0, len(old) - MIN_COPY + 1, 4):
        index.setdefault(old[i:i + MIN_COPY], i)

    ops = bytearray()
    for name in SECTIONS:
        ops += varint(len(english[name]))

    pos = 0         # current position in new
    done = 0        # end of what has been written so far
    old_pos = 0     # end of the last copy in old
    while pos < len(new):
        # Most changes are a few bytes in place, so try carrying on after the last copy first.
        gap = pos - done
        start, match = pos, old_pos + gap
        if gap > MAX_GAP or pos + 8 > len(new) or new[pos:pos + 8] != old[match:match + 8]:
            match = index.get(new[pos:pos + MIN_COPY])
            if match is None:
                pos += 1
                continue
            while start > done and match and new[start - 1] == old[match - 1]:
                start -= 1
                match -= 1
        length = match_length(new, start, old, match)
        ops += varint(start - done) + new[done:start] + varint(length) + varint(zigzag(match - old_pos))
        pos = done = start + length
        old_pos = match + length
    if done < len(new):
        ops += varint(len(new) - done) + new[done:] + varint(0) + varint(0)

    return MAGIC + hashlib.sha256(new).digest() + zlib.compress(bytes(ops), 9)
