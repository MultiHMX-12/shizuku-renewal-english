/* rn.c - options of the English Shizuku Renewal, in the added Options menu of the window
 * (rnexetext.py) and saved in shizuku_en.ini next to the EXE ([Options] Soundtrack=, CG=).
 *
 * Soundtrack: the music comes from the sound pack bgm.PAK (LAC, opened by FUN_0047fe40 with
 * the name pushed at 0x47FE92). That push now points at rn_bgm_name: "bgm" (Renewal), "bgm98"
 * (PC-98 FM, tools/renewal/rnmusic.py) or "bgm95" (Windows 95 CD audio). Changing it reopens the
 * pack in its slot and restarts the music that is playing. A set whose pack is missing stays
 * unavailable.
 *
 * CGs: every file the game reads goes first through a loose-file try "%s\%s" (folder, name)
 * in FUN_0040a020. rn_loose_path takes the place of that wsprintfA: with PC-98 CGs on, a
 * CG, background or character sprite found in the pc98cg folder is read from there
 * (tools/renewal/rncg.py; is_cg lists the names). Switching during the story saves to the
 * spare slot save___.sav and loads it back at once, so the scene is redrawn from the current
 * line with the other pictures.
 *
 * Language: Japanese is the original game. rn_init (before the game starts) writes back the
 * original bytes of every English-only change (the table rnexe.py puts at LANG_TABLE: moved
 * string references, vwf hooks, the resource directory, which then points at the Japanese
 * menus and dialogs with the Options menu added), and the loose English files in sdt\, fnt\
 * and grp\ are passed over. Switching saves Language= and quits the way System > Quit does;
 * when the window goes, the EXE is started again (no arguments: the game reads any as a
 * special start-up mode; wide-char path, 雫.exe is not in every ANSI code page) after writing
 * Restart=<this process id>, and the new one waits for this one to end (single-instance mutex).
 */
#include "rn.h"

static const char *const ost_pak[3] = { "bgm", "bgm98", "bgm95" };
static const char *const ost_name[3] = { "Renewal", "PC-98", "Windows 95" };
char rn_bgm_name[16] = "bgm";
static int ost, cg98, lang_jp, restart;
static char ini[264];
static unsigned short exe[264];

typedef u32 (WINAPI *gpi_t)(const char *, const char *, int, const char *);
typedef int (WINAPI *wps_t)(const char *, const char *, const char *, const char *);

static void *k32(const char *f)
{
    return GetProcAddress(GetModuleHandleA("kernel32.dll"), f);
}

static int exists(const char *path)
{
    return GetFileAttributesA(path) != 0xFFFFFFFFu;
}

static int ost_available(int n)
{
    char p[32];
    wsprintfA(p, "%s.PAK", ost_pak[n]);
    return n == 0 || exists(p);
}

static void save(const char *key, int v)
{
    wps_t put = k32("WritePrivateProfileStringA");
    char s[8];
    wsprintfA(s, "%d", v);
    if (put)
        put("Options", key, s, ini);
}

static void set_name(int n)
{
    const char *s = ost_pak[n];
    int i = 0;
    for (; s[i]; i++)
        rn_bgm_name[i] = s[i];
    rn_bgm_name[i] = 0;
}

struct lang_range { u32 va, len, off; };

static void japanese(void)
{
    int (WINAPI *protect)(void *, u32, u32, u32 *) = k32("VirtualProtect");
    const u32 *t = (const u32 *)LANG_TABLE;
    const struct lang_range *r = (const struct lang_range *)(t + 1);
    const u8 *orig = (const u8 *)(r + t[0]);
    if (!protect)
        return;
    for (u32 i = 0; i < t[0]; i++) {
        u32 old;
        u8 *d = (u8 *)r[i].va;
        protect(d, r[i].len, 0x40 /* PAGE_EXECUTE_READWRITE */, &old);
        for (u32 j = 0; j < r[i].len; j++)
            d[j] = orig[r[i].off + j];
        protect(d, r[i].len, old, &old);
    }
}

/* PE entry (rn.S), before the game starts */
void rn_init(void)
{
    timeBeginPeriod(1);                 /* 1 ms Sleep and timeGetTime (rn_time) */
    gpi_t get = k32("GetPrivateProfileIntA");
    u32 (WINAPI *modname_w)(void *, unsigned short *, u32) = k32("GetModuleFileNameW");
    if (modname_w)
        modname_w(0, exe, 260);
    int n = GetModuleFileNameA(0, ini, 256);
    while (n > 0 && ini[n - 1] != '\\')
        n--;
    wsprintfA(ini + n, "shizuku_en.ini");
    if (get) {
        ost = get("Options", "Soundtrack", 0, ini);
        cg98 = get("Options", "CG", 0, ini) != 0;
        lang_jp = get("Options", "Language", 0, ini) == 1;
        u32 pid = get("Options", "Restart", 0, ini);
        if (pid) {                      /* started by a language switch: let the old one go */
            void *(WINAPI *open)(u32, int, u32) = k32("OpenProcess");
            u32 (WINAPI *wait)(void *, u32) = k32("WaitForSingleObject");
            int (WINAPI *close)(void *) = k32("CloseHandle");
            save("Restart", 0);
            void *h = open ? open(0x100000 /* SYNCHRONIZE */, 0, pid) : 0;
            if (h) {
                wait(h, 15000);
                close(h);
            }
        }
    }
    if (lang_jp)
        japanese();
    if (ost < 0 || ost > 2 || !ost_available(ost))
        ost = 0;
    set_name(ost);
}

static void set_ost(HWND w, int n)
{
    if (!ost_available(n)) {
        char m[96];
        wsprintfA(m, "The %s soundtrack (%s.PAK) is not installed.", ost_name[n], ost_pak[n]);
        MessageBoxA(w, m, GAME_TITLE, 0x30);
        return;
    }
    if (n == ost)
        return;
    ost = n;
    set_name(n);
    save("Soundtrack", n);
    /* The streams read their OGG from the open pack, so they are stopped and released
     * before it is swapped (FUN_00480710 does the same before it starts a piece), then
     * whatever was playing starts again from the new pack. */
    void (__attribute__((thiscall)) *stop)(void *, int) = (void *)SND_STOP;
    void (__attribute__((thiscall)) *release)(void *, int) = (void *)SND_RELEASE;
    int was[BGM_CHANNELS];
    for (int c = 0; c < BGM_CHANNELS; c++) {
        int *ch = (int *)((char *)BGM_CH_STATE + c * 0x30);
        int *h = (int *)((char *)BGM_CH_HANDLE + c * 0x30);
        was[c] = *ch != 0 && *ch != 4;
        if (*h != -1 && SND_MGR) {
            stop(SND_MGR, *h);
            release(SND_MGR, *h);
            *h = -1;
        }
        if (!was[c])
            *ch = 0;
    }
    int (__attribute__((thiscall)) *open)(void *, const char *, int) = (void *)LAC_OPEN;
    open(SOUND_PACKS, rn_bgm_name, 0);
    void (*play)(int, int, int, int, int, int) = (void *)BGM_PLAY;
    for (int c = 0; c < BGM_CHANNELS; c++) {
        int *base = (int *)((char *)BGM_CH_ID + c * 0x30);   /* id, handle, _, state, ... */
        if (was[c])
            play(c, base[0], 0, base[6], base[9], 1);
    }
}

static void checks(HWND w)
{
    void *m = GetMenu(w);
    if (!m)
        return;
    for (int i = 0; i < 3; i++)
        CheckMenuItem(m, ID_OST + i, i == ost ? 8 : 0);
    for (int i = 0; i < 2; i++)
        CheckMenuItem(m, ID_CG + i, i == cg98 ? 8 : 0);
    for (int i = 0; i < 2; i++)
        CheckMenuItem(m, ID_LANG + i, i == lang_jp ? 8 : 0);
}

typedef long (WINAPI *wndproc_t)(HWND, u32, u32, long);

long WINAPI rn_wndproc(HWND w, u32 msg, u32 wp, long lp)
{
    if (msg == 0x111) {                     /* WM_COMMAND */
        u32 id = wp & 0xFFFF;
        if (id >= ID_OST && id < ID_OST + 3) {
            set_ost(w, id - ID_OST);
            checks(w);
            return 0;
        }
        if (id >= ID_CG && id < ID_CG + 2) {
            int was = cg98;
            cg98 = id - ID_CG;
            save("CG", cg98);
            checks(w);
            if (cg98 != was && GAME_MODE == 3 && !SAVELOAD_OPEN && !LOAD_STEP && !LOAD_STEP_NEXT) {
                ((void (*)(int))SAVE_SLOT)(-1);
                ((void (*)(int))LOAD_SLOT)(-1);
            }
            return 0;
        }
        if (id == ID_LANG || id == ID_LANG + 1) {
            int jp = id - ID_LANG;
            if (jp != lang_jp) {
                save("Language", jp);
                restart = 1;
                ((wndproc_t)GAME_WNDPROC)(w, 0x111, ID_QUIT, 0);
            }
            return 0;
        }
    } else if (msg == 2 && restart) {       /* WM_DESTROY after the language switch */
        int (WINAPI *create)(const unsigned short *, unsigned short *, void *, void *, int, u32,
                             void *, const unsigned short *, void *, void *) = k32("CreateProcessW");
        int (WINAPI *close)(void *) = k32("CloseHandle");
        u32 (WINAPI *pid)(void) = k32("GetCurrentProcessId");
        u32 si[17] = { sizeof si };     /* STARTUPINFOW */
        void *pi[4];                    /* PROCESS_INFORMATION */
        save("Restart", pid ? pid() : 0);
        if (create && create(exe, 0, 0, 0, 0, 0, 0, 0, si, pi)) {
            close(pi[0]);
            close(pi[1]);
        }
        restart = 0;
    } else if (msg == 0x117) {              /* WM_INITMENUPOPUP */
        checks(w);
    }
    return ((wndproc_t)GAME_WNDPROC)(w, msg, wp, lp);
}

static int digits(const char *s, int n)
{
    for (int i = 0; i < n; i++)
        if (s[i] < '0' || s[i] > '9')
            return 0;
    return 1;
}

static int ext_is(const char *s, const char *e)
{
    return s[0] == '.' && (s[1] | 0x20) == e[0] && (s[2] | 0x20) == e[1] &&
           (s[3] | 0x20) == e[2] && !s[4];
}

/* the pictures the PC-98 option replaces: CGs v#####.BJR / h#####.BJR and their v#####.bmp
 * overlays, backgrounds s#####.bmp (bak), sprites c######.bmp (grp) */
static int is_cg(const char *s)
{
    char c = s[0] | 0x20;
    if ((c == 'v' || c == 'h') && digits(s + 1, 5))
        return ext_is(s + 6, "bjr") || ext_is(s + 6, "bmp");
    if (c == 's' && digits(s + 1, 5))
        return ext_is(s + 6, "bmp");
    if (c == 'c' && digits(s + 1, 6))
        return ext_is(s + 7, "bmp");
    return 0;
}

/* the folders of the English loose files (rnbuild.py) */
static int english_dir(const char *d)
{
    static const char *const en[3] = { "sdt", "fnt", "grp" };
    for (int k = 0; k < 3; k++) {
        int i = 0;
        while (en[k][i] && (d[i] | 0x20) == en[k][i])
            i++;
        if (!en[k][i] && !d[i])
            return 1;
    }
    return 0;
}

int rn_loose_path(char *buf, char *unused, const char *dir, const char *name)
{
    (void)unused;
    if (cg98 && is_cg(name)) {
        wsprintfA(buf, "pc98cg\\%s", name);
        if (exists(buf))
            return 0;
    }
    if (lang_jp && english_dir(dir))        /* no such folder: the pak is read */
        return wsprintfA(buf, "japanese\\%s\\%s", dir, name);
    return wsprintfA(buf, "%s\\%s", dir, name);
}

/* One click per line. The text box types the page (FUN_0048fee0 state 1) and then waits for a
 * click (states 3/4); a click while it types only finishes the typing, so a second one is
 * needed. English pages are about twice as long as the Japanese ones, so they are still typing
 * through most of the voice. Now the click that finishes the typing also counts for the wait
 * that follows (the next frame or two). */
static int typing_click_frame = -100;

int rn_typing_click(void)
{
    int c = ((int (*)(void))TEXT_CLICK)();
    if (c)
        typing_click_frame = FRAME_COUNT;
    return c;
}

int rn_wait_click(void)
{
    int c = ((int (*)(void))TEXT_CLICK)();
    int d = FRAME_COUNT - typing_click_frame;
    if (!c && d >= 0 && d <= 3) {
        typing_click_frame = -100;
        return 1;
    }
    return c;
}

/* PC-98 frame. With PC-98 graphics the pictures are 800x500 between two 50 px black bars, as
 * on the PC-98 screen (rncg.py). The bars are also drawn here, on the frame itself, so that a
 * scripted zoom or stretch of a background (SCN024's distortion) cannot pull the picture over
 * them: FUN_00411660 composes the frame by draw priority (0-63); at the start of the pass for
 * priority 0x19 (script pictures use 1-2, the message window's text 0x19-0x1B, FUN_0040da00)
 * the top and bottom twelfth of the screen are filled black with the engine's own fill for
 * the frame's depth. Story only, not on the save/load screen. */
#define BAR_PRI     0x19
#define SCREEN_W    (*(volatile int *)0x4E1864)
#define SCREEN_H    (*(volatile int *)0x4E1868)
typedef void (*fill_t)(void *, int, int, int, int, int, int, int, int, int);

#ifdef RN_DEBUG
void rn_dbg_draw(void);
#endif

void rn_bars(int pri, void *frame, int bpp)
{
    fill_t fill;
    int h;
#ifdef RN_DEBUG
    if (pri == 0)
        rn_dbg_draw();
#endif
    if (pri != BAR_PRI || !cg98 || GAME_MODE != 3 || SAVELOAD_OPEN)
        return;
    fill = bpp == 16 ? (fill_t)0x464900 : bpp == 24 ? (fill_t)0x46A580 :
           bpp == 32 ? (fill_t)0x470480 : 0;
    if (!fill)
        return;
    h = SCREEN_H / 12;
    fill(frame, 0, 0, SCREEN_W, h, 0, 0, 0, 0, 0);
    fill(frame, 0, SCREEN_H - h, SCREEN_W, h, 0, 0, 0, 0, 0);
}


/* Frame clock. FUN_004a4580 runs a frame when it is due by the clock: the time (FUN_004a4570,
 * timeGetTime) goes into a float (DAT_00ccebd8) and each frame adds 1000/fps ms to the next
 * due time (DAT_00ccec00). timeGetTime counts from Windows start-up, and a float has 24 bits:
 * after 2^30 ms (12.4 days; with Fast Startup, shutting down does not reset it) the float only
 * moves in steps of 128 ms, "+33 ms" rounds back to the same value, the due time never moves
 * and every pass of the main loop runs a frame (500 a second: the opening, the title clouds
 * and the page icon race). rn_time, in place of FUN_004a4570's jump to timeGetTime, counts
 * from the game's start instead (exact for 4.6 hours, 2 ms steps at 9, 16 at 74).
 * timeBeginPeriod(1) in rn_init: 1 ms Sleep for the loop's waits and the movies' clock. */
static u32 time_base;

#ifdef RN_DEBUG
static void dbg_report(void);
static u32 dbg_clock;
#endif

u32 WINAPI rn_time(void)
{
    u32 t = timeGetTime();
#ifdef RN_DEBUG
    dbg_clock++;
    dbg_report();
#endif
    if (!time_base)
        time_base = t - 1000;           /* the tick reads 0 as "not set yet" */
    return t - time_base;
}

#ifdef RN_DEBUG
/* Debug build only (RN_DEBUG=1 rnexe.py): once a second the window title shows what the frame
 * tick did in that second - clock: readings of the frame clock (one per FUN_004a4580 call);
 * draw: frames composed (FUN_00411660); tmr: the smallest timeGetTime step seen; up: Windows
 * uptime in days; flag: DAT_00ccebf0; fps: DAT_004e4ff8; mode: GAME_MODE. */
#define MAIN_HWND       (*(HWND *)0xD1760C)
#define TICK_FLAG       (*(volatile int *)0xCCEBF0)
#define TICK_FPS        (*(volatile int *)0x4E4FF8)
static u32 dbg_draw, dbg_last, dbg_t, dbg_step = 999;

static void dbg_report(void)
{
    typedef int (WINAPI *swt_t)(HWND, const char *);
    static swt_t swt;
    char t[200];
    u32 now = timeGetTime();
    if (now != dbg_t) {
        if (dbg_t && now - dbg_t < dbg_step)
            dbg_step = now - dbg_t;
        dbg_t = now;
    }
    if (!dbg_last)
        dbg_last = now;
    if (now - dbg_last < 1000)
        return;
    if (!swt)
        swt = (swt_t)GetProcAddress(GetModuleHandleA("user32.dll"), "SetWindowTextA");
    wsprintfA(t, "CLOCKFIX dbg | clock %u/s | draw %u/s | tmr %ums | up %u.%u d | flag %d fps %d mode %d",
              dbg_clock, dbg_draw, dbg_step, now / 86400000, now / 8640000 % 10,
              TICK_FLAG, TICK_FPS, GAME_MODE);
    if (swt && MAIN_HWND)
        swt(MAIN_HWND, t);
    dbg_clock = dbg_draw = 0;
    dbg_step = 999;
    dbg_last = now;
}

void rn_dbg_draw(void)
{
    dbg_draw++;
    dbg_report();
}
#endif

