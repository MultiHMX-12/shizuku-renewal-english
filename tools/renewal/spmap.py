#!/usr/bin/env python3
"""spmap.py - pair W95 character sprites (max_cXX.lfg, XX = hex id from CHARA / ALLCHAR /
CHABG / REFCHAR) with Shizuku Renewal sprites (grp.pak c{char:02d}{pose:04d}.bmp, script
op 0x56 [char, pose, position, ...]) through the text both versions share.

Every W95 sprite change is tied to the next line of text; the Renewal op 0x56 calls since
the previous line, at the same line of the same scene number, get a vote.

  spmap.py        -> renewal/sprite_votes.tsv
"""
import collections, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import sdt, bgmap
import sztext as S
from leafpak import Pak, split_scn

ROOT = bgmap.ROOT


def ival(v):
    if isinstance(v, int):
        return v
    if isinstance(v, tuple) and v[0] == 'expr':
        try:
            return int(v[1], 0)
        except ValueError:
            return None
    return None


def w95_events(raw, font):
    """-> [(set of sprite ids, first text line after)]"""
    _, text = split_scn(raw)
    out = []; pending = set(); line = []
    for blk in S.blocks(text):
        for tk in S.tokens(blk):
            if tk[0] == 't':
                line.append(font.get(tk[1], ''))
                continue
            nm, arg = tk[1], tk[2].decode('latin1')
            if nm in ('CHARA', 'chara', 'REFCHAR', 'refchar'):
                pending.add(arg[1:3])
            elif nm in ('ALLCHAR', 'allchar'):
                pending.update(arg[i + 1:i + 3] for i in (0, 3, 6))
            elif nm == 'CHABG':
                pending.add(arg[1:3])
            elif nm in ('p', 'P', 'c', 'e'):
                n = bgmap.norm(''.join(line)); line = []
                if pending and len(n) >= 6:
                    out.append(({p.lower() for p in pending if p.lower() != '99'}, n)); pending = set()
    return out


def ren_lines(d):
    """-> [(norm line, sprites set since the previous line)]"""
    out = []; recent = set()
    for _, op, a in sdt.ops(d):
        if op == 0x56:
            c, p = ival(a[0]), ival(a[1])
            if c is not None and p is not None and c >= 0:
                recent.add((c, p))
        elif op in (0xC4, 0xC8):
            for part in sdt.text_of(a).split('\\k'):
                n = bgmap.norm(part)
                if len(n) >= 6:
                    out.append((n, recent)); recent = set()
    return out


def main(a):
    font = S.load_font()
    pk = Pak(os.path.join(bgmap.W95, 'MAX_DATA.PAK'))
    votes = collections.defaultdict(collections.Counter)
    for nm, _, _ in pk.files:
        if not re.fullmatch(r'scn\d{3}\.dat', nm):
            continue
        f = os.path.join(bgmap.SDT, 'SCN%03d.SDT' % int(nm[3:6]))
        if not os.path.exists(f):
            continue
        rl = ren_lines(open(f, 'rb').read())
        for ids, n in w95_events(pk.get(nm), font):
            k = next((i for i, (rn, _) in enumerate(rl) if n[:8] in rn or rn[:8] in n), None)
            if k is None:
                continue
            near = set().union(*(rl[j][1] for j in range(max(0, k - 1), k + 1)))
            for i in ids:
                for cp in near:
                    votes[i][cp] += 1
    rows = ['w95\trenewal c<char><pose>:votes']
    for i in sorted(votes):
        rows.append('max_c%s\t%s' % (i, ' '.join('c%02d%04d:%d' % (c, p, v) for (c, p), v in votes[i].most_common(5))))
    open(os.path.join(ROOT, 'renewal', 'sprite_votes.tsv'), 'w').write('\n'.join(rows) + '\n')
    print('\n'.join(rows))


if __name__ == '__main__':
    main(sys.argv[1:])
