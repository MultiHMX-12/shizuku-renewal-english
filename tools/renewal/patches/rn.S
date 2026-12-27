/* rn.S - new PE entry point: the options first (rn.c), then the game's own entry */
        .intel_syntax noprefix
        .text
        .globl  rn_entry
rn_entry:
        call    rn_init
        jmp     ORIG_ENTRY

/* 0x4118D8, start of each draw-priority pass of FUN_00411660 (was: mov eax,6D7EC4h):
 * ebp = frame, edi = its bits per pixel, [esp+18h] (caller's) = the priority */
        .globl  rn_pass_hook
rn_pass_hook:
        pushad
        mov     eax, [esp + 32 + 4 + 0x18]
        push    edi
        push    ebp
        push    eax
        call    rn_bars
        add     esp, 12
        popad
        mov     eax, 0x6D7EC4
        ret

/* 0x4A45A2, the every-call branch of the frame tick (was: jne 4A4885h, taken when
 * DAT_00ccebf0 is set): a frame only when rn_frame_due says so, else the clock branch's
 * "not yet" exit (Sleep(1), return) */
        .globl  rn_frame_gate
rn_frame_gate:
        jz      1f                      /* flags of the game's cmp eax,edi: not set */
        call    rn_frame_due
        test    eax, eax
        jz      2f
        mov     eax, 0x4A4885
        jmp     eax
1:      mov     eax, 0x4A45A8
        jmp     eax
2:      mov     eax, 0x4A4877
        jmp     eax
