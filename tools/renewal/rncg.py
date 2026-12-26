#!/usr/bin/env python3
"""rncg.py - the PC-98 CGs for the Renewal (patches/rn.c, Options > CGs > PC-98).

Source: the PC-98 version's VIS/HVS LFGs (SIZUKU\\VIS and SIZUKU\\HVS of a PC-98 image,
Japanese or English: paths.ini pc98_hdi, src_from_hdi). Each one keeps its pixels' shape: 640x400 scaled evenly
to 800x500 (x5 then 4x4 blocks averaged, so the dithering keeps its look) with black bars
above and below, and is written as a BJR (tools/renewal/bjr.py scrambling, the name as key) under every
Renewal name of that CG in renewal/cg_map.tsv: the CG and its BJR variants (the Renewal's
expression changes; the PC-98 had one picture).
Variants that are not 4:3 (v00121, an 800x1200 scroll) keep the Renewal picture; 1040x780 pan
variants get the picture at that size.
The variants that are .bmp files are 32-bit overlays the scripts lay over the CG (SetBmp,
e.g. v00082-v00085.bmp in SCN134); they get a copy with every pixel transparent, so no Renewal
piece shows on the PC-98 picture. Renewal-only CGs stay.

  rncg.py OUTDIR [--force]      -> OUTDIR/pc98cg/*.BJR, *.bmp (loose, read by rn.c)
"""
import io, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import kcap, lfg
import numpy as np
from PIL import Image

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
import config
GAME = config.get('renewal_game')
SRC = config.get('pc98cg_src') or os.path.join(ROOT, 'renewal', 'pc98cg', 'src')
DATA = config.get('renewal_data') or os.path.join(ROOT, 'renewal')     # the mapping tables
CG_MAP = os.path.join(DATA, 'cg_map.tsv')
BG_MAP = os.path.join(DATA, 'bg_map.tsv')
BG_VOTES = os.path.join(DATA, 'bg_votes.tsv')
SPRITE_MAP = os.path.join(DATA, 'sprite_map.tsv')


def src_from_hdi(img, dest):
    """the PC-98 LFGs this needs, from a PC-98 image (Japanese or English) (VIS, HVS -> DEST,
    BCK -> DEST/bck, CHR -> DEST/chr)"""
    import hdi
    h = hdi.Hdi(img)
    for sub, to in (('VIS', ''), ('HVS', ''), ('BCK', 'bck'), ('CHR', 'chr')):
        os.makedirs(os.path.join(dest, to), exist_ok=True)
        for nm, isdir, _ in h.listdir('SIZUKU/' + sub):
            if not isdir and nm.upper().endswith('.LFG'):
                open(os.path.join(dest, to, nm.upper()), 'wb').write(h.read('SIZUKU/%s/%s' % (sub, nm)))
    return dest
W95_EXE = os.path.join(ROOT, 'W95', 'SIZUKU', 'SIZUKU.EXE')
BG_TABLE = 0x414710          # W95: 64 x (file number, colours 1-3 as 8-bit RGB)


def bjr_encode(header, rgb, name):
    """rgb: 800x600 PIL image -> BJR bytes with the original file's header (bjr.py, inverted)"""
    w, h = struct.unpack_from('<ii', header, 18); h = abs(h)
    off = struct.unpack_from('<I', header, 10)[0]
    assert rgb.size == (w, h), (rgb.size, w, h)
    s = sum(name.encode()) & 0xFF; x = 0
    for b in name.encode():
        x ^= b
    stride = w * 3 + (w & 3)
    ev = bytes((255 + s - v) & 0xFF for v in range(256))
    od = bytes((v + s) & 0xFF for v in range(256))
    bgr = rgb.tobytes('raw', 'BGR')
    out = bytearray(header[:off]) + bytearray(stride * h)
    r = x % h
    for i in range(h):
        r = (r + 7) % h
        row = bgr[i * w * 3:(i + 1) * w * 3]
        enc = bytearray(w * 3)
        enc[0::2] = row[0::2].translate(ev)
        enc[1::2] = row[1::2].translate(od)
        out[off + r * stride:off + r * stride + w * 3] = enc
    return bytes(out)


def fit(a, size):
    """640x400 RGB array -> size: scaled evenly to the width (square pixels, 800x600 -> 800x500),
    centred, black above and below"""
    W, H = size
    h = round(W * 400 / 640)
    big = Image.fromarray(a).resize((3200, 2000), Image.NEAREST).resize((W, h), Image.BOX)
    out = np.zeros((H, W, 3), np.uint8)
    out[(H - h) // 2:(H - h) // 2 + h] = np.asarray(big)
    return out


def pc98_picture(path, size):
    im, (xo, yo) = lfg.to_image(open(path, 'rb').read())
    canvas = Image.new('RGB', (640, 400))
    canvas.paste(im.convert('RGB'), (xo, yo))
    return Image.fromarray(fit(np.asarray(canvas), size))


def transparent(b):
    off = struct.unpack_from('<I', b, 10)[0]
    return b[:off] + bytes(len(b) - off)


def build(outdir, force=False):
    if not os.path.isdir(SRC):
        if not (config.pc98_hdi() and os.path.exists(config.pc98_hdi())):
            return 'no PC-98 image (paths.ini pc98_hdi): no PC-98 CGs'
        src_from_hdi(config.pc98_hdi(), SRC)
    d, ents = kcap.read(os.path.join(GAME, 'grp.pak'))
    E = {e[0].lower(): e for e in ents}
    out = os.path.join(outdir, 'pc98cg'); os.makedirs(out, exist_ok=True)
    n = {'cg': 0, 'overlay': 0, 'no pc98': []}
    for ln in open(CG_MAP, encoding='utf-8').read().splitlines()[1:]:
        f = ln.split('\t')
        if f[0] in ('-', ''):
            continue
        src = os.path.join(SRC, f[0].upper())
        if not os.path.exists(src):
            n['no pc98'].append(f[0]); continue
        names = [f[1]] + (f[2].split() if len(f) > 2 else [])
        pics = {}
        for nm in names:
            dst = os.path.join(out, nm)
            if os.path.exists(dst) and not force:
                continue
            raw = kcap.get(d, E[nm.lower()])
            if nm.lower().endswith('.bjr'):
                w, h = struct.unpack_from('<ii', raw, 18); size = (w, abs(h))
                if size[0] * 3 != size[1] * 4:          # not 4:3 (a scrolling CG)
                    n.setdefault('kept', []).append(nm); continue
                if size not in pics:
                    pics[size] = pc98_picture(src, size)
                open(dst, 'wb').write(bjr_encode(raw, pics[size], nm)); n['cg'] += 1
            else:
                open(dst, 'wb').write(transparent(raw)); n['overlay'] += 1
    n.update(build_bg_sprites(out, force))
    return n


# ---------------------------------------------------------------- backgrounds
# The PC-98 backgrounds (SIZUKU\\BCK, byte-identical to the W95 max_s*.lfg) get colours 1-3 from
# the background table: one picture, several times of day. A Renewal background
# (bak.pak s<picture><time><variant>.bmp) gets the PC-98 picture and tint of the W95 id the
# scripts show it for (renewal/bg_votes.tsv, the mapping made for the W95 graphics mod);
# a time of day no id was voted for gets the picture's other tints, nearest in colour.
# Backgrounds the PC-98 never had get the 800x500 frame (build_bg_sprites).


def bg_table():
    p = os.path.join(DATA, 'bg_table.hex')        # the same, written once (no W95 needed)
    if os.path.exists(p):
        return {i: bytes.fromhex(l) for i, l in enumerate(open(p).read().split())}
    sys.path.insert(0, os.path.dirname(HERE))
    import szexe
    d = bytearray(open(W95_EXE, 'rb').read())
    o = szexe.va_to_off(d, BG_TABLE)
    return {i: bytes(d[o + 10 * i:o + 10 * i + 10]) for i in range(64)}


def bg_targets(names):
    """Renewal bak names -> W95 background id"""
    table = bg_table()
    pics = {}
    for l in open(BG_MAP, encoding='utf-8').read().splitlines()[1:]:
        f = l.split('\t')
        if f[0].startswith('max_s') and f[1]:
            pics[int(f[0][5:])] = re.compile(f[1].replace('?', r'(\d)') + r'\.bmp$')
    votes = {}
    for l in open(BG_VOTES, encoding='utf-8').read().splitlines()[1:]:
        f = l.split('\t')
        votes[int(f[0])] = [(v.split(':')[0] + '.bmp', int(v.split(':')[1])) for v in f[2].split()]
    best = {}                       # name -> (votes, id)
    for bid in range(1, 64):
        rx = pics.get(table[bid][0])
        if not rx:
            continue
        for nm, v in votes.get(bid, []):
            if rx.match(nm) and v > best.get(nm, (0,))[0]:
                best[nm] = (v, bid)
    out = {nm: b for nm, (v, b) in best.items()}
    # the rest of each picture's names: the tint of that picture nearest the Renewal one
    rest = {}
    for nm in names:
        if nm in out:
            continue
        for fileno, rx in pics.items():
            if rx.match(nm):
                rest[nm] = [b for b in range(1, 64) if table[b][0] == fileno]
    return out, table, rest


def pc98_bg(fileno, tint, size):
    rw, rh, xo, yo, pal, trans, px = lfg.decode(
        open(os.path.join(SRC, 'bck', 'MAX_S%02d.LFG' % fileno), 'rb').read())
    pal = [list(c) for c in pal]
    for k in range(3):
        pal[1 + k] = list(tint[1 + 3 * k:4 + 3 * k])
    ix = np.frombuffer(px, np.uint8).reshape(rh, rw)
    canvas = np.zeros((400, 640, 3), np.uint8)
    canvas[yo:yo + rh, xo:xo + rw] = np.asarray(pal, np.uint8)[ix]
    a = fit(canvas, (800, 600))
    if size != (800, 600):          # 880x660 (room to shake): the picture in the middle
        px_, py_ = (size[0] - 800) // 2, (size[1] - 600) // 2
        a = np.pad(a, ((py_, size[1] - 600 - py_), (px_, size[0] - 800 - px_), (0, 0)))
    return a


def bmp_pixels(b, a):
    """b: original BMP (24-bit, same size); a: HxWx3 -> b with its pixels replaced"""
    off = struct.unpack_from('<I', b, 10)[0]
    w, h = struct.unpack_from('<ii', b, 18)
    stride = (w * 3 + 3) & ~3
    rows = np.zeros((abs(h), stride), np.uint8)
    rows[:, :w * 3] = a[..., ::-1].reshape(abs(h), w * 3)
    if h > 0:
        rows = rows[::-1]
    return b[:off] + rows.tobytes() + b[off + rows.size:]

# ---------------------------------------------------------------- sprites
# A Renewal sprite (grp.pak c<char><pose>.bmp) is 32-bit with alpha; its header's
# resolution fields hold where it sits on the 800x600 screen (x, w=800 | y, h=600) - the
# loader (FUN_00403340) reads them. The PC-98 sprite (SIZUKU\\CHR, = W95 max_c*.lfg, colour
# 15... its own transparent colour) is placed as the PC-98 centre slot does (x 160-480 of
# 640) and scaled like the backgrounds (x1.25 both ways, below the 50 px bar).


def pc98_sprite(code):
    rw, rh, xo, yo, pal, trans, px = lfg.decode(
        open(os.path.join(SRC, 'chr', 'MAX_C%s.LFG' % code.upper()), 'rb').read())
    ix = np.frombuffer(px, np.uint8).reshape(rh, rw)
    rgb = np.asarray(pal, np.uint8)[ix].astype(float)
    al = (ix != trans).astype(float)
    big = lambda a: np.asarray(Image.fromarray(a).resize((rw * 5, rh * 5), Image.NEAREST))
    x0, y0 = (160 + xo) * 5 / 4, yo * 5 / 4 + 50      # 50: the bar above the 800x500 picture
    # square pixels like the backgrounds: x1.25 both ways (box-filter the x5 image by 4)
    W, H = round(rw * 5 / 4), round(rh * 5 / 4)
    prem = np.dstack([rgb * al[..., None], al * 255]).astype(np.uint8)
    p = np.asarray(Image.fromarray(big(prem), 'RGBA').resize((W, H), Image.BOX), float)
    a = p[..., 3:]
    out = np.where(a > 0, p[..., :3] * 255 / np.maximum(a, 1), 0)
    rgba = np.dstack([out, a]).round().clip(0, 255).astype(np.uint8)
    ys, xs = np.nonzero(rgba[..., 3])
    rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return rgba, round(x0) + xs.min(), round(y0) + ys.min()


def sprite_bmp(b, rgba, x, y):
    """a 32-bit sprite BMP in the original's header layout, with its own size and place"""
    h, w = rgba.shape[:2]
    hdr = bytearray(b[:54])
    oh = struct.unpack_from('<i', b, 22)[0]
    struct.pack_into('<I', hdr, 2, 54 + w * h * 4)
    struct.pack_into('<ii', hdr, 18, w, h if oh > 0 else -h)
    struct.pack_into('<I', hdr, 34, w * h * 4)
    x1, y1 = struct.unpack_from('<II', b, 38)
    struct.pack_into('<II', hdr, 38, (x1 & 0xFFFF0000) | x, (y1 & 0xFFFF0000) | y)
    px = rgba[..., [2, 1, 0, 3]]
    if oh > 0:
        px = px[::-1]
    return bytes(hdr) + px.tobytes()


# not pictures: s030xx door-opening masks, s080xx-s083xx title and omake, s103xx glow,
# s200xx / s999xx white "to be continued" and flash screens
UNFRAMED = re.compile(r's(030|08[0-3]|103|200|999)\d\d\.bmp$')


def build_bg_sprites(out, force=False):
    n = {'bg': 0, 'sprite': 0}
    d, ents = kcap.read(os.path.join(GAME, 'bak.pak'))
    E = {e[0].lower(): e for e in ents}
    targets, table, rest = bg_targets(sorted(E))
    for nm, ids in rest.items():            # by colour: Renewal picture vs each PC-98 tint
        if not ids:
            continue
        raw = kcap.get(d, E[nm])
        w, h = struct.unpack_from('<ii', raw, 18)
        ref = np.asarray(Image.open(io.BytesIO(raw)).convert('RGB').resize((40, 30)), float).mean((0, 1))
        def dist(b):
            m = pc98_bg(table[b][0], table[b], (800, 600))[::20, ::20].reshape(-1, 3).mean(0)
            return ((m - ref) ** 2).sum()
        targets[nm] = min(ids, key=dist)
    for nm, bid in sorted(targets.items()):
        dst = os.path.join(out, nm)
        if os.path.exists(dst) and not force:
            continue
        raw = kcap.get(d, E[nm])
        w, h = struct.unpack_from('<ii', raw, 18)
        if struct.unpack_from('<H', raw, 28)[0] != 24:
            continue
        a = pc98_bg(table[bid][0], table[bid], (w, abs(h)))
        open(dst, 'wb').write(bmp_pixels(raw, a)); n['bg'] += 1
    # Renewal-only backgrounds (no PC-98 picture): same frame as the PC-98 ones (the picture
    # cropped to 800x500 between the 50 px bars), so the PC-98 sprites stand on its bottom
    # edge everywhere. Flat ones (flashes, fades) stay as they are.
    for nm in sorted(E):
        if nm in targets or rest.get(nm) or not nm.endswith('.bmp'):
            continue
        dst = os.path.join(out, nm)
        if os.path.exists(dst) and not force:
            continue
        raw = kcap.get(d, E[nm])
        w, h = struct.unpack_from('<ii', raw, 18)
        if struct.unpack_from('<H', raw, 28)[0] != 24:
            continue
        a = np.asarray(Image.open(io.BytesIO(raw)).convert('RGB')).copy()
        if a.reshape(-1, 3).std(0).max() < 4 or UNFRAMED.match(nm):
            continue
        top = (abs(h) - 600) // 2 + 50
        a[:top] = 0; a[abs(h) - top:] = 0
        open(dst, 'wb').write(bmp_pixels(raw, a)); n['framed'] = n.get('framed', 0) + 1
    d, ents = kcap.read(os.path.join(GAME, 'grp.pak'))
    E = {e[0].lower(): e for e in ents}
    for l in open(SPRITE_MAP, encoding='utf-8').read().splitlines()[1:]:
        f = l.split('\t')
        if not f[1]:
            continue
        nm = f[1] + '.bmp'; dst = os.path.join(out, nm)
        if os.path.exists(dst) and not force:
            continue
        raw = kcap.get(d, E[nm])
        rgba, x, y = pc98_sprite(f[0][5:])
        open(dst, 'wb').write(sprite_bmp(raw, rgba, x, y)); n['sprite'] += 1
    return n


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    print(build(a[0] if a else os.path.join(ROOT, 'renewal', 'build'), '--force' in sys.argv))
