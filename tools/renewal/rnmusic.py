#!/usr/bin/env python3
"""rnmusic.py - the PC-98 and Windows 95 soundtracks as Renewal music packs (patches/rn.c,
Options > Soundtrack).

bgm.PAK is a LAC pack: "LAC\\0", u32 count, count x {32-byte name stored bit-inverted up to its
end, u32 size, u32 offset}, then the files: Ogg Vorbis BGM_nnn.OGG, or an intro BGM_nnn_A.OGG
followed in the pack by its loop BGM_nnn_B.OGG. The engine (FUN_004ad480) plays BGM_nnn.OGG if
the pack has it, else BGM_nnn_A.OGG and then the next entry.

The Renewal BGM numbers are the W95 BGM numbers (the scripts play the same number at the same
lines); the W95 plays CD track table[n] + 2 (SIZUKU.EXE 0x413B28) and tools/szmusic.py MAP
pairs each CD track with its PC-98 piece.
  bgm95.PAK  BGM_nnn.OGG = the CD track, looped whole as the W95 does
  bgm98.PAK  the PC-98 FM piece (SZ_FMnn from a PC-98 image, Japanese or English, tools/pmd98.py): BGM_nnn_A.OGG up to the VGM loop point,
             BGM_nnn_B.OGG the loop; a piece without a loop, or looping from its start, is
             one BGM_nnn.OGG
Numbers without a W95 piece (23-26, Renewal-only music) keep the Renewal files.

  rnmusic.py OUTDIR [--force]   -> OUTDIR/bgm95.PAK, OUTDIR/bgm98.PAK
"""
import gzip, io, os, struct, subprocess, sys, tempfile, wave
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import config, szmusic

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
GAME = config.get('renewal_game')
VGM2WAV = config.get('vgm2wav') or 'vgm2wav'
# W95 BGM number (= Renewal number) -> CD track (SIZUKU.EXE's table at 0x413B28, + 2)
CD_TABLE = {n: t for n, t in enumerate([2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 2, 16, 17, 18, 19,
                                         20, 21, 22, 23])}
QUALITY = '5'                    # libvorbis -q


def lac_read(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'LAC\0'
    n = struct.unpack_from('<I', d, 4)[0]; out = []
    for i in range(n):
        o = 8 + 40 * i
        name = bytes(255 - b for b in d[o:o + 32].split(b'\0')[0]).decode('cp932')
        size, off = struct.unpack_from('<II', d, o + 32)
        out.append((name, d[off:off + size]))
    return out


def lac_write(path, files):
    head = bytearray(b'LAC\0' + struct.pack('<I', len(files)))
    off = 8 + 40 * len(files); body = bytearray()
    for name, data in files:
        nb = bytes(255 - b for b in name.encode('cp932'))
        head += nb.ljust(32, b'\0') + struct.pack('<II', len(data), off + len(body))
        body += data
    open(path, 'wb').write(head + body)


def to_ogg(src, start=None, length=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', src]
    if start is not None:
        cmd += ['-af', f'atrim=start_sample={start}' + (f':end_sample={start + length}' if length else '')]
    cmd += ['-c:a', 'libvorbis', '-q:a', QUALITY, '-f', 'ogg', '-']
    return subprocess.run(cmd, capture_output=True, check=True).stdout


def vgm_loop(path):
    """-> (total samples, loop samples) from the VGM header (44.1 kHz)"""
    d = open(path, 'rb').read()
    if d[:2] == b'\x1f\x8b':
        d = gzip.decompress(d)
    total, _, loop = struct.unpack_from('<III', d, 0x18)
    return total, loop


def pc98_files(n, cd, tmp, hdi):
    g = szmusic.MAP.get(cd, (None, None))[0]
    if g is None:
        return None
    import pmd98
    pmd98.from_hdi(hdi, tmp, {g})
    src = os.path.join(tmp, 'SZ_FM%02d.vgm' % g)
    total, loop = vgm_loop(src)
    wav = os.path.join(tmp, 'pc98.wav')
    subprocess.run([VGM2WAV, '--loops', '1', '--fade', '0', src, wav], check=True, capture_output=True)
    if not loop:
        return [('BGM_%03d.OGG' % n, to_ogg(wav))]
    intro = total - loop
    if intro < 4410:                    # loops from (almost) the start: one looping file
        return [('BGM_%03d.OGG' % n, to_ogg(wav, intro, loop))]
    return [('BGM_%03d_A.OGG' % n, to_ogg(wav, 0, intro)),
            ('BGM_%03d_B.OGG' % n, to_ogg(wav, intro, loop))]


def build(outdir, force=False, kinds=('95', '98'), cd_dir=None, hdi=None, game=None, log=print):
    """bgm95.PAK from the W95 CD rip (cd_dir: NN.flac, tools/szcd.py), bgm98.PAK from a
    PC-98 image, Japanese or English (pieces it lacks: the CD track, else the Renewal's own)"""
    game = game or GAME
    hdi = hdi or config.pc98_hdi()
    if not (hdi and os.path.exists(hdi)):        # no PC-98 image: no bgm98.PAK
        kinds = [k for k in kinds if k != '98']
    if cd_dir is None:
        cd_dir = config.get('w95_cd_rip') or os.path.join(ROOT, 'W95', 'build', 'CD')
    if '95' in kinds and not os.path.isdir(cd_dir):
        if config.get('w95_cd'):                 # rip the W95 CD image once (tools/szcd.py)
            import szcd
            szcd.main(os.path.dirname(cd_dir) or '.', config.get('w95_cd'), log=log)
        if not os.path.isdir(cd_dir):
            kinds = [k for k in kinds if k != '95']
    ren = lac_read(os.path.join(game, 'bgm.PAK'))
    by_num = {}
    for name, data in ren:
        by_num.setdefault(int(name[4:7]), []).append((name, data))
    cd = lambda t: os.path.join(cd_dir, '%02d.flac' % t)
    done = {}
    with tempfile.TemporaryDirectory() as tmp:
        for kind in kinds:
            dst = os.path.join(outdir, f'bgm{kind}.PAK')
            if os.path.exists(dst) and not force:
                done[kind] = 'kept'; continue
            files = []
            for n in sorted(by_num):
                new = None
                t = CD_TABLE.get(n)
                if t is not None:
                    log(f'bgm{kind}.PAK: BGM {n}')
                    if kind == '95':
                        new = [('BGM_%03d.OGG' % n, to_ogg(cd(t)))]
                    else:
                        new = pc98_files(n, t, tmp, hdi)
                        if new is None and os.path.exists(cd(t)):
                            new = [('BGM_%03d.OGG' % n, to_ogg(cd(t)))]
                files += new or by_num[n]
            lac_write(dst, files)
            done[kind] = f'{len(files)} files, {os.path.getsize(dst) >> 20} MB'
    return done


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    print(build(a[0] if a else os.path.join(ROOT, 'renewal', 'build'), '--force' in sys.argv))
