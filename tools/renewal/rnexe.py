#!/usr/bin/env python3
"""rnexe.py - the English Shizuku Renewal EXE (雫.exe, DVD 2004).

  - English strings (map/renewal_exe.tsv, rnexetext.py) in a new section .entxt; every
    reference to a Japanese string in .text is repointed (the EXE has no .reloc: references
    are found as the string address in the code)
  - English menus/dialogs and the Options menu in a new resource section .rsrc2
  - patch code (renewal/patches: vwf.c/.S proportional text and word wrap, rn.c/.S options,
    entry point) in a new section .rnpatch, built at its address by cpatch.py
  - in-place edits (renewal/patches/rn_sites.S): no DVD check, hooks, window procedure,
    loose-file name, music pack name

  rnexe.py [OUT.exe]        default renewal/build/雫.exe

Source: renewal/SIZUKU_orig.exe (copy of the installed, unpatched 雫.exe). Needs
patches/rn_widths.h from rnfont.py.
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import cpatch, szexe
import rnexetext as T

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
import config
SRC_EXE = config.get('renewal_exe') or os.path.join(ROOT, 'renewal', 'SIZUKU_orig.exe')   # untouched 雫.exe
PATCHES = os.path.join(HERE, 'patches')
OUT = os.path.join(ROOT, 'renewal', 'build', '雫.exe')
BASE = 0x400000
CODE_SIZE = 0x2000       # .rnpatch: the patch code, then the Japanese table (LANG_SIZE)
LANG_SIZE = 0x4000

# the game's bytes at every rn_sites.S site
ORIGINAL = {
    0x4B4A20: bytes.fromhex('81ec0c020000'),
    0x4B2F49: bytes.fromhex('c7442410b02f4b00'),
    0x40A04C: bytes.fromhex('68b0164e0050ffd3'),
    0x47FE92: bytes.fromhex('68c0704e00'),
    0x49017B: bytes.fromhex('e870e5feff'),
    0x490542: bytes.fromhex('e8a9e1feff'),
    0x4118D8: bytes.fromhex('b8c47e6d00'),
    0x4A4570: bytes.fromhex('ff2590834d00'),
}
# vwf_sites.S: English only
ORIGINAL_EN = {
    0x4B1291: bytes.fromhex('8b4424188b4c241c992bc28b94244c010000'),
    0x4B0D4C: bytes.fromhex('8b8c24440100000faf8c24600100002bc88b84243c010000412bd03bd10f8c4e080000'),
}


def pe_off(d):
    return struct.unpack_from('<I', d, 0x3C)[0]


def strings_section(rows):
    """English strings -> (blob, {jp address: offset in blob})"""
    blob = bytearray(); where = {}
    for rid, (kind, addr, jp, en) in rows.items():
        if kind != 'sjis' or not en:
            continue
        where[int(addr, 16)] = len(blob)
        blob += en.encode('cp932') + b'\0'
    return bytes(blob), where


def patch(src=SRC_EXE, dst=OUT):
    d = bytearray(open(src, 'rb').read())
    rows = T.read_tsv()
    pe = pe_off(d)
    nsec = len(szexe.sections(d)[2])
    # strings
    blob, where = strings_section(rows)
    srva = szexe.add_section(d, len(blob), b'.entxt', 0x40000040)
    so = szexe.va_to_off(d, BASE + srva)
    d[so:so + len(blob)] = blob
    refs = {}
    for a in where:
        refs[a] = T.code_refs(d, a)
        if not refs[a]:
            sys.exit(f'{a:#x}: no reference found')
    # resources (English, and Japanese + the Options menu): size first, then build in place
    res = {}
    for en, name in ((True, b'.rsrc2'), (False, b'.rsrcj')):
        probe = T.build_rsrc(d, rows, 0, en)
        rrva = szexe.add_section(d, len(probe), name, 0x40000040)
        res[en] = (rrva, len(probe))
    for en, (rrva, n) in res.items():
        rsrc = T.build_rsrc(d, rows, rrva, en)
        ro = szexe.va_to_off(d, BASE + rrva)
        d[ro:ro + len(rsrc)] = rsrc
    # patch code
    crva = szexe.add_section(d, CODE_SIZE + LANG_SIZE, b'.rnpatch', 0xE0000020)
    entry = struct.unpack_from('<I', d, pe + 40)[0]
    code, syms = cpatch.build(['vwf.c', 'vwf.S', 'rn.c', 'rn.S'], BASE + crva,
                              defines={'ORIG_ENTRY': hex(BASE + entry),
                                       'LANG_TABLE': hex(BASE + crva + CODE_SIZE),
                                       **({'RN_DEBUG': '1'} if os.environ.get('RN_DEBUG') else {})},
                              srcdir=PATCHES)
    if len(code) > CODE_SIZE:
        sys.exit(f'patch code {len(code):#x} bytes > {CODE_SIZE:#x}')
    co = szexe.va_to_off(d, BASE + crva)
    d[co:co + len(code)] = code
    wndproc = next(v for k, v in syms.items() if k.split('@')[0] == 'rn_wndproc')
    defines = {'VWF_ADV_HOOK': hex(syms['vwf_adv_hook']), 'VWF_WRAP_HOOK': hex(syms['vwf_wrap_hook']),
               'RN_WNDPROC': hex(wndproc), 'RN_LOOSE_PATH': hex(syms['rn_loose_path']),
               'RN_BGM_NAME': hex(syms['rn_bgm_name']),
               'RN_TYPING_CLICK': hex(syms['rn_typing_click']), 'RN_WAIT_CLICK': hex(syms['rn_wait_click']),
               'RN_PASS_HOOK': hex(syms['rn_pass_hook']),
               'RN_TIME': hex(syms['rn_time'])}
    off = lambda a: szexe.va_to_off(d, a)
    nsites = cpatch.apply_sites(d, 'rn_sites.S', ORIGINAL, off, src, defines=defines, srcdir=PATCHES)
    struct.pack_into('<I', d, pe + 40, syms['rn_entry'] - BASE)
    struct.pack_into('<I', d, pe + 88, 0)                     # checksum
    struct.pack_into('<II', d, pe + 24 + 96 + 16, *res[False])
    # everything above is in both languages, everything below only in English
    common = bytes(d)
    nsites += cpatch.apply_sites(d, 'vwf_sites.S', ORIGINAL_EN, off, src, defines=defines, srcdir=PATCHES)
    nref = 0
    for a, o in where.items():
        for r in refs[a]:
            struct.pack_into('<I', d, r, BASE + srva + o); nref += 1
    struct.pack_into('<II', d, pe + 24 + 96 + 16, *res[True])
    lt, nl = szexe.lang_table(d, common, nsec, res[False])
    if len(lt) > LANG_SIZE:
        sys.exit(f'Japanese table: {len(lt)} bytes > {LANG_SIZE:#x}')
    d[co + CODE_SIZE:co + CODE_SIZE + len(lt)] = lt
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'wb').write(d)
    return {'strings': len(where), 'refs': nref, 'sites': nsites, 'code': len(code), 'jp ranges': nl}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    print(patch(dst=out), '->', out)
