#!/usr/bin/env python3
"""
Draws the built-in pixel-art skulls of the DeathEffects phonk edit (pure stdlib).

    python3 tools/phonk/generate_skulls.py OUT_DIR

writes OUT_DIR/skull_<n>.png: 32x32 art scaled 4x to 128x128 RGBA. They are white and gray on purpose,
the client tints each one with a random color when it shows it. The count must match PhonkLibrary.BUILTIN_SKULLS.
"""
import os
import struct
import sys
import zlib

SIZE = 32
SCALE = 4

CLEAR = (0, 0, 0, 0)
BLACK = (12, 12, 12, 255)
BONE = (242, 242, 242, 255)
SHADE = (190, 190, 190, 255)
DEEP = (120, 120, 120, 255)


class Canvas:
    def __init__(self):
        self.px = [[CLEAR] * SIZE for _ in range(SIZE)]

    def set(self, x, y, color):
        if 0 <= x < SIZE and 0 <= y < SIZE:
            self.px[y][x] = color

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < SIZE and 0 <= y < SIZE else CLEAR

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(SIZE):
            for x in range(SIZE):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    self.set(x, y, color)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, color)

    def line(self, x0, y0, x1, y1, color, width=1):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for i in range(steps + 1):
            t = i / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for dy in range(width):
                for dx in range(width):
                    self.set(int(round(x)) + dx - width // 2, int(round(y)) + dy - width // 2, color)

    def outline(self):
        """Every clear pixel that touches a drawn one becomes the black outline."""
        edge = []
        for y in range(SIZE):
            for x in range(SIZE):
                if self.px[y][x] != CLEAR:
                    continue
                if any(self.get(x + dx, y + dy) not in (CLEAR,) and self.get(x + dx, y + dy) != BLACK
                       for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    edge.append((x, y))
        for x, y in edge:
            self.set(x, y, BLACK)

    def shade(self):
        """Darkens the bone on the lower right so it reads as round."""
        for y in range(SIZE):
            for x in range(SIZE):
                if self.px[y][x] != BONE:
                    continue
                right = self.get(x + 1, y) in (CLEAR, BLACK) or self.get(x + 2, y) in (CLEAR, BLACK)
                below = self.get(x, y + 1) in (CLEAR, BLACK)
                if right or below:
                    self.set(x, y, SHADE)


def skull(c, eyes=True):
    """The base skull: round cranium, cheekbones, a row of teeth."""
    c.ellipse(16, 13, 11, 10, BONE)
    c.rect(10, 18, 21, 23, BONE)
    c.rect(11, 24, 20, 27, BONE)
    if eyes:
        c.ellipse(11.5, 15, 3.2, 3.0, BLACK)
        c.ellipse(20.5, 15, 3.2, 3.0, BLACK)
    # Nose
    c.set(15, 19, BLACK)
    c.set(16, 19, BLACK)
    c.set(15, 20, BLACK)
    c.set(16, 20, BLACK)
    c.set(15, 21, DEEP)
    c.set(16, 21, DEEP)
    # Teeth
    c.rect(11, 24, 20, 24, BLACK)
    for x in (12, 14, 16, 18):
        c.rect(x, 25, x, 27, DEEP)


def classic():
    c = Canvas()
    skull(c)
    c.shade()
    c.outline()
    return c


def crossbones():
    c = Canvas()
    for x0, y0, x1, y1 in ((5, 5, 26, 27), (26, 5, 5, 27)):
        c.line(x0, y0, x1, y1, BONE, 3)
        for x, y in ((x0, y0), (x1, y1)):
            c.ellipse(x + 0.5, y + 0.5, 2.2, 2.2, BONE)
    c.outline()
    skull(c)
    c.shade()
    c.outline()
    return c


def shades():
    c = Canvas()
    skull(c, eyes=False)
    c.shade()
    c.rect(6, 13, 25, 14, BLACK)
    c.rect(7, 15, 14, 17, BLACK)
    c.rect(17, 15, 24, 17, BLACK)
    c.set(8, 15, BONE)
    c.set(18, 15, BONE)
    c.outline()
    return c


def horns():
    c = Canvas()
    for side in (-1, 1):
        for i in range(7):
            w = 3 - i // 3
            x = 16 + side * (9 + i // 2)
            c.rect(min(x, x + side * w), 7 - i, max(x, x + side * w), 7 - i, BONE)
    skull(c)
    c.shade()
    # Angry brows cut the top of the sockets
    c.line(8, 12, 14, 14, BLACK, 2)
    c.line(23, 12, 17, 14, BLACK, 2)
    c.set(12, 16, BONE)
    c.set(19, 16, BONE)
    c.outline()
    return c


def cracked():
    c = Canvas()
    skull(c)
    c.shade()
    for x0, y0, x1, y1 in ((19, 4, 17, 7), (17, 7, 20, 9), (20, 9, 18, 11)):
        c.line(x0, y0, x1, y1, DEEP)
    # One eye glows
    c.ellipse(20.5, 15, 1.2, 1.2, BONE)
    c.outline()
    return c


SKULLS = [classic, crossbones, shades, horns, cracked]


def write_png(path, canvas):
    width = height = SIZE * SCALE
    rows = []
    for y in range(height):
        row = bytearray([0])  # filter: none
        for x in range(width):
            row.extend(canvas.px[y // SCALE][x // SCALE])
        rows.append(bytes(row))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "out"
    for i, draw in enumerate(SKULLS):
        write_png(os.path.join(out, f"skull_{i}.png"), draw())
        print(f"skull_{i}: {draw.__name__}")
