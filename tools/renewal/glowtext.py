"""glowtext.py - redraw the Renewal's baked menu words in another font with the original look.

A word in the Renewal's system images is a solid core colour with a glow (or shadow) around
it. learn() takes the original and the same area without the word (the background) and
measures that look: the core colour, and the average change the word makes to the
background at each distance from the core (0..DMAX px). draw() puts a new word on the
background with the same core and the same change by distance, so glow colour, reach and
falloff carry over to any font.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

DMAX = 16
SS = 4


def _dist(core):
    """distance (px) of every pixel from the core mask; 0 inside"""
    return ndimage.distance_transform_edt(~core)


def learn(orig, bg, box, tol=40):
    """orig, bg: HxWx3 float arrays; box: (x0, y0, x1, y1) holding the word(s).
    -> style dict: core colour, overlay by distance (DMAX+1 x 3)"""
    x0, y0, x1, y1 = box
    o = orig[y0:y1, x0:x1]; b = bg[y0:y1, x0:x1]
    diff = o - b
    strength = np.abs(diff).sum(-1)
    # the core: the most common colour among the pixels the word changes most
    cand = o[strength >= np.percentile(strength[strength > 8], 85)].round().astype(int)
    keys, counts = np.unique(cand, axis=0, return_counts=True)
    core_col = keys[counts.argmax()].astype(float)
    core = (np.abs(o - core_col).max(-1) <= tol) & (strength > 8)
    d = np.minimum(np.round(_dist(core)), DMAX + 1).astype(int)
    table = np.zeros((DMAX + 2, o.shape[-1]))
    for k in range(1, DMAX + 1):
        sel = d == k
        if sel.any():
            table[k] = diff[sel].mean(0)
    return {'core': core_col, 'glow': table, 'ncore': int(core.sum())}


def mask(text, font, size, slant=0.0, bold=0):
    """-> float HxW coverage of text (1 = inside), baseline at row int(size * 1.0)"""
    f = ImageFont.truetype(font, size * SS)
    w = int(f.getlength(text)) + size * SS
    h = int(size * 1.5) * SS
    im = Image.new('L', (w, h), 0)
    ImageDraw.Draw(im).text((size * SS // 2, size * SS), text, font=f, fill=255, anchor='ls')
    if slant:
        im = im.transform(im.size, Image.AFFINE, (1, slant, -slant * size * SS, 0, 1, 0),
                          resample=Image.BICUBIC)
    m = np.asarray(im.resize((w // SS, h // SS), Image.LANCZOS), float) / 255
    if bold:
        m = np.maximum(m, ndimage.grey_dilation(m, size=(1, bold + 1)))
    ys, xs = np.nonzero(m > 0.02)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1], size - ys.min()   # mask, baseline


def draw(bg, m, x, y, style):
    """bg: HxWx3 float (changed in place); m: coverage mask placed with its top-left at x, y"""
    H, W = bg.shape[:2]
    pad = DMAX + 1
    big = np.zeros((m.shape[0] + 2 * pad, m.shape[1] + 2 * pad))
    big[pad:pad + m.shape[0], pad:pad + m.shape[1]] = m
    d = np.minimum(np.round(_dist(big > 0.5)), DMAX + 1).astype(int)
    ox, oy = x - pad, y - pad
    sx0, sy0 = max(0, -ox), max(0, -oy)
    sx1, sy1 = min(big.shape[1], W - ox), min(big.shape[0], H - oy)
    region = bg[oy + sy0:oy + sy1, ox + sx0:ox + sx1]
    dd = d[sy0:sy1, sx0:sx1]; cov = big[sy0:sy1, sx0:sx1][..., None]
    glow = region + style['glow'][np.maximum(dd, 1)]
    glow = np.where((dd == 0)[..., None], region + style['glow'][1], glow)
    region[:] = np.clip(glow * (1 - cov) + style['core'] * cov, 0, 255)
