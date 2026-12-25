#!/usr/bin/env python3
"""rncredits.py - the Renewal's ending credits in English (grp.pak EDb*.bmp), in Marcellus like
the menus (rnmenu.py).

Two kinds of image:
  tile    EDbT_0nn / EDbT_1nn / EDb201: 8-bit, then a second plane of the same size = alpha (the
          palette's colour 0, white, is the only colour); bfReserved1 = 1 and the resolution
          fields give the place on the 800x600 screen (x = low16 of 0x26, y = low16 of 0x2A).
  scroll  EDb200 / EDb300: 800 x 15700 / 11790, 8-bit grey palette (index order scrambled), the
          staff roll scrolled up.
Each text item (a line, or a run of a line split by a wide gap) is found by its ink, erased and
redrawn in English centred on the same place, the size taken from the Japanese line height. A
tile too narrow for its English is widened around its centre (its x moved to match).

map/renewal_credits.tsv: image, item number (top to bottom, left to right), JP, EN; EN "=" keeps
the original pixels (the Leaf logo).

  rncredits.py [OUTDIR]       -> OUTDIR/grp/EDb*.bmp
  rncredits.py --dump DIR     item crops for writing the TSV
"""
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import kcap

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
try:
    import config
    MAPDIR = config.get('map') or os.path.join(ROOT, 'map')
except ImportError:
    MAPDIR = os.path.join(ROOT, 'map')
import config
GAME = config.get('renewal_game')
TSV = os.path.join(MAPDIR, 'renewal_credits.tsv')
FONT = os.path.join(ROOT, 'renewal', 'fonts', 'Marcellus-Regular.ttf')
OUTDIR = os.path.join(ROOT, 'renewal', 'build')
SS = 4                                  # supersampling for the text


def names(ents):
    return [e for e in ents if e[0].startswith('EDbT_') or e[0] in ('EDb200.bmp', 'EDb201.bmp', 'EDb300.bmp')]


def read(b):
    """-> (kind, ink array 0..255 (top-down), extra)"""
    off = struct.unpack_from('<I', b, 10)[0]
    w, h = struct.unpack_from('<ii', b, 18)
    st = (w + 3) & ~3
    if b[6] == 1:
        a = np.frombuffer(b, np.uint8, st * h, off + st * h).reshape(h, st)[::-1, :w].copy()
        return 'tile', a
    pal = np.frombuffer(b, np.uint8, 1024, 54).reshape(256, 4)[:, :3]
    idx = np.frombuffer(b, np.uint8, st * h, off).reshape(h, st)[::-1, :w]
    lum = pal.max(axis=1)[idx]
    return 'scroll', lum.astype(np.uint8)


def items(ink, gap_y=6, gap_x=150):
    """text items: [(x0, y0, x1, y1)] top to bottom, left to right"""
    rows = np.nonzero((ink > 24).any(axis=1))[0]
    bands = []
    for y in rows:
        if bands and y - bands[-1][1] <= gap_y:
            bands[-1][1] = y
        else:
            bands.append([y, y])
    out = []
    for y0, y1 in bands:
        cols = np.nonzero((ink[y0:y1 + 1] > 24).any(axis=0))[0]
        runs = []
        for x in cols:
            if runs and x - runs[-1][1] <= gap_x:
                runs[-1][1] = x
            else:
                runs.append([x, x])
        for x0, x1 in runs:
            ys = np.nonzero((ink[y0:y1 + 1, x0:x1 + 1] > 24).any(axis=1))[0]
            out.append((x0, y0 + ys[0], x1 + 1, y0 + ys[-1] + 1))
    return out


def read_tsv():
    rows = {}
    for line in open(TSV, encoding='utf-8'):
        if line.startswith('#') or not line.strip():
            continue
        img, n, jp, en = (line.rstrip('\n').split('\t') + ['', '', '', ''])[:4]
        rows[(img, int(n))] = en
    return rows


def text_mask(text, px):
    """white-on-black L image of text at px pixels (Marcellus, supersampled)"""
    f = ImageFont.truetype(FONT, px * SS)
    l, t, r, b = f.getbbox(text)
    asc, desc = f.getmetrics()
    im = Image.new('L', (r - l + 4 * SS, asc + desc + 2 * SS), 0)
    ImageDraw.Draw(im).text((2 * SS - l, SS), text, font=f, fill=255)
    im = im.resize((max(1, im.width // SS), max(1, im.height // SS)), Image.LANCZOS)
    cap = ImageFont.truetype(FONT, px).getbbox('H')
    return np.asarray(im), (asc // SS + 1, cap[3] - cap[1])      # baseline row, cap height


def size_for(h):
    """Japanese item height -> Marcellus size giving a cap height of ~70 % of it"""
    return max(9, round(h * 0.70 / 0.70))


def render(ink, boxes, texts, width_limit):
    """erase every box with an English text and draw it centred there. -> new ink, needed width"""
    out = ink.copy()
    need = (out.shape[1], 0, out.shape[1])
    draws = []
    for (x0, y0, x1, y1), en in zip(boxes, texts):
        if en == '=':
            continue
        out[y0:y1, x0:x1] = 0
        if not en:
            continue
        px = size_for(y1 - y0)
        while True:
            m, (base, cap) = text_mask(en, px)
            if m.shape[1] <= width_limit or px <= 8:
                break
            px -= 1
        cx = (x0 + x1) / 2
        cy = (y0 + y1) / 2
        draws.append((m, round(cx - m.shape[1] / 2), round(cy + cap / 2 - base)))
    lo = min([0] + [x for m, x, y in draws])
    hi = max([out.shape[1]] + [x + m.shape[1] for m, x, y in draws])
    return out, draws, lo, hi


def paste(canvas, m, x, y):
    h, w = m.shape
    ys, xs = max(0, -y), max(0, -x)
    ye, xe = min(h, canvas.shape[0] - y), min(w, canvas.shape[1] - x)
    if ye > ys and xe > xs:
        reg = canvas[y + ys:y + ye, x + xs:x + xe]
        np.maximum(reg, m[ys:ye, xs:xe], out=reg)


def write_tile(b, ink, x_shift):
    """the tile's header and palette with ink as its alpha (colour plane 0 = white)"""
    h, w = ink.shape
    st = (w + 3) & ~3
    hdr = bytearray(b[:struct.unpack_from('<I', b, 10)[0]])
    struct.pack_into('<ii', hdr, 18, w, h)
    plane = np.zeros((h, st), np.uint8)
    a = plane.copy(); a[:, :w] = ink[::-1]
    data = plane.tobytes() + a.tobytes()
    struct.pack_into('<I', hdr, 34, len(data))
    struct.pack_into('<I', hdr, 2, len(hdr) + len(data))
    rx = struct.unpack_from('<I', hdr, 38)[0]
    x = (rx & 0xFFFF) + x_shift
    struct.pack_into('<I', hdr, 38, (rx & 0xFFFF0000) | (x & 0xFFFF))
    return bytes(hdr) + data


def write_scroll(b, lum, orig_lum):
    """back to palette indices: changed pixels to the nearest grey of the palette"""
    off = struct.unpack_from('<I', b, 10)[0]
    w, h = struct.unpack_from('<ii', b, 18)
    st = (w + 3) & ~3
    pal = np.frombuffer(b, np.uint8, 1024, 54).reshape(256, 4)[:, :3].astype(int)
    grey = [i for i in range(256) if pal[i, 0] == pal[i, 1] == pal[i, 2]]
    g = np.array([pal[i, 0] for i in grey])
    lut = np.array([grey[int(np.abs(g - v).argmin())] for v in range(256)], np.uint8)
    idx = np.frombuffer(b, np.uint8, st * h, off).reshape(h, st)[::-1].copy()
    ch = lum != orig_lum
    idx[:, :w][ch] = lut[lum[ch]]
    return b[:off] + idx[::-1].tobytes() + b[off + st * h:]


def build(outdir=OUTDIR):
    d, ents = kcap.read(os.path.join(GAME, 'grp.pak'))
    rows = read_tsv()
    os.makedirs(os.path.join(outdir, 'grp'), exist_ok=True)
    n = 0
    for e in names(ents):
        name = e[0][:-4]
        b = kcap.get(d, e)
        kind, ink = read(b)
        boxes = items(ink)
        texts = [rows.get((name, i + 1), '') for i in range(len(boxes))]
        if not any(texts):
            continue
        if kind == 'tile':
            out, draws, lo, hi = render(ink, boxes, texts, 790)
            w = ink.shape[1]
            grow = max(0, -lo, hi - w)
            W = w + 2 * grow
            H = max([ink.shape[0]] + [y + m.shape[0] for m, x, y in draws])   # descenders
            canvas = np.zeros((H, W), np.uint8)
            canvas[:ink.shape[0], grow:grow + w] = out
            for m, x, y in draws:
                paste(canvas, m, x + grow, y)
            nb = write_tile(b, canvas, -grow)
        else:
            out, draws, lo, hi = render(ink, boxes, texts, 780)
            for m, x, y in draws:
                paste(out, m, x, y)
            nb = write_scroll(b, out, ink)
        open(os.path.join(outdir, 'grp', e[0]), 'wb').write(nb)
        n += 1
    return {'images': n}


def dump(outdir):
    d, ents = kcap.read(os.path.join(GAME, 'grp.pak'))
    os.makedirs(outdir, exist_ok=True)
    for e in names(ents):
        kind, ink = read(kcap.get(d, e))
        for i, (x0, y0, x1, y1) in enumerate(items(ink)):
            Image.fromarray(ink[y0:y1, x0:x1]).save(os.path.join(outdir, '%s_%02d.png' % (e[0][:-4], i + 1)))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--dump']:
        dump(sys.argv[2])
    else:
        print(build(*(sys.argv[1:] or [OUTDIR])))
