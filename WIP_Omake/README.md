# WIP: the omake translation
`renewal_omake.tsv` is a draft English translation of SCN801, the bonus scenario the Renewal
wrote from scratch (no Windows 95 text exists for it). It is a work in progress and is left
out of the release installer. The rows are `file, op, part, id, JP, EN`: one row per text part
of the script, the Japanese next to the English (`\n` = line break).

## Playing it
Set up the build as in the main README (`paths.ini`, the map files). The tools read this
file from `WIP_Omake/` (a copy in `map/` takes precedence).
- Installers: `installer/make.sh` always makes two, `Shizuku_Renewal_EN.exe` (release, no omake)
  and `Shizuku_Renewal_EN_omake.exe` (pre-release, with it).
- Already patched game: `python3 tools/renewal/rnbuild.py --omake` adds `sdt/SCN801.SDT` to
  `renewal/build/`; copy it into the game's `sdt/` folder.

In the game, the omake is the third choice at the start of a new game once it is unlocked.
