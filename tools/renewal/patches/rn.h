/* rn.h - Shizuku Renewal (雫.exe, DVD 2004): the game's addresses used by the patches */
#ifndef RN_H
#define RN_H

#define WINAPI __attribute__((stdcall))
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned u32;
typedef void *HWND;

/* imports (IAT) */
typedef void *(WINAPI *gmh_t)(const char *);
typedef void *(WINAPI *gpa_t)(void *, const char *);
typedef u32 (WINAPI *gmfn_t)(void *, char *, u32);
typedef u32 (WINAPI *gfa_t)(const char *);
typedef int (*wsprintf_t)(char *, const char *, ...);
typedef void *(WINAPI *getmenu_t)(HWND);
typedef u32 (WINAPI *checkmenu_t)(void *, u32, u32);
typedef int (WINAPI *msgbox_t)(HWND, const char *, const char *, u32);
#define IAT(a, t)           (*(t *)(a))
#define GetModuleHandleA    IAT(0x4D813C, gmh_t)
#define GetProcAddress      IAT(0x4D81F8, gpa_t)
#define GetModuleFileNameA  IAT(0x4D81D8, gmfn_t)
#define GetFileAttributesA  IAT(0x4D8178, gfa_t)
#define wsprintfA           IAT(0x4D82B8, wsprintf_t)
#define GetMenu             IAT(0x4D82A8, getmenu_t)
#define CheckMenuItem       IAT(0x4D8330, checkmenu_t)
#define MessageBoxA         IAT(0x4D82C4, msgbox_t)
typedef u32 (WINAPI *tgt_t)(void);
typedef u32 (WINAPI *tbp_t)(u32);
#define timeGetTime         IAT(0x4D8390, tgt_t)
#define timeBeginPeriod     IAT(0x4D8398, tbp_t)

/* game */
#define GAME_WNDPROC        0x4B2FB0        /* the window procedure FUN_004b2fb0 */
#define LAC_OPEN            0x4AA6F0        /* thiscall (sound packs, name, slot): opens NAME.PAK */
#define SOUND_PACKS         (*(void **)0xD175BC)
#define BGM_PLAY            0x480710        /* (channel, bgm, fade, loop, volume, force) */
#define BGM_CH_ID           ((int *)0x4E50B8)   /* per channel, 12 ints apart */
#define BGM_CH_STATE        ((int *)0x4E50C4)   /* 0 / 4 = not playing */
#define BGM_CH_HANDLE       ((int *)0x4E50BC)   /* stream handle, -1 = none */
#define BGM_CHANNELS        4                   /* FUN_00481850 walks 0x4E50C8..0x4E5187 */
#define SND_MGR             (*(void **)0xD175E0)
#define SND_STOP            0x4ADF40        /* thiscall (mgr, handle) */
#define SND_RELEASE         0x4AD2D0        /* thiscall (mgr, handle) */
#define BGM_CH_LOOP         ((int *)0x4E50D0)
#define BGM_CH_VOLUME       ((int *)0x4E50DC)
#define GAME_MODE           (*(volatile int *)0x4E9054) /* FUN_004a39a0: 1 title, 3 story */
#define SAVELOAD_OPEN       (*(volatile int *)0xCCDC40) /* the save/load screen is up */
#define LOAD_STEP           (*(volatile int *)0xC69ACC) /* FUN_00483650: load in progress */
#define LOAD_STEP_NEXT      (*(volatile int *)0xC69AE0) /* its value for the next frame */
#define SAVE_SLOT           0x499D70        /* (slot): writes save_%02d.sav, -1 = save___.sav */
#define LOAD_SLOT           0x483600        /* (slot): fades out, then loads it (FUN_00483650) */
#define TEXT_CLICK          0x47E6F0        /* 1: left click this frame, not on a button */
#define FRAME_COUNT         (*(volatile int *)0xCCEBD0)
#define GAME_TITLE          ((const char *)0x4EA918)

/* patches/rn.c: added Options menu (rnexetext.py builds it) */
#define ID_OST              41001           /* + 0 Renewal, 1 PC-98, 2 Windows 95 */
#define ID_CG               41011           /* + 0 Renewal, 1 PC-98 */
#define ID_LANG             41021           /* + 0 English, 1 Japanese */
#define ID_QUIT             40006           /* the game's System > Quit */

#endif
