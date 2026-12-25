#!/usr/bin/env python3
"""rnmenu.py - the Renewal's menus in English: the words baked into its system images,
redrawn in Marcellus with each original's own colours and glow
(tools/renewal/glowtext.py learns them from the Japanese).

  t0011.bmp            title menu atlas (FUN_0049a310): 632x864, 36 rows of 24 px, three per
                       entry (bright / normal / dim), word centred on x 316, plain on black
                       (the engine adds the glow). Sprites draw the 120 px middle (x 256-376;
                       243-389 for two entries) or the whole row.
  sys0110-0113         right-click menu, four states (glow baked in, black background)
  sys0200/0300/0400    save / load / options screens: heading; options: the row labels
  sys0250/0350         overwrite / load confirmation boxes; sys0251 their Yes/No highlights
  sys0410-0416         option buttons, seven states of the same grid
The Japanese is painted out first: every background here is either black, constant along a
row (scanlines: filled between the pixels left and right of the word) or a flat button
(filled with the column next to the word). Labels: map/renewal_menu.tsv (image, n, jp, en).

  rnmenu.py [OUTDIR]        -> OUTDIR/grp/*.bmp (loose files, read before grp.pak)
"""
import io, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import kcap, glowtext as G

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
try:
    import config
    MAPDIR = config.get('map') or os.path.join(ROOT, 'map')
except ImportError:
    MAPDIR = os.path.join(ROOT, 'map')
sys.path.insert(1, os.path.dirname(HERE))
import config
GAME = config.get('renewal_game')
FONT = os.path.join(ROOT, 'renewal', 'fonts', 'Marcellus-Regular.ttf')
TITLE = os.path.join(MAPDIR, 'renewal_title.tsv')
LABELS = os.path.join(MAPDIR, 'renewal_menu.tsv')

# ---------------------------------------------------------------- title atlas

W, ROW, CX, SIZE, BASE, SS = 632, 24, 316, 20, 18, 4
TINTS = [(255, 255, 255), (167, 153, 191), (77, 80, 129)]
LIMIT = {9: 146, 10: 146}                       # wider sprite rect for these entries


def title_word(text, limit):
    f = ImageFont.truetype(FONT, SIZE * SS)
    w = f.getlength(text)
    sx = min(1.0, (limit - 4) * SS / w)          # squeeze only if it would not fit
    big = Image.new('L', (int(w) + 8 * SS, ROW * SS), 0)
    ImageDraw.Draw(big).text((4 * SS, BASE * SS), text, font=f, fill=255, anchor='ls')
    big = big.resize((max(1, int(big.size[0] * sx)), big.size[1]), Image.LANCZOS)
    return big.resize((max(1, big.size[0] // SS), ROW), Image.LANCZOS)


def title_atlas():
    rows = [l.split('\t') for l in open(TITLE, encoding='utf-8').read().splitlines()[1:]]
    out = np.zeros((len(rows) * 3 * ROW, W, 3))
    for r, _, en in rows:
        r = int(r)
        m = np.asarray(title_word(en, LIMIT.get(r, 120)), float) / 255
        x = CX - m.shape[1] // 2
        for k, tint in enumerate(TINTS):
            y = (r * 3 + k) * ROW
            out[y:y + ROW, x:x + m.shape[1]] = m[..., None] * tint
    return Image.fromarray(out.round().astype(np.uint8))

# ---------------------------------------------------------------- painting out


def _sides(l, r, tol=25):
    """one sample left and right of the word per row. Where they disagree, the word's glow
    reached one of them: keep the one nearer the other rows of the same scanline parity
    for both (rows where both agree keep their own colour: rules and lines stay)"""
    l = l.copy(); r = r.copy()
    for p in (0, 1):
        sl, sr = l[p::2], r[p::2]
        ml, mr = np.median(sl, 0), np.median(sr, 0)
        bad = np.abs(sl - sr).max(-1) > tol
        lbad = bad & (np.abs(sl - ml).max(-1) > np.abs(sr - mr).max(-1))
        rbad = bad & ~lbad
        sl[lbad] = sr[lbad]; sr[rbad] = sl[rbad]
        l[p::2], r[p::2] = sl, sr
    return l, r


def erase_rows(a, box, pad=1):
    """fill box from the pixels just left and right of it, row by row"""
    x0, y0, x1, y1 = box
    l, r = _sides(a[y0:y1, x0 - pad:x0].mean(1), a[y0:y1, x1:x1 + pad].mean(1))
    t = (np.arange(x1 - x0) + 0.5) / (x1 - x0)
    a[y0:y1, x0:x1] = l[:, None] * (1 - t)[None, :, None] + r[:, None] * t[None, :, None]


def erase_face(a, box, q=20):
    """fill box row by row with a low percentile of the row (a striped button face: the text
    covers less than half of each row)"""
    x0, y0, x1, y1 = box
    a[y0:y1, x0:x1] = np.percentile(a[y0:y1, x0:x1], q, axis=1)[:, None]


def _grow(m, k):
    for _ in range(k):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m


def erase_glow(a, box, it=600):
    """paint out pinkish glowing text over a picture: the glow (red above green), the white
    cores it surrounds and 2 px around, filled in from the pixels above and beside (repeated
    4-neighbour averaging)"""
    x0, y0, x1, y1 = box
    r = a[y0:y1, x0:x1, :3]
    glow = (r[..., 0] - r[..., 1]) > 6
    core = (r.max(-1) > 40) & _grow(glow, 4)
    m = _grow(glow | core, 2)
    m[0, :] = False; m[:, [0, -1]] = False     # the bottom row (above the rule) is glow too
    v = r.copy()
    v[m] = r[~m].mean(0)
    for _ in range(it):
        avg = (np.roll(v, 1, 0) + np.roll(v, -1, 0) + np.roll(v, 1, 1) + np.roll(v, -1, 1)) / 4
        v[m] = avg[m]
    a[y0:y1, x0:x1, :3] = v


def erase_col(a, box, xref):
    """fill box with the column xref (a flat button: rows differ, columns do not)"""
    x0, y0, x1, y1 = box
    a[y0:y1, x0:x1] = a[y0:y1, xref][:, None]


def text_box(orig, bg, box, thr=14):
    x0, y0, x1, y1 = box
    d = np.abs(orig[y0:y1, x0:x1] - bg[y0:y1, x0:x1]).sum(-1) > thr
    ys, xs = np.nonzero(d)
    return x0 + xs.min(), y0 + ys.min(), x0 + xs.max() + 1, y0 + ys.max() + 1

# ---------------------------------------------------------------- one word


def place(out, orig, bg, box, text, size, align='c', limit=None, style=None, core_box=None, min_size=None):
    """write text where the Japanese in box was. bg = orig with box painted out; out gets
    the result. align: c/l/r against the Japanese's extent, centred vertically on it"""
    tb = text_box(orig, bg, box)
    st = style or G.learn(orig, bg, box)
    m, _ = G.mask(text, FONT, size, bold=1)
    while min_size and limit and m.shape[1] > limit and size > min_size:
        size -= 1
        m, _ = G.mask(text, FONT, size, bold=1)
    if limit and m.shape[1] > limit:            # squeeze to fit
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize(
            (limit, m.shape[0]), Image.LANCZOS), float) / 255
    # the Japanese core (not its glow) gives the anchor
    cb = core_box or tb
    cy = (cb[1] + cb[3]) // 2
    if align == 'l':
        x = cb[0]
    elif align == 'r':
        x = cb[2] - m.shape[1]
    else:
        x = (cb[0] + cb[2] - m.shape[1]) // 2
    # Marcellus: centre on the x-height band, not the full box (looks centred with caps)
    y = cy - m.shape[0] // 2
    out[box[1]:box[3], box[0]:box[2]] = bg[box[1]:box[3], box[0]:box[2]]
    G.draw(out, m, x, y, st)
    return st


def core_extent(orig, bg, box, st):
    x0, y0, x1, y1 = box
    c = np.abs(orig[y0:y1, x0:x1] - st['core']).max(-1) <= 40
    c &= np.abs(orig[y0:y1, x0:x1] - bg[y0:y1, x0:x1]).sum(-1) > 14
    ys, xs = np.nonzero(c)
    return x0 + xs.min(), y0 + ys.min(), x0 + xs.max() + 1, y0 + ys.max() + 1

# ---------------------------------------------------------------- the images


def labels():
    t = {}
    for l in open(LABELS, encoding='utf-8').read().splitlines()[1:]:
        f = l.split('\t')
        t[(f[0], int(f[1]))] = f[3]
    return t


def job(orig, items, lab, name, centre=False, min_size=None):
    """items: (n, box, erase, size, align, limit); erase: 'black', 'rows', 'face' or ('col', x).
    centre: on the box, not on the Japanese; min_size: shrink to fit before squeezing"""
    bg = orig.copy()
    for n, box, er, size, align, limit in items:
        if er == 'rows':
            erase_rows(bg, box)
        elif er == 'black':
            bg[box[1]:box[3], box[0]:box[2]] = 0
        elif er == 'face':
            erase_face(bg, box)
        elif er == 'glow':
            erase_glow(bg, box)
        else:
            erase_col(bg, box, er[1])
    out = bg.copy()
    for n, box, er, size, align, limit in items:
        st = G.learn(orig, bg, box)
        cb = box if centre else core_extent(orig, bg, box, st)
        place(out, orig, bg, box, lab[(name, n)], size, align, limit, st, cb, min_size)
    return out


MENU = [(0, (255, 130, 470, 190)), (1, (255, 200, 470, 260)), (2, (255, 270, 470, 330)),
        (3, (255, 340, 470, 400)), (4, (255, 410, 470, 470))]
HEAD = (540, 112, 790, 168)
CONFIRM = [(0, (150, 22, 650, 52)), (1, (150, 52, 650, 82)),
           (2, (244, 97, 364, 124)), (3, (436, 97, 556, 124))]
YESNO = [(0, (3, 3, 125, 28)), (1, (131, 3, 253, 28)),
         (0, (3, 34, 125, 59)), (1, (131, 34, 253, 59))]
# option buttons: (n, cell) cells of the 480x358 grid
OPT_CELLS = [((5, 4, 234, 29), (245, 4, 474, 29)),
             ((5, 40, 154, 65), (165, 40, 314, 65), (325, 40, 474, 65)),
             ((5, 76, 114, 101), (125, 76, 234, 101), (245, 76, 354, 101), (365, 76, 474, 101)),
             ((392, 113, 476, 137),), ((392, 149, 476, 173),), ((392, 185, 476, 209),),
             ((5, 220, 114, 245), (125, 220, 234, 245), (245, 220, 354, 245), (365, 220, 474, 245)),
             ((5, 256, 114, 281), (125, 256, 234, 281), (245, 256, 354, 281), (365, 256, 474, 281)),
             ((5, 292, 90, 317), (101, 292, 186, 317), (197, 292, 282, 317), (293, 292, 378, 317),
              (389, 292, 474, 317)),
             ((5, 328, 234, 353), (245, 328, 474, 353))]


# music room: 8 rows x 3 buttons, each row 10 px left of the one above (t0301-t0304 button
# states, t0401-t0404 the fade-in frames)
def music_boxes():
    for r in range(8):
        for c in range(3):
            x0 = 241 - 10 * r + c * 171; y0 = 188 + 39 * r
            yield r * 3 + c, (x0 + 5, y0 + 4, x0 + 161, y0 + 31)


# voice cast: the eight names of the list (t2000-t2002) and the actor's name on each card
# (t2010-t2017) and the "NAME as" line above it (redrawn: the original spelled Saori's name
# SINJYOU and left out "as" on two cards)
CAST_ROWS = [124, 160, 195, 229, 264, 299, 334, 368]
CARD_X0 = {5: 600}                      # Nagase's card: the portrait reaches in on the left


def option_cells():
    out = []; n = 0
    for row in OPT_CELLS:
        for c in row:
            out.append((n, c)); n += 1
    return out


def build_images(get, lab):
    res = {}
    for i, name in enumerate(('sys0110', 'sys0111', 'sys0112', 'sys0113')):
        o = get(name)
        res[name] = job(o, [(n, b, 'black', 30, 'l', None) for n, b in MENU], lab, 'menu')
    for name, n0 in (('sys0200', 0), ('sys0300', 1), ('sys0400', 2)):
        o = get(name)
        out = job(o, [(n0, HEAD, 'rows', 28, 'r', None)], {(name, n0): lab[('heading', n0)]}, name)
        if name == 'sys0400':
            boxes = option_label_boxes(o)
            out = job(out, [(n, b, 'rows', 19, 'c', 150) for n, b in boxes],
                      {(name, n): lab[('options', n)] for n, _ in boxes}, name)
        res[name] = out
    for name, msg in (('sys0250', 'save'), ('sys0350', 'load')):
        o = get(name)
        tx = {(name, 0): lab[(msg, 0)], (name, 1): lab[(msg, 1)],
              (name, 2): lab[('yesno', 0)], (name, 3): lab[('yesno', 1)]}
        items = [(n, b, 'rows', 22 if n < 2 else 20, 'c', None) for n, b in CONFIRM]
        res[name] = job(o, items, tx, name)
    o = get('sys0251')
    out = o.copy()
    for k, (n, b) in enumerate(YESNO):
        part = job(o, [(n, b, ('col', b[0] + 2), 20, 'c', None)],
                   {('sys0251', n): lab[('yesno', n)]}, 'sys0251')
        out[b[1]:b[3], b[0]:b[2]] = part[b[1]:b[3], b[0]:b[2]]
    res['sys0251'] = out
    for name in ('t2000', 't2001', 't2002'):
        o = get(name)
        items = [(n, (520, y - 17, 735, y + 17), 'rows', 22, 'c', 205) for n, y in enumerate(CAST_ROWS)]
        res[name] = job(o, items, {(name, n): lab[('voicecast', n)] for n in range(8)}, name, True, 16)
    for n in range(8):
        name = 't%04d' % (2010 + n)
        o = get(name)
        box = (CARD_X0.get(n, 540), 492, 800, 534)
        out = job(o, [(n, box, 'black', 26, 'c', 250)], {(name, n): lab[('actor', n)]}, name, True, 18)
        # the "NAME as" line above it (over the portrait in places), left-aligned
        res[name] = job(out, [(n, (452, 460, 800, 487), 'glow', 20, 'l', 330)],
                        {(name, n): lab[('cardrole', n)]}, name, False, 15)
    for name in ('t0301', 't0302', 't0303', 't0304', 't0401', 't0402', 't0403', 't0404'):
        o = get(name)
        out = o.copy()
        for n, b in music_boxes():
            part = job(o, [(n, b, 'face', 18, 'c', b[2] - b[0] - 4)], {(name, n): lab[('music', n)]}, name, True, 14)
            out[b[1]:b[3], b[0]:b[2]] = part[b[1]:b[3], b[0]:b[2]]
        res[name] = out
    cells = option_cells()
    for k in range(7):
        name = 'sys%04d' % (410 + k)
        o = get(name)
        items = []
        for n, (x0, y0, x1, y1) in cells:
            items.append((n, (x0 + 3, y0 + 1, x1 - 3, y1 - 1), ('col', x0 + 3), 16 if n in (9, 10, 11) else 19, 'c', x1 - x0 - 8))
        out = o.copy()
        for it in items:
            part = job(o, [it], {(name, it[0]): lab[('buttons', it[0])]}, name)
            b = it[1]
            out[b[1]:b[3], b[0]:b[2]] = part[b[1]:b[3], b[0]:b[2]]
        res[name] = out
    return res


OPT_ROWS = [(186, 219), (222, 255), (258, 291), (294, 327), (330, 363), (366, 399), (402, 471),
            (474, 507), (510, 543)]


def option_label_boxes(o):
    """the nine label cells of the options screen (x 126-290, between the dark rules)"""
    return [(n, (128, y0 + 1, 288, y1)) for n, (y0, y1) in enumerate(OPT_ROWS)]


def read_bmp(b):
    """-> HxWxC float (C = 4 for 32-bit: the alpha is the engine's mask), palette or None"""
    off = struct.unpack_from('<I', b, 10)[0]
    w, h, _, bpp = struct.unpack_from('<iiHH', b, 18)
    hh = abs(h); stride = (w * bpp // 8 + 3) & ~3
    rows = np.frombuffer(b, np.uint8, stride * hh, off).reshape(hh, stride)
    if h > 0:
        rows = rows[::-1]
    pal = None
    if bpp == 8:
        ncol = (off - 54) // 4
        pal = np.frombuffer(b, np.uint8, ncol * 4, 54).reshape(-1, 4)[:, 2::-1]
        a = pal[rows[:, :w]]
    elif bpp == 24:
        a = rows[:, :w * 3].reshape(hh, w, 3)[..., ::-1]
    else:
        a = rows[:, :w * 4].reshape(hh, w, 4)[..., [2, 1, 0, 3]]
    return a.astype(float), pal


def write_like(b, a, pal):
    """the original file b with its pixels replaced by a: header (flags and rect the loader
    reads from the reserved and resolution fields), palette and alpha layout kept"""
    off = struct.unpack_from('<I', b, 10)[0]
    w, h, _, bpp = struct.unpack_from('<iiHH', b, 18)
    hh = abs(h); stride = (w * bpp // 8 + 3) & ~3
    a = np.clip(a, 0, 255).round().astype(np.uint8)
    if bpp == 8:
        cols, inv = np.unique(a[..., :3].reshape(-1, 3), axis=0, return_inverse=True)
        dist = ((cols[:, None, :].astype(int) - pal[None].astype(int)) ** 2).sum(-1)
        px = dist.argmin(1).astype(np.uint8)[inv.reshape(-1)].reshape(hh, w)
    elif bpp == 24:
        px = a[..., 2::-1].reshape(hh, w * 3)
    else:
        px = a[..., [2, 1, 0, 3]].reshape(hh, w * 4)
    rows = np.zeros((hh, stride), np.uint8)
    rows[:, :px.shape[1]] = px
    if h > 0:
        rows = rows[::-1]
    out = bytearray(b)
    out[off:off + stride * hh] = rows.tobytes()
    return bytes(out)


def build(outdir):
    d, ents = kcap.read(os.path.join(GAME, 'grp.pak'))
    E = {e[0].lower(): e for e in ents}
    raw = {}

    def get(name):
        b = kcap.get(d, E[name + '.bmp'])
        a, pal = read_bmp(b)
        raw[name] = (b, pal)
        return a

    os.makedirs(os.path.join(outdir, 'grp'), exist_ok=True)
    get('t0011')
    res = build_images(get, labels())
    res['t0011'] = np.asarray(title_atlas().convert('RGB'), float)
    for name, a in res.items():
        b, pal = raw[name]
        open(os.path.join(outdir, 'grp', name + '.bmp'), 'wb').write(write_like(b, a, pal))
    return {'images': len(res)}


if __name__ == '__main__':
    print(build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'renewal', 'build')))
