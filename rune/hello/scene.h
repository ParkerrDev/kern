#ifndef RUNE_HELLO_SCENE_H
#define RUNE_HELLO_SCENE_H

#define SC_ERROR (-9223372036854775807LL - 1)
typedef struct { long long on, position, speed; } Scene;
enum SceneEvent { SC_TICK, SC_CLICK, SC_SPACE, SC_ENTER, SC_ACTIVATE };
enum SceneField { SC_ON, SC_POSITION, SC_SPEED, SC_LEFT, SC_TOP, SC_KNOB_X,
                  SC_HIT, SC_CHECKED, SC_TARGET };

extern int kern_run(const long long *args, long long *result);

static inline long long scene_query(const Scene *s, enum SceneEvent event,
                                    enum SceneField field, int x, int y)
{
    const long long args[] = {s->on, s->position, s->speed, event, field, x, y};
    long long result;
    return kern_run(args, &result) == 0 ? result : SC_ERROR;
}

static inline long long scene_get(const Scene *s, enum SceneField field, int x, int y)
{
    /* Ticks preserve the switch. Activation preserves the spring. */
    return scene_query(s, field == SC_ON ? SC_TICK : SC_ACTIVATE, field, x, y);
}

static inline int scene_moving(const Scene *s)
{
    long long target = scene_get(s, SC_TARGET, 0, 0);
    if (target == SC_ERROR)
        return -1;
    return s->speed != 0 || s->position != target;
}

static inline int scene_update(Scene *s, enum SceneEvent event, int x, int y, int animate)
{
    /* Read one snapshot. A failed call must leave the entire prior frame intact. */
    Scene next;
    next.on = scene_query(s, event, SC_ON, x, y);
    if (next.on == SC_ERROR)
        return 1;
    next.position = scene_query(s, event, SC_POSITION, x, y);
    if (next.position == SC_ERROR)
        return 1;
    next.speed = scene_query(s, event, SC_SPEED, x, y);
    if (next.speed == SC_ERROR)
        return 1;
    if (!animate) {
        next.position = scene_get(&next, SC_TARGET, 0, 0);
        if (next.position == SC_ERROR)
            return 1;
        next.speed = 0;
    }
    *s = next;
    return 0;
}

#endif
