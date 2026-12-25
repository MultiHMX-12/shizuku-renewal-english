#!/usr/bin/env python3
"""bjr.py - Shizuku Renewal .BJR images (grp.pak v#####.BJR / h#####.BJR): 24-bit BMPs whose
rows and bytes are scrambled with a key made from the file name (雫.exe FUN_00402ae0):
  s = sum of the name's bytes, x = their XOR (name as the engine spells it, "v00010.BJR")
  output row i (top-down, i = 0..h-1) = stored row r, r starting at x % h, r = (r + 7) % h
  bytes of a row: even index -> 255 - b + s, odd index -> b - s   (mod 256)

  bjr.py IN.BJR OUT.png [--name v00010.BJR]
"""
import struct, sys


def decode(d, name):
    w, h = struct.unpack_from('<ii', d, 18); h = abs(h)
    off = struct.unpack_from('<I', d, 10)[0]
    s = sum(name.encode()) & 0xFF; x = 0
    for b in name.encode():
        x ^= b
    stride = w * 3 + (w & 3)
    rows = []; r = x % h
    ev = bytes((255 - b + s) & 0xFF for b in range(256))
    od = bytes((b - s) & 0xFF for b in range(256))
    for _ in range(h):
        r = (r + 7) % h
        src = d[off + r * stride:off + r * stride + w * 3]
        row = bytearray(w * 3)
        row[0::2] = src[0::2].translate(ev)
        row[1::2] = src[1::2].translate(od)
        rows.append(bytes(row))
    return w, h, b''.join(rows)          # BGR, top-down


def to_image(d, name):
    from PIL import Image
    w, h, px = decode(d, name)
    return Image.frombytes('RGB', (w, h), px, 'raw', 'BGR')


if __name__ == '__main__':
    import os
    a = sys.argv[1:]
    name = a[a.index('--name') + 1] if '--name' in a else os.path.basename(a[0])
    to_image(open(a[0], 'rb').read(), name).save(a[1])
