#!/usr/bin/env python3
"""rnbuild.py - the English Shizuku Renewal (DVD 2004), built into renewal/build/:

  雫.exe          English EXE: strings, menus, dialogs (map/renewal_exe.tsv), proportional text
                  and word wrap, no DVD check, Options menu (soundtrack, CGs)    rnexe.py
  fnt/font28.*    the Renewal font, half-width glyphs left-aligned                rnfont.py
  fnt/font14.*
  sdt/SCN*.SDT    the scripts with the W95 English (map/scnNNN.tsv)              rnscript.py
                  --omake: also SCN801, the omake (map/renewal_omake.tsv, WIP)
  bgm95.PAK       Windows 95 CD soundtrack (made once; --music remakes it)      rnmusic.py
  bgm98.PAK       PC-98 FM soundtrack
  pc98cg/         PC-98 CGs, backgrounds, sprites (once; --cg remakes them)     rncg.py
  grp/*.bmp       title + system menus in English (map/renewal_title.tsv,
                  map/renewal_menu.tsv; Marcellus)                              rnmenu.py
  grp/EDb*.bmp    ending credits in English (map/renewal_credits.tsv)          rncredits.py

Install: copy everything in renewal/build/ into the game folder (next to the original
雫.exe, which it replaces). The loose fnt/, sdt/ and grp/ files are read before the paks; the
options are kept in shizuku_en.ini.

  rnbuild.py [--music] [--cg] [--omake]
"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import rnfont, rnexe, rnscript, rnmusic, rncg, rnmenu, rncredits

ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'renewal', 'build')


def main(a):
    t = time.time()
    os.makedirs(OUT, exist_ok=True)
    rnfont.main(OUT)
    print('font      fnt/font28, font14')
    print('exe      ', rnexe.patch(dst=os.path.join(OUT, '雫.exe')))
    tot, rep = rnscript.build_all(OUT, '--omake' in a)
    print('scripts  ', dict(tot))
    print('music    ', rnmusic.build(OUT, '--music' in a))
    print('cg       ', rncg.build(OUT, '--cg' in a))
    print('menus    ', rnmenu.build(OUT))
    print('credits  ', rncredits.build(OUT))
    print('-> %s (%.0f s)' % (OUT, time.time() - t))


if __name__ == '__main__':
    main(sys.argv[1:])
