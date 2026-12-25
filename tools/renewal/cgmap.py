#!/usr/bin/env python3
"""cgmap.py - W95 event/H CGs -> their Shizuku Renewal redraws (checked by eye, 2026-12-24).

Renewal grp.pak numbers its redraws after the W95 files: W95 visNN.lfg -> Renewal v0NN0,
hvsNN.lfg -> h0NN0 (.BJR, scrambled, see bjr.py; a few .bmp). v0NN1.. / h0NN1.. are the
redraw's variants (expressions, steps of the scene; .bmp ones are partial overlays).
Renewal-only: v00210, v00280-v00331, v01000-v01040 (no W95 vis21; W95 stops at vis27).
Renewal's own visNN.bmp / hvsNN.bmp are the old W95 art framed for its gallery.
Backgrounds (max_sNN <-> bak.pak sNNNNN) are redrawn too differently to pair by image.

  cgmap.py                      -> renewal/cg_map.tsv
  cgmap.py --export DIR         also the Renewal CGs as PNG, named after the W95 file
"""
import io, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import kcap, bjr
from leafpak import Pak

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
import config
W95_PAK = config.path('w95_game', 'MAX_DATA.PAK')
GRP = config.path('renewal_game', 'grp.pak')
OUT = os.path.join(ROOT, 'renewal', 'cg_map.tsv')


def main(a):
    w95 = sorted(n for n, _, _ in Pak(W95_PAK).files if re.fullmatch(r'(vis|hvs)\d+\.lfg', n))
    d, ents = kcap.read(GRP)
    byname = {e[0].lower(): e for e in ents}
    rows = ['w95\trenewal\tvariants']; used = set()
    for n in w95:
        pre = 'v' if n.startswith('vis') else 'h'; k = int(n[3:5])
        base = '%s%04d0' % (pre, k)
        main_ = next((byname[base + x][0] for x in ('.bjr', '.bmp') if base + x in byname), '')
        var = sorted(e[0] for x, e in byname.items()
                     if re.fullmatch(r'%s%04d\d\.(bjr|bmp)' % (pre, k), x) and e[0] != main_)
        used |= {main_.lower()} | {v.lower() for v in var}
        rows.append('\t'.join((n, main_, ' '.join(var))))
    extra = sorted(e[0] for x, e in byname.items() if re.fullmatch(r'[vh]\d{5}\.(bjr|bmp)', x) and x not in used)
    rows.append('-\t-\tRenewal only: ' + ' '.join(extra))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
    print(OUT, len(w95), 'W95 CGs mapped,', len(extra), 'Renewal-only')
    if '--export' in a:
        from PIL import Image
        dst = a[a.index('--export') + 1]; os.makedirs(dst, exist_ok=True)
        for r in rows[1:-1]:
            n, m, _ = r.split('\t')
            if m:
                raw = kcap.get(d, byname[m.lower()])
                im = bjr.to_image(raw, m) if m.lower().endswith('.bjr') else Image.open(io.BytesIO(raw))
                im.convert('RGB').save(os.path.join(dst, n[:-4] + '.png'))


if __name__ == '__main__':
    main(sys.argv[1:])
