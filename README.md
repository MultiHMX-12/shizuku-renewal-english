# shizuku-renewal-english
Tools and installer for an English Shizuku Renewal (Leaf, 2004, DVD).

The English comes from the Windows 95 translation's map (`map/scnNNN.tsv`, made by
`tools/szmap.py` from the PC-98 English patch's hard disk image), matched onto the Renewal
scripts. The Options menu adds the PC-98 graphics and music (from the same image) and the
Windows 95 CD soundtrack. Nothing from the game or from either translation is in this repository;
the one exception is our own work-in-progress translation of the omake, which the Renewal wrote
from scratch (`WIP_Omake/`, below).

## Building a patch
Needs Python 3.10+ (numpy, Pillow, unicorn), ffmpeg, xdelta3, gcc with 32-bit support and
binutils, vgm2wav (libvgm), NSIS and mingw-w64; the fonts in `renewal/fonts/` (Marcellus-Regular.ttf, Google Fonts, OFL).

1. `cp paths.example.ini paths.ini` and fill it in.
2. `python3 tools/szmap.py` (the W95 map), `python3 tools/renewal/rnexetext.py` (EXE strings);
   the menu, title, credits and Renewal-only lines go in `map/renewal_*.tsv` (see `examples/map/`).
   To translate from scratch, from a Japanese copy only, or the Renewal without the Windows 95
   game, see `tools/GUIDE.md`.
3. `python3 tools/renewal/rnbuild.py` builds into `renewal/build/`.
4. `installer/make.sh` makes `build/release/Shizuku_Renewal_EN.exe`.

## The omake (work in progress)
The bonus scenario (SCN801) has no Windows 95 text, so the release leaves it in Japanese.
`WIP_Omake/renewal_omake.tsv` is a draft English translation of it, the Japanese next to the
English. `installer/make.sh` makes a second installer with it, `Shizuku_Renewal_EN_omake.exe`
(pre-release); `python3 tools/renewal/rnbuild.py --omake` builds it for an already patched game.
Details in `WIP_Omake/README.md`.

## Layout
- `tools/renewal/`: SDT scripts, fonts, EXE patches (`patches/`), menus, credits, CGs, music
- `renewal/*.tsv`: which PC-98 CG / background / sprite stands for each Renewal one
- `installer/`: NSIS installer (`renewal/renewal.nsi`, `common.nsh`) and `renewal/install.py`
- `examples/map/`: the map files' format
- `WIP_Omake/`: the omake's draft translation

## Credits
- **The PC-98 English patch** (Shizuku Translation Project, 2024-2026), which this work is
  built on: her-saki (translation, coding, and documentation of the PC-98 game); Rei, Toast and FCC (script editing); TeamSM, J and Aebe09
  (text insertion tools); and the patch's testers.
- Shizuku (1996) and Shizuku Renewal (2004): Leaf / AQUAPLUS.
- Formats after xlvns (script codes, LFG images, Leaf LZSS); compression after Haruhiko
  Okumura's LZSS.C; the PC-98 music is played by P.M.D. (KAJA) from the player's image.
- Menu and credits lettering: Marcellus (SIL OFL 1.1).
- The installer's tools and what it downloads: `installer/licenses_head.txt`.
