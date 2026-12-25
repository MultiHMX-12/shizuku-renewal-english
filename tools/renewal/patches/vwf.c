/* vwf.c - English text in the Renewal's text routine FUN_004b0a00.
 *
 * The routine draws single-byte codes (0x20-0x7E, 0xA1-0xDF) with the font's half-width
 * glyphs and moves on by size/2 + spacing. tools/renewal/rnfont.py left-aligns those glyphs
 * and measures them (rn_widths.h); rn_advance gives the proportional advance instead
 * (vwf.S, 0x4B1291).
 *
 * The routine breaks a line only when the pen passes the box width (cols * size - size + 1
 * from the left edge, 0x4B0D4C), anywhere in a word. rn_wrap_here adds word wrap: at a space,
 * if the next word would not fit, the line breaks there and the space is dropped. Every
 * AddMessage re-lays out the whole page, so this has to be done here and not in the script.
 */
#include "rn.h"
#include "rn_widths.h"

int rn_advance(u32 c, int size)
{
    c &= 0xFF;
    if (size == 28)
        return rn_width28[c];
    if (size == 14)
        return rn_width14[c];
    return (rn_width28[c] * size + 14) / 28;
}

static int word_char(u32 c)
{
    if (c <= ' ' || c == '\\' || c == '<' || c == '>' || c == '|')
        return 0;
    return c < 0x80 || (c >= 0xA0 && c < 0xE0);
}

/* text[idx] = the next character; x = pen position from the left edge of the box */
int rn_wrap_here(const u8 *text, int idx, int x, int limit, int size, int spacing)
{
    if (text[idx] != ' ')
        return 0;
    int w = rn_advance(' ', size) + spacing;
    for (int i = idx + 1; word_char(text[i]); i++)
        w += rn_advance(text[i], size) + spacing;
    return x + w >= limit;
}
