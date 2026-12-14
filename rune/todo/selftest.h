#ifndef RUNE_TODO_SELFTEST_H
#define RUNE_TODO_SELFTEST_H
#include "draw.h"

static int same_text(const char *a, const char *b)
{
    while (*a && *a == *b) {
        ++a;
        ++b;
    }
    return *a == *b;
}

static int has_text(const Canvas *c, const char *text)
{
    for (int i = 0; i < c->count; i++)
        if (same_text(c->items[i].text, text))
            return 1;
    return 0;
}

/* Entries come from the unmodified upstream tree inspector. The first
   key is zero, so use signed one-based serials to carry checked state. */
typedef struct {
    int timed, length, taps[12][2], count, marks[12], mode, width, footer, offset;
} Example;
static const Example cases[] = {
#include "cases.h"
};

static int compare_upstream(Todo *s, Canvas *display)
{
    for (unsigned k = 0; k < sizeof(cases)/sizeof(cases[0]); k++) {
        const Example *ref = &cases[k];
        initialize(s, ref->timed);
        for (int j = 0; j < ref->length; j++) {
            int x = ref->taps[j][0], y = ref->taps[j][1];
            down(s, x, y, 0);
            up(s, x, y, 0);
        }
        draw_scene(display, s);
        /* Rune rounds tree coordinates to hundredths, Kern truncates
           the progress fraction to thousandths. */
        if (s->count != ref->count || s->timed != ref->mode || s->offset != ref->offset ||
            s->pos < ref->width-5 || s->pos > ref->width+5 ||
            display->items[display->count-2].y != ref->footer)
            return 20+(int)k;
        for (int j = 0; j < s->count; j++) {
            int mark = (int)s->rows[j].id + 1;
            if ((s->rows[j].checked ? mark : -mark) != ref->marks[j])
                return 20+(int)k;
        }
    }
    return 0;
}

/* Execute the same handlers, bridge and display-list builder as the window. */
static int selftest(Todo *s, Canvas *display)
{
    initialize(s, 0);
    draw_scene(display, s);
    if (s->pos != 104000 || display->items[2].w != 104 ||
        !has_text(display, "Write the view") || !has_text(display, "Ship it") ||
        hit(s, 35, 50) != -1 || hit(s, 44, 50) != 0)
        return 1;
    down(s, 44, 98, 1);
    drag(s, 0, 0, 1);
    if (s->hover)
        return 2;
    up(s, 44, 98, 1);
    Clock remainder = 0;
    advance(s, 100000, &remainder);
    if (s->completed != 2 || s->pos != 158676 || s->velocity != 626894)
        return 3;
    advance(s, 1000000, &remainder);
    if (moving(s) || s->pos != 208000)
        return 4;
    /* Remove the first row between down and up. Row one now has another key. */
    down(s, 44, 98, 0);
    activate(s, 1, 0);
    up(s, 44, 98, 0);
    if (s->rows[0].id != 1 || s->rows[1].id != 2 || s->rows[1].checked ||
        s->completed != 1 || s->count != 2)
        return 5;
    down(s, 280, 135, 1);
    up(s, 280, 135, 1);
    if (!s->timed)
        return 6;
    down(s, 36, 135, 1);
    up(s, 36, 135, 1);
    advance(s, 250000, &remainder);
    draw_scene(display, s);
    if (s->next != 4 || s->count != 3 || s->pos != 104000 ||
        moving(s) || !has_text(display, "Todo 4"))
        return 7;
    for (int i = 0; i < 6; i++)
        key(s, 0, 0);
    if (s->count != 9 || s->offset != 207 || s->focus != 18)
        return 8;
    wheel(s, -80);
    key(s, 0, 0);
    if (s->offset != 127 || s->count != 10)
        return 9;
    key(s, -1, 0);
    if (s->focus != 19 || s->offset != 247)
        return 10;
    while (s->count)
        activate(s, 1, 0);
    if (s->offset || s->completed || s->pos || s->focus)
        return 11;
    key(s, 0, 0);
    draw_scene(display, s);
    if (!has_text(display, "Todo 12") || s->rows[0].id != 11)
        return 12;
    key(s, 1, 0);
    key(s, 1, 0);
    key(s, 0, 0);
    if (s->completed != 1 || s->pos != 312000)
        return 13;
    return compare_upstream(s, display);
}
#endif
