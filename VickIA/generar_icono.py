from __future__ import annotations
import math
import struct
import zlib
from pathlib import Path

SIZE = 64
pixels = [[(0, 0, 0, 0) for _ in range(SIZE)] for _ in range(SIZE)]

def blend(x, y, color):
    if 0 <= x < SIZE and 0 <= y < SIZE:
        pixels[y][x] = color

def rounded_rect(x0, y0, x1, y1, radius, color):
    for y in range(y0, y1):
        for x in range(x0, x1):
            cx = min(max(x, x0 + radius), x1 - radius - 1)
            cy = min(max(y, y0 + radius), y1 - radius - 1)
            if (x-cx)**2 + (y-cy)**2 <= radius**2:
                blend(x, y, color)

# Marco oscuro y ribete cian luminoso.
rounded_rect(2, 2, 62, 62, 13, (18, 43, 76, 255))
rounded_rect(5, 5, 59, 59, 10, (39, 199, 230, 255))
rounded_rect(8, 8, 56, 56, 8, (18, 43, 76, 255))

# Cabecera y tres líneas de menú.
rounded_rect(15, 15, 49, 21, 3, (49, 210, 235, 255))
for y in (27, 37, 47):
    rounded_rect(14, y, 50, y + 6, 3, (226, 244, 252, 255))
    rounded_rect(18, y + 2, 21, y + 4, 1, (39, 199, 230, 255))

# Destello coral en la esquina superior derecha.
for y in range(7, 20):
    for x in range(43, 56):
        dx, dy = x - 49, y - 13
        d = abs(dx) + abs(dy)
        if (dx == 0 and abs(dy) <= 6) or (dy == 0 and abs(dx) <= 6) or (abs(dx) == abs(dy) and abs(dx) <= 3):
            blend(x, y, (255, 128, 111, 255))
# Reabrir centro del destello en coral claro.
blend(49, 13, (255, 190, 166, 255))

def png_bytes():
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for rgba in row:
            raw.extend(rgba)
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">2I5B", SIZE, SIZE, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))

png = png_bytes()
ico_header = struct.pack("<HHH", 0, 1, 1)
ico_entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
Path(__file__).with_name("icono.ico").write_bytes(ico_header + ico_entry + png)
print("Icono creado: icono.ico")
