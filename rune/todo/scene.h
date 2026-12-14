#ifndef RUNE_TODO_SCENE_H
#define RUNE_TODO_SCENE_H
/* Storage for the checked model. Only active rows have a slot. Keys never
   move to another row. No platform stores pointers into this array. */
enum { WIDTH = 360, HEIGHT = 240, CAPACITY = 65536, FPS = 60, DURATION = 15 };
enum { COUNT, COMPLETE, SERIAL, TIMED, CHECKED, TARGET, SCROLL, HIT, TAB,
       REVEAL, ROW_TOP, FOOTER, POSITION, VELOCITY, PROGRESS, ENTER_ROW,
       EXIT_ROW, PRESS, RELEASE, MATCH, AFTER_FOCUS };
typedef long long Word64;
typedef unsigned long long Clock;
typedef struct { unsigned id, checked; Clock born; } Row;
typedef struct { Row row; int top; Clock until; } ExitRow;
typedef struct {
    Row rows[CAPACITY];
    ExitRow exits[16];
    unsigned next, exit_cursor;
    int count, completed, timed, offset;
    int pos, velocity, target, origin, bar_frame;
    int focus, keyboard, held, hover;
    Word64 held_key;
    int press_slot, press_size, press_from, press_frame;
    Clock now, busy_until;
} Todo;

extern int kern_run(const Word64 *, Word64 *);
static void failed(void);

static Word64 request(int op, Word64 a, Word64 b, Word64 c, Word64 d, Word64 e, Word64 f)
{
    const Word64 args[] = {op, a, b, c, d, e, f};
    Word64 value;
    if (kern_run(args, &value) || value == (-9223372036854775807LL - 1))
        failed();
    return value;
}

static int read_scene(int op, int a, int b, int c, int d)
{
    return (int)request(op, a, b, c, d, 0, 0);
}

static void initialize(Todo *s, int timed)
{
    s->count = s->next = 3;
    s->completed = 1;
    s->offset = s->velocity = s->keyboard = s->hover = s->press_size = 0;
    s->busy_until = 0;
    s->exit_cursor = 0;
    for (int i = 0; i < 16; i++)
        s->exits[i].until = 0;
    s->timed = timed;
    for (int i = 0; i < 3; i++)
        s->rows[i] = (Row){(unsigned)i, i == 0, 0};
    s->pos = s->target = read_scene(TARGET, 3, 1, 0, 0);
    s->bar_frame = s->press_frame = DURATION;
    s->focus = s->held = s->press_slot = -1;
    s->now = DURATION;
}

static Word64 identity(const Todo *s, int slot)
{
    if (slot < 0 || slot > 2*s->count+1)
        return -1;
    if (slot/2 == s->count)
        return slot % 2 ? -3 : -2;
    return s->rows[slot/2].id;
}

static void retarget(Todo *s, int animate)
{
    int goal = read_scene(TARGET, s->count, s->completed, 0, 0);
    if (!animate) {
        s->pos = s->target = goal;
        s->velocity = 0;
        s->bar_frame = DURATION;
    } else if (goal != s->target || s->timed) {
        s->origin = s->pos;
        s->target = goal;
        s->bar_frame = 0;
        if (s->timed)
            s->velocity = 0;
    }
}

static void activate(Todo *s, int slot, int animate)
{
    if (slot < 0 || slot > 2*s->count+1)
        return;
    int i = slot / 2;
    int checked = i < s->count ? s->rows[i].checked : 0;
    Word64 fields[5];
    for (int field = 0; field < 5; field++) {
        fields[field] = request(field, s->count, s->completed, s->next, s->timed, slot, checked);
        if (fields[field] < 0)
            return;
    }
    int n = (int)fields[COUNT];
    if (n < 0 || n > CAPACITY || n > s->count+1 || n < s->count-1 ||
        fields[COMPLETE] > n || fields[SERIAL] > 4294967295LL)
        failed();
    int offset = read_scene(SCROLL, s->count, s->offset, n, 0);
    int focus = read_scene(AFTER_FOCUS, s->count, slot, 0, 0);
    if (s->keyboard)
        offset = read_scene(REVEAL, n, offset, focus, 0);
    if (offset < 0 || focus < 0 || focus > 2*n+1)
        failed();
    if (n > s->count) {
        Clock born = animate && s->timed ? s->now : 0;
        s->rows[s->count] = (Row){s->next, 0, born};
        if (born)
            s->busy_until = born + DURATION;
    } else if (n < s->count) {
        if (animate && s->timed) {
            int y = read_scene(ROW_TOP, s->count, s->offset, i, 0);
            s->busy_until = s->now + DURATION;
            s->exits[s->exit_cursor++ % 16] = (ExitRow){s->rows[i], y, s->busy_until};
        }
        for (int j = i; j < n; j++)
            s->rows[j] = s->rows[j+1];
    } else if (i < n) {
        s->rows[i].checked = (unsigned)fields[CHECKED];
    }
    s->count = n;
    s->completed = (int)fields[COMPLETE];
    s->next = (unsigned)fields[SERIAL];
    s->timed = (int)fields[TIMED];
    s->focus = focus;
    s->offset = offset;
    retarget(s, animate);
}

static int hit(const Todo *s, int x, int y)
{
    return read_scene(HIT, s->count, s->offset, x, y);
}

static void highlight(Todo *s, int slot, int animate)
{
    s->hover = slot >= 0;
    if (slot >= 0)
        s->press_slot = slot;
    s->press_from = s->press_size;
    s->press_frame = animate && s->timed ? 0 : DURATION;
    if (s->press_frame == DURATION)
        s->press_size = s->hover ? 10000 : 0;
}

static void down(Todo *s, int x, int y, int animate)
{
    s->held = hit(s, x, y);
    s->held_key = identity(s, s->held);
    s->keyboard = 0;
    if (s->held >= 0)
        s->focus = s->held;
    highlight(s, s->held, animate);
}

static int match(const Todo *s, int x, int y)
{
    int slot = hit(s, x, y);
    return (int)request(MATCH, s->held, s->held_key, slot, identity(s, slot), 0, 0);
}

static void drag(Todo *s, int x, int y, int animate)
{
    if (s->held < 0)
        return;
    int slot = match(s, x, y);
    if (s->hover != (slot >= 0))
        highlight(s, slot, animate);
}

static void cancel_press(Todo *s)
{
    s->held = s->press_slot = -1;
    s->press_frame = DURATION;
    s->press_size = s->hover = 0;
}

static void up(Todo *s, int x, int y, int animate)
{
    int slot = match(s, x, y);
    s->held = -1;
    highlight(s, -1, animate);
    activate(s, slot, animate);
    if (slot >= 0 && slot % 2 == 0)
        s->press_slot = s->focus;
    else
        cancel_press(s);
}

static void wheel(Todo *s, int points)
{
    cancel_press(s);
    int next = read_scene(SCROLL, s->count, s->offset, s->count, points);
    if (next >= 0)
        s->offset = next;
}

static void key(Todo *s, int direction, int animate)
{
    cancel_press(s);
    s->keyboard = 1;
    if (direction) {
        s->focus = read_scene(TAB, s->count, s->focus, direction, 0);
        s->offset = read_scene(REVEAL, s->count, s->offset, s->focus, 0);
    } else {
        activate(s, s->focus, animate);
    }
}

static int moving(const Todo *s)
{
    return s->pos != s->target || s->velocity || s->now < s->busy_until ||
           s->press_frame < DURATION;
}

static void tick(Todo *s)
{
    s->now++;
    if (s->pos != s->target || s->velocity) {
        if (s->timed) {
            if (s->bar_frame < DURATION)
                s->bar_frame++;
            s->pos = read_scene(PROGRESS, s->bar_frame, s->origin, s->target, 0);
        } else {
            int p = read_scene(POSITION, s->pos, s->velocity, s->target, 0);
            s->velocity = read_scene(VELOCITY, s->pos, s->velocity, s->target, 0);
            s->pos = p;
        }
    }
    if (s->press_frame < DURATION)
        s->press_size = read_scene(s->hover ? PRESS : RELEASE, ++s->press_frame,
                                   s->press_from, s->hover ? 10000 : 0, 0);
}

/* Carry partial frames between callbacks. Limit catch-up after suspension. */
static void advance(Todo *s, Clock elapsed_us, Clock *fraction)
{
    *fraction += FPS * (elapsed_us > 1000000 ? 1000000 : elapsed_us);
    for (unsigned i = 0; i < *fraction/1000000 && moving(s); i++)
        tick(s);
    *fraction %= 1000000;
}
#endif
