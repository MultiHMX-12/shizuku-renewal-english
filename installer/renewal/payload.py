#!/usr/bin/env python3
"""The Shizuku Renewal English patch's payload (renewal.nsi carries it), with no game data and
none of the PC-98 English patch's text in it:
  kit/install.py, kit/w/       the tools the install needs (tools/, a subset) and the CG tables
  kit/d/NAME.xd                xdelta of the player's file -> the English one: 雫.exe, fnt/*
                               and grp/* (from the same-named file of their fnt.pak / grp.pak)
  kit/sdt/NAME.xd              xdelta of their script (sdt.pak) -> the English one with the
                               text that comes from the English patch blanked
  kit/fill.json                where that text goes back: {"blocks": [[scene, block, crc32]],
                               "files": {SDT: [[offset, k, a, b], ...]}} = characters a..b of
                               block k (tools/hdi.py block_text of the player's .hdi)
  kit/release.json             SHA-1s: the originals the patch is made for, the results
  uninst.nsh                   the uninstaller's file list

  payload.py BUILD_DIR OUT_DIR    (BUILD_DIR = tools/renewal/rnbuild.py's output)
The WIP omake script goes in only from OMAKE_SDT=path of its SCN801.SDT (make.sh's pre-release);
a sdt/SCN801.SDT in BUILD_DIR (rnbuild.py --omake) is left out.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
TOOLS = os.path.join(ROOT, 'tools')
sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'renewal')]
import config, recipe, kcap, sdt, rnscript

KIT_TOOLS = ['config.py', 'leafpak.py', 'sztext.py', 'hdi.py', 'recipe.py', 'szcd.py', 'szmusic.py', 'pmd98.py',
             'lfg.py', 'data/core.tsv', 'data/pc98_vwf.tsv',
             'renewal/kcap.py', 'renewal/rnmusic.py', 'renewal/rncg.py', 'renewal/bjr.py']
CG_DATA = ['cg_map.tsv', 'bg_map.tsv', 'bg_votes.tsv', 'sprite_map.tsv', 'bg_table.hex']
TEXT_OPS = (0xC4, 0xC8, 0xCC)
ORIGINAL = ['雫.exe', 'sdt.pak', 'grp.pak', 'fnt.pak', 'bak.pak', 'bgm.PAK']


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def xdelta(src, dst, out):
    with tempfile.TemporaryDirectory() as tmp:
        a, b = os.path.join(tmp, 'a'), os.path.join(tmp, 'b')
        open(a, 'wb').write(src); open(b, 'wb').write(dst)
        subprocess.run(['xdelta3', '-e', '-9', '-f', '-s', a, b, out], check=True)


def pak_files(game, pak):
    d, ents = kcap.read(os.path.join(game, pak))
    return {e[0].lower(): (lambda e=e: kcap.get(d, e)) for e in ents}


def main(build, out):
    game = config.get('renewal_game')
    orig_exe = config.get('renewal_exe') or os.path.join(ROOT, 'renewal', 'SIZUKU_orig.exe')
    kit = os.path.join(out, 'kit')
    shutil.rmtree(out, ignore_errors=True)
    for sub in ('d', 'sdt', 'w/data', 'w/renewal', 'w/cgdata'):
        os.makedirs(os.path.join(kit, sub))
    for f in KIT_TOOLS:
        shutil.copy2(os.path.join(TOOLS, f), os.path.join(kit, 'w', f))
    for f in CG_DATA:
        shutil.copy2(os.path.join(ROOT, 'renewal', f), os.path.join(kit, 'w', 'cgdata', f))
    shutil.copy2(os.path.join(HERE, 'install.py'), kit)
    rel = {'original': {}, 'english': {}}
    exe = open(orig_exe, 'rb').read()
    rel['original']['雫.exe'] = sha1(exe)
    new = open(os.path.join(build, '雫.exe'), 'rb').read()
    xdelta(exe, new, os.path.join(kit, 'd', '雫.exe.xd')); rel['english']['雫.exe'] = sha1(new)
    for pak in ('sdt.pak', 'grp.pak', 'fnt.pak', 'bak.pak', 'bgm.PAK'):
        rel['original'][pak] = sha1(open(os.path.join(game, pak), 'rb').read())
    for sub, pak in (('fnt', 'fnt.pak'), ('grp', 'grp.pak')):
        src = pak_files(game, pak)
        os.makedirs(os.path.join(kit, 'd', sub))
        for f in sorted(os.listdir(os.path.join(build, sub))):
            b = open(os.path.join(build, sub, f), 'rb').read()
            a = src[f.lower()]() if f.lower() in src else b''
            xdelta(a, b, os.path.join(kit, 'd', sub, f + '.xd'))
            rel['english'][sub + '/' + f] = sha1(b)
    # the scripts: the English patch's text blanked, its places in fill.json
    idx = recipe.Index(recipe.hdi_texts(config.get('eng_hdi')))
    src = pak_files(game, 'sdt.pak'); fills = {}; tot = cop = 0
    omake = os.environ.get('OMAKE_SDT')
    files = {f: os.path.join(build, 'sdt', f) for f in os.listdir(os.path.join(build, 'sdt'))
             if f.upper() not in rnscript.OWN}
    if omake:
        files[os.path.basename(omake)] = omake
    for f in sorted(files):
        d = bytearray(open(files[f], 'rb').read())
        rel['english']['sdt/' + f] = sha1(d)
        ops = sdt.ops(bytes(d)); spans = []
        for i, (p, op, a) in enumerate(ops):
            if op not in TEXT_OPS or not a or not isinstance(a[0], bytes):
                continue
            nxt = ops[i + 1][0] if i + 1 < len(ops) else len(d)
            o = bytes(d[p:nxt]).find(a[0])
            if o < 0 or not a[0].isascii():
                continue
            o += p; text = a[0].decode('ascii'); tot += len(text)
            pos = 0
            for pc in idx.pieces(text):
                if isinstance(pc, str):
                    pos += len(pc); continue
                k, x, y = pc
                spans.append([o + pos, k, x, y]); cop += y - x
                d[o + pos:o + pos + y - x] = b' ' * (y - x)
                pos += y - x
        if spans:
            fills[f] = spans
        a = src[f.lower()]() if f.lower() in src else b''
        xdelta(a, bytes(d), os.path.join(kit, 'sdt', f + '.xd'))
    json.dump({'blocks': idx.table(), 'files': fills}, open(os.path.join(kit, 'fill.json'), 'w'),
              separators=(',', ':'))
    json.dump(rel, open(os.path.join(kit, 'release.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'scripts: {tot} characters, {cop / max(tot, 1):.1%} from the English patch')
    with open(os.path.join(out, 'uninst.nsh'), 'w', encoding='utf-8') as f:
        f.write('; written by payload.py\n')
        f.write('IfFileExists "$INSTDIR\\_original\\雫.exe" 0 +3\n  Delete "$INSTDIR\\雫.exe"\n'
                '  Rename "$INSTDIR\\_original\\雫.exe" "$INSTDIR\\雫.exe"\nRMDir "$INSTDIR\\_original"\n')
        for d_ in ('sdt', 'fnt', 'grp', 'pc98cg'):
            f.write('RMDir /r "$INSTDIR\\%s"\n' % d_)
        for m in ('bgm95.PAK', 'bgm98.PAK', 'shizuku_en.ini', 'english_patch.log'):
            f.write('Delete "$INSTDIR\\%s"\n' % m)
    print('payload:', out, sum(os.path.getsize(os.path.join(r, x)) for r, _, fs in os.walk(out) for x in fs) // 1024, 'KB')


if __name__ == '__main__':
    main(*sys.argv[1:])
