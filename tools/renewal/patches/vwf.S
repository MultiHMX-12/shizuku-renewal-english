/* vwf.S - glue for vwf.c inside FUN_004b0a00 (text routine). Its frame: [esp+0x10] index of the
 * character, ebx text, [esp+0x18] font size, [esp+0x1c] pen x, [esp+0x13c] left edge,
 * [esp+0x144] columns, [esp+0x14c] spacing, [esp+0x160] size the box is counted in. */
        .intel_syntax noprefix
        .text

/* 0x4B1291, after a half-width character: the game computes eax = size, then halves it
 * (sar eax,1 at 0x4B12AB) and adds it to x. -> eax = 2 * advance, ecx = x, edx = spacing */
        .globl  vwf_adv_hook
vwf_adv_hook:
        mov     ecx, [esp + 0x10]
        movzx   ecx, byte ptr [ebx + ecx]
        push    dword ptr [esp + 0x18]
        push    ecx
        call    rn_advance
        add     esp, 8
        add     eax, eax
        mov     ecx, [esp + 0x1c]
        mov     edx, [esp + 0x14c]
        jmp     0x4B12A3

/* 0x4B0D4C, after every character (index already moved on, eax = size, edx = x):
 * the game's own break when the line is full, else ours at a space */
        .globl  vwf_wrap_hook
vwf_wrap_hook:
        mov     ecx, [esp + 0x144]
        imul    ecx, [esp + 0x160]
        sub     ecx, eax
        inc     ecx                             /* limit */
        sub     edx, [esp + 0x13c]              /* x from the left edge */
        cmp     edx, ecx
        jge     0x4B0D6F                        /* line full: the game breaks it */
        push    dword ptr [esp + 0x14c]         /* spacing */
        push    dword ptr [esp + 0x18 + 4]      /* size */
        push    ecx
        push    edx
        push    dword ptr [esp + 0x10 + 16]     /* index of the next character */
        push    ebx
        call    rn_wrap_here
        add     esp, 24
        test    eax, eax
        jz      0x4B15BD                        /* no break */
        inc     dword ptr [esp + 0x10]          /* the space the line breaks on goes */
        jmp     0x4B0D6F
