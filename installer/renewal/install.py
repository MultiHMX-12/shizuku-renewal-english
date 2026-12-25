"""Run by the installer (renewal.nsi) from the kit it unpacked into the player's Shizuku
Renewal folder (_en_setup). Everything copyrighted comes from the player's own files:
  - 雫.exe, the fonts and the English menus/credits are xdelta patches of theirs (d/);
  - the scripts are xdelta patches of their sdt.pak's (sdt/), with the English text put back
    from their PC-98 English patch (.hdi; fill.json, w/hdi.py);
  - the PC-98 graphics and music come from that .hdi, the Windows 95 soundtrack from their
    Shizuku CD (its drive or an image).

    python install.py core ENG.HDI
    python install.py cg ENG.HDI
    python install.py music ENG.HDI [CD_IMAGE|D:|-]

The working folder is the game folder. Progress: _en_setup/progress.txt (UTF-16LE: the bar's
position 0-30000, the status line, then "END <exit code>"); log: english_patch.log. Exit 2:
made, but the result differs from the release (another version of the English patch)."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time, traceback, zlib

KIT = os.path.dirname(os.path.abspath(__file__))
GAME = os.getcwd()
W = os.path.join(KIT, 'w')
RT = os.path.join(KIT, 'rt')
sys.path[:0] = [W, os.path.join(W, 'renewal')]
os.environ['PATH'] = RT + os.pathsep + os.environ.get('PATH', '')
os.environ['SHIZUKU_RENEWAL_GAME'] = GAME
os.environ['SHIZUKU_RENEWAL_DATA'] = os.path.join(W, 'cgdata')
os.environ['SHIZUKU_VGM2WAV'] = os.path.join(RT, 'vgm2wav.exe') if os.name == 'nt' else 'vgm2wav'
LOG = open(os.path.join(GAME, 'english_patch.log'), 'a', encoding='utf-8')
BACKUP = os.path.join(GAME, '_original')

if os.name == 'nt':
    _popen = subprocess.Popen.__init__

    def _hidden(self, *a, **k):
        k['creationflags'] = k.get('creationflags', 0) | 0x08000000
        _popen(self, *a, **k)
    subprocess.Popen.__init__ = _hidden

_pos = 0


def progress(pos, msg, end=None):
    global _pos
    _pos = pos
    text = '%d\r\n%s\r\n%s\r\n' % (pos, msg, '' if end is None else 'END %d' % end)
    for i in range(200):                # the installer may be reading it (sharing violation)
        try:
            with open(os.path.join(KIT, 'progress.txt'), 'w', encoding='utf-16-le', newline='') as f:
                f.write(text)
            break
        except OSError:
            if end is None and i > 20:
                break                   # only a status line: skip it
            time.sleep(0.05)
    log(msg)


def log(msg):
    LOG.write(str(msg) + '\n'); LOG.flush()


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def xdelta(src, patch):
    """the bytes of PATCH applied to SRC (bytes)"""
    exe = os.path.join(RT, 'xdelta3.exe') if os.name == 'nt' else 'xdelta3'
    with tempfile.TemporaryDirectory(dir=KIT) as tmp:     # plain names: xdelta3 opens ANSI paths only
        open(os.path.join(tmp, 'a'), 'wb').write(src)
        shutil.copyfile(patch, os.path.join(tmp, 'p'))
        subprocess.run([exe, '-d', '-f', '-s', 'a', 'p', 'b'], check=True, capture_output=True, cwd=tmp)
        return open(os.path.join(tmp, 'b'), 'rb').read()


def pak(name):
    import kcap
    d, ents = kcap.read(os.path.join(GAME, name))
    return {e[0].lower(): (lambda e=e: kcap.get(d, e)) for e in ents}


def core(img):
    import hdi
    rel = json.load(open(os.path.join(KIT, 'release.json'), encoding='utf-8'))
    progress(500, 'Checking the game files')
    exe = os.path.join(BACKUP, '雫.exe') if os.path.exists(os.path.join(BACKUP, '雫.exe')) else '雫.exe'
    for f, want in rel['original'].items():
        p = exe if f == '雫.exe' else f
        if not os.path.exists(p):
            raise SystemExit(f'{f} is missing: pick the folder Shizuku Renewal is installed in.')
        if f in ('雫.exe', 'sdt.pak', 'fnt.pak', 'grp.pak') and sha1(open(p, 'rb').read()) != want:
            raise SystemExit(f'{f} is not the original Shizuku Renewal file (another version, or already patched).')
    out = {}
    progress(1500, 'Patching 雫.exe, the fonts and the menus')
    os.makedirs(BACKUP, exist_ok=True)
    if exe == '雫.exe':
        shutil.copy2('雫.exe', os.path.join(BACKUP, '雫.exe'))
    out['雫.exe'] = xdelta(open(os.path.join(BACKUP, '雫.exe'), 'rb').read(), os.path.join(KIT, 'd', '雫.exe.xd'))
    for sub, pk in (('fnt', 'fnt.pak'), ('grp', 'grp.pak')):
        src = pak(pk)
        for f in sorted(os.listdir(os.path.join(KIT, 'd', sub))):
            nm = f[:-3]
            out[sub + '/' + nm] = xdelta(src[nm.lower()]() if nm.lower() in src else b'',
                                         os.path.join(KIT, 'd', sub, f))
    progress(8000, 'Reading the English patch')
    fill = json.load(open(os.path.join(KIT, 'fill.json'), encoding='utf-8'))
    texts = {(sc, b): t for sc, bl in hdi.scene_texts(img).items() for b, t in enumerate(bl)}
    blocks = []; nbad = 0
    for sc, b, crc in fill['blocks']:
        t = texts.get((sc, b), '')
        nbad += zlib.crc32(t.encode()) != crc
        blocks.append(t)
    if nbad:
        log(f'{nbad} blocks of this English patch differ from the version the patch was made with')
    src = pak('sdt.pak'); names = sorted(os.listdir(os.path.join(KIT, 'sdt')))
    for i, f in enumerate(names):
        if i % 10 == 0:
            progress(10000 + 12000 * i // len(names), 'Writing the English scripts: %d / %d' % (i, len(names)))
        nm = f[:-3]
        d = bytearray(xdelta(src[nm.lower()]() if nm.lower() in src else b'', os.path.join(KIT, 'sdt', f)))
        for off, k, a, b in fill['files'].get(nm, ()):
            piece = blocks[k][a:b].encode('ascii', 'replace')
            piece = piece[:b - a].ljust(b - a)
            d[off:off + b - a] = piece
        out['sdt/' + nm] = bytes(d)
    for p, b in out.items():
        os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
        open(p, 'wb').write(b)
    same = all(sha1(b) == rel['english'].get(p) for p, b in out.items())
    log('result: ' + ('identical to the release' if same else 'differs from the release'))
    return 0 if same else 2


def cg(img):
    import rncg
    progress(22000, 'PC-98 graphics (a few minutes)')
    with tempfile.TemporaryDirectory() as tmp:
        rncg.SRC = rncg.src_from_hdi(img, tmp)
        log(rncg.build(GAME, True))
    return 0


def music(img, image='-'):
    import rnmusic
    progress(26000, 'Soundtracks')
    with tempfile.TemporaryDirectory() as tmp:
        kinds = ['98']
        if image != '-':
            import szcd
            progress(_pos, 'Windows 95 soundtrack: reading the CD')
            szcd.main(tmp, image, log=lambda m: progress(_pos, 'CD: ' + m))
            kinds.insert(0, '95')
        log(rnmusic.build(GAME, True, kinds, cd_dir=os.path.join(tmp, 'CD'), hdi=img,
                          log=lambda m: progress(_pos, m)))
    return 0


def main(a):
    code = 1
    try:
        code = {'core': core, 'cg': cg, 'music': music}[a[0]](*a[1:])
        progress(30000, 'Done', code)
    except SystemExit as e:
        progress(_pos, str(e) if not isinstance(e.code, int) else 'Failed', 1)
    except Exception:
        log(traceback.format_exc())
        progress(_pos, 'Failed (see english_patch.log)', 1)
    LOG.close()
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
