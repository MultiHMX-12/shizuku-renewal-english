#!/usr/bin/env python3
"""lfg.py - W95/PC-98 Leaf LFG images (MAX_DATA.PAK: vis/hvs/max_s/max_c...), after xlvns lfg.c.

"LEAFCODE", 24 bytes of 4-bit palette (16 colours, RG BR GB ...), u16 x/8, u16 y,
u16 w/8-1, u16 h-1, u8 direction (0 = column pairs, 1 = rows), u8 transparent colour,
u16 ?, u32 unpacked size, Leaf LZSS (MSB-first flags, not inverted). Each byte = 2 pixels.

  lfg.py IN.lfg OUT.png
"""
import struct, sys


def lzs(src, size):
    ring = bytearray(0x1000); m = 0xFEE; out = bytearray(); p = 0; c = 0; flag = 0
    while len(out) < size:
        if c == 0:
            flag = src[p]; p += 1; c = 8
        c -= 1
        if flag & 0x80:
            b = src[p]; p += 1; out.append(b); ring[m] = b; m = (m + 1) & 0xFFF
        else:
            v = src[p] | src[p + 1] << 8; p += 2
            pos = v >> 4
            for _ in range((v & 15) + 3):
                b = ring[pos]; out.append(b); ring[m] = b
                pos = (pos + 1) & 0xFFF; m = (m + 1) & 0xFFF
        flag = (flag << 1) & 0xFF
    return bytes(out[:size])


def decode(d):
    """-> (image size w, h, offset x, y, palette [(r,g,b)]*16, transparent, pixels rows) """
    assert d[:8] == b'LEAFCODE'
    pal = []
    for b in d[8:32]:
        hi = b & 0xF0; lo = b & 0x0F
        pal += [hi | hi >> 4, lo | lo << 4]
    pal = [tuple(pal[i:i + 3]) for i in range(0, 48, 3)]
    # x0/8 and x1/8 are signed: the game adds them to the sprite slot (FUN_0040d9b0)
    xo = struct.unpack_from('<h', d, 32)[0] * 8; yo = struct.unpack_from('<H', d, 34)[0]
    w = (struct.unpack_from('<h', d, 36)[0] + 1) * 8; h = struct.unpack_from('<H', d, 38)[0] + 1
    direction, trans = d[40], d[41]
    size = struct.unpack_from('<I', d, 44)[0]
    work = lzs(d[48:], size)
    rw, rh = w - xo, h - yo
    px = bytearray(rw * rh)
    def two(b):
        return (((b & 0x80) >> 4 | (b & 0x20) >> 3 | (b & 0x08) >> 2 | (b & 0x02) >> 1),
                ((b & 0x40) >> 3 | (b & 0x10) >> 2 | (b & 0x04) >> 1 | (b & 0x01)))
    if not direction:
        x = y = 0
        for b in work:
            a, c = two(b)
            if y < rh and x + 1 < rw + 1:
                px[rw * y + x] = a
                if x + 1 < rw:
                    px[rw * y + x + 1] = c
            y += 1
            if y >= rh:
                y = 0; x += 2
    else:
        i = 0
        for b in work:
            a, c = two(b)
            if i < len(px): px[i] = a
            if i + 1 < len(px): px[i + 1] = c
            i += 2
    return rw, rh, xo, yo, pal, trans, bytes(px)


def to_image(d):
    from PIL import Image
    rw, rh, xo, yo, pal, trans, px = decode(d)
    im = Image.frombytes('P', (rw, rh), px)
    im.putpalette([c for rgb in pal for c in rgb])
    return im, (xo, yo)


if __name__ == '__main__':
    im, _ = to_image(open(sys.argv[1], 'rb').read())
    im.convert('RGB').save(sys.argv[2])
