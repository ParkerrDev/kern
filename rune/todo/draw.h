#ifndef RUNE_TODO_DRAW_H
#define RUNE_TODO_DRAW_H
#include "scene.h"

/* Shared display list. Bounds are in whole logical points, with top-left
   origin. Every string owns its storage, including generated titles. */
enum { BACKGROUND = 0x121314, CARD = 0x1c1d20, TEXT = 0xeff0f2,
       MUTED = 0xa2a5aa, TRACK = 0x262728, OFF = 0x303033, BLUE = 0x4392f7 };
enum { BOX, BODY, LABEL, CLIP, RESTORE };
typedef struct { int kind, x, y, w, h, radius, color; char text[32]; } Draw;
typedef struct { int count; Draw items[128]; } Canvas;

static Draw *emit(Canvas *list, int kind, int x, int y, int w, int h, int radius, int color)
{
    if (list->count >= 128)
        failed();
    Draw *item = &list->items[list->count++];
    item->kind = kind;
    item->x = x;
    item->y = y;
    item->w = w;
    item->h = h;
    item->radius = radius;
    item->color = color;
    item->text[0] = 0;
    return item;
}

static void box(Canvas *list, int x, int y, int w, int h, int radius, int color)
{
    if (w > 0 && h > 0)
        emit(list, BOX, x, y, w, h, radius, color);
}

static void label(Canvas *list, int kind, int x, int y, int w, int color,
                  const char *title, unsigned number)
{
    Draw *item = emit(list, kind, x, y, w, 16, 0, color);
    int i = 0;
    while (title[i] && i < 20) {
        item->text[i] = title[i];
        i++;
    }
    if (number) {
        char digits[10];
        int n = 0;
        do {
            digits[n++] = '0' + number % 10;
            number /= 10;
        } while (number);
        while (n)
            item->text[i++] = digits[--n];
    }
    item->text[i] = 0;
}

static int fade(int color, int opacity)
{
    int result = 0;
    for (int shift = 0; shift <= 16; shift += 8) {
        int c = (color >> shift) & 255, bg = (BACKGROUND >> shift) & 255;
        result |= (bg + (c-bg)*opacity/10000) << shift;
    }
    return result;
}

static void draw_row(Canvas *list, const Todo *s, Row row, int top, int alpha, int slot)
{
    static const char *titles[] = {"Write the view", "Run it headless", "Ship it"};
    const char *title = row.id < 3 ? titles[row.id] : "Todo ";
    int active = slot >= 0 && s->press_slot == slot;
    int size = active && s->timed && s->press_size >= 6250 ? 7 : 8;
    int focus = slot >= 0 && s->keyboard ? s->focus : -4;
    int check = row.checked ? BLUE : OFF;
    if (active && s->press_size)
        check = row.checked ? 0x6da8fa : 0x4a4c51;
    box(list, 24, top, 312, 36, 6, fade(CARD, alpha));
    if (focus == slot) {
        box(list, 32, top+6, 24, 24, 12, BLUE);
        box(list, 34, top+8, 20, 20, 10, CARD);
    }
    box(list, 44-size, top+18-size, 2*size, 2*size, size, fade(check, alpha));
    label(list, BODY, 64, top+10, 202, fade(row.checked ? MUTED : TEXT, alpha),
          title, row.id < 3 ? 0 : row.id+1);
    label(list, LABEL, 278, top+10, 46, fade(MUTED, alpha), "Remove", 0);
    if (focus == slot+1)
        box(list, 278, top+28, 46, 2, 1, BLUE);
}

static void draw_scene(Canvas *list, const Todo *s)
{
    list->count = 0;
    box(list, 0, 0, WIDTH, HEIGHT, 0, BACKGROUND);
    box(list, 24, 24, 312, 4, 2, TRACK);
    int width = (s->pos+500)/1000;
    box(list, 24, 24, width > 312 ? 312 : width, 4, 2, BLUE);
    int footer = read_scene(FOOTER, s->count, 0, 0, 0);
    /* Departing keys can stay visible after the list has shrunk. */
    emit(list, CLIP, 24, 40, 312, 149, 0, 0);
    for (int i = 0; i < 16; i++) {
        ExitRow old = s->exits[i];
        if (old.until > s->now) {
            int frame = DURATION - (int)(old.until-s->now);
            int alpha = read_scene(EXIT_ROW, frame, 10000, 0, 0);
            if (alpha)
                draw_row(list, s, old.row, old.top, alpha, -2);
        }
    }
    for (int i = s->offset/40; i < s->count; i++) {
        int y = read_scene(ROW_TOP, s->count, s->offset, i, 0);
        if (y >= footer-12)
            break;
        Row row = s->rows[i];
        Clock age = s->now-row.born;
        int alpha = age >= DURATION ? 10000 : read_scene(ENTER_ROW, (int)age, 0, 10000, 0);
        draw_row(list, s, row, y, alpha, 2*i);
    }
    emit(list, RESTORE, 0, 0, 0, 0, 0, 0);
    int shift = s->press_slot == 2*s->count && s->press_size >= 5000 ? 1 : 0;
    int enabled = s->count < CAPACITY && s->next < 4294967295U;
    label(list, LABEL, 24+shift, footer, 63, enabled ? BLUE : MUTED, "Add a todo", 0);
    label(list, LABEL, 258, footer, 78, s->timed ? BLUE : MUTED, "Timed curves", 0);
    if (s->keyboard && s->focus >= 2*s->count) {
        int add = s->focus == 2*s->count;
        box(list, add ? 24 : 258, footer+17, add ? 63 : 78, 2, 1, BLUE);
    }
}
#endif
