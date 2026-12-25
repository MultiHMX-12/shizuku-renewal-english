/* vwf_sites.S - the English-only edits in the game's code (rnexe.py; Japanese restores them,
 * rn.c rn_init). */
        .intel_syntax noprefix

/* proportional advance after a half-width character (vwf.S).
 * was: mov eax,[esp+18h] / mov ecx,[esp+1Ch] / cdq / sub eax,edx / mov edx,[esp+14Ch] */
        .section .at_4b1291, "ax"
        jmp     VWF_ADV_HOOK
        .fill   13, 1, 0x90

/* word wrap (vwf.S). was: the line-full test, mov ecx,[esp+144h] ... jl 4B15BD */
        .section .at_4b0d4c, "ax"
        jmp     VWF_WRAP_HOOK
        .fill   30, 1, 0x90

