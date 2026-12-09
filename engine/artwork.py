"""Pictures made with only the standard library:
- the 'album cover' for the Windows media overlay (skull above a lit dial, PNG)
- the app icon for the window, taskbar and exe (brass skull on walnut, ICO)"""
from __future__ import annotations

import os
import random
import struct
import tempfile
import zlib

SIZE = 300

SKULL = (
    "...XXXXXX...",
    ".XXXXXXXXXX.",
    "XXXXXXXXXXXX",
    "XXX..XX..XXX",
    "XX...XX...XX",
    "XXX..XX..XXX",
    "XXXXX..XXXXX",
    ".XXXXXXXXXX.",
    "..XXXXXXXX..",
    "..X.X..X.X..",
    "..XXXXXXXX..",
)


def _mix(c1, c2, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def ensure_artwork_png(path: str | None = None) -> str:
    path = path or os.path.join(tempfile.gettempdir(), "etherpiraat_hoes_v1.png")
    if os.path.isfile(path) and os.path.getsize(path) > 500:
        return path

    rnd = random.Random(1975)
    dark, light = (52, 25, 9), (128, 70, 32)
    px = [[(0, 0, 0)] * SIZE for _ in range(SIZE)]

    # walnut with horizontal grain
    for y in range(SIZE):
        base = _mix(dark, light, 0.35 + 0.25 * rnd.random())
        for x in range(SIZE):
            px[y][x] = _mix(base, dark, 0.15 * rnd.random())

    # lit dial window with a warm glow, ticks and the red needle
    x0, y0, x1, y1 = 34, 168, 266, 262
    edge, center = (212, 180, 111), (252, 239, 200)
    for y in range(y0, y1):
        for x in range(x0, x1):
            dx = abs(x - (x0 + x1) / 2) / ((x1 - x0) / 2)
            dy = abs(y - (y0 + y1) / 2) / ((y1 - y0) / 2)
            px[y][x] = _mix(center, edge, max(dx, dy) ** 2)
    for i, x in enumerate(range(48, 254, 10)):
        top = 214 if i % 4 == 0 else 224
        for y in range(top, 232):
            px[y][x] = (59, 38, 17)
    for x in range(48, 253):
        px[232][x] = (59, 38, 17)
    for y in range(176, 256):
        for x in (178, 179, 180):
            px[y][x] = (196, 35, 27)

    # brass skull
    scale, sx, sy = 9, (SIZE - 12 * 9) // 2, 30
    for row, line in enumerate(SKULL):
        for col, ch in enumerate(line):
            if ch == "X":
                shade = (236, 208, 138) if row < 5 else (196, 154, 76)
                for y in range(sy + row * scale, sy + (row + 1) * scale):
                    for x in range(sx + col * scale, sx + (col + 1) * scale):
                        px[y][x] = shade

    _write_atomic(path, _encode_png(px))
    return path


# ---------------------------------------------------------------- app icon (.ico)
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _icon_pixels(size: int) -> list[list[tuple]]:
    """A rounded walnut tile with the brass skull, RGBA, edges smoothed by supersampling."""
    radius = size * 0.22
    top, bottom = (140, 78, 36), (48, 22, 8)
    rows = []
    for y in range(size):
        row = []
        wood = _mix(top, bottom, y / max(1, size - 1))
        for x in range(size):
            hits = 0
            for sy in range(4):
                for sx in range(4):
                    px_, py_ = x + (sx + 0.5) / 4, y + (sy + 0.5) / 4
                    cx = min(max(px_, radius), size - radius)
                    cy = min(max(py_, radius), size - radius)
                    hits += (px_ - cx) ** 2 + (py_ - cy) ** 2 <= radius ** 2
            row.append((*wood, round(255 * hits / 16)))
        rows.append(row)

    scale = max(1, round(size * 0.72 / 12))
    ox = (size - 12 * scale) // 2
    oy = (size - 11 * scale) // 2
    for r, line in enumerate(SKULL):
        for c, ch in enumerate(line):
            if ch != "X":
                continue
            color = (240, 212, 140) if r < 5 else (200, 156, 76)
            for y in range(oy + r * scale, oy + (r + 1) * scale):
                for x in range(ox + c * scale, ox + (c + 1) * scale):
                    if 0 <= x < size and 0 <= y < size:
                        rows[y][x] = (*color, 255)
    return rows


def write_icon_ico(path: str) -> str:
    """Multi-size Windows icon (PNG-compressed entries, fine on Vista and later)."""
    images = [_encode_png(_icon_pixels(s)) for s in ICON_SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    for size, data in zip(ICON_SIZES, images):
        dim = 0 if size >= 256 else size   # 0 means 256 in an ICO directory
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    _write_atomic(path, header + entries + b"".join(images))
    return path


def ensure_icon_ico(path: str | None = None) -> str:
    path = path or os.path.join(tempfile.gettempdir(), "etherpiraat_icoon_v1.ico")
    if os.path.isfile(path) and os.path.getsize(path) > 500:
        return path
    return write_icon_ico(path)


# ---------------------------------------------------------------- tiny PNG writer
def _encode_png(px: list[list[tuple]]) -> bytes:
    height, width = len(px), len(px[0])
    channels = len(px[0][0])   # 3 = RGB, 4 = RGBA
    raw = b"".join(b"\x00" + bytes(c for p in row for c in p) for row in px)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    color_type = 6 if channels == 4 else 2
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def _write_atomic(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
