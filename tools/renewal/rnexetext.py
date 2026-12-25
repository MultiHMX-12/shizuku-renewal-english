#!/usr/bin/env python3
"""rnexetext.py - Shizuku Renewal EXE (雫.exe) text: extract to map/renewal_exe.tsv, build the
English copy.

Kinds of row:
  sjis    a Shift-JIS C string in .rdata/.data that the code references (push/mov imm32). The EXE
          has no .reloc, so the references are found as the string's address in .text; the
          English copy goes to a new section and each reference is repointed.
  menu    item k of window menu 101 / 102 (rows menu101_k)
  dialog  dialog <id> title / item k (rows dlg<id>_title, dlg<id>_k), MS Sans Serif in English
Kept Japanese on purpose: the registry key strings (saved settings) and the unused ones.

TSV columns: id  kind  addr  JP  EN      (\\n in JP/EN = newline)

  rnexetext.py        (re)write map/renewal_exe.tsv, keeping any EN already in it
"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import szexetext as X
import szexe

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
try:
    import config
    MAPDIR = config.get('map') or os.path.join(ROOT, 'map')
except ImportError:
    MAPDIR = os.path.join(ROOT, 'map')
EXE = config.get('renewal_exe') or os.path.join(ROOT, 'renewal', 'SIZUKU_orig.exe')   # untouched 雫.exe
TSV = os.path.join(MAPDIR, 'renewal_exe.tsv')
BASE = 0x400000
RANGE = (0x4E1500, 0x4EAC00)
KEEP = {0x4E4C60, 0x4E712C}                 # SoftWare\Leaf\雫... registry keys
MENUS = (101, 102)

# patches/rn.c: menu ids of the added Options menu
ID_OST = 41001          # + 0 Renewal, 1 PC-98, 2 Windows 95
ID_CG = 41011           # + 0 Renewal, 1 PC-98
ID_LANG = 41021         # + 0 English, 1 Japanese


def text_bytes(d):
    for name, va, vs, ro, rs, _ in szexe.sections(d)[2]:
        if name.startswith(b'.text'):
            return ro, d[ro:ro + rs], va
    raise ValueError('.text')


def code_refs(d, va):
    """file offsets in .text holding the 32-bit value va"""
    ro, t, _ = text_bytes(d)
    k = struct.pack('<I', va)
    return [ro + m.start() for m in re.finditer(re.escape(k), t)]


def strings(d):
    out = []
    for name, va, vs, ro, rs, _ in szexe.sections(d)[2]:
        if name.rstrip(b'\0') not in (b'.rdata', b'.data'):
            continue
        b = d[ro:ro + rs]
        for m in re.finditer(rb'(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e\t\r\n]){2,}\x00', b):
            t = m.group()[:-1]
            if not re.search(rb'[\x81-\x9f\xe0-\xef][\x40-\xfc]', t):
                continue
            try:
                u = t.decode('cp932')
            except UnicodeDecodeError:
                continue
            a = BASE + va + m.start()
            if not RANGE[0] <= a < RANGE[1] or a in KEEP or not code_refs(d, a):
                continue
            out.append((a, u))
    return out


def esc(s):
    return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')


def unesc(s):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t'}.get(m.group(1), m.group(1)), s)


def extract(d):
    rows = []
    for a, u in strings(d):
        rows.append(('s%06x' % a, 'sjis', '%x' % a, u))
    tree = X.res_tree(d)
    for mid in MENUS:
        data, _ = X.res_find(tree, 4, mid, 1041)
        for k, (fl, i, t) in enumerate(X.menu_items(data)):
            if t:
                rows.append(('menu%d_%d' % (mid, k), 'menu', str(i or ''), t))
    for name, child in X.res_find(tree, 5):
        data, _ = dict(child)[1041]
        p = X.dialog_parse(data)
        if p[8]:
            rows.append(('dlg%d_title' % name, 'dialog', '', p[8]))
        for k, it in enumerate(p[10]):
            if isinstance(it[8], str) and re.search(r'[^\x00-\x7f]', it[8]):
                rows.append(('dlg%d_%d' % (name, k), 'dialog', str(it[6]), it[8]))
    return rows


def read_tsv(path=TSV):
    rows = {}
    if os.path.exists(path):
        for ln in open(path, encoding='utf-8').read().splitlines()[1:]:
            f = ln.split('\t')
            if len(f) >= 5:
                rows[f[0]] = (f[1], f[2], unesc(f[3]), unesc(f[4]))
    return rows


def write_map(d):
    old = read_tsv()
    lines = ['id\tkind\taddr\tJP\tEN']
    for rid, kind, addr, jp in extract(d):
        en = old.get(rid, ('', '', '', ''))[3]
        lines.append('\t'.join((rid, kind, addr, esc(jp), esc(en))))
    open(TSV, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    return len(lines) - 1


# ----------------------------------------------------------------------------- build
def menu_template(items):
    """[(flags, id or None, text)] -> MENUTEMPLATE"""
    out = bytearray(4)
    for fl, mid, t in items:
        out += struct.pack('<H', fl)
        if not fl & 0x10:
            out += struct.pack('<H', mid or 0)
        out += t.encode('utf-16le') + b'\0\0'
    return bytes(out)


def options_menu():
    """the added top-level Options popup (patches/rn.c)"""
    return [(0x10, None, '&Options'),
            (0x10, None, '&Soundtrack'),
            (0, ID_OST + 0, '&Renewal (2004)'),
            (0, ID_OST + 1, '&PC-98 (1996)'),
            (0x80, ID_OST + 2, '&Windows 95 (1997)'),
            (0x10, None, '&Graphics'),
            (0, ID_CG + 0, '&Renewal'),
            (0x80, ID_CG + 1, '&PC-98'),
            (0x90, None, '&Language'),
            (0, ID_LANG + 0, '&English'),
            (0x80, ID_LANG + 1, '&Japanese (日本語)')]


def build_rsrc(d, rows, rva, english=True):
    """english=False: the Japanese menus and dialogs, with only the Options menu added"""
    tree = X.res_tree(d)
    tr = lambda rid, jp: ((english and rows.get(rid, ('', '', '', ''))[3]) or jp)
    for mid in MENUS:
        data, cp = X.res_find(tree, 4, mid, 1041)
        items = [(fl, i, tr('menu%d_%d' % (mid, k), t)) for k, (fl, i, t) in enumerate(X.menu_items(data))]
        last_top = top_items(items)[-1]               # Options goes before Help
        items = items[:last_top] + options_menu() + items[last_top:]
        tree = X._res_replace(tree, [4, mid, 1041], (menu_template(items), cp))
    for name, child in X.res_find(tree, 5):
        data, cp = dict(child)[1041]
        p = X.dialog_parse(data)
        p[8] = tr('dlg%d_title' % name, p[8])
        if not english:
            continue
        if p[9]:
            p[9] = (8, 'MS Sans Serif')
        for k, it in enumerate(p[10]):
            if isinstance(it[8], str):
                it[8] = tr('dlg%d_%d' % (name, k), it[8])
        tree = X._res_replace(tree, [5, name, 1041], (X.dialog_build(p), cp))
    return X._res_serialize(tree, rva)


def top_items(items):
    """indices of the top-level items of a menu item list (MF_POPUP 0x10 opens a level,
    MF_END 0x80 marks the last item of its level)"""
    tops = []; stack = []
    for k, (fl, i, t) in enumerate(items):
        if not stack:
            tops.append(k)
        if fl & 0x10:
            stack.append(bool(fl & 0x80))
        elif fl & 0x80:
            while stack and stack.pop():
                pass
    return tops


if __name__ == '__main__':
    print(write_map(open(EXE, 'rb').read()), 'rows ->', TSV)
