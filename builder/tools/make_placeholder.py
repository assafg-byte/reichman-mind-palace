#!/usr/bin/env python3
"""Write a plain 16:9 placeholder PNG with a 10% grid (stdlib only), for test builds."""
import struct, sys, zlib
def png(path, w=1600, h=900):
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            grid = (x % (w // 10) < 2) or (y % (h // 10) < 2)
            rows += bytes((70, 85, 105) if grid else (30, 41, 59))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    open(path, "wb").write(data)
for p in sys.argv[1:]:
    png(p)
