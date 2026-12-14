#ifndef KERN_TODO_WINDOW_H
#define KERN_TODO_WINDOW_H
#include "storage.h"

/* The platform sends one event per call. Only the task can change rows,
   focus, animation or display commands. Each window owns its task arena. */
enum { WIDTH = 360, HEIGHT = 240, FPS = 60 };
enum { BOX, BODY, LABEL, CLIP, RESTORE };
typedef unsigned long long Clock;
typedef struct { int kind, x, y, w, h, radius, color; char text[32]; } Draw;
typedef struct { int count; Draw items[128]; } Canvas;
typedef struct { unsigned id, checked; Clock born; } Row;
typedef struct {
    int count, completed;
    unsigned next;
    int timed, offset, focus, held, hover, pos, velocity, active, result, carry, keyboard;
    Row rows[12];  /* Sample for the upstream scene checks. */
    Clock arena[(TODO_STORAGE+7)/8];
} Todo;
_Static_assert(sizeof(Draw) == 60 && sizeof(Canvas) == 7684, "display layout");
_Static_assert(__builtin_offsetof(Todo, rows) == 56 && sizeof(Row) == 16, "reply layout");

extern int kern_stream(Clock *);
static void failed(void);

static Clock send_event(Todo *s, int op, int x, int y, int animate, void *out, Clock cap)
{
    int event[] = {op, x, y, animate};
    Clock *p = s->arena;
    p[4] = (Clock)event;
    p[5] = sizeof event;
    p[6] = 0;
    p[7] = (Clock)out;
    p[8] = cap;
    p[9] = 0;
    int status = kern_stream(p);
    p[4] = p[7] = 0;
    if (status || p[6] != sizeof event || p[9] > cap)
        failed();
    return p[9];
}

static void update(Todo *s, int op, int a, int b, int animate)
{
    Clock n = send_event(s, op, a, b, animate, s, __builtin_offsetof(Todo, arena));
    if (n < 56 || s->count < 0 || s->count > 65536 ||
        n != 56 + sizeof(Row) * (s->count < 12 ? s->count : 12))
        failed();
}

static void initialize(Todo *s, int mode) { update(s, 0, mode, 0, 0); }
static void down(Todo *s, int x, int y, int a) { update(s, 1, x, y, a); }
static void drag(Todo *s, int x, int y, int a) { update(s, 2, x, y, a); }
static void up(Todo *s, int x, int y, int a) { update(s, 3, x, y, a); }
static void cancel_press(Todo *s) { update(s, 4, 0, 0, 0); }
static void wheel(Todo *s, int points) { update(s, 5, points, 0, 0); }
static void key(Todo *s, int direction, int a) { update(s, 6, direction, 0, a); }
static void advance(Todo *s, Clock us, Clock *fraction)
{
    update(s, 7, us > 1000000 ? 1000000 : (int)us, (int)*fraction, 0);
    *fraction = (Clock)s->carry;
}
static int moving(const Todo *s) { return s->active; }
static int hit(Todo *s, int x, int y) { update(s, 8, x, y, 0); return s->result; }
static void activate(Todo *s, int slot, int a) { update(s, 9, slot, 0, a); }

static void draw_scene(Canvas *list, Todo *s)
{
    Clock n = send_event(s, 10, 0, 0, 0, list, sizeof *list);
    if (n < 4 || list->count < 2 || list->count > 128 ||
        n != 4 + sizeof(Draw) * list->count)
        failed();
    for (int i = 0; i < list->count; i++)
        if (list->items[i].text[31] != 0)
            failed();
}
#endif
