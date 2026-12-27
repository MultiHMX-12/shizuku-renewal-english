/* rn_sites.S - edits in the game's own code (rnexe.py checks the original bytes first).
 * Addresses of the patch code come in as -D defines from the patch build. */
        .intel_syntax noprefix

/* no DVD check. FUN_004b4a20 (called once at start-up, FUN_004b4e10) scans drives A-Z for a
 * CD/DVD holding the 1 GB padding files sizuku1/2/3 and the game loops on "insert the DVD"
 * otherwise. Nothing else is read from the disc: every file is opened from the install
 * folder (loose file, NAME.pak, pak\NAME.pak, FUN_0040a020) and the Disc2.ID finder at
 * 0x4B4A00 has no callers. -> always "found". was: sub esp,0x20c */
        .section .at_4b4a20, "ax"
        mov     al, 1
        ret
        nop
        nop
        nop

/* window procedure of the game's class -> rn_wndproc (Options menu). was: 4B2FB0 */
        .section .at_4b2f49, "ax"
        mov     dword ptr [esp + 0x10], RN_WNDPROC

/* loose-file name in FUN_0040a020 -> rn_loose_path (PC-98 CGs).
 * was: push 4E16B0 ("%s\%s") / push eax / call ebx (wsprintfA) */
        .section .at_40a04c, "ax"
        push    eax
        push    eax
        call    RN_LOOSE_PATH
        nop

/* name of the music pack -> rn_bgm_name. was: push 4E70C0 ("bgm") */
        .section .at_47fe92, "ax"
        push    RN_BGM_NAME

/* one click per line (rn.c): the click test while the text is still being typed (FUN_0048fee0
 * state 1) and the one in the click wait (states 3/4). was: call 47E6F0h, both */
        .section .at_49017b, "ax"
        call    RN_TYPING_CLICK
        .section .at_490542, "ax"
        call    RN_WAIT_CLICK

/* PC-98 frame drawn on the frame (rn_bars). was: mov eax,6D7EC4h */
        .section .at_4118d8, "ax"
        call    RN_PASS_HOOK

/* frame clock from the game's start (rn_time). was: jmp [timeGetTime] */
        .section .at_4a4570, "ax"
        jmp     RN_TIME
        nop
