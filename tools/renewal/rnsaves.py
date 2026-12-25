"""rnsaves.py - move Renewal saves onto rebuilt scripts.

A save (save_NN.sav, save___.sav) holds the scene file name (0x455C) and the script position
(0x3878 + 0xCC8: an offset from the end of the SDT header, at the text op on screen). A rebuild
that changes the English moves the ops, so the saved position lands mid-op and the game
crashes. This finds, for each save, the old build whose op starts at that position, aligns
the old and new op sequences, and writes the new position of the same op.

  rnsaves.py SAVE_DIR NEW_SDT_DIR OLD_SDT_DIR [OLD_SDT_DIR...]   (newest old build first)
Originals are kept as *.sav.bak (once).
"""
import difflib
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdt

NAME, POS = 0x455C, 0x3878 + 0xCC8
TEXT_OPS = (0xC4, 0xC8, 0xCC)


def key(op):
    p, code, a = op
    return code if code in TEXT_OPS else (code, repr(a))


def remap(old, new, pos):
    """old/new: SDT bytes; pos: file offset of an op in old -> its offset in new, or None"""
    o, n = sdt.ops(old), sdt.ops(new)
    idx = next((i for i, x in enumerate(o) if x[0] == pos), None)
    if idx is None:
        return None
    sm = difflib.SequenceMatcher(None, [key(x) for x in o], [key(x) for x in n], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if i1 <= idx < i2:
            if tag == 'equal' or (tag == 'replace' and i2 - i1 == j2 - j1):
                return n[j1 + idx - i1][0]
            # inserted / removed ops (page splits): the nearest text op after it in new
            for x in n[j1:]:
                if x[1] in TEXT_OPS:
                    return x[0]
    return None


def fix(save_dir, new_dir, old_dirs):
    for f in sorted(os.listdir(save_dir)):
        if not (f.startswith('save_') and f.endswith('.sav')):
            continue
        path = os.path.join(save_dir, f)
        b = bytearray(open(path, 'rb').read())
        scn = bytes(b[NAME:NAME + 16]).split(b'\0')[0].decode().upper()
        pos = struct.unpack_from('<i', b, POS)[0] + sdt.HDR
        new = open(os.path.join(new_dir, scn), 'rb').read()
        for d in old_dirs:                      # newest first
            p = os.path.join(d, scn)
            if not os.path.exists(p):
                continue
            old = open(p, 'rb').read()
            if pos not in {x[0] for x in sdt.ops(old)}:
                continue
            q = remap(old, new, pos)
            if q is None:
                continue
            if not os.path.exists(path + '.bak'):
                shutil.copy2(path, path + '.bak')
            struct.pack_into('<i', b, POS, q - sdt.HDR)
            open(path, 'wb').write(b)
            print(f, scn, hex(pos), '->', hex(q), '(%s)' % os.path.basename(os.path.dirname(p + '/')))
            break
        else:
            fits = pos in {x[0] for x in sdt.ops(new)}
            print(f, scn, hex(pos), 'fits the new build' if fits else 'NO MATCH')


if __name__ == '__main__':
    fix(sys.argv[1], sys.argv[2], sys.argv[3:])
