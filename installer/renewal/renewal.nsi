; Shizuku Renewal English patch installer (make.sh builds it: makensis -DOUT=... -DRT=...).
; It carries no game data and none of the PC-98 English patch's text: install.py (run from
; the kit unpacked into the game folder) makes the English files from the player's own
; Shizuku Renewal and their PC-98 English patch's hard disk image (.hdi); the PC-98 graphics
; and music from that .hdi, the Windows 95 soundtrack from their Shizuku CD (drive or image).
; Silent: Shizuku_Renewal_EN.exe /S /HDI=<English patch .hdi> [/CD=<drive (D:), .mds or .cue>] [/NOCG]
;         /D=<game folder>
Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel admin
!include MUI2.nsh
!include LogicLib.nsh
!include FileFunc.nsh
!include TextFunc.nsh
!include nsDialogs.nsh

!ifndef OUT
  !error "-DOUT=payload folder (payload.py)"
!endif
!ifndef RT
  !error "-DRT=the bundled tools' folder (make.sh)"
!endif
!ifndef OUTFILE
  !define OUTFILE "Shizuku_Renewal_EN.exe"
!endif
!ifdef OMAKE
  !define OMAKE_TEXT "$\r$\n$\r$\nPre-release: this one also translates the bonus scenario (omake), a work in progress."
!else
  !define OMAKE_TEXT ""
!endif
!define K "$INSTDIR\_en_setup"
!define PYCHECK "import sys,struct,unicorn,numpy,PIL;sys.exit(not(sys.version_info>=(3,10) and struct.calcsize('P')==8))"
!define PYNEED "with unicorn, numpy and Pillow, 35 MB"
!define FFNEED "the PC-98 and Windows 95 soundtracks"
!define NEED_PIL
!define UNEXE "Uninstall Shizuku Renewal English.exe"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Shizuku_Renewal_EN"

Name "Shizuku Renewal English Patch"
OutFile "${OUTFILE}"
InstallDir "$PROGRAMFILES\LEAF\SIZUKU_DVD\"
ShowInstDetails show

Var HDI
Var CD
Var NOCG
Var BOX1
Var BOX2

!include "..\common.nsh"

!define MUI_ICON "${NSISDIR}\Contrib\Graphics\Icons\modern-install.ico"
!define MUI_UNICON "${NSISDIR}\Contrib\Graphics\Icons\modern-uninstall.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Shizuku Renewal English Patch"
!define MUI_WELCOMEPAGE_TEXT "This translates Shizuku Renewal (Leaf, 2004) into English.$\r$\n$\r$\nYou need:$\r$\n  - Shizuku Renewal installed$\r$\n  - the PC-98 English patch's hard disk image (.hdi): the English text, and the PC-98 graphics and music of the Options menu, come from it$\r$\n$\r$\nOptional:$\r$\n  - your Shizuku (Windows 95) CD in a drive, or an image of it (.mds/.mdf or .cue/.bin): its soundtrack for the Options menu$\r$\n$\r$\nThe game's own files are not changed: the English files are put next to them, and the uninstaller removes them.${OMAKE_TEXT}"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE Tools
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${OUT}\LICENSES.txt"
!define MUI_PAGE_HEADER_TEXT "Shizuku Renewal"
!define MUI_PAGE_HEADER_SUBTEXT "Where is the game installed?"
!define MUI_DIRECTORYPAGE_TEXT_TOP "Pick the folder Shizuku Renewal is installed in, the one with 雫.exe and sdt.pak."
!define MUI_DIRECTORYPAGE_TEXT_DESTINATION "Game folder"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE LeaveGame
!insertmacro MUI_PAGE_DIRECTORY
Page custom FilesPage FilesLeave
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Shizuku Renewal is now in English. The soundtrack (Renewal, PC-98, Windows 95) and the graphics (Renewal, PC-98) are picked in the game's Options menu."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${GetParameters} $1
  !insertmacro GETOPT $1 "/HDI=" $HDI
  !insertmacro GETOPT $1 "/CD=" $CD
  StrCpy $NOCG 0
  ClearErrors
  ${GetOptions} $1 "/NOCG" $0
  ${IfNot} ${Errors}
    StrCpy $NOCG 1
  ${EndIf}
  ${If} ${Silent}
    ${IfNot} ${FileExists} "$HDI"
    ${OrIfNot} ${FileExists} "$INSTDIR\sdt.pak"
      Abort
    ${EndIf}
  ${EndIf}
FunctionEnd

Function LeaveGame
  ${IfNot} ${FileExists} "$INSTDIR\sdt.pak"
  ${OrIfNot} ${FileExists} "$INSTDIR\grp.pak"
    MessageBox MB_ICONEXCLAMATION "This folder has no sdt.pak and grp.pak: pick the folder Shizuku Renewal is installed in."
    Abort
  ${EndIf}
FunctionEnd

!macro ROW Y LABEL VAR BOX FN
  ${NSD_CreateLabel} 0 ${Y}u 100% 10u "${LABEL}"
  Pop $0
  IntOp $1 ${Y} + 11
  ${NSD_CreateText} 0 $1u 80% 12u ${VAR}
  Pop ${BOX}
  IntOp $1 $1 - 1
  ${NSD_CreateBrowseButton} 82% $1u 18% 14u "Browse..."
  Pop $0
  ${NSD_OnClick} $0 ${FN}
!macroend

Function FilesPage
  !insertmacro MUI_HEADER_TEXT "Your files" "The English patch, and what the Options menu's extras are made from"
  nsDialogs::Create 1018
  Pop $0
  Call FindCdDrive
  !insertmacro ROW 0 "The PC-98 English patch's hard disk image (.hdi), required:" $HDI $BOX1 BrowseHdi
  !insertmacro ROW 30 "Your Shizuku (Windows 95) CD (its drive, e.g. D:, or a .mds/.cue image), optional:" $CD $BOX2 BrowseCd
  nsDialogs::Show
FunctionEnd

Function BrowseHdi
  ${NSD_GetText} $BOX1 $0
  nsDialogs::SelectFileDialog open $0 "Hard disk images (*.hdi)|*.hdi|All files|*.*"
  Pop $0
  StrCmp $0 "" +2
    ${NSD_SetText} $BOX1 $0
FunctionEnd
Function BrowseCd
  ${NSD_GetText} $BOX2 $0
  nsDialogs::SelectFileDialog open $0 "CD images (*.mds;*.cue)|*.mds;*.cue|All files|*.*"
  Pop $0
  StrCmp $0 "" +2
    ${NSD_SetText} $BOX2 $0
FunctionEnd

Function FilesLeave
  ${NSD_GetText} $BOX1 $HDI
  ${NSD_GetText} $BOX2 $CD
  ${IfNot} ${FileExists} "$HDI"
    MessageBox MB_ICONEXCLAMATION "Pick the PC-98 English patch's hard disk image (.hdi)."
    Abort
  ${EndIf}
  !insertmacro CHECKCD
FunctionEnd

Section "English patch"
  SetOutPath "${K}"
  File /r "${OUT}\kit\*.*"
  File "${OUT}\fetch.cmd"
  SetOutPath "${K}\rt"
  File /r "${RT}\*.*"
  SetOutPath "$INSTDIR"
  ${If} ${Silent}
    Call Tools                       ; the pages (and the Welcome page's check) are skipped
  ${EndIf}
  Call Downloads
  !insertmacro NOSLASH $CD
  !insertmacro RUN '"core" "$HDI"'
  ${If} $0 == 2
    MessageBox MB_ICONEXCLAMATION "The English text is in, but your English patch differs from the version this patch was made with: some lines may read differently." /SD IDOK
  ${ElseIf} $0 != 0
    RMDir /r "${K}"
    MessageBox MB_ICONSTOP "The patch could not be applied (see the details and english_patch.log in the game folder)." /SD IDOK
    Abort
  ${EndIf}
  ${If} $NOCG != 1
    !insertmacro RUN '"cg" "$HDI"'
    StrCmp $0 0 +2
      DetailPrint "The PC-98 graphics could not be made (see english_patch.log)."
  ${EndIf}
  ${If} $HAVEFF == 1
    StrCpy $1 "-"
    StrCmp $CD "" +2
      StrCpy $1 $CD
    !insertmacro RUN '"music" "$HDI" "$1"'
    StrCmp $0 0 +2
      DetailPrint "The soundtracks could not be made (see english_patch.log)."
  ${Else}
    DetailPrint "Skipped: the PC-98 and Windows 95 soundtracks (no ffmpeg)."
  ${EndIf}
SectionEnd

Section "-post"
  SetOutPath "$INSTDIR"
  StrCpy $0 0
  rm:
    RMDir /r "${K}"
    IfFileExists "${K}\*.*" 0 +4
      IntOp $0 $0 + 1
      Sleep 500
      IntCmp $0 20 0 rm 0
  File "/oname=$INSTDIR\LICENSES.txt" "${OUT}\LICENSES.txt"
  WriteUninstaller "$INSTDIR\${UNEXE}"
  WriteRegStr HKLM "${UNKEY}" "DisplayName" "Shizuku Renewal English Patch"
  WriteRegStr HKLM "${UNKEY}" "UninstallString" '"$INSTDIR\${UNEXE}"'
  WriteRegStr HKLM "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKLM "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKLM "${UNKEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  !include "${OUT}\uninst.nsh"
  Delete "$INSTDIR\LICENSES.txt"
  Delete "$INSTDIR\${UNEXE}"
  DeleteRegKey HKLM "${UNKEY}"
SectionEnd
