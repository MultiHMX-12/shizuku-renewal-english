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

